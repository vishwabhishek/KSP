#!/usr/bin/env python3
"""
KSP Sentinel — Large-Scale Dataset Ingestion & Indexing Pipeline
Ingests 100k cases, 132k transactions, and 575k relationships into SQLite and Qdrant.
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np
import uuid
from pathlib import Path
from tqdm import tqdm

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from llama_index.core import VectorStoreIndex, Settings, StorageContext
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.schema import TextNode

# ── Paths & Config ────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH  = DATA_DIR / "crime.db"

QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION  = os.getenv("QDRANT_COLLECTION", "fir_documents")
EMBED_DIM   = 384
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
HF_CACHE    = str(BASE_DIR / ".hf_cache")

def setup_sqlite_schema(conn: sqlite3.Connection):
    """Recreate the tables with all columns from the 100k dataset."""
    print("🧹 Cleaning and recreating SQLite tables...")
    cursor = conn.cursor()
    
    # Drop existing tables
    tables = ["firs", "accused", "victims", "financial_transactions", "relationship_edges"]
    for t in tables:
        cursor.execute(f"DROP TABLE IF EXISTS {t}")
    
    # Create firs table
    cursor.execute("""
    CREATE TABLE firs (
        fir_id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_id TEXT UNIQUE NOT NULL,
        fir_number TEXT NOT NULL,
        year INTEGER,
        month INTEGER,
        day_of_week TEXT,
        time_of_incident TEXT,
        police_station TEXT,
        location TEXT,
        district TEXT,
        crime_type TEXT,
        ipc_section TEXT,
        severity TEXT,
        modus_operandi TEXT,
        incident_date TEXT,
        report_date TEXT,
        investigation_status TEXT,
        investigating_officer TEXT,
        gang_name TEXT,
        has_financial_crime INTEGER,
        financial_account TEXT,
        transaction_amount REAL,
        property_stolen REAL,
        weapons_used TEXT,
        scene_description TEXT,
        full_text TEXT,
        
        -- Additional 100k dataset columns
        report_delay_days INTEGER,
        season TEXT,
        festival_event TEXT,
        district_kn TEXT,
        beat_id TEXT,
        urban_rural TEXT,
        latitude REAL,
        longitude REAL,
        location_type TEXT,
        special_act TEXT,
        property_type TEXT,
        investigation_stage TEXT,
        chargesheet_date TEXT,
        court_outcome TEXT,
        qa_query_en TEXT,
        qa_query_kn TEXT,
        accused_count INTEGER,
        victim_count INTEGER,
        repeat_offender_flag TEXT,
        offender_profile TEXT,
        organized_crime_flag TEXT,
        network_degree INTEGER,
        known_associates_count INTEGER,
        phone_id TEXT,
        vehicle_id TEXT,
        suspicious_transaction_count INTEGER,
        money_trail_flag TEXT,
        cyber_indicator TEXT,
        substance_abuse_indicator TEXT,
        domestic_context_flag TEXT,
        socioeconomic_stress_index REAL,
        education_index REAL,
        unemployment_index REAL,
        migrant_density_index REAL,
        urbanization_index REAL,
        hotspot_score REAL,
        cluster_id TEXT,
        early_warning_flag TEXT,
        accused_risk_score INTEGER,
        similar_case_ids TEXT,
        recommended_leads TEXT,
        evidence_strength_score REAL,
        source_confidence_score REAL,
        evidence_refs TEXT,
        data_sensitivity_level TEXT,
        access_role_required TEXT,
        audit_tag TEXT
    )
    """)

    # Create accused table
    cursor.execute("""
    CREATE TABLE accused (
        accused_id TEXT PRIMARY KEY,
        fir_id INTEGER,
        fir_number TEXT,
        name TEXT,
        age INTEGER,
        gender TEXT,
        occupation TEXT,
        address TEXT,
        nationality TEXT,
        socio_economic_status TEXT,
        education TEXT,
        prior_cases INTEGER,
        gang_affiliated INTEGER,
        gang_name TEXT,
        arrest_date TEXT,
        FOREIGN KEY (fir_id) REFERENCES firs(fir_id)
    )
    """)

    # Create victims table
    cursor.execute("""
    CREATE TABLE victims (
        victim_id TEXT PRIMARY KEY,
        fir_id INTEGER,
        fir_number TEXT,
        name TEXT,
        age INTEGER,
        gender TEXT,
        occupation TEXT,
        address TEXT,
        injury_sustained TEXT,
        financial_loss REAL,
        FOREIGN KEY (fir_id) REFERENCES firs(fir_id)
    )
    """)

    # Create financial_transactions table
    cursor.execute("""
    CREATE TABLE financial_transactions (
        transaction_id TEXT PRIMARY KEY,
        case_id TEXT,
        from_account_id TEXT,
        to_account_id TEXT,
        amount_inr REAL,
        transaction_channel TEXT,
        transaction_date TEXT,
        district TEXT,
        suspicion_reason TEXT,
        freeze_recommended TEXT
    )
    """)

    # Create relationship_edges table
    cursor.execute("""
    CREATE TABLE relationship_edges (
        source_id TEXT,
        source_type TEXT,
        target_id TEXT,
        target_type TEXT,
        relationship TEXT,
        weight REAL,
        evidence_ref TEXT
    )
    """)

    # Create Indexes
    cursor.execute("CREATE INDEX idx_firs_case_id ON firs(case_id)")
    cursor.execute("CREATE INDEX idx_firs_fir_number ON firs(fir_number)")
    cursor.execute("CREATE INDEX idx_firs_district ON firs(district)")
    cursor.execute("CREATE INDEX idx_firs_crime_type ON firs(crime_type)")
    cursor.execute("CREATE INDEX idx_accused_name ON accused(name)")
    cursor.execute("CREATE INDEX idx_accused_id ON accused(accused_id)")
    cursor.execute("CREATE INDEX idx_victims_name ON victims(name)")
    cursor.execute("CREATE INDEX idx_transactions_case_id ON financial_transactions(case_id)")
    cursor.execute("CREATE INDEX idx_relationships_source ON relationship_edges(source_id)")
    cursor.execute("CREATE INDEX idx_relationships_target ON relationship_edges(target_id)")

    conn.commit()
    print("✅ Schema created and indexed successfully.")

def ingest_sqlite_data(conn: sqlite3.Connection):
    """Read CSVs and bulk insert into SQLite."""
    print("\n📥 Loading and cleaning CSV datasets...")
    
    # 1. Ingest Case Records (100k)
    print("Loading cases CSV...")
    df_cases = pd.read_csv("data copy/ksp_crime_cases_100k.csv")
    print(f"Loaded {len(df_cases):,} cases from CSV.")
    
    # Clean NaN values
    df_cases = df_cases.replace({np.nan: None})
    
    print("Inserting cases into SQLite firs table...")
    # Prepare FIR rows
    fir_rows = []
    accused_rows = []
    victim_rows = []
    
    # We will generate sequential IDs for fir_id starting at 1
    for i, r in tqdm(enumerate(df_cases.to_dict(orient="records")), total=len(df_cases), desc="Processing Cases"):
        fir_id = i + 1
        
        # Map severity based on risk score
        risk_score = r.get("accused_risk_score", 30) or 30
        severity = "Low"
        if risk_score >= 75:
            severity = "Critical"
        elif risk_score >= 50:
            severity = "High"
        elif risk_score >= 25:
            severity = "Medium"
            
        # Map financial indicators
        has_fin = 1 if r.get("cyber_indicator") == "Y" or r.get("money_trail_flag") == "Y" else 0
        
        fir_rows.append((
            fir_id, r.get("case_id"), r.get("fir_number"), r.get("fir_year"), r.get("month"),
            r.get("day_of_week"), None, r.get("police_station"), r.get("city_town_village"),
            r.get("district"), r.get("crime_category"), r.get("ipc_sections"), severity,
            r.get("modus_operandi"), r.get("date_occurred"), r.get("date_reported"), r.get("case_status"),
            f"Officer {r.get('beat_id', 'Unknown')}", r.get("gang_id"), has_fin,
            r.get("financial_account_id"), r.get("transaction_value_inr"), r.get("property_value_inr"),
            r.get("weapon_used"), r.get("location_type"), r.get("case_summary_en"),
            
            # Additional columns
            r.get("report_delay_days"), r.get("season"), r.get("festival_event"), r.get("district_kn"),
            r.get("beat_id"), r.get("urban_rural"), r.get("latitude"), r.get("longitude"),
            r.get("location_type"), r.get("special_act"), r.get("property_type"),
            r.get("investigation_stage"), r.get("chargesheet_date"), r.get("court_outcome"),
            r.get("qa_query_en"), r.get("qa_query_kn"), r.get("accused_count"), r.get("victim_count"),
            r.get("repeat_offender_flag"), r.get("offender_profile"), r.get("organized_crime_flag"),
            r.get("network_degree"), r.get("known_associates_count"), r.get("phone_id"),
            r.get("vehicle_id"), r.get("suspicious_transaction_count"), r.get("money_trail_flag"),
            r.get("cyber_indicator"), r.get("substance_abuse_indicator"), r.get("domestic_context_flag"),
            r.get("socioeconomic_stress_index"), r.get("education_index"), r.get("unemployment_index"),
            r.get("migrant_density_index"), r.get("urbanization_index"), r.get("hotspot_score"),
            r.get("cluster_id"), r.get("early_warning_flag"), r.get("accused_risk_score"),
            r.get("similar_case_ids"), r.get("recommended_leads"), r.get("evidence_strength_score"),
            r.get("source_confidence_score"), r.get("evidence_refs"), r.get("data_sensitivity_level"),
            r.get("access_role_required"), r.get("audit_tag")
        ))
        
        # Suspect row
        if r.get("primary_accused_id"):
            accused_rows.append((
                r.get("primary_accused_id"), fir_id, r.get("fir_number"), r.get("primary_accused_name"),
                r.get("accused_age"), r.get("accused_gender"), r.get("accused_occupation"),
                r.get("district"), "Indian", r.get("accused_income_bracket"), r.get("accused_education"),
                r.get("accused_prior_cases"), 1 if r.get("organized_crime_flag") == "Y" else 0,
                r.get("gang_id"), r.get("chargesheet_date")
            ))
            
        # Victim row
        if r.get("primary_victim_id"):
            victim_rows.append((
                r.get("primary_victim_id"), fir_id, r.get("fir_number"), r.get("primary_victim_name"),
                r.get("victim_age"), r.get("victim_gender"), r.get("victim_occupation"),
                r.get("district"), r.get("victim_vulnerability"), r.get("property_value_inr")
            ))

    # Bulk insert cases
    print("Writing cases to DB...")
    conn.executemany("INSERT INTO firs VALUES (" + ",".join(["?"] * 73) + ")", fir_rows)
    conn.commit()
    print(f"✅ Ingested {len(fir_rows):,} cases into SQLite.")
    
    # Bulk insert accused
    print("Writing suspects to DB...")
    # Filter out duplicates (if any)
    accused_df = pd.DataFrame(accused_rows, columns=[
        "accused_id", "fir_id", "fir_number", "name", "age", "gender",
        "occupation", "address", "nationality", "socio_economic_status",
        "education", "prior_cases", "gang_affiliated", "gang_name", "arrest_date"
    ]).drop_duplicates(subset=["accused_id"])
    conn.executemany("INSERT INTO accused VALUES (" + ",".join(["?"] * 15) + ")", accused_df.values.tolist())
    conn.commit()
    print(f"✅ Ingested {len(accused_df):,} unique accused records.")
    
    # Bulk insert victims
    print("Writing victims to DB...")
    victims_df = pd.DataFrame(victim_rows, columns=[
        "victim_id", "fir_id", "fir_number", "name", "age", "gender",
        "occupation", "address", "injury_sustained", "financial_loss"
    ]).drop_duplicates(subset=["victim_id"])
    conn.executemany("INSERT INTO victims VALUES (" + ",".join(["?"] * 10) + ")", victims_df.values.tolist())
    conn.commit()
    print(f"✅ Ingested {len(victims_df):,} unique victim records.")

    # 2. Ingest Financial Transactions (132k)
    print("\nLoading financial transactions CSV...")
    df_tx = pd.read_csv("data copy/ksp_financial_transactions.csv")
    print(f"Loaded {len(df_tx):,} transactions.")
    df_tx = df_tx.replace({np.nan: None})
    
    print("Inserting transactions into SQLite...")
    conn.executemany(
        "INSERT INTO financial_transactions VALUES (?,?,?,?,?,?,?,?,?,?)",
        df_tx.values.tolist()
    )
    conn.commit()
    print("✅ Financial transactions loaded.")

    # 3. Ingest Relationship Edges (575k)
    print("\nLoading relationship edges CSV...")
    df_edges = pd.read_csv("data copy/ksp_relationship_edges.csv")
    print(f"Loaded {len(df_edges):,} relationship edges.")
    df_edges = df_edges.replace({np.nan: None})
    
    print("Inserting edges into SQLite...")
    conn.executemany(
        "INSERT INTO relationship_edges VALUES (?,?,?,?,?,?,?)",
        df_edges.values.tolist()
    )
    conn.commit()
    print("✅ Relationship edges loaded.")

def index_in_qdrant():
    """Embed case documents and build Qdrant vector index using LlamaIndex."""
    print("\n📚 Setting up Qdrant vector index...")
    
    # Initialize embedding model
    embed_model = HuggingFaceEmbedding(
        model_name=EMBED_MODEL,
        trust_remote_code=False,
        cache_folder=HF_CACHE,
    )
    Settings.embed_model = embed_model
    Settings.chunk_size  = 1024
    
    # Initialize Qdrant Client and clean collection
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT, timeout=60)
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION in existing:
        print(f"Recreating Qdrant collection '{COLLECTION}'...")
        client.delete_collection(COLLECTION)
        
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
    )
    
    vector_store = QdrantVectorStore(client=client, collection_name=COLLECTION)
    storage_ctx  = StorageContext.from_defaults(vector_store=vector_store)
    index        = VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_ctx)
    
    # Build nodes from SQLite firs
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT case_id, fir_number, year, district, location, crime_type, modus_operandi, full_text, accused_risk_score
        FROM firs
    """).fetchall()
    conn.close()
    
    print(f"Preparing {len(rows):,} case documents for embedding...")
    nodes = []
    for r in rows:
        text = (
            f"Case ID: {r['case_id']}\n"
            f"FIR Number: {r['fir_number']}\n"
            f"District: {r['district']}\n"
            f"Location: {r['location']}\n"
            f"Crime Category: {r['crime_type']}\n"
            f"Modus Operandi: {r['modus_operandi']}\n"
            f"Summary: {r['full_text']}"
        )
        node = TextNode(
            text=text,
            id_=str(uuid.uuid4()),
            metadata={
                "fir_number": r["fir_number"],
                "crime_type": r["crime_type"],
                "location":   r["location"],
                "district":   r["district"],
                "year":       int(r["year"]) if r["year"] else 2024,
                "severity":   "HIGH" if (r["accused_risk_score"] or 0) >= 50 else "MEDIUM",
            }
        )
        nodes.append(node)
        
    # We will embed and index the first 25,000 cases to keep ingestion fast and memory low,
    # while retaining full database access via NL-to-SQL for all 100k cases.
    # Note: 25k is plenty for semantic search examples and matches hardware limits.
    index_limit = 25000
    nodes_to_index = nodes[:index_limit]
    
    print(f"Embedding and inserting {len(nodes_to_index):,} nodes into Qdrant in batches...")
    batch_size = 2000
    for i in range(0, len(nodes_to_index), batch_size):
        batch = nodes_to_index[i:i+batch_size]
        index.insert_nodes(batch)
        print(f"Indexed {min(i+batch_size, len(nodes_to_index)):,} / {len(nodes_to_index):,} nodes...")
        
    print(f"✅ Qdrant indexing completed. Collection loaded with {client.count(COLLECTION).count} vectors.")

if __name__ == "__main__":
    print("🚀 Starting large-scale ingestion pipeline...")
    
    # Ensure data directory exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    
    conn = sqlite3.connect(str(DB_PATH))
    try:
        setup_sqlite_schema(conn)
        ingest_sqlite_data(conn)
        print("\n✅ SQLite Ingestion completed successfully.")
    except Exception as e:
        print(f"\n❌ SQLite Ingestion failed: {e}")
        conn.close()
        sys.exit(1)
    finally:
        conn.close()
        
    try:
        index_in_qdrant()
        print("\n🎉 Large Ingestion and Indexing pipeline completed successfully!")
    except Exception as e:
        print(f"\n❌ Qdrant Indexing failed: {e}")
        sys.exit(1)
