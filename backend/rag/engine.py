"""
KSP Sentinel — LlamaIndex Intelligence Core v2
Layer C: RouterQueryEngine + NL→SQL + ReActAgent + Redis Memory

Architecture:
  1. Language detect → translate Kannada→English
  2. Query Router decides: STRUCTURED (SQL) | SEMANTIC (Qdrant) | HYBRID
  3. ReActAgent calls analytics FunctionTools as needed
  4. Redis-backed per-session ChatMemoryBuffer
  5. Single Gemini API call with full context
  6. Translate response back to Kannada if needed
  7. Source citations from Qdrant hits
"""

import os
import sqlite3
import asyncio
import hashlib
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

# ── LlamaIndex core ────────────────────────────────────────────────────────────
from llama_index.core import Settings, SQLDatabase
from llama_index.core.query_engine import NLSQLTableQueryEngine
from llama_index.core.agent import ReActAgent
from llama_index.core.llms import LLM
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

# ── Gemini via LlamaIndex ──────────────────────────────────────────────────────
from llama_index.llms.gemini import Gemini
import google.generativeai as genai

# ── Internal modules ───────────────────────────────────────────────────────────
from .memory       import add_turn, get_history_block, clear_session, get_history
from .vector_store import retrieve, warmup as qdrant_warmup
from .tools        import ALL_TOOLS
from .language     import prepare_query, localize_response

# ── Paths & Config ────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent.parent.parent
DATA_DIR     = BASE_DIR / "data"
DB_PATH      = DATA_DIR / "crime.db"
HF_CACHE     = str(BASE_DIR / ".hf_cache")

API_KEY      = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable is required")
_raw_model   = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
GEMINI_MODEL = _raw_model.replace("models/", "")

genai.configure(api_key=API_KEY)

# ── System prompt ──────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """\
You are KSP-AI, an expert crime intelligence analyst for Karnataka State Police.
You have access to the state's 2024 FIR database, district statistics, crime motives,
and network analysis tools.

Rules:
- Cite FIR numbers or district data when available (e.g., DIST-BEN-2024).
- Use bullet points for lists of data.
- Format currency as Indian Rupees (₹).
- Maintain law-enforcement professionalism.
- If data is insufficient, say so clearly.
- Respond in the SAME LANGUAGE as the investigator's query (English or Kannada).
- When analysis tools are available, use them for precise data-backed answers.\
"""

# ── Singletons ────────────────────────────────────────────────────────────────
_embed:     Optional[HuggingFaceEmbedding] = None
_llm:       Optional[LLM]                  = None
_sql_engine: Optional[NLSQLTableQueryEngine] = None
_agent:     Optional[ReActAgent]            = None


# ══════════════════════════════════════════════════════════════════════════════
# Init helpers
# ══════════════════════════════════════════════════════════════════════════════

def _get_embed() -> HuggingFaceEmbedding:
    global _embed
    if _embed is None:
        _embed = HuggingFaceEmbedding(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            trust_remote_code=False,
            cache_folder=HF_CACHE,
        )
        Settings.embed_model = _embed
        print("✅ Embed model ready")
    return _embed


def _get_llm() -> LLM:
    global _llm
    if _llm is None:
        _llm = Gemini(
            model=f"models/{GEMINI_MODEL}",
            api_key=API_KEY,
            temperature=0.2,
            max_tokens=1024,
        )
        Settings.llm = _llm
        print(f"✅ LLM ready: {GEMINI_MODEL}")
    return _llm


def _get_sql_engine() -> NLSQLTableQueryEngine:
    """NL→SQL engine over the crime SQLite tables."""
    global _sql_engine
    if _sql_engine is None:
        from sqlalchemy import create_engine as sa_create_engine
        sa_engine = sa_create_engine(f"sqlite:///{DB_PATH}")
        sql_db    = SQLDatabase(
            sa_engine,
            include_tables=[
                "district_crimes", "monthly_motives", "vulnerable_crimes",
                "firs", "accused", "victims", "financial_transactions", "relationship_edges"
            ],
        )
        _sql_engine = NLSQLTableQueryEngine(
            sql_database=sql_db,
            llm=_get_llm(),
            synthesize_response=True,
            verbose=False,
        )
        print("✅ NL→SQL engine ready (all 8 tables registered)")
    return _sql_engine


def _get_agent() -> ReActAgent:
    """ReActAgent with all 9 analytics FunctionTools."""
    global _agent
    if _agent is None:
        _agent = ReActAgent(
            tools=ALL_TOOLS,
            llm=_get_llm(),
            verbose=False,
            system_prompt=SYSTEM_PROMPT,
        )
        print(f"✅ ReActAgent ready with {len(ALL_TOOLS)} tools")
    return _agent


# ══════════════════════════════════════════════════════════════════════════════
# Query Router
# ══════════════════════════════════════════════════════════════════════════════

# Keywords that suggest structured DB queries
_STRUCTURED_TRIGGERS = {
    "how many", "total", "count", "top", "rank", "highest", "lowest",
    "trend", "increase", "decrease", "year", "compare", "which district",
    "motive", "reason", "why", "statistics", "stats", "percentage",
    "most", "least", "worst", "best",
}
# Keywords that suggest agentic tool use
_AGENT_TRIGGERS = {
    "hotspot", "cluster", "network", "connection", "gang", "associate",
    "risk score", "profile", "predict", "forecast", "pattern",
    "map", "geo", "spatial", "heatmap",
}


def _route_query(query: str) -> str:
    """
    Decide which engine to use:
      - 'agent'    → ReActAgent (multi-tool reasoning)
      - 'sql'      → NL→SQL engine (direct structured query)
      - 'hybrid'   → Both vector + SQL context + direct Gemini call
    """
    q = query.lower()

    # Agent for complex multi-step analysis
    if any(t in q for t in _AGENT_TRIGGERS):
        return "agent"

    # SQL for factual structured lookups
    if any(t in q for t in _STRUCTURED_TRIGGERS):
        return "sql"

    # Default: hybrid (semantic + SQL context)
    return "hybrid"


# ══════════════════════════════════════════════════════════════════════════════
# SQL Context builder (fast, no LLM — same as v1)
# ══════════════════════════════════════════════════════════════════════════════

def _sql_context(query: str) -> str:
    """Structured SQL lookup injected directly into prompt."""
    conn  = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    parts: List[str] = []
    q = query.lower()

    try:
        DISTRICTS = [
            "bengaluru","bangalore","mysuru","mysore","mangaluru","hubballi","dharwad",
            "belagavi","kalaburagi","tumakuru","shivamogga","davanagere","ballari",
            "vijayapur","raichur","udupi","chikkamagaluru","kodagu","mandya",
            "chamarajanagar","chickballapura","kolar","chitradurga","bagalkot",
            "gadag","haveri","uttara kannada","yadgir","vijayanagara","koppal","bidar",
        ]
        for dist in DISTRICTS:
            if dist in q:
                rows = conn.execute("""
                    SELECT district, murder, rape, theft, cyber_crime, robbery,
                           dacoity, molestation, pocso, total_crimes
                    FROM   district_crimes WHERE LOWER(district) LIKE ?
                """, (f"%{dist}%",)).fetchall()
                for r in rows:
                    parts.append(
                        f"\n=== {r['district'].upper()} CRIME DATA (2024) ===\n"
                        f"Total: {r['total_crimes']:,} | Murder: {r['murder']} | "
                        f"Theft: {r['theft']:,} | Cyber: {r['cyber_crime']:,} | "
                        f"Rape: {r['rape']} | Robbery: {r['robbery']} | POCSO: {r['pocso']}"
                    )

        CRIME_MAP = {
            "murder":"murder","rape":"rape","theft":"theft","cyber":"cyber_crime",
            "fraud":"cyber_crime","robbery":"robbery","dacoity":"dacoity",
            "molestation":"molestation","pocso":"pocso","dowry":"dowry_deaths",
            "burglary":"burglary_day","hurt":"hurt","riot":"riots",
        }
        for kw, col in CRIME_MAP.items():
            if kw in q:
                rows = conn.execute(f"""
                    SELECT district, {col} AS count FROM district_crimes
                    WHERE {col} > 0 ORDER BY {col} DESC LIMIT 8
                """).fetchall()
                if rows:
                    total = sum(r["count"] for r in rows)
                    parts.append(f"\n=== {col.upper()} RANKINGS (2024) ===")
                    parts.append(f"Karnataka total: {total:,}")
                    for r in rows:
                        parts.append(f"• {r['district']}: {r['count']}")

        TREND_KWS = ["trend","increase","surge","rise","compare","year","previous","2024","2023"]
        if any(kw in q for kw in TREND_KWS):
            rows = conn.execute("""
                SELECT major_crime,
                       SUM(ytd_current) AS cur, SUM(ytd_previous) AS prev,
                       ROUND((CAST(SUM(ytd_current) AS REAL) - SUM(ytd_previous))
                             / MAX(SUM(ytd_previous),1)*100, 1) AS pct
                FROM monthly_motives GROUP BY major_crime
                ORDER BY ABS(pct) DESC LIMIT 10
            """).fetchall()
            if rows:
                parts.append("\n=== YEAR-ON-YEAR TRENDS ===")
                for r in rows:
                    arrow = "↑" if r["pct"] > 0 else "↓"
                    parts.append(f"• {r['major_crime'][:40]}: {r['cur']} cases {arrow}{abs(r['pct'])}%")

        MOTIVE_KWS = ["motive","reason","why","cause","gang","rivalry","dowry","quarrel","property"]
        if any(kw in q for kw in MOTIVE_KWS):
            rows = conn.execute("""
                SELECT major_crime, motive, ytd_current FROM monthly_motives
                WHERE ytd_current > 10 ORDER BY ytd_current DESC LIMIT 12
            """).fetchall()
            if rows:
                parts.append("\n=== CRIME MOTIVES (2024) ===")
                for r in rows:
                    parts.append(f"• {r['major_crime'][:35]} | {r['motive']}: {r['ytd_current']} cases")

        if not parts:
            s = conn.execute("""
                SELECT SUM(total_crimes) AS t, SUM(murder) AS m,
                       SUM(cyber_crime) AS c, SUM(theft) AS th, COUNT(*) AS d
                FROM district_crimes
            """).fetchone()
            top = conn.execute("""
                SELECT district FROM district_crimes ORDER BY total_crimes DESC LIMIT 3
            """).fetchall()
            parts.append(
                f"KARNATAKA 2024: {s['t']:,} total crimes | {s['m']} murders | "
                f"{s['c']:,} cyber | {s['th']:,} thefts | {s['d']} districts\n"
                f"Top districts: {', '.join(r['district'] for r in top)}"
            )

    except Exception as e:
        print(f"⚠️  SQL context error: {e}")
    finally:
        conn.close()

    return "\n".join(parts)


# ══════════════════════════════════════════════════════════════════════════════
# Main chat function
# ══════════════════════════════════════════════════════════════════════════════

async def chat(
    query:      str,
    session_id: str = "default",
    language:   str = "en",
) -> Dict[str, Any]:
    """
    Full RAG pipeline v2 with Explainability Trace & Accountability Audit Seal:
      1. Language detect + translate
      2. Route query → agent | sql | hybrid
      3. Retrieve Qdrant sources for citations
      4. Build context + history
      5. One Gemini call (or agent reasoning loop)
      6. Translate response back
      7. Store in Redis memory
      8. Compile evidence trail & digital signature hash
    """
    reasoning_steps = []

    # ── Step 1: Language ──────────────────────────────────────────────────────
    original_query  = query
    english_query, detected_lang = prepare_query(query, language)
    effective_lang  = detected_lang if language == "auto" else language

    reasoning_steps.append({
        "title": "Query Translation & Analysis",
        "detail": f"Detected language: {detected_lang.upper()}. Processed query: '{english_query}'." if detected_lang != "en" else f"Analyzed query: '{english_query}'.",
        "status": "success"
    })

    # ── Step 2: Route ─────────────────────────────────────────────────────────
    route = _route_query(english_query)
    print(f"🔀 Route → {route.upper()} | Lang: {effective_lang}")

    reasoning_steps.append({
        "title": "Decision Routing Engine",
        "detail": f"Engine selected route: {route.upper()} based on query trigger tokens.",
        "status": "success"
    })

    ai_text    = ""
    sources    = []
    sql_result = ""

    # ── Step 3: Qdrant semantic retrieval (always, for citations) ─────────────
    semantic_nodes = retrieve(english_query, top_k=5)
    sources = [
        {
            "fir_number":      n["fir_number"],
            "crime_type":      n["crime_type"],
            "location":        n["location"],
            "year":            n["year"],
            "relevance_score": n["relevance_score"],
        }
        for n in semantic_nodes
        if n["relevance_score"] > 0.15
    ]

    # ── Step 4: Execute route ─────────────────────────────────────────────────
    _get_embed()

    if route == "agent":
        # Multi-step reasoning via ReActAgent + tools
        trace_events = []
        try:
            agent   = _get_agent()
            history = get_history_block(session_id)
            full_q  = f"{history}\n\nQuery: {english_query}" if history else english_query
            
            # Start workflow run
            handler = agent.run(user_msg=full_q)
            
            # Concurrently listen to events
            async def collect_events():
                async for ev in handler.stream_events():
                    ev_type = ev.__class__.__name__
                    trace_item = {"type": ev_type}
                    if ev_type == "ToolCall":
                        trace_item["tool_name"] = getattr(ev, "tool_name", "")
                        trace_item["tool_kwargs"] = getattr(ev, "tool_kwargs", {})
                    elif ev_type == "ToolCallResult":
                        trace_item["tool_name"] = getattr(ev, "tool_name", "")
                        trace_item["tool_kwargs"] = getattr(ev, "tool_kwargs", {})
                        trace_item["tool_output"] = str(getattr(ev, "tool_output", ""))
                    elif ev_type == "AgentOutput":
                        resp_obj = getattr(ev, "response", None)
                        if resp_obj:
                            trace_item["content"] = str(resp_obj.content)
                    trace_events.append(trace_item)
            
            # Wait for both
            resp, _ = await asyncio.gather(handler, collect_events())
            ai_text = str(resp)

            # Compile trace events into reasoning_steps
            for ev in trace_events:
                if ev["type"] == "ToolCall":
                    reasoning_steps.append({
                        "title": f"Agent Tool Call: {ev['tool_name']}",
                        "detail": f"Invoked analysis function tool with arguments: {ev['tool_kwargs']}",
                        "status": "success"
                    })
                elif ev["type"] == "ToolCallResult":
                    reasoning_steps.append({
                        "title": "Tool Execution Result",
                        "detail": f"Returned data payload: {ev['tool_output']}",
                        "status": "success"
                    })
                elif ev["type"] == "AgentOutput":
                    content = ev.get("content", "")
                    if "Thought:" in content:
                        thought = content.split("Thought:")[1].split("Answer:")[0].strip()
                        reasoning_steps.append({
                            "title": "AI Agent Reasoning Step",
                            "detail": thought,
                            "status": "success"
                        })
        except Exception as e:
            print(f"⚠️  ReActAgent error: {e} — falling back to hybrid")
            route = "hybrid"

    if route == "sql":
        # NL→SQL structured query
        try:
            sql_engine = _get_sql_engine()
            resp       = sql_engine.query(english_query)
            sql_result = str(resp)
            
            # Extract metadata
            sql_query = resp.metadata.get("sql_query", "")
            sql_raw_res = resp.metadata.get("result", "")
            
            if sql_query:
                reasoning_steps.append({
                    "title": "NL→SQL Model Translation",
                    "detail": f"Parsed query to executable SQLite query:\n```sql\n{sql_query}\n```",
                    "status": "success"
                })
            if sql_raw_res:
                reasoning_steps.append({
                    "title": "Database Schema Retrieval",
                    "detail": f"Fetched raw database records: {str(sql_raw_res)}",
                    "status": "success"
                })
        except Exception as e:
            print(f"⚠️  NL→SQL error: {e} — falling back to hybrid")
            route = "hybrid"

    if route == "hybrid" or (route == "sql" and sql_result):
        # Build context and make single Gemini call
        sql_ctx = _sql_context(english_query)
        context_parts = []

        if sql_result:
            context_parts.append(f"SQL QUERY RESULT:\n{sql_result}")
        if sql_ctx:
            context_parts.append(f"STRUCTURED DB CONTEXT:\n{sql_ctx}")
            reasoning_steps.append({
                "title": "Relational Context Lookup",
                "detail": f"Retrieved structural metrics from database table logs for relevance matching.",
                "status": "success"
            })
        if semantic_nodes:
            context_parts.append("SEMANTIC SEARCH (relevant FIR records):")
            searched_nodes_info = []
            for n in semantic_nodes[:4]:
                context_parts.append(
                    f"  [{n['fir_number']}] {n['crime_type']} @ {n['location']} "
                    f"({n['year']}) — {n['document'][:200]} [score={n['relevance_score']:.2f}]"
                )
                searched_nodes_info.append(f"{n['fir_number']} (Correlation Score: {n['relevance_score']:.2f})")
            
            reasoning_steps.append({
                "title": "Semantic Index Vector Search",
                "detail": f"Queried Qdrant embeddings. Found top correlated matches: {', '.join(searched_nodes_info)}",
                "status": "success"
            })

        full_context = "\n".join(context_parts) or "No specific records found."
        history_block = get_history_block(session_id)

        prompt = f"""{SYSTEM_PROMPT}

{history_block}

CRIME DATABASE CONTEXT:
{full_context}

INVESTIGATOR QUERY: {english_query}

Provide a detailed, evidence-grounded response. Cite specific data points where available.
"""
        try:
            reasoning_steps.append({
                "title": "Generative Context Assembly",
                "detail": f"Prepared prompt payload ({len(prompt)} characters) with database bindings. Sent to Gemini ({GEMINI_MODEL}) under strict low-temperature (0.2) grounding constraints.",
                "status": "success"
            })
            
            model   = genai.GenerativeModel(GEMINI_MODEL)
            resp    = model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.2,
                    max_output_tokens=1024,
                ),
            )
            ai_text = resp.text or ""
        except Exception as e:
            ai_text = "⚠️ LLM API service connection unavailable or quota limits reached."

    # ── Step 5: Translate response ────────────────────────────────────────────
    if effective_lang == "kn" and ai_text:
        ai_text = localize_response(ai_text, "kn")
        reasoning_steps.append({
            "title": "Localization Response Phase",
            "detail": "Translated synthesized answer back to Kannada to maintain language consistency.",
            "status": "success"
        })

    # ── Step 6: Store in Redis memory ─────────────────────────────────────────
    add_turn(session_id, "user",      original_query)
    add_turn(session_id, "assistant", ai_text[:4000])

    # ── Step 7: Generate Law-Enforcement Compliance Seal ──────────────────────
    timestamp = datetime.utcnow().isoformat()
    seal_raw = {
        "agency": "Karnataka State Police",
        "system": "KSP Sentinel Core",
        "session_id": session_id,
        "query": original_query,
        "route": route,
        "timestamp": timestamp,
        "integrity_mode": "Strict RAG Grounding",
        "model_version": GEMINI_MODEL
    }
    seal_str = json.dumps(seal_raw, sort_keys=True)
    seal_hash = hashlib.sha256(seal_str.encode("utf-8")).hexdigest()
    
    compliance_seal = {
        **seal_raw,
        "seal_hash": f"KSP-SEC-{seal_hash[:16].upper()}"
    }

    return {
        "response":         ai_text,
        "sources":          sources,
        "route_used":       route,
        "translated_query": english_query,
        "original_query":   original_query,
        "language":         effective_lang,
        "reasoning_steps":  reasoning_steps,
        "compliance_seal":  compliance_seal
    }


# ══════════════════════════════════════════════════════════════════════════════
# Re-export for backwards compatibility
# ══════════════════════════════════════════════════════════════════════════════

def warmup() -> None:
    """Pre-load everything at startup."""
    try:
        _get_embed()
        qdrant_warmup()
        print("✅ KSP Intelligence Core v2 warmed up")
    except Exception as e:
        print(f"⚠️  Warmup failed: {e}")
