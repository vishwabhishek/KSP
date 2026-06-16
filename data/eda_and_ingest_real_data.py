"""
KSP Real Data Pipeline
======================
Step 1: EDA  — Exploratory Data Analysis of all 5 CSVs
Step 2: Clean — Normalise, fix encoding, handle nulls, unify schema  
Step 3: Ingest — Load into crime.db + rebuild ChromaDB vector index

Source: Karnataka Open City data (KSP_REAL_DATA/)
Files:
  A. 2a1e057f — District-wise crime counts (49 rows × 23 cols)
  B. f3dc65a9 — Monthly/motive breakdown, 748 rows (most granular)
  C. e8a7c66c — Detailed heads of crime, 627 rows
  D. 5bb7a3f7 — Summary heads, 235 rows
  E. 3305d3ec — Women/Children/SC-ST breakdowns
"""

import os, sys, re, sqlite3, json, warnings
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

warnings.filterwarnings("ignore")

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT      = Path(__file__).parent.parent
DATA_DIR  = ROOT / "KSP_REAL_DATA"
OUT_DIR   = ROOT / "data"
DB_PATH   = OUT_DIR / "crime.db"
CHROMA    = OUT_DIR / "chroma_db"

OUT_DIR.mkdir(exist_ok=True)

# ── Colour output ──────────────────────────────────────────────────────────────
def section(title): print(f"\n{'═'*60}\n  {title}\n{'═'*60}")
def ok(msg):   print(f"  ✅ {msg}")
def warn(msg): print(f"  ⚠️  {msg}")
def info(msg): print(f"  ℹ️  {msg}")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 1 — EDA
# ══════════════════════════════════════════════════════════════════════════════

section("STEP 1 — EDA: Exploratory Data Analysis")

raw = {}

FILE_MAP = {
    "district":  "2a1e057f-3b0b-42e4-ae4b-6cdb49902d31.csv",
    "women_sc":  "3305d3ec-e701-4a9b-9fa5-35926acede1d.csv",
    "heads_sm":  "5bb7a3f7-8fe1-4eff-94db-c0e905301ebe.csv",
    "heads_det": "e8a7c66c-42d7-4436-936b-f55bfb157319.csv",
    "monthly":   "f3dc65a9-63ae-49fd-82c4-873048e9fa7c.csv",
}

for key, fname in FILE_MAP.items():
    path = DATA_DIR / fname
    df = pd.read_csv(path, encoding="utf-8-sig")
    raw[key] = df
    info(f"{key:12s} → {df.shape[0]:4d} rows × {df.shape[1]:2d} cols  |  "
         f"NaN: {df.isnull().mean().mean()*100:5.1f}%  |  "
         f"Cols: {list(df.columns[:5])} ...")

print()
# District-level EDA
df_d = raw["district"]
district_rows = df_d[df_d["DISTRICT/UNITS"].notna() & 
                     ~df_d["DISTRICT/UNITS"].str.contains("Range|Commissionerate|Units|Range|Total", case=False, na=False)]
ok(f"District-level records: {len(district_rows)} Karnataka districts/units")
ok(f"Crime categories in district file: {df_d.columns[2:].tolist()}")

# Monthly EDA
df_m = raw["monthly"]
ok(f"Monthly data crime heads: {list(df_m['HEADS CIRME'].dropna().unique())}")
ok(f"Major crime types: {df_m['MAJOR HEADS'].dropna().nunique()} unique")
ok(f"Motive breakdown records: {len(df_m)} rows")

total_ytd = df_m["During the current year upto the end of month under review"].sum()
ok(f"Total YTD crimes recorded: {int(total_ytd):,}")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 2 — CLEANING
# ══════════════════════════════════════════════════════════════════════════════

section("STEP 2 — Data Cleaning & Normalisation")

# ── 2A: Clean district data ────────────────────────────────────────────────────
info("Cleaning district data ...")

CRIME_COLS = [
    "MURDER","ATTEMPT TO MURDER","RAPE","DACOITY","ROBBERY",
    "BURGLARY-DAY","BURGLARY-NIGHT","THEFT","RIOTS","CASES OF HURT",
    "CRUELTY BY HUSBAND","DOWRY DEATHS","FATAL MOTOR ACCIDENTS",
    "NON-FATAL MOTOR ACCIDENTS","MOLESTATION","SC/ST","GAMBLING",
    "DP ACT","CYBER CRIME","POCSO","POCSO RAPE"
]

DISTRICT_NORMALIZE = {
    "Bengaluru City": "Bengaluru Urban",
    "Bengaluru Dist.": "Bengaluru Rural",
    "Belagavi Dist": "Belagavi",
    "Belagavi City": "Belagavi",
    "Mysuru Dist.": "Mysuru",
    "Mysuru City": "Mysuru",
    "Hubballi-Dharwad": "Dharwad",
    "Dakshina Kannada": "Mangaluru",
}

def is_district(name):
    if pd.isna(name): return False
    excl = ["range","commissionerate","total","units","region","nil","—","division"]
    return not any(x in name.lower() for x in excl)

df_d_clean = df_d[df_d["DISTRICT/UNITS"].apply(is_district)].copy()
df_d_clean["DISTRICT"] = df_d_clean["DISTRICT/UNITS"].str.strip().replace(DISTRICT_NORMALIZE)
for col in CRIME_COLS:
    df_d_clean[col] = pd.to_numeric(df_d_clean[col], errors="coerce").fillna(0).astype(int)
df_d_clean = df_d_clean[["DISTRICT"] + CRIME_COLS].reset_index(drop=True)
ok(f"District data cleaned: {len(df_d_clean)} districts")

# ── 2B: Clean monthly / motive data ───────────────────────────────────────────
info("Cleaning monthly/motive data ...")

df_m_clean = raw["monthly"].copy()
df_m_clean.columns = ["sl_no","crime_head","major_crime","motive",
                       "ytd_current","ytd_previous","prev_month","curr_month"]
# Forward-fill crime_head
df_m_clean["crime_head"] = df_m_clean["crime_head"].ffill()
df_m_clean["crime_head"] = df_m_clean["crime_head"].str.strip().str.replace(r"\s+", " ", regex=True)
# Strip whitespace from major / motive
df_m_clean["major_crime"] = df_m_clean["major_crime"].astype(str).str.strip()
df_m_clean["motive"]      = df_m_clean["motive"].astype(str).str.strip()
# Numeric columns
for col in ["ytd_current","ytd_previous","prev_month","curr_month"]:
    df_m_clean[col] = pd.to_numeric(df_m_clean[col], errors="coerce").fillna(0).astype(int)
# Drop header-rows (where major_crime is NaN or empty)
df_m_clean = df_m_clean[
    df_m_clean["major_crime"].notna() & 
    (df_m_clean["major_crime"] != "") &
    (df_m_clean["major_crime"] != "nan")
].reset_index(drop=True)

ok(f"Monthly data cleaned: {len(df_m_clean)} motive-level records")

# ── 2C: Clean detailed heads ───────────────────────────────────────────────────
info("Cleaning detailed heads data ...")

df_h = raw["heads_det"].copy()
df_h.columns = ["sl_no","crime_head","count_2024"]
df_h["crime_head"] = df_h["crime_head"].astype(str).str.strip()
df_h["count_2024"] = pd.to_numeric(df_h["count_2024"], errors="coerce").fillna(0).astype(int)
df_h = df_h[df_h["count_2024"] > 0].reset_index(drop=True)
ok(f"Heads data cleaned: {len(df_h)} non-zero crime categories")

# ── 2D: Clean women/SC-ST data ─────────────────────────────────────────────────
info("Cleaning women/children/SC-ST data ...")

df_w = raw["women_sc"].copy()
# Split into 3 sub-datasets
women_df = df_w[["Crimes Against Women","2024"]].dropna(subset=["Crimes Against Women"])
women_df.columns = ["crime_type","count"]
women_df["category"] = "Women"

children_df = df_w[["Crimes Against Children","2024.1"]].dropna(subset=["Crimes Against Children"])
children_df.columns = ["crime_type","count"]
children_df["category"] = "Children"

sc_df = df_w[["Crimes against SCs/STs","2024.2"]].dropna(subset=["Crimes against SCs/STs"])
sc_df.columns = ["crime_type","count"]
sc_df["category"] = "SC/ST"

df_w_clean = pd.concat([women_df, children_df, sc_df], ignore_index=True)
df_w_clean["count"] = pd.to_numeric(df_w_clean["count"], errors="coerce").fillna(0).astype(int)
df_w_clean = df_w_clean[df_w_clean["count"] > 0].copy()
ok(f"Women/Children/SC-ST data cleaned: {len(df_w_clean)} records")

# Save cleaned CSVs
df_d_clean.to_csv(OUT_DIR / "real_district_crimes.csv",  index=False)
df_m_clean.to_csv(OUT_DIR / "real_monthly_motives.csv",  index=False)
df_h.to_csv(     OUT_DIR / "real_crime_heads.csv",       index=False)
df_w_clean.to_csv(OUT_DIR / "real_vulnerable_crimes.csv",index=False)
ok(f"Cleaned CSVs saved to {OUT_DIR}/")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 3 — BUILD REAL DATABASE
# ══════════════════════════════════════════════════════════════════════════════

section("STEP 3 — Building Real Crime Database")

KARNATAKA_DISTRICTS = list(df_d_clean["DISTRICT"].unique())
ok(f"Districts with data: {len(KARNATAKA_DISTRICTS)}")
info(f"  {KARNATAKA_DISTRICTS}")

conn = sqlite3.connect(DB_PATH)
conn.execute("PRAGMA journal_mode=WAL")
c = conn.cursor()

# ── Drop old tables ─────────────────────────────────────────────────────────────
c.executescript("""
    DROP TABLE IF EXISTS district_crimes;
    DROP TABLE IF EXISTS monthly_motives;
    DROP TABLE IF EXISTS crime_heads;
    DROP TABLE IF EXISTS vulnerable_crimes;
    DROP TABLE IF EXISTS real_crime_records;
""")

# ── district_crimes table ──────────────────────────────────────────────────────
c.execute("""
CREATE TABLE district_crimes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    district        TEXT NOT NULL,
    murder          INTEGER DEFAULT 0,
    attempt_murder  INTEGER DEFAULT 0,
    rape            INTEGER DEFAULT 0,
    dacoity         INTEGER DEFAULT 0,
    robbery         INTEGER DEFAULT 0,
    burglary_day    INTEGER DEFAULT 0,
    burglary_night  INTEGER DEFAULT 0,
    theft           INTEGER DEFAULT 0,
    riots           INTEGER DEFAULT 0,
    hurt            INTEGER DEFAULT 0,
    cruelty_husband INTEGER DEFAULT 0,
    dowry_deaths    INTEGER DEFAULT 0,
    fatal_accidents INTEGER DEFAULT 0,
    nonfatal_accidents INTEGER DEFAULT 0,
    molestation     INTEGER DEFAULT 0,
    sc_st           INTEGER DEFAULT 0,
    gambling        INTEGER DEFAULT 0,
    dp_act          INTEGER DEFAULT 0,
    cyber_crime     INTEGER DEFAULT 0,
    pocso           INTEGER DEFAULT 0,
    pocso_rape      INTEGER DEFAULT 0,
    total_crimes    INTEGER DEFAULT 0,
    year            INTEGER DEFAULT 2024
)
""")

for _, row in df_d_clean.iterrows():
    total = sum(row[c] for c in CRIME_COLS if c in row.index)
    c.execute("""
        INSERT INTO district_crimes 
        (district,murder,attempt_murder,rape,dacoity,robbery,burglary_day,burglary_night,
         theft,riots,hurt,cruelty_husband,dowry_deaths,fatal_accidents,nonfatal_accidents,
         molestation,sc_st,gambling,dp_act,cyber_crime,pocso,pocso_rape,total_crimes,year)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        row["DISTRICT"],
        row.get("MURDER",0),row.get("ATTEMPT TO MURDER",0),row.get("RAPE",0),
        row.get("DACOITY",0),row.get("ROBBERY",0),row.get("BURGLARY-DAY",0),
        row.get("BURGLARY-NIGHT",0),row.get("THEFT",0),row.get("RIOTS",0),
        row.get("CASES OF HURT",0),row.get("CRUELTY BY HUSBAND",0),row.get("DOWRY DEATHS",0),
        row.get("FATAL MOTOR ACCIDENTS",0),row.get("NON-FATAL MOTOR ACCIDENTS",0),
        row.get("MOLESTATION",0),row.get("SC/ST",0),row.get("GAMBLING",0),
        row.get("DP ACT",0),row.get("CYBER CRIME",0),row.get("POCSO",0),
        row.get("POCSO RAPE",0),int(total),2024
    ))

ok(f"Inserted {len(df_d_clean)} district records into district_crimes")

# ── monthly_motives table (let pandas infer schema) ───────────────────────────
df_m_clean.to_sql("monthly_motives", conn, if_exists="replace", index=False)
ok(f"Inserted {len(df_m_clean)} motive records into monthly_motives")

# ── crime_heads table ──────────────────────────────────────────────────────────
df_h.to_sql("crime_heads", conn, if_exists="replace", index=False)
ok(f"Inserted {len(df_h)} crime head records")

# ── vulnerable_crimes table ────────────────────────────────────────────────────
df_w_clean.to_sql("vulnerable_crimes", conn, if_exists="replace", index=False)
ok(f"Inserted {len(df_w_clean)} vulnerable crime records")

# ── real_crime_records — expanded row-per-crime-type for FIR-style RAG docs ────
info("Generating per-district × per-crime-type records for RAG ...")

c.execute("""
CREATE TABLE real_crime_records (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    district      TEXT,
    crime_type    TEXT,
    count         INTEGER DEFAULT 0,
    severity      TEXT,
    year          INTEGER DEFAULT 2024,
    source        TEXT DEFAULT 'Karnataka State Crime Records 2024'
)
""")

SEVERITY_MAP = {
    "MURDER": "Critical", "ATTEMPT TO MURDER": "Critical", "RAPE": "Critical",
    "DACOITY": "Critical", "ROBBERY": "High", "BURGLARY-NIGHT": "High",
    "BURGLARY-DAY": "Medium", "THEFT": "Medium", "RIOTS": "High",
    "CASES OF HURT": "Medium", "CRUELTY BY HUSBAND": "High",
    "DOWRY DEATHS": "Critical", "FATAL MOTOR ACCIDENTS": "High",
    "NON-FATAL MOTOR ACCIDENTS": "Medium", "MOLESTATION": "High",
    "SC/ST": "High", "GAMBLING": "Low", "DP ACT": "Low",
    "CYBER CRIME": "Medium", "POCSO": "Critical", "POCSO RAPE": "Critical",
}

records = []
for _, row in df_d_clean.iterrows():
    for crime_col in CRIME_COLS:
        count = int(row.get(crime_col, 0))
        if count > 0:
            records.append((
                row["DISTRICT"], crime_col.title(), count,
                SEVERITY_MAP.get(crime_col, "Medium"), 2024,
                "Karnataka State Crime Records 2024"
            ))

c.executemany("""
    INSERT INTO real_crime_records (district, crime_type, count, severity, year, source)
    VALUES (?,?,?,?,?,?)
""", records)
ok(f"Generated {len(records)} district×crime-type records for RAG")

conn.commit()
conn.close()
ok(f"Database saved: {DB_PATH}")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 4 — BUILD VECTOR INDEX (ChromaDB)
# ══════════════════════════════════════════════════════════════════════════════

section("STEP 4 — Building ChromaDB Vector Index")

import shutil
if CHROMA.exists():
    shutil.rmtree(CHROMA)
    info("Cleared old ChromaDB index")

try:
    import chromadb
    from chromadb.utils import embedding_functions

    emb_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name="all-MiniLM-L6-v2"
    )
    client     = chromadb.PersistentClient(path=str(CHROMA))
    collection = client.get_or_create_collection("fir_documents", embedding_function=emb_fn)

    documents, metadatas, ids = [], [], []

    # A. District crime documents
    for _, row in df_d_clean.iterrows():
        top_crimes = sorted(
            [(c, int(row.get(c, 0))) for c in CRIME_COLS if int(row.get(c, 0)) > 0],
            key=lambda x: -x[1]
        )[:5]
        top_str = ", ".join(f"{k.title()}: {v}" for k, v in top_crimes)
        total   = sum(v for _, v in top_crimes)
        text    = (
            f"Karnataka Crime Statistics 2024 — {row['DISTRICT']} district. "
            f"Total crimes: {total}. "
            f"Top crimes: {top_str}. "
            f"Cyber crime: {row.get('CYBER CRIME',0)}, Murder: {row.get('MURDER',0)}, "
            f"Rape: {row.get('RAPE',0)}, Theft: {row.get('THEFT',0)}."
        )
        documents.append(text)
        metadatas.append({
            "district":   row["DISTRICT"],
            "crime_type": "Multiple",
            "year":       2024,
            "total":      total,
            "source":     "district_crimes",
        })
        ids.append(f"dist_{row['DISTRICT'].replace(' ','_')}")

    # B. Monthly motive documents (group by major_crime)
    for crime, grp in df_m_clean.groupby("major_crime"):
        ytd = int(grp["ytd_current"].sum())
        motives = grp[grp["ytd_current"] > 0]["motive"].tolist()[:5]
        text = (
            f"Karnataka 2024 crime data: {crime}. "
            f"Year-to-date total: {ytd} cases. "
            f"Key motives: {', '.join(motives)}. "
            f"Previous year: {int(grp['ytd_previous'].sum())} cases. "
            f"Current month: {int(grp['curr_month'].sum())} cases."
        )
        documents.append(text)
        metadatas.append({
            "crime_type": crime,
            "year":       2024,
            "total":      ytd,
            "source":     "monthly_motives",
        })
        ids.append(f"motive_{re.sub(r'[^a-z0-9]', '_', crime.lower())[:40]}")

    # C. Vulnerable groups documents
    for cat, grp in df_w_clean.groupby("category"):
        crimes_str = "; ".join(
            f"{r['crime_type']}: {r['count']}" 
            for _, r in grp.iterrows() if r["count"] > 0
        )
        total = int(grp["count"].sum())
        text  = (
            f"Karnataka 2024 crimes against {cat}: total {total} cases. "
            f"Breakdown: {crimes_str}."
        )
        documents.append(text)
        metadatas.append({
            "crime_type": f"Crimes against {cat}",
            "year":       2024,
            "total":      total,
            "source":     "vulnerable_crimes",
        })
        ids.append(f"vuln_{cat.lower().replace('/','_')}")

    # Deduplicate IDs
    seen_ids = set()
    final_docs, final_meta, final_ids = [], [], []
    for doc, meta, uid in zip(documents, metadatas, ids):
        if uid not in seen_ids:
            seen_ids.add(uid)
            final_docs.append(doc)
            final_meta.append(meta)
            final_ids.append(uid)

    # Batch upsert
    BATCH = 50
    for i in range(0, len(final_docs), BATCH):
        collection.upsert(
            documents=final_docs[i:i+BATCH],
            metadatas=final_meta[i:i+BATCH],
            ids=final_ids[i:i+BATCH],
        )

    ok(f"ChromaDB index built: {collection.count()} documents")

except Exception as e:
    warn(f"ChromaDB failed: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# SUMMARY REPORT
# ══════════════════════════════════════════════════════════════════════════════

section("EDA SUMMARY REPORT")

conn2 = sqlite3.connect(DB_PATH)

totals = {
    "Total murder cases (2024)":       conn2.execute("SELECT SUM(murder) FROM district_crimes").fetchone()[0],
    "Total cyber crimes (2024)":        conn2.execute("SELECT SUM(cyber_crime) FROM district_crimes").fetchone()[0],
    "Total theft cases (2024)":         conn2.execute("SELECT SUM(theft) FROM district_crimes").fetchone()[0],
    "Total POCSO cases (2024)":         conn2.execute("SELECT SUM(pocso) FROM district_crimes").fetchone()[0],
    "Highest crime district":           conn2.execute("SELECT district FROM district_crimes ORDER BY total_crimes DESC LIMIT 1").fetchone()[0],
    "Districts in database":            conn2.execute("SELECT COUNT(*) FROM district_crimes").fetchone()[0],
    "Motive records":                   conn2.execute("SELECT COUNT(*) FROM monthly_motives").fetchone()[0],
    "Vulnerable crime records":         conn2.execute("SELECT COUNT(*) FROM vulnerable_crimes").fetchone()[0],
    "RAG-ready crime records":          conn2.execute("SELECT COUNT(*) FROM real_crime_records").fetchone()[0],
}

for k, v in totals.items():
    info(f"{k}: {v}")

conn2.close()

print()
ok("Pipeline complete! Real Karnataka data is now the active dataset.")
ok(f"Database: {DB_PATH}")
ok(f"Vector index: {CHROMA}")
print()
