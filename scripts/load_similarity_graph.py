
from pathlib import Path
import os
import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

load_dotenv(ROOT / ".env")

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")

MODEL = "primary"
INPUT = DATA / f"knn_edges_{MODEL}.csv"

# Safety check: this script must only write to local Neo4j.
if not URI or not URI.startswith(("neo4j://localhost", "bolt://localhost",
                                  "neo4j://127.0.0.1", "bolt://127.0.0.1")):
    raise RuntimeError(
        f"STOP: Expected a local Neo4j URI, but found: {URI}"
    )

if not USERNAME or not PASSWORD:
    raise RuntimeError("Neo4j credentials are missing from .env")

if not INPUT.exists():
    raise FileNotFoundError(INPUT)


def main():
    print("=" * 60)
    print("HCC GRAPH - LOAD PATIENT SIMILARITY")
    print("=" * 60)

    df = pd.read_csv(INPUT, dtype={
        "patient_id_1": str,
        "patient_id_2": str
    })

    required = {
        "patient_id_1",
        "patient_id_2",
        "distance",
        "similarity",
        "mutual_knn",
        "model"
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing CSV columns: {missing}")

    if df.empty:
        raise ValueError("The similarity CSV is empty.")

    if (df["patient_id_1"] == df["patient_id_2"]).any():
        raise ValueError("Self-links found in similarity CSV.")

    if df.duplicated(["patient_id_1", "patient_id_2"]).any():
        raise ValueError("Duplicate patient pairs found.")

    if not (df["model"] == MODEL).all():
        raise ValueError("Unexpected model name in CSV.")

    if not df[["distance", "similarity"]].notna().all().all():
        raise ValueError("Missing distance or similarity values.")

    rows = df.to_dict(orient="records")

    driver = GraphDatabase.driver(
        URI,
        auth=(USERNAME, PASSWORD)
    )

    try:
        driver.verify_connectivity()
        print("\nConnected to:", URI)

        with driver.session(database="neo4j") as session:

            # Read existing local patient IDs before changing relationships.
            result = session.run("""
                MATCH (p:Patient)
                RETURN toString(p.patient_id) AS patient_id
            """)

            existing_ids = {
                record["patient_id"] for record in result
            }

            csv_ids = (
                set(df["patient_id_1"])
                | set(df["patient_id_2"])
            )

            missing_ids = csv_ids - existing_ids

            if missing_ids:
                raise ValueError(
                    f"{len(missing_ids)} patient IDs are missing "
                    f"from local Neo4j: {sorted(missing_ids)[:10]}"
                )

            patient_count = len(existing_ids)

            if patient_count != 233:
                raise ValueError(
                    f"Expected 233 patients, found {patient_count}."
                )

            print("Patients verified:", patient_count)
            print("Similarity edges to load:", len(rows))

            # Replace only this model's old similarity relationships.
            deleted = session.run("""
                MATCH ()-[r:SIMILAR_TO {model: $model}]->()
                DELETE r
                RETURN count(r) AS deleted
            """, model=MODEL).single()["deleted"]

            print(f"Previous {MODEL} relationships deleted:", deleted)

            # Create one stored relationship per undirected pair.
            result = session.run("""
                UNWIND $rows AS row
                MATCH (a:Patient)
                WHERE toString(a.patient_id) = row.patient_id_1
                MATCH (b:Patient)
                WHERE toString(b.patient_id) = row.patient_id_2

                CREATE (a)-[r:SIMILAR_TO {
                    model: row.model,
                    distance: toFloat(row.distance),
                    similarity: toFloat(row.similarity),
                    mutual_knn: toBoolean(row.mutual_knn),
                    k: 5
                }]->(b)

                RETURN count(r) AS created
            """, rows=rows, model=MODEL)

            created = result.single()["created"]

            if created != len(rows):
                raise RuntimeError(
                    f"Expected {len(rows)} relationships, "
                    f"but created {created}."
                )

            print("Relationships created:", created)

            # Verify the stored graph.
            verification = session.run("""
                MATCH ()-[r:SIMILAR_TO {model: $model}]->()
                RETURN
                    count(r) AS total,
                    avg(r.similarity) AS mean_similarity,
                    sum(CASE WHEN r.mutual_knn THEN 1 ELSE 0 END)
                        AS mutual_edges
            """, model=MODEL).single()

            print("\nVERIFICATION")
            print("Total relationships:", verification["total"])
            print(
                "Mean similarity:",
                round(verification["mean_similarity"], 4)
            )
            print("Mutual edges:", verification["mutual_edges"])

            if verification["total"] != len(rows):
                raise RuntimeError("Relationship count verification failed.")

        print(f"\n{MODEL.upper()} SIMILARITY GRAPH LOADED SUCCESSFULLY.")

    finally:
        driver.close()


if __name__ == "__main__":
    main()
