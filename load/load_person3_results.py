"""
Load Person 3's graph-algorithm results into the shared Neo4j (AuraDB).

Input (handover_person1/):
    community_comparison.csv     patient_id, louvain_primary, louvain_sensitivity
    knn_edges_primary.csv        patient_id_1, patient_id_2, distance, similarity, mutual_knn, model
    knn_edges_sensitivity.csv    same columns, model = sensitivity

What it writes:
    Patient.community_primary / Patient.community_sensitivity
        Louvain IDs relabelled 1..N, largest community = 1 (raw GDS IDs are arbitrary numbers)
    Patient.louvain_primary / Patient.louvain_sensitivity   the original Louvain IDs (names used in Person 3's report)
    (:Patient)-[:SIMILAR_TO {model, distance, similarity, mutual_knn, k}]->(:Patient)

Also writes handover_person1/community_labels.csv (raw Louvain ID -> 1..10 label, with sizes).

Usage (from the repo root, with .env pointing to AuraDB):
    python load/load_person3_results.py
    python load/load_person3_results.py --replace     # delete existing SIMILAR_TO links first
"""

import argparse
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
HANDOVER = ROOT / "handover_person1"
BATCH = 500


def relabel(series: pd.Series) -> pd.Series:
    """Arbitrary community IDs -> 1..N ordered by size (1 = largest)."""
    sizes = series.value_counts()
    order = sorted(sizes.index, key=lambda raw: (-sizes[raw], raw))  # ties: smaller raw ID first
    mapping = {raw: i + 1 for i, raw in enumerate(order)}
    return series.map(mapping)


def to_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--replace", action="store_true", help="delete existing SIMILAR_TO relationships first")
    args = parser.parse_args()

    comm = pd.read_csv(HANDOVER / "community_comparison.csv")
    edges = pd.concat(
        [pd.read_csv(HANDOVER / "knn_edges_primary.csv"), pd.read_csv(HANDOVER / "knn_edges_sensitivity.csv")],
        ignore_index=True,
    )

    # Checks before touching the database
    assert comm["patient_id"].is_unique, "duplicate patient_id in community_comparison.csv"
    comm["community_primary"] = relabel(comm["louvain_primary"])
    comm["community_sensitivity"] = relabel(comm["louvain_sensitivity"])
    edges["mutual_knn"] = to_bool(edges["mutual_knn"])

    # Lookup table raw Louvain ID -> 1..10 label, so the report (raw IDs) and the app (labels) can be matched
    labels = pd.concat(
        [
            comm[["louvain_primary", "community_primary"]].drop_duplicates()
            .rename(columns={"louvain_primary": "louvain_id", "community_primary": "community"}).assign(model="primary"),
            comm[["louvain_sensitivity", "community_sensitivity"]].drop_duplicates()
            .rename(columns={"louvain_sensitivity": "louvain_id", "community_sensitivity": "community"}).assign(model="sensitivity"),
        ]
    )
    labels["patients"] = labels.apply(
        lambda r: int((comm[f"louvain_{r.model}"] == r.louvain_id).sum()), axis=1
    )
    labels = labels.sort_values(["model", "community"])[["model", "community", "louvain_id", "patients"]]
    labels.to_csv(HANDOVER / "community_labels.csv", index=False)
    unknown = set(edges["patient_id_1"]) | set(edges["patient_id_2"])
    unknown -= set(comm["patient_id"])
    assert not unknown, f"edges point to patients not in community file: {sorted(unknown)[:10]}"

    print(f"Patients with communities: {len(comm)}")
    for col in ["community_primary", "community_sensitivity"]:
        sizes = comm[col].value_counts().sort_index().to_dict()
        print(f"  {col}: {len(sizes)} communities, sizes {sizes}")
    print(f"Edges: {edges['model'].value_counts().to_dict()}  (expected: primary 860, sensitivity 863)")

    load_dotenv(ROOT / ".env")
    uri, user, password = (os.getenv(k) for k in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD"))
    if not all([uri, user, password]):
        raise SystemExit("Missing NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD in .env")

    comm_rows = [
        {
            "patient_id": int(r.patient_id),
            "community_primary": int(r.community_primary),
            "community_sensitivity": int(r.community_sensitivity),
            "raw_primary": int(r.louvain_primary),
            "raw_sensitivity": int(r.louvain_sensitivity),
        }
        for r in comm.itertuples()
    ]
    edge_rows = [
        {
            "a": int(r.patient_id_1),
            "b": int(r.patient_id_2),
            "model": str(r.model),
            "distance": float(r.distance),
            "similarity": float(r.similarity),
            "mutual_knn": bool(r.mutual_knn),
        }
        for r in edges.itertuples()
    ]

    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        print(f"Connected to {uri}")
        with driver.session() as session:
            if args.replace:
                session.run("MATCH ()-[r:SIMILAR_TO]->() DELETE r").consume()
                print("  old SIMILAR_TO links deleted")

            for i in range(0, len(comm_rows), BATCH):
                session.run(
                    """
                    UNWIND $rows AS row
                    MATCH (p:Patient {patient_id: row.patient_id})
                    SET p.community_primary = row.community_primary,
                        p.community_sensitivity = row.community_sensitivity,
                        p.louvain_primary = row.raw_primary,
                        p.louvain_sensitivity = row.raw_sensitivity
                    """,
                    rows=comm_rows[i:i + BATCH],
                ).consume()
            print(f"  communities set on {len(comm_rows)} patients")

            for i in range(0, len(edge_rows), BATCH):
                session.run(
                    """
                    UNWIND $rows AS row
                    MATCH (a:Patient {patient_id: row.a})
                    MATCH (b:Patient {patient_id: row.b})
                    MERGE (a)-[r:SIMILAR_TO {model: row.model}]->(b)
                    SET r.distance = row.distance, r.similarity = row.similarity, r.mutual_knn = row.mutual_knn, r.k = 5
                    """,
                    rows=edge_rows[i:i + BATCH],
                ).consume()
            print(f"  SIMILAR_TO links: {len(edge_rows)}")

            print("\nCheck:")
            for rec in session.run(
                "MATCH ()-[r:SIMILAR_TO]->() RETURN r.model AS model, count(r) AS n ORDER BY model"
            ):
                print(f"  SIMILAR_TO {rec['model']}: {rec['n']}")
            rec = session.run(
                "MATCH (p:Patient) WHERE p.community_primary IS NULL RETURN count(p) AS n"
            ).single()
            print(f"  patients without a community: {rec['n']}")


if __name__ == "__main__":
    main()
