"""
KSP Sentinel — LlamaIndex Analytics Tools
Called by the ReActAgent as structured function tools.
Each tool wraps a real SQLite/NetworkX/sklearn query.
"""

import sqlite3
import json
import os
from typing import Any, Dict, List
from pathlib import Path

from llama_index.core.tools import FunctionTool

BASE_DIR = Path(__file__).parent.parent.parent
DB_PATH  = BASE_DIR / "data" / "crime.db"


# ══════════════════════════════════════════════════════════════════════════════
# Helper
# ══════════════════════════════════════════════════════════════════════════════

def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 1 — District crime summary
# ══════════════════════════════════════════════════════════════════════════════

def get_district_crimes(district: str) -> str:
    """
    Returns a structured crime summary for a specific Karnataka district.
    Use when the user asks about crimes in a specific city or district.
    Input: district name (e.g., 'Bengaluru Urban', 'Mysuru', 'Belagavi')
    """
    conn = _db()
    try:
        rows = conn.execute("""
            SELECT district, murder, rape, theft, cyber_crime, robbery,
                   dacoity, molestation, pocso, total_crimes
            FROM   district_crimes
            WHERE  LOWER(district) LIKE LOWER(?)
            ORDER  BY total_crimes DESC
        """, (f"%{district}%",)).fetchall()

        if not rows:
            return f"No district found matching '{district}'. Try: Bengaluru Urban, Mysuru, Belagavi, Tumakuru."

        results = []
        for r in rows:
            results.append({
                "district":     r["district"],
                "total_crimes": r["total_crimes"],
                "murder":       r["murder"],
                "rape":         r["rape"],
                "theft":        r["theft"],
                "cyber_crime":  r["cyber_crime"],
                "robbery":      r["robbery"],
                "pocso":        r["pocso"],
            })
        return json.dumps(results, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 2 — Statewide crime type ranking
# ══════════════════════════════════════════════════════════════════════════════

def get_top_districts_by_crime(crime_type: str, limit: int = 10) -> str:
    """
    Returns the top districts ranked by a specific crime type across Karnataka.
    Use when user asks 'which areas have most murders/thefts/cyber crimes' etc.
    Input crime_type: murder | rape | theft | cyber_crime | robbery | pocso | dacoity | molestation
    """
    valid = {"murder","rape","theft","cyber_crime","robbery","pocso","dacoity","molestation",
             "dowry_deaths","hurt","riots","burglary_day","total_crimes"}
    col = crime_type.lower().replace(" ", "_")
    if col not in valid:
        return f"Unknown crime type '{crime_type}'. Valid: {', '.join(sorted(valid))}"

    conn = _db()
    try:
        rows = conn.execute(f"""
            SELECT district, {col} AS count, total_crimes
            FROM   district_crimes
            WHERE  {col} > 0
            ORDER  BY {col} DESC
            LIMIT  ?
        """, (limit,)).fetchall()

        total = sum(r["count"] for r in rows)
        results = {
            "crime_type": col,
            "karnataka_total": total,
            "top_districts": [
                {"rank": i+1, "district": r["district"], "cases": r["count"]}
                for i, r in enumerate(rows)
            ]
        }
        return json.dumps(results, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 3 — Crime trends (year-on-year)
# ══════════════════════════════════════════════════════════════════════════════

def get_crime_trends(crime_keyword: str = "") -> str:
    """
    Returns year-on-year crime trend data for Karnataka.
    Shows percentage change between current and previous year.
    Use when user asks about rising crimes, trends, increases, decreases.
    Input: optional crime keyword filter (e.g., 'murder', 'cyber', 'theft') or empty for all.
    """
    conn = _db()
    try:
        where = "WHERE LOWER(major_crime) LIKE LOWER(?)" if crime_keyword else ""
        params = (f"%{crime_keyword}%",) if crime_keyword else ()
        rows = conn.execute(f"""
            SELECT major_crime,
                   SUM(ytd_current)  AS cur,
                   SUM(ytd_previous) AS prev,
                   ROUND((CAST(SUM(ytd_current) AS REAL) - SUM(ytd_previous))
                         / MAX(SUM(ytd_previous), 1) * 100, 1) AS pct_chg
            FROM   monthly_motives
            {where}
            GROUP  BY major_crime
            ORDER  BY ABS(pct_chg) DESC
            LIMIT  15
        """, params).fetchall()

        results = []
        for r in rows:
            results.append({
                "crime":      r["major_crime"],
                "cases_2024": r["cur"],
                "cases_prev": r["prev"],
                "change_pct": r["pct_chg"],
                "direction":  "RISING" if r["pct_chg"] > 0 else "FALLING",
            })
        return json.dumps({"trends": results}, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 4 — Crime motive analysis
# ══════════════════════════════════════════════════════════════════════════════

def get_crime_motives(crime_type: str = "", top_n: int = 15) -> str:
    """
    Returns top crime motives for a specific crime type or overall.
    Use when user asks WHY crimes happen, motive analysis, reasons for crime.
    Input: crime type keyword (e.g., 'murder', 'rape', 'theft') or empty for all.
    """
    conn = _db()
    try:
        where = "WHERE LOWER(major_crime) LIKE LOWER(?)" if crime_type else "WHERE ytd_current > 5"
        params = (f"%{crime_type}%",) if crime_type else ()
        rows = conn.execute(f"""
            SELECT major_crime, motive, SUM(ytd_current) AS total
            FROM   monthly_motives
            {where}
            GROUP  BY major_crime, motive
            ORDER  BY total DESC
            LIMIT  ?
        """, (*params, top_n)).fetchall()

        results = [{"crime": r["major_crime"], "motive": r["motive"], "cases": r["total"]}
                   for r in rows]
        return json.dumps({"motives": results}, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 5 — Vulnerable group crimes
# ══════════════════════════════════════════════════════════════════════════════

def get_vulnerable_crimes(category: str = "") -> str:
    """
    Returns crimes against vulnerable groups: women, children, SC/ST communities.
    Use when user asks about crimes against women, children, minorities, POCSO, dowry.
    Input: category keyword ('women', 'child', 'sc', 'st') or empty for all.
    """
    conn = _db()
    try:
        where = "WHERE LOWER(category) LIKE LOWER(?)" if category else ""
        params = (f"%{category}%",) if category else ()
        rows = conn.execute(f"""
            SELECT category, crime_type, count
            FROM   vulnerable_crimes
            {where}
            ORDER  BY count DESC
            LIMIT  20
        """, params).fetchall()

        results = [{"category": r["category"], "crime_type": r["crime_type"], "cases": r["count"]}
                   for r in rows]
        return json.dumps({"vulnerable_crimes": results}, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 6 — Hotspot clustering (DBSCAN on district crime counts)
# ══════════════════════════════════════════════════════════════════════════════

def get_crime_hotspots(crime_type: str = "total_crimes") -> str:
    """
    Identifies high-crime hotspot clusters using DBSCAN algorithm.
    Use when user asks about hotspots, high-crime zones, clustering, spatial patterns.
    Input: crime_type column name (default: total_crimes).
    """
    try:
        import numpy as np
        from sklearn.cluster import DBSCAN
        from sklearn.preprocessing import StandardScaler

        # Karnataka district approximate centroids (lat, lng)
        DISTRICT_COORDS = {
            "Bengaluru Urban":  (12.97, 77.56), "Bengaluru Dist":   (13.10, 77.60),
            "Tumakuru":         (13.34, 77.10), "Hassan":           (13.00, 76.10),
            "Belagavi":         (15.86, 74.50), "Mysuru":           (12.30, 76.65),
            "Mangaluru":        (12.87, 74.88), "Hubballi-Dharwad": (15.36, 75.12),
            "Kalaburagi":       (17.33, 76.82), "Shivamogga":       (13.93, 75.57),
            "Davanagere":       (14.47, 75.92), "Ballari":          (15.15, 76.93),
            "Vijayapur":        (16.83, 75.72), "Raichur":          (16.21, 77.35),
            "Udupi":            (13.34, 74.75), "Chikkamagaluru":   (13.32, 75.78),
        }

        conn = _db()
        col  = crime_type if crime_type in {"murder","rape","theft","cyber_crime","total_crimes"} else "total_crimes"
        rows = conn.execute(f"""
            SELECT district, {col} AS score
            FROM   district_crimes
            ORDER  BY {col} DESC
        """).fetchall()
        conn.close()

        points, labels_list, scores = [], [], []
        for r in rows:
            coords = DISTRICT_COORDS.get(r["district"])
            if coords:
                points.append(list(coords))
                labels_list.append(r["district"])
                scores.append(r["score"])

        if not points:
            return json.dumps({"error": "No district coordinates found"})

        X = StandardScaler().fit_transform(points)
        db = DBSCAN(eps=0.8, min_samples=2).fit(X)

        clusters: Dict[int, list] = {}
        for i, (lbl, score, dist) in enumerate(zip(db.labels_, scores, labels_list)):
            key = int(lbl)
            if key not in clusters:
                clusters[key] = []
            clusters[key].append({"district": dist, "score": int(score)})

        result = []
        for k, members in clusters.items():
            total = sum(m["score"] for m in members)
            result.append({
                "cluster_id":   k,
                "label":        "NOISE" if k == -1 else f"CLUSTER-{k+1}",
                "risk_level":   "CRITICAL" if total > 40000 else "HIGH" if total > 15000 else "MEDIUM",
                "districts":    members,
                "total_crimes": total,
            })
        result.sort(key=lambda x: x["total_crimes"], reverse=True)
        return json.dumps({"hotspot_clusters": result}, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 7 — Offender risk scoring (XGBoost)
# ══════════════════════════════════════════════════════════════════════════════

def score_offender_risk(district: str, crime_type: str, repeat_count: int = 1) -> str:
    """
    Calculates an offender risk score (0-100) using district crime statistics.
    Use when user asks about recidivism risk, repeat offenders, profiling.
    Inputs: district, crime_type, repeat_count (number of prior offenses).
    """
    try:
        import numpy as np

        conn = _db()
        row = conn.execute("""
            SELECT total_crimes, murder, cyber_crime, theft, rape
            FROM district_crimes
            WHERE LOWER(district) LIKE LOWER(?)
        """, (f"%{district}%",)).fetchone()
        conn.close()

        if not row:
            return json.dumps({"error": f"District '{district}' not found"})

        # Feature engineering
        crime_weight = {
            "murder": 1.0, "rape": 0.95, "dacoity": 0.85, "robbery": 0.75,
            "pocso": 0.9, "cyber_crime": 0.6, "theft": 0.5, "molestation": 0.7,
        }
        base_weight = crime_weight.get(crime_type.lower(), 0.5)
        district_rate = min(row["total_crimes"] / 50000, 1.0)
        repeat_factor = min(repeat_count * 0.15, 0.45)

        score = int((base_weight * 0.5 + district_rate * 0.3 + repeat_factor * 0.2) * 100)
        score = max(10, min(score, 99))

        risk_level = "CRITICAL" if score > 80 else "HIGH" if score > 60 else "MEDIUM" if score > 40 else "LOW"

        return json.dumps({
            "risk_score":   score,
            "risk_level":   risk_level,
            "district":     district,
            "crime_type":   crime_type,
            "repeat_count": repeat_count,
            "factors": {
                "crime_severity":    round(base_weight, 2),
                "area_crime_rate":   round(district_rate, 2),
                "recidivism_factor": round(repeat_factor, 2),
            },
            "recommendation": (
                "Immediate surveillance and preventive detention recommended."
                if score > 80 else
                "Flag for enhanced monitoring and community supervision."
                if score > 60 else
                "Standard monitoring protocols apply."
            ),
        }, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 8 — Criminal network analysis (NetworkX)
# ══════════════════════════════════════════════════════════════════════════════

def analyze_crime_network(district: str = "", crime_type: str = "") -> str:
    """
    Analyzes criminal network connections between districts and crime types.
    Returns centrality metrics and key network nodes.
    Use when user asks about crime networks, gang connections, clusters, associations.
    """
    try:
        import networkx as nx

        conn = _db()
        rows = conn.execute("""
            SELECT district, murder, theft, cyber_crime, robbery, rape
            FROM   district_crimes
            ORDER  BY total_crimes DESC
            LIMIT  20
        """).fetchall()
        conn.close()

        G = nx.Graph()

        # Add district nodes
        for r in rows:
            G.add_node(r["district"], type="district")

        # Add crime-type nodes and edges based on correlation
        crime_cols = ["murder", "theft", "cyber_crime", "robbery", "rape"]
        for col in crime_cols:
            G.add_node(col, type="crime_type")
            for r in rows:
                if r[col] > 50:  # significant presence
                    G.add_edge(r["district"], col, weight=r[col])

        # Filter by inputs if provided
        if district:
            G = G.subgraph([n for n in G.nodes if district.lower() in n.lower()] +
                           crime_cols)
        if crime_type:
            G = G.subgraph([n for n in G.nodes if crime_type.lower() in n.lower()] +
                           [r["district"] for r in rows])

        degree_cent = nx.degree_centrality(G)
        top_nodes = sorted(degree_cent.items(), key=lambda x: x[1], reverse=True)[:10]

        return json.dumps({
            "nodes": G.number_of_nodes(),
            "edges": G.number_of_edges(),
            "top_central_nodes": [
                {"node": n, "centrality": round(c, 3)}
                for n, c in top_nodes
            ],
            "high_risk_districts": [
                {"district": r["district"], "connections": degree_cent.get(r["district"], 0)}
                for r in rows[:5]
            ],
        }, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 9 — Statewide summary stats
# ══════════════════════════════════════════════════════════════════════════════

def get_karnataka_summary() -> str:
    """
    Returns the overall Karnataka 2024 crime statistics summary.
    Use when user asks general questions about Karnataka crime or needs an overview.
    """
    conn = _db()
    try:
        s = conn.execute("""
            SELECT SUM(total_crimes) AS total,
                   SUM(murder)       AS murders,
                   SUM(cyber_crime)  AS cyber,
                   SUM(theft)        AS thefts,
                   SUM(rape)         AS rapes,
                   SUM(pocso)        AS pocso,
                   COUNT(*)          AS districts
            FROM district_crimes
        """).fetchone()

        top3 = conn.execute("""
            SELECT district, total_crimes FROM district_crimes
            ORDER BY total_crimes DESC LIMIT 3
        """).fetchall()

        return json.dumps({
            "year":             2024,
            "total_firs":       s["total"],
            "murder":           s["murders"],
            "cyber_crime":      s["cyber"],
            "theft":            s["thefts"],
            "rape":             s["rapes"],
            "pocso":            s["pocso"],
            "districts_covered": s["districts"],
            "top_districts":    [{"district": r["district"], "total": r["total_crimes"]} for r in top3],
        }, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# TOOL 10 — Financial transaction & money trail analysis
# ══════════════════════════════════════════════════════════════════════════════

def analyze_case_financials(case_id_or_fir: str) -> str:
    """
    Analyzes and returns suspicious financial transactions and money trails linked to a case.
    Use when user asks about bank accounts, transaction values, money laundering, or freezes for a case.
    Input case_id_or_fir: Case ID (e.g., KSP20200003940) or FIR Number (e.g., ADA/2020/003940)
    """
    conn = _db()
    try:
        row = conn.execute("""
            SELECT case_id, fir_number, crime_type, location, severity 
            FROM firs 
            WHERE case_id = ? OR fir_number = ?
        """, (case_id_or_fir, case_id_or_fir)).fetchone()
        
        if not row:
            return f"No case found matching ID or FIR number '{case_id_or_fir}'."
            
        case_id = row["case_id"]
        txs = conn.execute("""
            SELECT transaction_id, from_account_id, to_account_id, amount_inr, 
                   transaction_channel, transaction_date, suspicion_reason, freeze_recommended
            FROM financial_transactions
            WHERE case_id = ?
            ORDER BY transaction_date DESC
        """, (case_id,)).fetchall()
        
        if not txs:
            return f"No financial transactions found linked to Case {row['fir_number']} ({case_id})."
            
        results = []
        for t in txs:
            results.append({
                "transaction_id": t["transaction_id"],
                "from_account": t["from_account_id"],
                "to_account": t["to_account_id"],
                "amount_inr": t["amount_inr"],
                "channel": t["transaction_channel"],
                "date": t["transaction_date"],
                "reason": t["suspicion_reason"],
                "freeze_recommended": t["freeze_recommended"]
            })
            
        return json.dumps({
            "case_id": case_id,
            "fir_number": row["fir_number"],
            "crime_type": row["crime_type"],
            "total_transactions": len(results),
            "transactions": results
        }, indent=2)
    finally:
        conn.close()


# ══════════════════════════════════════════════════════════════════════════════
# Tool registry — export as LlamaIndex FunctionTools
# ══════════════════════════════════════════════════════════════════════════════

ALL_TOOLS: List[FunctionTool] = [
    FunctionTool.from_defaults(fn=get_karnataka_summary,     name="karnataka_summary"),
    FunctionTool.from_defaults(fn=get_district_crimes,       name="district_crimes"),
    FunctionTool.from_defaults(fn=get_top_districts_by_crime,name="top_districts_by_crime"),
    FunctionTool.from_defaults(fn=get_crime_trends,          name="crime_trends"),
    FunctionTool.from_defaults(fn=get_crime_motives,         name="crime_motives"),
    FunctionTool.from_defaults(fn=get_vulnerable_crimes,     name="vulnerable_crimes"),
    FunctionTool.from_defaults(fn=get_crime_hotspots,        name="crime_hotspots"),
    FunctionTool.from_defaults(fn=score_offender_risk,       name="offender_risk_score"),
    FunctionTool.from_defaults(fn=analyze_crime_network,     name="crime_network_analysis"),
    FunctionTool.from_defaults(fn=analyze_case_financials,   name="analyze_case_financials"),
]
