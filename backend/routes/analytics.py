"""
KSP — Analytics Routes (Real Karnataka Crime Data 2024)
Queries the real district_crimes, monthly_motives, vulnerable_crimes tables
"""

import sqlite3
import os
from fastapi import APIRouter, Query, Depends
from typing import Optional
from backend.auth_utils import get_current_user, RoleChecker

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "crime.db")


def qdb(sql: str, params: tuple = ()):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Crime Trends ───────────────────────────────────────────────────────────────
@router.get("/crime-trends")
async def crime_trends(user: dict = Depends(get_current_user)):
    """Top crime types with YTD and current month counts from real data"""
    rows = qdb("""
        SELECT major_crime AS crime_type,
               SUM(ytd_current) AS ytd,
               SUM(curr_month)  AS this_month,
               SUM(ytd_previous) AS prev_year
        FROM   monthly_motives
        WHERE  major_crime IS NOT NULL AND major_crime != '' AND major_crime != 'nan'
        GROUP  BY major_crime
        ORDER  BY ytd DESC
        LIMIT  20
    """)
    # Format for Recharts
    chart_data = [
        {
            "month": r["crime_type"][:30],
            "total": r["ytd"],
            "current_month": r["this_month"],
            "previous_year": r["prev_year"],
        }
        for r in rows
    ]
    return {
        "data": chart_data,
        "crime_types": [r["crime_type"] for r in rows],
        "source": "Karnataka State Crime Records 2024 (Real Data)",
    }


# ── Hotspots ───────────────────────────────────────────────────────────────────
@router.get("/hotspots")
async def crime_hotspots(top: int = 15, user: dict = Depends(get_current_user)):
    """District-wise total crime hotspots from real data"""
    rows = qdb(f"""
        SELECT district,
               total_crimes,
               murder,
               theft,
               cyber_crime,
               rape,
               robbery
        FROM   district_crimes
        ORDER  BY total_crimes DESC
        LIMIT  {top}
    """)
    return {
        "hotspots": [
            {
                "location":    r["district"],
                "total":       r["total_crimes"],
                "murder":      r["murder"],
                "theft":       r["theft"],
                "cyber_crime": r["cyber_crime"],
                "rape":        r["rape"],
                "robbery":     r["robbery"],
            }
            for r in rows
        ],
        "source": "Karnataka State Crime Records 2024 (Real Data)",
    }


# ── Demographics / Vulnerable Groups ──────────────────────────────────────────
@router.get("/demographics")
async def demographics(user: dict = Depends(get_current_user)):
    # 1. Vulnerable groups
    rows = qdb("""
        SELECT category,
               crime_type,
               count
        FROM   vulnerable_crimes
        ORDER  BY category, count DESC
    """)

    by_cat: dict = {}
    for r in rows:
        cat = r["category"]
        if cat not in by_cat:
            by_cat[cat] = {"category": cat, "total": 0, "crimes": []}
        by_cat[cat]["total"] += r["count"]
        by_cat[cat]["crimes"].append({"type": r["crime_type"], "count": r["count"]})

    # 2. Accused Age Groups
    age_rows = qdb("""
        SELECT CASE 
                 WHEN age < 18 THEN 'Under 18'
                 WHEN age BETWEEN 18 AND 25 THEN '18-25'
                 WHEN age BETWEEN 26 AND 35 THEN '26-35'
                 WHEN age BETWEEN 36 AND 45 THEN '36-45'
                 WHEN age BETWEEN 46 AND 60 THEN '46-60'
                 ELSE 'Over 60'
               END AS age_group, 
               COUNT(*) AS count 
        FROM accused 
        GROUP BY age_group
        ORDER BY 
          CASE age_group
            WHEN 'Under 18' THEN 1
            WHEN '18-25' THEN 2
            WHEN '26-35' THEN 3
            WHEN '36-45' THEN 4
            WHEN '46-60' THEN 5
            ELSE 6
          END
    """)

    # 3. Accused Gender
    gender_rows = qdb("""
        SELECT gender, COUNT(*) AS count
        FROM accused
        GROUP BY gender
        ORDER BY count DESC
    """)

    # 4. Socio-Economic Background
    ses_rows = qdb("""
        SELECT socio_economic_status AS ses, COUNT(*) AS count
        FROM accused
        GROUP BY socio_economic_status
        ORDER BY count DESC
    """)

    # 5. Education Background
    edu_rows = qdb("""
        SELECT education AS edu, COUNT(*) AS count
        FROM accused
        GROUP BY education
        ORDER BY count DESC
    """)

    return {
        "vulnerable_groups": list(by_cat.values()),
        "age_groups": age_rows,
        "gender": gender_rows,
        "socio_economic": ses_rows,
        "education": edu_rows,
        "source": "Karnataka State Crime Records 2024 (Real Data)",
    }


# ── Seasonal / Motive Breakdown ────────────────────────────────────────────────
@router.get("/seasonal")
async def seasonal_patterns(user: dict = Depends(get_current_user)):
    """Motive breakdown for major crimes — what drives crime in Karnataka"""
    rows = qdb("""
        SELECT crime_head,
               major_crime,
               motive,
               ytd_current,
               curr_month
        FROM   monthly_motives
        WHERE  ytd_current > 5
        ORDER  BY ytd_current DESC
        LIMIT  50
    """)
    # Group by crime_head for the chart
    by_head: dict = {}
    for r in rows:
        head = r["crime_head"]
        if head not in by_head:
            by_head[head] = {"head": head, "total": 0, "motives": []}
        by_head[head]["total"] += r["ytd_current"]
        by_head[head]["motives"].append({
            "crime": r["major_crime"],
            "motive": r["motive"],
            "count": r["ytd_current"],
        })
    return {
        "data": list(by_head.values()),
        "source": "Karnataka State Crime Records 2024 (Real Data)",
    }


# ── Dashboard KPIs ─────────────────────────────────────────────────────────────
@router.get("/summary")
async def dashboard_summary(user: dict = Depends(get_current_user)):
    """Top-level KPIs for the dashboard from real Karnataka data"""
    totals = qdb("""
        SELECT
            SUM(murder)        AS total_murder,
            SUM(theft)         AS total_theft,
            SUM(cyber_crime)   AS total_cyber,
            SUM(rape)          AS total_rape,
            SUM(dacoity)       AS total_dacoity,
            SUM(pocso)         AS total_pocso,
            SUM(total_crimes)  AS grand_total,
            COUNT(*)           AS districts
        FROM district_crimes
    """)[0]

    top_district = qdb("""
        SELECT district, total_crimes
        FROM district_crimes ORDER BY total_crimes DESC LIMIT 1
    """)[0]

    ytd_total = qdb("SELECT SUM(ytd_current) AS t FROM monthly_motives")[0]["t"] or 0

    return {
        "total_firs":         int(totals.get("grand_total") or 0),
        "murder_cases":       int(totals.get("total_murder") or 0),
        "theft_cases":        int(totals.get("total_theft") or 0),
        "cyber_crimes":       int(totals.get("total_cyber") or 0),
        "rape_cases":         int(totals.get("total_rape") or 0),
        "pocso_cases":        int(totals.get("total_pocso") or 0),
        "districts_covered":  int(totals.get("districts") or 0),
        "highest_crime_dist": top_district["district"],
        "ytd_motive_records": int(ytd_total),
        "year":               2024,
        "data_source":        "Karnataka State Crime Records 2024 (Open Data)",
    }


# ── District Detail ────────────────────────────────────────────────────────────
@router.get("/district/{district_name}")
async def district_detail(district_name: str, user: dict = Depends(get_current_user)):
    """Full crime breakdown for a specific district"""
    rows = qdb("""
        SELECT *
        FROM district_crimes
        WHERE LOWER(district) LIKE ?
    """, (f"%{district_name.lower()}%",))

    if not rows:
        return {"error": f"District '{district_name}' not found"}

    r = rows[0]
    crimes = {k: v for k, v in r.items() if k not in ["id", "district", "total_crimes", "year"] and isinstance(v, int) and v > 0}
    return {
        "district":    r["district"],
        "year":        r["year"],
        "total":       r["total_crimes"],
        "breakdown":   crimes,
        "top_crimes":  sorted(crimes.items(), key=lambda x: -x[1])[:5],
    }


# ── Crime Type Rank ────────────────────────────────────────────────────────────
@router.get("/crime-type-rank")
async def crime_type_rank(user: dict = Depends(get_current_user)):
    """Rank all crime types by total count across Karnataka"""
    cols = [
        ("murder","Murder"),("attempt_murder","Attempt to Murder"),("rape","Rape"),
        ("dacoity","Dacoity"),("robbery","Robbery"),("burglary_day","Burglary Day"),
        ("burglary_night","Burglary Night"),("theft","Theft"),("riots","Riots"),
        ("hurt","Hurt"),("cruelty_husband","Cruelty by Husband"),
        ("dowry_deaths","Dowry Deaths"),("fatal_accidents","Fatal Accidents"),
        ("nonfatal_accidents","Non-fatal Accidents"),("molestation","Molestation"),
        ("sc_st","SC/ST Crimes"),("gambling","Gambling"),("dp_act","DP Act"),
        ("cyber_crime","Cyber Crime"),("pocso","POCSO"),("pocso_rape","POCSO Rape"),
    ]
    results = []
    for col, label in cols:
        total = qdb(f"SELECT SUM({col}) AS t FROM district_crimes")[0]["t"] or 0
        results.append({"crime_type": label, "total": int(total)})

    results.sort(key=lambda x: -x["total"])
    results.sort(key=lambda x: -x["total"])
    return {
        "rankings": results,
        "source":   "Karnataka State Crime Records 2024",
    }


@router.get("/hotspots-geojson")
async def hotspots_geojson(crime_type: str = "total_crimes", user: dict = Depends(get_current_user)):
    """
    Runs DBSCAN clustering on Karnataka districts and returns results as GeoJSON
    for map visualizers (e.g. Leaflet/Mapbox).
    """
    import numpy as np
    from sklearn.cluster import DBSCAN
    from sklearn.preprocessing import StandardScaler

    # Coordinates dictionary matching KSP districts
    DISTRICT_COORDS = {
        "Bengaluru Urban":  (12.97, 77.56), "Bengaluru Dist":   (13.10, 77.60),
        "Tumakuru":         (13.34, 77.10), "Hassan":           (13.00, 76.10),
        "Belagavi":         (15.86, 74.50), "Mysuru":           (12.30, 76.65),
        "Mangaluru":        (12.87, 74.88), "Hubballi-Dharwad": (15.36, 75.12),
        "Kalaburagi":       (17.33, 76.82), "Shivamogga":       (13.93, 75.57),
        "Davanagere":       (14.47, 75.92), "Ballari":          (15.15, 76.93),
        "Vijayapur":        (16.83, 75.72), "Raichur":          (16.21, 77.35),
        "Udupi":            (13.34, 74.75), "Chikkamagaluru":   (13.32, 75.78),
        "Mysuru Dist":      (12.30, 76.65), "Belagavi Dist":    (15.86, 74.50),
        "Dharwad":          (15.45, 75.00), "Mangaluru City":   (12.87, 74.88),
        "Bagalkot":         (16.18, 75.70), "Bidar":            (17.91, 77.53),
        "Chamarajanagar":   (11.92, 76.94), "Chikkaballapur":   (13.43, 77.72),
        "Chitradurga":      (14.23, 76.40), "Dakshina Kannada": (12.78, 75.24),
        "Gadag":            (15.43, 75.63), "Havery":           (14.80, 75.40),
        "Haveri":           (14.80, 75.40), "Kodagu":           (12.33, 75.80),
        "Kolar":            (13.13, 78.13), "Koppal":           (15.35, 76.15),
        "Mandya":           (12.52, 76.90), "Ramanagara":       (12.72, 77.28),
        "Uttara Kannada":   (14.62, 74.84), "Yadgir":           (16.77, 77.14),
    }

    col = crime_type.lower() if crime_type in {"murder", "rape", "theft", "cyber_crime", "total_crimes"} else "total_crimes"
    rows = qdb(f"SELECT district, {col} AS score FROM district_crimes")

    points, districts, scores = [], [], []
    for r in rows:
        name = r["district"]
        # Handle coordinate lookup with fallback logic
        coords = DISTRICT_COORDS.get(name)
        if not coords:
            for k, v in DISTRICT_COORDS.items():
                if k.lower() in name.lower() or name.lower() in k.lower():
                    coords = v
                    break
        if coords:
            points.append(list(coords))
            districts.append(name)
            scores.append(r["score"] or 0)

    if not points:
        return {"type": "FeatureCollection", "features": []}

    # DBSCAN Clustering
    X = StandardScaler().fit_transform(points)
    db = DBSCAN(eps=0.7, min_samples=2).fit(X)

    # Compute cluster total crimes to assign risk levels
    cluster_totals = {}
    for i, lbl in enumerate(db.labels_):
        c_id = int(lbl)
        cluster_totals[c_id] = cluster_totals.get(c_id, 0) + scores[i]

    features = []
    for i, (coords, dist, score, label) in enumerate(zip(points, districts, scores, db.labels_)):
        c_id = int(label)
        c_total = cluster_totals.get(c_id, score)

        # Risk details
        risk = "MEDIUM"
        color = "#eab308"
        if c_id == -1:
            risk = "LOW"
            color = "#22c55e"
        elif c_total > 40000:
            risk = "CRITICAL"
            color = "#ef4444"
        elif c_total > 12000:
            risk = "HIGH"
            color = "#f97316"

        # Note: GeoJSON coordinates are [longitude, latitude]
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [coords[1], coords[0]]
            },
            "properties": {
                "district": dist,
                "crime_count": int(score),
                "crime_type_analyzed": col,
                "cluster_id": c_id,
                "risk_level": risk,
                "marker-color": color,
                "marker-symbol": "fire",
            }
        })

    return {
        "type": "FeatureCollection",
        "features": features,
        "summary": {
            "total_districts": len(features),
            "clusters_count": len(set(db.labels_)) - (1 if -1 in db.labels_ else 0),
            "noise_count": int(np.sum(db.labels_ == -1))
        }
    }


@router.get("/audit-logs")
async def get_audit_logs(limit: int = 15, user: dict = Depends(RoleChecker(["supervisor", "admin"]))):
    """Retrieve recent system-wide audit logs for security oversight"""
    logs = qdb("""
        SELECT id, timestamp, endpoint, method, client_ip, response_ms, status_code, username, query
        FROM audit_log
        ORDER BY timestamp DESC
        LIMIT ?
    """, (limit,))
    return {"logs": logs}
