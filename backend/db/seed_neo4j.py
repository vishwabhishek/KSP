"""
KSP Sentinel — Neo4j Graph Database Seeder
Re-architected to bulk-load 575,764 edges from ksp_relationship_edges.csv in optimized batches.
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np
import csv
from pathlib import Path
from tqdm import tqdm

BASE_DIR = Path(__file__).parent.parent.parent
DB_PATH  = BASE_DIR / "data" / "crime.db"

NEO4J_URI      = os.getenv("NEO4J_URI",      "bolt://localhost:7687")
NEO4J_USER     = os.getenv("NEO4J_USER",     "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

_driver = None

def _get_driver():
    global _driver
    if _driver is None:
        from neo4j import GraphDatabase
        _driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        _driver.verify_connectivity()
    return _driver

def _run(query: str, params: dict = {}):
    driver = _get_driver()
    with driver.session() as session:
        return session.run(query, **params).data()

def _clear_graph():
    print("🗑️ Clearing existing Neo4j graph...")
    _run("MATCH (n) DETACH DELETE n")

def _create_constraints():
    print("📌 Creating constraints and indexes...")
    labels = ["Case", "Accused", "Victim", "Phone", "BankAccount", "Gang", "Vehicle", "PoliceStation", "CrimeCluster"]
    for lbl in labels:
        _run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{lbl}) REQUIRE n.id IS UNIQUE")

def seed_all(clear: bool = True):
    """Import the relationship network into Neo4j in optimized batches."""
    try:
        driver = _get_driver()
        if clear:
            _clear_graph()
        _create_constraints()
        
        # 1. Fetch metadata from SQLite
        print("\n📥 Fetching suspect and case metadata from SQLite...")
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        
        accused_meta = {r["accused_id"]: dict(r) for r in conn.execute("SELECT accused_id, name, age, gender, occupation, prior_cases, gang_name FROM accused").fetchall()}
        victim_meta = {r["victim_id"]: dict(r) for r in conn.execute("SELECT victim_id, name, age, gender, occupation FROM victims").fetchall()}
        case_meta = {r["case_id"]: dict(r) for r in conn.execute("SELECT case_id, fir_number, district, crime_type, severity, incident_date FROM firs").fetchall()}
        
        conn.close()
        
        # Map CSV source/target type names to Neo4j labels
        label_map = {
            "CASE": "Case",
            "ACCUSED": "Accused",
            "VICTIM": "Victim",
            "POLICE_STATION": "PoliceStation",
            "CRIME_CLUSTER": "CrimeCluster",
            "PHONE": "Phone",
            "BANK_ACCOUNT": "BankAccount",
            "GANG": "Gang",
            "VEHICLE": "Vehicle"
        }
        
        # 2. First Pass: Create nodes from relationship CSV to make sure all nodes exist
        print("\n📂 Scanning edges to identify unique nodes...")
        df_edges = pd.read_csv("data copy/ksp_relationship_edges.csv")
        print(f"Loaded {len(df_edges):,} relationships.")
        
        # Get unique nodes grouped by label
        unique_nodes = {}
        for source_id, source_type in zip(df_edges["source_id"], df_edges["source_type"]):
            lbl = label_map.get(source_type)
            if lbl:
                if lbl not in unique_nodes:
                    unique_nodes[lbl] = set()
                unique_nodes[lbl].add(source_id)
                
        for target_id, target_type in zip(df_edges["target_id"], df_edges["target_type"]):
            lbl = label_map.get(target_type)
            if lbl:
                if lbl not in unique_nodes:
                    unique_nodes[lbl] = set()
                unique_nodes[lbl].add(target_id)
        
        # Bulk create nodes by label
        print("\n🧱 Bulk creating nodes in Neo4j...")
        for label, ids in unique_nodes.items():
            id_list = list(ids)
            print(f"Creating {len(id_list):,} {label} nodes...")
            
            # Prepare data with metadata where available
            nodes_data = []
            for node_id in id_list:
                node_props = {"id": node_id}
                
                # Attach extra details
                if label == "Accused" and node_id in accused_meta:
                    meta = accused_meta[node_id]
                    node_props.update({
                        "name": meta["name"],
                        "age": meta["age"],
                        "gender": meta["gender"],
                        "occupation": meta["occupation"],
                        "prior_cases": meta["prior_cases"],
                        "gang_name": meta["gang_name"]
                    })
                elif label == "Victim" and node_id in victim_meta:
                    meta = victim_meta[node_id]
                    node_props.update({
                        "name": meta["name"],
                        "age": meta["age"],
                        "gender": meta["gender"],
                        "occupation": meta["occupation"]
                    })
                elif label == "Case" and node_id in case_meta:
                    meta = case_meta[node_id]
                    node_props.update({
                        "fir_number": meta["fir_number"],
                        "district": meta["district"],
                        "crime_type": meta["crime_type"],
                        "severity": meta["severity"],
                        "incident_date": meta["incident_date"]
                    })
                
                # Make sure name/fir_number properties are filled as fallbacks for visualizer label
                if "name" not in node_props and label in ["Accused", "Victim"]:
                    node_props["name"] = node_id
                if "fir_number" not in node_props and label == "Case":
                    node_props["fir_number"] = node_id
                    
                nodes_data.append(node_props)
                
            # Execute batch creation
            batch_size = 10000
            for k in range(0, len(nodes_data), batch_size):
                batch = nodes_data[k:k+batch_size]
                _run(f"""
                    UNWIND $batch AS row
                    MERGE (n:{label} {{id: row.id}})
                    SET n += row
                """, {"batch": batch})
                
        # 3. Second Pass: Create relationship edges in batches grouped by (source_lbl, target_lbl, rel)
        print("\n🔗 Grouping edges for batch creation...")
        grouped_edges = {}
        for r in df_edges.to_dict(orient="records"):
            src_lbl = label_map.get(r["source_type"])
            tgt_lbl = label_map.get(r["target_type"])
            rel = r["relationship"]
            
            if src_lbl and tgt_lbl and rel:
                key = (src_lbl, tgt_lbl, rel)
                if key not in grouped_edges:
                    grouped_edges[key] = []
                grouped_edges[key].append({
                    "source_id": r["source_id"],
                    "target_id": r["target_id"],
                    "weight": float(r["weight"]) if r["weight"] is not None else 1.0,
                    "evidence_ref": r["evidence_ref"]
                })
                
        # Bulk create relationships
        print("\n⚡ Creating relationships in Neo4j...")
        for (src_lbl, tgt_lbl, rel), edges in grouped_edges.items():
            print(f"Creating {len(edges):,} edges: ({src_lbl})-[{rel}]->({tgt_lbl})...")
            batch_size = 10000
            for k in tqdm(range(0, len(edges), batch_size), desc=f"Seeding {rel}"):
                batch = edges[k:k+batch_size]
                _run(f"""
                    UNWIND $batch AS row
                    MATCH (s:{src_lbl} {{id: row.source_id}})
                    MATCH (t:{tgt_lbl} {{id: row.target_id}})
                    MERGE (s)-[r:{rel}]->(t)
                    SET r.weight = row.weight, r.evidence_ref = row.evidence_ref
                """, {"batch": batch})
                
        # Verify stats
        nodes_count = _run("MATCH (n) RETURN count(n) AS cnt")[0]["cnt"]
        edges_count = _run("MATCH ()-[r]->() RETURN count(r) AS cnt")[0]["cnt"]
        print(f"\n🎉 Neo4j network graph seeded! {nodes_count:,} nodes, {edges_count:,} relationships.")
        
    except Exception as e:
        print(f"❌ Neo4j Seeding failed: {e}")
        raise

def get_full_network() -> dict:
    """
    Returns a default visual sample of the network for the dashboard load.
    Includes the top 40 accused profiles with relationships to Cases, Phones, and Vehicles.
    """
    try:
        # Fetch top Accused
        nodes_data = _run("""
            MATCH (a:Accused)
            WHERE a.prior_cases >= 3
            RETURN a.id AS id, 'accused' AS type, a.name AS label, a.prior_cases AS value, '#ef4444' AS color, 25 AS size
            ORDER BY a.prior_cases DESC LIMIT 30
        """)
        
        accused_ids = [n["id"] for n in nodes_data]
        
        # Fetch connected Cases, Phones, Vehicles, BankAccounts
        rel_data = _run("""
            MATCH (a:Accused)-[r]->(t)
            WHERE a.id IN $accused_ids
            RETURN a.id AS source, t.id AS target, type(r) AS rel_type, labels(t)[0] AS target_label, 
                   COALESCE(t.name, t.fir_number, t.id) AS target_name
            LIMIT 120
        """, {"accused_ids": accused_ids})
        
        nodes = list(nodes_data)
        node_ids = {n["id"] for n in nodes}
        edges = []
        edge_id = 0
        
        # Map target labels to colors and sizes
        color_map = {
            "Case": ("#22c55e", 20, "location"),
            "Phone": ("#3b82f6", 18, "phone"),
            "BankAccount": ("#ec4899", 18, "bank_account"),
            "Vehicle": ("#eab308", 18, "vehicle"),
            "Gang": ("#f97316", 22, "gang")
        }
        
        for r in rel_data:
            target_id = r["target"]
            tgt_lbl = r["target_label"]
            
            # Add target node if not present
            if target_id not in node_ids:
                color, size, ntype = color_map.get(tgt_lbl, ("#94a3b8", 15, "unknown"))
                nodes.append({
                    "id": target_id,
                    "type": ntype,
                    "label": r["target_name"],
                    "color": color,
                    "size": size
                })
                node_ids.add(target_id)
                
            # Add edge
            edges.append({
                "id": f"e_{edge_id}",
                "from": r["source"],
                "to": target_id,
                "label": r["rel_type"],
                "color": "#475569"
            })
            edge_id += 1
            
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "total_nodes": len(nodes),
                "total_edges": len(edges),
                "accused_count": len([n for n in nodes if n["type"] == "accused"]),
                "location_count": len([n for n in nodes if n["type"] == "location"]),
                "gang_count": len([n for n in nodes if n["type"] == "gang"]),
                "victim_count": len([n for n in nodes if n["type"] == "victim"])
            }
        }
    except Exception as e:
        print(f"Error fetching network: {e}")
        return {"nodes": [], "edges": [], "error": str(e)}

def _print_stats() -> None:
    """Prints current node and relationship counts in Neo4j."""
    try:
        nodes_count = _run("MATCH (n) RETURN count(n) AS cnt")[0]["cnt"]
        edges_count = _run("MATCH ()-[r]->() RETURN count(r) AS cnt")[0]["cnt"]
        print(f"📊 Neo4j status: {nodes_count:,} nodes, {edges_count:,} relationships")
    except Exception as e:
        print(f"⚠️  Could not retrieve Neo4j stats: {e}")

if __name__ == "__main__":
    print("🚀 Seeding Neo4j from 575k edges CSV...")
    seed_all(clear=True)
