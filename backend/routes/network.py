"""
KSP — Criminal Network Routes
Queries Neo4j database to build the criminal network graph dynamically.
Supports both the new detailed 100k relationship networks and fallback district aggregation.
"""

import os
from fastapi import APIRouter, Depends
from typing import Optional
from neo4j import GraphDatabase
from backend.auth_utils import get_current_user, RoleChecker
allowed_roles = RoleChecker(["investigator", "analyst", "supervisor", "admin"])

router = APIRouter(prefix="/api/network", tags=["Network"])

NEO4J_URI      = os.getenv("NEO4J_URI",      "bolt://localhost:7687")
NEO4J_USER     = os.getenv("NEO4J_USER",     "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

_driver = None

def get_neo4j_driver():
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    return _driver

def run_cypher(query: str, params: dict = {}):
    driver = get_neo4j_driver()
    with driver.session() as session:
        return session.run(query, **params).data()


@router.get("/criminal")
async def get_criminal_network(min_connections: int = 1, user: dict = Depends(allowed_roles)):
    """
    Build the full crime network graph from Neo4j.
    Returns the top 30 accused profiles with relationships to Cases, Phones, Vehicles, and Gangs.
    """
    try:
        # Check if the new Accused label exists in the database
        has_accused = run_cypher("MATCH (n:Accused) RETURN count(n) AS cnt")[0]["cnt"]
        
        if has_accused == 0:
            # Fallback to the old district-based network schema if not seeded with the new data
            # 1. Fetch top Districts (Locations)
            district_records = run_cypher("""
                MATCH (d:District)
                RETURN d.name AS name, d.total_crimes AS total_crimes, d.risk_level AS risk
                ORDER BY d.total_crimes DESC LIMIT 15
            """)

            # 2. Fetch all CrimeTypes
            crime_records = run_cypher("""
                MATCH (c:CrimeType)
                RETURN c.name AS name, c.severity AS severity, c.category AS category
            """)

            # 3. Fetch top Motives
            motive_records = run_cypher("""
                MATCH (m:Motive)
                RETURN m.name AS name, m.total_cases AS total_cases
                ORDER BY m.total_cases DESC LIMIT 20
            """)

            # 4. Fetch relationships
            has_crime_edges = run_cypher("""
                MATCH (d:District)-[e:HAS_CRIME]->(c:CrimeType)
                WHERE e.count > 100
                RETURN d.name AS source, c.name AS target, e.count AS count, e.weight AS weight
                ORDER BY e.count DESC LIMIT 60
            """)

            driven_by_edges = run_cypher("""
                MATCH (c:CrimeType)-[e:DRIVEN_BY]->(m:Motive)
                RETURN c.name AS source, m.name AS target, e.cases AS count
                ORDER BY e.cases DESC LIMIT 40
            """)

            nodes = []
            edges = []
            node_ids = set()
            edge_id = 0

            for r in district_records:
                n_id = f"loc_{r['name'].replace(' ', '_')}"
                if n_id not in node_ids:
                    nodes.append({
                        "id": n_id,
                        "label": r["name"],
                        "type": "location",
                        "color": "#22c55e",
                        "size": min(50, max(20, int(r["total_crimes"] / 2000))),
                        "crime_count": r["total_crimes"],
                        "risk_level": r["risk"],
                    })
                    node_ids.add(n_id)

            for r in crime_records:
                n_id = f"gang_{r['name'].replace(' ', '_')}"
                if n_id not in node_ids:
                    nodes.append({
                        "id": n_id,
                        "label": r["name"],
                        "type": "gang",
                        "color": "#f97316",
                        "size": 35,
                        "severity": r["severity"],
                        "category": r["category"],
                    })
                    node_ids.add(n_id)

            for r in motive_records:
                n_id = f"acc_{r['name'].replace(' ', '_')}"
                if n_id not in node_ids:
                    nodes.append({
                        "id": n_id,
                        "label": r["name"][:15],
                        "type": "accused",
                        "color": "#ef4444",
                        "size": 25,
                        "prior_cases": r["total_cases"],
                        "risk_score": min(100, r["total_cases"] * 10),
                    })
                    node_ids.add(n_id)

            for e in has_crime_edges:
                src_id = f"loc_{e['source'].replace(' ', '_')}"
                tgt_id = f"gang_{e['target'].replace(' ', '_')}"
                if src_id in node_ids and tgt_id in node_ids:
                    edges.append({
                        "id": f"e_{edge_id}",
                        "from": src_id,
                        "to": tgt_id,
                        "label": f"Count: {e['count']}",
                        "type": "committed_at",
                        "color": "#94a3b8",
                    })
                    edge_id += 1

            for e in driven_by_edges:
                src_id = f"gang_{e['source'].replace(' ', '_')}"
                tgt_id = f"acc_{e['target'].replace(' ', '_')}"
                if src_id in node_ids and tgt_id in node_ids:
                    edges.append({
                        "id": f"e_{edge_id}",
                        "from": src_id,
                        "to": tgt_id,
                        "label": f"Cases: {e['count']}",
                        "type": "gang_member",
                        "color": "#f97316",
                    })
                    edge_id += 1

            return {
                "nodes": nodes,
                "edges": edges,
                "stats": {
                    "total_nodes": len(nodes),
                    "total_edges": len(edges),
                    "location_count": len([n for n in nodes if n["type"] == "location"]),
                    "gang_count": len([n for n in nodes if n["type"] == "gang"]),
                    "accused_count": len([n for n in nodes if n["type"] == "accused"]),
                    "victim_count": 0,
                }
            }

        # Otherwise, query from the rich entity relationship network!
        # Fetch top Accused
        nodes_data = run_cypher("""
            MATCH (a:Accused)
            WHERE a.prior_cases >= 3
            RETURN a.id AS id, 'accused' AS type, a.name AS label, a.prior_cases AS prior_cases, '#ef4444' AS color, 25 AS size, a.gang_name AS gang_name
            ORDER BY a.prior_cases DESC LIMIT 30
        """)
        
        accused_ids = [n["id"] for n in nodes_data]
        
        # Fetch relationships connected to these accused profiles
        rel_data = run_cypher("""
            MATCH (a:Accused)-[r]-(t)
            WHERE a.id IN $accused_ids
            RETURN a.id AS source, t.id AS target, type(r) AS rel_type, labels(t)[0] AS target_label, 
                   COALESCE(t.name, t.fir_number, t.id) AS target_name
            LIMIT 120
        """, {"accused_ids": accused_ids})
        
        nodes = list(nodes_data)
        node_ids = {n["id"] for n in nodes}
        edges = []
        edge_id = 0
        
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
                "victim_count": len([n for n in nodes if n["type"] == "victim"]),
                "bank_account_count": len([n for n in nodes if n["type"] == "bank_account"]),
                "phone_count": len([n for n in nodes if n["type"] == "phone"]),
                "vehicle_count": len([n for n in nodes if n["type"] == "vehicle"]),
            }
        }
    except Exception as e:
        return {"error": str(e), "nodes": [], "edges": [], "stats": {}}


@router.get("/offender/{accused_name}")
async def get_offender_network(accused_name: str, user: dict = Depends(allowed_roles)):
    """Ego network for a specific suspect, phone, case, or gang using Neo4j"""
    try:
        # Check if the new Accused label exists in the database
        has_accused = run_cypher("MATCH (n:Accused) RETURN count(n) AS cnt")[0]["cnt"]
        
        if has_accused == 0:
            # Fallback to old schema search
            district_match = run_cypher("""
                MATCH (d:District)
                WHERE toLower(d.name) CONTAINS toLower($name)
                RETURN d.name AS name, d.total_crimes AS total_crimes, d.risk_level AS risk
            """, {"name": accused_name})

            crime_match = run_cypher("""
                MATCH (c:CrimeType)
                WHERE toLower(c.name) CONTAINS toLower($name)
                RETURN c.name AS name, c.severity AS severity
            """, {"name": accused_name})

            nodes = []
            edges = []
            node_ids = set()

            if district_match:
                dist = district_match[0]
                center_id = f"loc_{dist['name'].replace(' ', '_')}"
                nodes.append({
                    "id": center_id,
                    "label": dist['name'],
                    "type": "location",
                    "color": "#22c55e",
                    "size": 40,
                })
                node_ids.add(center_id)

                crimes = run_cypher("""
                    MATCH (d:District {name: $name})-[r:HAS_CRIME]->(c:CrimeType)
                    RETURN c.name AS name, r.count AS count
                """, {"name": dist['name']})

                for i, c in enumerate(crimes):
                    c_id = f"gang_{c['name'].replace(' ', '_')}"
                    if c_id not in node_ids:
                        nodes.append({
                            "id": c_id,
                            "label": c['name'],
                            "type": "gang",
                            "color": "#f97316",
                            "size": 25,
                        })
                        node_ids.add(c_id)
                    edges.append({
                        "id": f"e_{i}",
                        "from": center_id,
                        "to": c_id,
                        "label": f"Count: {c['count']}",
                    })

                return {"nodes": nodes, "edges": edges, "accused": {"name": dist['name'], "prior_cases": dist['total_crimes']}}

            elif crime_match:
                crime = crime_match[0]
                center_id = f"gang_{crime['name'].replace(' ', '_')}"
                nodes.append({
                    "id": center_id,
                    "label": crime['name'],
                    "type": "gang",
                    "color": "#f97316",
                    "size": 40,
                })
                node_ids.add(center_id)

                dists = run_cypher("""
                    MATCH (d:District)-[r:HAS_CRIME]->(c:CrimeType {name: $name})
                    RETURN d.name AS name, r.count AS count
                    ORDER BY r.count DESC LIMIT 10
                """, {"name": crime['name']})

                for i, d in enumerate(dists):
                    d_id = f"loc_{d['name'].replace(' ', '_')}"
                    if d_id not in node_ids:
                        nodes.append({
                            "id": d_id,
                            "label": d['name'],
                            "type": "location",
                            "color": "#22c55e",
                            "size": 25,
                        })
                        node_ids.add(d_id)
                    edges.append({
                        "id": f"e_{i}",
                        "from": d_id,
                        "to": center_id,
                        "label": f"Count: {d['count']}",
                    })

                return {"nodes": nodes, "edges": edges, "accused": {"name": crime['name'], "prior_cases": 0}}

            else:
                return {"nodes": [], "edges": [], "message": f"'{accused_name}' not found."}

        # Rich schema search logic:
        # Search for matching node (Accused, Case, Phone, Gang, Vehicle, BankAccount)
        accused_match = run_cypher("""
            MATCH (a:Accused)
            WHERE toLower(a.name) CONTAINS toLower($name) OR toLower(a.id) = toLower($name)
            RETURN a.id AS id, a.name AS name, a.prior_cases AS prior_cases
            LIMIT 1
        """, {"name": accused_name})
        
        target_id = None
        label_text = ""
        prior_cases = 0
        
        if accused_match:
            target_id = accused_match[0]["id"]
            label_text = accused_match[0]["name"]
            prior_cases = accused_match[0]["prior_cases"] or 0
        else:
            # Try searching other labels: Case, Phone, Gang, etc.
            other_match = run_cypher("""
                MATCH (n)
                WHERE (n:Case OR n:Phone OR n:Gang OR n:BankAccount OR n:Vehicle) AND 
                      (toLower(n.id) = toLower($name) OR 
                       (exists(n.name) AND toLower(n.name) CONTAINS toLower($name)) OR
                       (exists(n.fir_number) AND toLower(n.fir_number) CONTAINS toLower($name)))
                RETURN n.id AS id, COALESCE(n.name, n.fir_number, n.id) AS name, labels(n)[0] AS lbl
                LIMIT 1
            """, {"name": accused_name})
            
            if other_match:
                target_id = other_match[0]["id"]
                label_text = other_match[0]["name"]
                prior_cases = 0
                
        if not target_id:
            return {"nodes": [], "edges": [], "message": f"'{accused_name}' not found."}
            
        # Retrieve ego network of connected nodes
        ego_edges = run_cypher("""
            MATCH (s {id: $id})-[r]-(t)
            RETURN s.id AS source_id, labels(s)[0] AS source_label, COALESCE(s.name, s.fir_number, s.id) AS source_name,
                   t.id AS target_id, labels(t)[0] AS target_label, COALESCE(t.name, t.fir_number, t.id) AS target_name,
                   type(r) AS rel_type
            LIMIT 50
        """, {"id": target_id})
        
        nodes = []
        edges = []
        node_ids = set()
        edge_id = 0
        
        color_map = {
            "Case": ("#22c55e", 25, "location"),
            "Accused": ("#ef4444", 25, "accused"),
            "Victim": ("#ec4899", 25, "victim"),
            "Phone": ("#3b82f6", 18, "phone"),
            "BankAccount": ("#ec4899", 18, "bank_account"),
            "Vehicle": ("#eab308", 18, "vehicle"),
            "Gang": ("#f97316", 30, "gang"),
            "PoliceStation": ("#8b5cf6", 20, "location"),
            "CrimeCluster": ("#06b6d4", 20, "location")
        }
        
        # Add center node
        center_lbl = "Accused"
        if ego_edges:
            center_lbl = ego_edges[0]["source_label"]
        color, size, ntype = color_map.get(center_lbl, ("#ef4444", 35, "accused"))
        
        nodes.append({
            "id": target_id,
            "label": label_text,
            "type": ntype,
            "color": color,
            "size": size + 10,
            "prior_cases": prior_cases,
            "risk_score": 85 if prior_cases >= 3 else 60
        })
        node_ids.add(target_id)
        
        for i, e in enumerate(ego_edges):
            tgt_id = e["target_id"]
            tgt_lbl = e["target_label"]
            
            if tgt_id not in node_ids:
                color, size, ntype = color_map.get(tgt_lbl, ("#94a3b8", 15, "accused"))
                nodes.append({
                    "id": tgt_id,
                    "label": e["target_name"],
                    "type": ntype,
                    "color": color,
                    "size": size
                })
                node_ids.add(tgt_id)
                
            edges.append({
                "id": f"e_{edge_id}",
                "from": target_id,
                "to": tgt_id,
                "label": e["rel_type"],
            })
            edge_id += 1
            
        return {"nodes": nodes, "edges": edges, "accused": {"name": label_text, "prior_cases": prior_cases}}
        
    except Exception as e:
        return {"nodes": [], "edges": [], "error": str(e)}
