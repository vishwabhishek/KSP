"""
KSP Sentinel — Qdrant Vector Store Manager

Replaces ChromaDB with Qdrant for production-grade vector search.
- Connects to Docker-hosted Qdrant on localhost:6333
- Creates/loads the 'fir_documents' collection
- Migrates existing ChromaDB data if Qdrant collection is empty
- Used by the RAG engine for semantic FIR document retrieval
"""

import os
import sqlite3
import uuid
from typing import List, Dict, Optional
from pathlib import Path

from llama_index.core import VectorStoreIndex, Settings, StorageContext
from llama_index.core.schema import TextNode
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

# ── Config ─────────────────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).parent.parent.parent
DATA_DIR      = BASE_DIR / "data"
DB_PATH       = DATA_DIR / "crime.db"
CHROMA_PATH   = DATA_DIR / "chroma_db"      # old store (for migration)

QDRANT_HOST   = os.getenv("QDRANT_HOST",       "localhost")
QDRANT_PORT   = int(os.getenv("QDRANT_PORT",   "6333"))
COLLECTION    = os.getenv("QDRANT_COLLECTION",  "fir_documents")
EMBED_DIM     = 384   # all-MiniLM-L6-v2 output dim
EMBED_MODEL   = "sentence-transformers/all-MiniLM-L6-v2"
HF_CACHE      = str(BASE_DIR / ".hf_cache")

# ── Singletons ─────────────────────────────────────────────────────────────────
_qdrant_client: Optional[QdrantClient] = None
_index: Optional[VectorStoreIndex]     = None
_embed: Optional[HuggingFaceEmbedding] = None


def _get_embed() -> HuggingFaceEmbedding:
    global _embed
    if _embed is None:
        _embed = HuggingFaceEmbedding(
            model_name=EMBED_MODEL,
            trust_remote_code=False,
            cache_folder=HF_CACHE,
        )
        Settings.embed_model = _embed
        print("✅ HuggingFace embed model ready (all-MiniLM-L6-v2)")
    return _embed


def _get_qdrant_client() -> QdrantClient:
    global _qdrant_client
    if _qdrant_client is None:
        _qdrant_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT, timeout=10)
        # Ensure collection exists
        existing = [c.name for c in _qdrant_client.get_collections().collections]
        if COLLECTION not in existing:
            _qdrant_client.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
            )
            print(f"✅ Qdrant collection '{COLLECTION}' created")
        else:
            cnt = _qdrant_client.count(COLLECTION).count
            print(f"✅ Qdrant collection '{COLLECTION}' loaded ({cnt} vectors)")
    return _qdrant_client


def get_index() -> VectorStoreIndex:
    """Return (or build) the Qdrant-backed LlamaIndex VectorStoreIndex."""
    global _index
    if _index is not None:
        return _index

    _get_embed()
    client = _get_qdrant_client()

    vector_store  = QdrantVectorStore(client=client, collection_name=COLLECTION)
    storage_ctx   = StorageContext.from_defaults(vector_store=vector_store)
    _index        = VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_ctx)

    # ── Auto-populate from SQLite if collection is empty ─────────────────────
    try:
        doc_count = client.count(COLLECTION).count
    except Exception:
        # Collection may have been recreated — check again
        doc_count = 0

    if doc_count == 0:
        print("⚠️  Qdrant collection is empty — seeding from SQLite crime DB …")
        _seed_from_sqlite(_index)

    try:
        doc_count = client.count(COLLECTION).count
    except Exception:
        doc_count = -1

    print(f"✅ Qdrant VectorStoreIndex ready — {doc_count} documents")
    return _index


def _seed_from_sqlite(index: VectorStoreIndex, limit: int = 500) -> None:
    """
    Pull records from SQLite and embed them into Qdrant.
    Seeds the top crime records across districts for semantic search.
    """
    try:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row

        # Pull from district_crimes + monthly_motives
        rows = conn.execute("""
            SELECT
                district,
                total_crimes,
                murder,
                rape,
                theft,
                cyber_crime,
                robbery,
                dacoity,
                molestation,
                pocso
            FROM district_crimes
            ORDER BY total_crimes DESC
            LIMIT ?
        """, (limit,)).fetchall()

        nodes = []
        for i, r in enumerate(rows):
            text = (
                f"District Crime Report — {r['district']} (2024):\n"
                f"Total crimes: {r['total_crimes']}\n"
                f"Murder: {r['murder']} | Rape: {r['rape']} | Theft: {r['theft']}\n"
                f"Cyber crime: {r['cyber_crime']} | Robbery: {r['robbery']}\n"
                f"POCSO: {r['pocso']} | Dacoity: {r['dacoity']}\n"
                f"Molestation: {r['molestation']}"
            )
            node = TextNode(
                text=text,
                id_=str(uuid.uuid4()),
                metadata={
                    "fir_number":  f"DIST-{r['district'][:3].upper()}-2024",
                    "crime_type":  "District Summary",
                    "location":    r["district"],
                    "district":    r["district"],
                    "year":        2024,
                    "severity":    "HIGH" if r["murder"] > 50 else "MEDIUM",
                },
            )
            nodes.append(node)

        # Pull motive records
        motive_rows = conn.execute("""
            SELECT major_crime, motive, ytd_current, ytd_previous
            FROM monthly_motives
            WHERE ytd_current > 5
            ORDER BY ytd_current DESC
            LIMIT 200
        """).fetchall()

        for i, r in enumerate(motive_rows):
            text = (
                f"Crime Motive Analysis — {r['major_crime']}:\n"
                f"Primary motive: {r['motive']}\n"
                f"Cases (2024): {r['ytd_current']} | Previous year: {r['ytd_previous']}\n"
                f"Trend: {'↑ increase' if r['ytd_current'] > r['ytd_previous'] else '↓ decrease'}"
            )
            node = TextNode(
                text=text,
                id_=str(uuid.uuid4()),
                metadata={
                    "fir_number":  f"MOTIVE-{i:04d}",
                    "crime_type":  r["major_crime"],
                    "location":    "Karnataka",
                    "district":    "State-wide",
                    "year":        2024,
                    "severity":    "MEDIUM",
                    "motive":      r["motive"],
                },
            )
            nodes.append(node)

        conn.close()

        if nodes:
            index.insert_nodes(nodes)
            print(f"✅ Seeded {len(nodes)} documents into Qdrant")

    except Exception as e:
        print(f"⚠️  Qdrant seed failed: {e}")


def retrieve(query: str, top_k: int = 5) -> List[Dict]:
    """
    Semantic retrieval from Qdrant.
    Returns list of source dicts for FIR citation chips.
    """
    retriever = get_index().as_retriever(similarity_top_k=top_k)
    hits      = retriever.retrieve(query)

    results = []
    seen    = set()
    for h in hits:
        node = h.node
        meta = node.metadata or {}
        fir  = meta.get("fir_number", "")
        if fir in seen:
            continue
        seen.add(fir)
        score = float(h.score) if h.score else 0.0
        results.append({
            "fir_number":      fir,
            "crime_type":      meta.get("crime_type", ""),
            "location":        meta.get("location",   ""),
            "district":        meta.get("district",   ""),
            "year":            int(meta.get("year", 0)),
            "severity":        meta.get("severity",   ""),
            "relevance_score": round(score, 3),
            "document":        node.text[:300],
        })
    return results


def warmup() -> None:
    """Pre-load at startup."""
    try:
        get_index()
        print("✅ Qdrant RAG store warmed up")
    except Exception as e:
        print(f"⚠️  Qdrant warmup failed: {e}")
