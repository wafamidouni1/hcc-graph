"""
Load the clean WAW-TACE CSVs into Neo4j (AuraDB or local Neo4j Desktop).

Usage (from the repo root):
    python load/load_graph.py                 # load / update the graph
    python load/load_graph.py --reset         # delete everything first, then load
    python load/load_graph.py --with-scans    # also load the optional CTScan layer

Connection details are read from a .env file in the repo root (never commit it):
    NEO4J_URI=neo4j+s://xxxxxxxx.databases.neo4j.io
    NEO4J_USERNAME=neo4j
    NEO4J_PASSWORD=your-password

Every write uses MERGE, so running the script twice does not create duplicates.
"""

import argparse
import math
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
BATCH = 500

CONSTRAINTS = [
    "CREATE CONSTRAINT patient_id IF NOT EXISTS FOR (n:Patient) REQUIRE n.patient_id IS UNIQUE",
    "CREATE CONSTRAINT tumor_id IF NOT EXISTS FOR (n:Tumor) REQUIRE n.tumor_id IS UNIQUE",
    "CREATE CONSTRAINT bclc_name IF NOT EXISTS FOR (n:BCLCStage) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT childpugh_name IF NOT EXISTS FOR (n:ChildPugh) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT etiology_name IF NOT EXISTS FOR (n:Etiology) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT response_name IF NOT EXISTS FOR (n:Response) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT scan_id IF NOT EXISTS FOR (n:CTScan) REQUIRE n.scan_id IS UNIQUE",
]

# Category nodes with a short description, so the graph explains itself (useful for the LLM too)
CATEGORY_NODES = {
    "BCLCStage": [
        {"name": "A", "description": "Early stage HCC"},
        {"name": "B", "description": "Intermediate stage HCC"},
    ],
    "ChildPugh": [
        {"name": "A", "description": "Well-preserved liver function"},
        {"name": "B", "description": "Moderately impaired liver function"},
    ],
    "Response": [
        {"name": "Nonviable", "description": "No viable tumor after first TACE (good response, LR-TR nonviable)"},
        {"name": "Equivocal", "description": "Unclear response after first TACE (LR-TR equivocal)"},
        {"name": "Viable", "description": "Viable tumor remains after first TACE (poor response, LR-TR viable)"},
    ],
    "Etiology": [
        {"name": "HCV", "description": "Hepatitis C virus infection"},
        {"name": "HBV", "description": "Hepatitis B virus infection"},
        {"name": "Alcoholic", "description": "Alcoholic cirrhosis"},
        {"name": "Cryptogenic", "description": "Cirrhosis of unknown cause"},
    ],
}

PATIENT_PROPERTIES = [
    "age", "sex", "albumin_g_dl", "creatinine_mg_dl", "bilirubin_mg_dl", "afp_ng_ml", "inr", "alt_iu_l",
    "lesions_number", "largest_lesion_mm", "any_lesion_over_30mm", "biopsy", "tace_number", "etiology_group",
    "reached_nonviable", "death", "survival_days", "survival_months", "progression", "progression_days",
    "progression_days_imputed", "progression_months", "hap_score", "mhap2_score", "albi_tae_score",
    "six_twelve_value", "six_twelve_score",
]

PATIENT_INT_COLUMNS = [
    "patient_id", "age", "lesions_number", "largest_lesion_mm", "any_lesion_over_30mm", "biopsy", "tace_number",
    "reached_nonviable", "death", "survival_days", "progression", "progression_days", "progression_days_imputed",
    "hap_score", "mhap2_score", "albi_tae_score", "six_twelve_score",
]

LOAD_PATIENTS = """
UNWIND $rows AS row
MERGE (p:Patient {patient_id: row.patient_id})
SET p += row.props
WITH p, row
MATCH (s:BCLCStage {name: row.bclc_stage})
MATCH (c:ChildPugh {name: row.child_pugh})
MATCH (r:Response {name: row.initial_response})
MERGE (p)-[:HAS_STAGE]->(s)
MERGE (p)-[:HAS_LIVER_FUNCTION]->(c)
MERGE (p)-[:INITIAL_RESPONSE]->(r)
"""

LOAD_TUMORS = """
UNWIND $rows AS row
MATCH (p:Patient {patient_id: row.patient_id})
MERGE (t:Tumor {tumor_id: row.tumor_id})
SET t.lesion_index = row.lesion_index, t.lobe = row.lobe,
    t.diameter_mm = row.diameter_mm, t.lirads = row.lirads
MERGE (p)-[:HAS_TUMOR]->(t)
"""

LOAD_ETIOLOGY = """
UNWIND $rows AS row
MATCH (p:Patient {patient_id: row.patient_id})
MATCH (e:Etiology {name: row.etiology})
MERGE (p)-[:HAS_ETIOLOGY]->(e)
"""

LOAD_SCANS = """
UNWIND $rows AS row
MATCH (p:Patient {patient_id: row.patient_id})
MERGE (s:CTScan {scan_id: row.scan_id})
SET s.phase = row.phase, s.phase_code = row.phase_code,
    s.tumor_masks = row.tumor_masks, s.slice_thickness_mm = row.slice_thickness_mm
MERGE (p)-[:HAS_SCAN]->(s)
"""


def clean_value(v):
    """pandas missing values -> None (Neo4j does not store null properties)."""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if v is pd.NA:
        return None
    if hasattr(v, "item"):  # numpy scalar -> plain Python
        return v.item()
    return v


def records(df):
    return [{k: clean_value(v) for k, v in row.items()} for row in df.to_dict("records")]


def run_batches(session, query, rows, label):
    for i in range(0, len(rows), BATCH):
        session.run(query, rows=rows[i:i + BATCH]).consume()
    print(f"  {label}: {len(rows)} rows")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="delete all nodes and relationships first")
    parser.add_argument("--with-scans", action="store_true", help="also load the optional CTScan layer")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    uri, user, password = (os.getenv(k) for k in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD"))
    if not all([uri, user, password]):
        raise SystemExit("Missing NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD in .env (see .env.example)")

    # Integer columns with a few missing values must stay integers (not 1.0, 0.0) in Neo4j
    patients = pd.read_csv(CLEAN / "patients_clean.csv", dtype={c: "Int64" for c in PATIENT_INT_COLUMNS})
    tumors = pd.read_csv(CLEAN / "tumors_clean.csv", dtype={"diameter_mm": "Int64"})
    etiology = pd.read_csv(CLEAN / "patient_etiology.csv")

    patient_rows = []
    for row in records(patients):
        patient_rows.append({
            "patient_id": row["patient_id"],
            "bclc_stage": row["bclc_stage"],
            "child_pugh": row["child_pugh"],
            "initial_response": row["initial_response"],
            "props": {k: row[k] for k in PATIENT_PROPERTIES if row[k] is not None},
        })

    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        print(f"Connected to {uri}")
        with driver.session() as session:
            if args.reset:
                session.run("MATCH (n) DETACH DELETE n").consume()  # small graph (~1,500 nodes)
                print("  graph emptied")

            for q in CONSTRAINTS:
                session.run(q).consume()
            print("  constraints ready")

            for label, nodes in CATEGORY_NODES.items():
                session.run(
                    f"UNWIND $rows AS row MERGE (n:{label} {{name: row.name}}) SET n.description = row.description",
                    rows=nodes,
                ).consume()
            print("  category nodes ready")

            run_batches(session, LOAD_PATIENTS, patient_rows, "patients")
            run_batches(session, LOAD_TUMORS, records(tumors), "tumors")
            run_batches(session, LOAD_ETIOLOGY, records(etiology), "etiology links")

            if args.with_scans:
                scans = pd.read_csv(CLEAN / "ct_scans_clean.csv")
                run_batches(session, LOAD_SCANS, records(scans), "CT scans")

            print("\nCounts in the database:")
            for rec in session.run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label"):
                print(f"  {rec['label']}: {rec['n']}")
            for rec in session.run("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n ORDER BY type"):
                print(f"  {rec['type']}: {rec['n']}")


if __name__ == "__main__":
    main()
