#!/usr/bin/env python3
"""
KSP Crime Analytics Platform — Database Seeder
Seeds SQLite DB from CSVs and builds ChromaDB vector index
"""

import os
import sys
import sqlite3
import csv
import json

# ─── Paths ───────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH  = os.path.join(DATA_DIR, "crime.db")
CHROMA_PATH = os.path.join(DATA_DIR, "chroma_db")

def create_tables(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS firs (
        fir_id INTEGER PRIMARY KEY,
        fir_number TEXT UNIQUE NOT NULL,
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
        full_text TEXT
    );

    CREATE TABLE IF NOT EXISTS accused (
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
    );

    CREATE TABLE IF NOT EXISTS victims (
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
    );

    CREATE INDEX IF NOT EXISTS idx_firs_location ON firs(location);
    CREATE INDEX IF NOT EXISTS idx_firs_crime_type ON firs(crime_type);
    CREATE INDEX IF NOT EXISTS idx_firs_year ON firs(year);
    CREATE INDEX IF NOT EXISTS idx_accused_name ON accused(name);
    CREATE INDEX IF NOT EXISTS idx_accused_fir ON accused(fir_number);
    """)
    conn.commit()
    print("✅ Tables created")

def seed_firs(conn):
    fir_csv = os.path.join(DATA_DIR, "firs.csv")
    with open(fir_csv, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    conn.executemany("""
        INSERT OR REPLACE INTO firs VALUES (
            :fir_id, :fir_number, :year, :month, :day_of_week, :time_of_incident,
            :police_station, :location, :district, :crime_type, :ipc_section,
            :severity, :modus_operandi, :incident_date, :report_date,
            :investigation_status, :investigating_officer, :gang_name,
            :has_financial_crime, :financial_account, :transaction_amount,
            :property_stolen, :weapons_used, :scene_description, :full_text
        )
    """, rows)
    conn.commit()
    print(f"✅ Seeded {len(rows)} FIR records")

def seed_accused(conn):
    csv_path = os.path.join(DATA_DIR, "accused.csv")
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    conn.executemany("""
        INSERT OR REPLACE INTO accused VALUES (
            :accused_id, :fir_id, :fir_number, :name, :age, :gender,
            :occupation, :address, :nationality, :socio_economic_status,
            :education, :prior_cases, :gang_affiliated, :gang_name, :arrest_date
        )
    """, rows)
    conn.commit()
    print(f"✅ Seeded {len(rows)} accused records")

def seed_victims(conn):
    csv_path = os.path.join(DATA_DIR, "victims.csv")
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    conn.executemany("""
        INSERT OR REPLACE INTO victims VALUES (
            :victim_id, :fir_id, :fir_number, :name, :age, :gender,
            :occupation, :address, :injury_sustained, :financial_loss
        )
    """, rows)
    conn.commit()
    print(f"✅ Seeded {len(rows)} victim records")

def build_chroma_index():
    """Build ChromaDB vector index from FIR full_text"""
    try:
        import chromadb
        from chromadb.utils import embedding_functions

        print("\n📚 Building ChromaDB vector index...")
        client = chromadb.PersistentClient(path=CHROMA_PATH)

        # Use sentence-transformers for local embeddings
        emb_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name="all-MiniLM-L6-v2"
        )

        # Delete existing collection if exists
        try:
            client.delete_collection("fir_documents")
        except:
            pass

        collection = client.create_collection(
            name="fir_documents",
            embedding_function=emb_fn,
            metadata={"hnsw:space": "cosine"}
        )

        # Load FIRs
        fir_csv = os.path.join(DATA_DIR, "firs.csv")
        with open(fir_csv, encoding="utf-8") as f:
            firs = list(csv.DictReader(f))

        documents = []
        metadatas = []
        ids = []

        for fir in firs:
            documents.append(fir["full_text"])
            metadatas.append({
                "fir_number": fir["fir_number"],
                "crime_type": fir["crime_type"],
                "location": fir["location"],
                "district": fir["district"],
                "year": int(fir["year"]),
                "severity": fir["severity"],
                "status": fir["investigation_status"],
            })
            ids.append(f"fir_{fir['fir_id']}")

        # Batch insert (ChromaDB has batch limits)
        batch_size = 50
        for i in range(0, len(documents), batch_size):
            collection.add(
                documents=documents[i:i+batch_size],
                metadatas=metadatas[i:i+batch_size],
                ids=ids[i:i+batch_size],
            )
            print(f"   Indexed batch {i//batch_size + 1}/{(len(documents)-1)//batch_size + 1}")

        print(f"✅ ChromaDB index built with {len(documents)} documents → {CHROMA_PATH}")
        return True

    except ImportError as e:
        print(f"⚠️  ChromaDB not available ({e}), skipping vector index")
        return False
    except Exception as e:
        print(f"⚠️  ChromaDB indexing failed: {e}")
        return False

def main():
    print("=" * 60)
    print("  KSP Crime Analytics Platform — Database Seeder")
    print("=" * 60)

    # Check CSVs exist
    for fname in ["firs.csv", "accused.csv", "victims.csv"]:
        path = os.path.join(DATA_DIR, fname)
        if not os.path.exists(path):
            print(f"❌ Missing: {path}")
            print("   Run: python data/generate_synthetic_data.py first")
            sys.exit(1)

    os.makedirs(DATA_DIR, exist_ok=True)

    # SQLite
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    create_tables(conn)
    seed_firs(conn)
    seed_accused(conn)
    seed_victims(conn)
    conn.close()
    print(f"\n✅ SQLite database ready → {DB_PATH}")

    # ChromaDB
    build_chroma_index()

    print("\n🚀 Database seeding complete!")

if __name__ == "__main__":
    main()
