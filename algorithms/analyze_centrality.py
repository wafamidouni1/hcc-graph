
from pathlib import Path
import os

import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase


# --------------------------------------------------
# PATHS AND CONNECTION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "results" / "tables"
OUTPUT_FILE = OUTPUT_DIR / "patient_centrality.csv"

load_dotenv(ROOT / ".env")

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")

MODELS = ["primary", "sensitivity"]

if not URI or not URI.startswith((
    "neo4j://localhost",
    "bolt://localhost",
    "neo4j://127.0.0.1",
    "bolt://127.0.0.1",
)):
    raise RuntimeError("STOP: This script requires local Neo4j.")

if not USERNAME or not PASSWORD:
    raise RuntimeError("Neo4j credentials missing from .env")


# --------------------------------------------------
# MAIN ANALYSIS
# --------------------------------------------------

def main():

    print("=" * 65)
    print("HCC GRAPH - PATIENT CENTRALITY ANALYSIS")
    print("=" * 65)

    driver = GraphDatabase.driver(
        URI,
        auth=(USERNAME, PASSWORD)
    )

    all_results = []

    try:
        driver.verify_connectivity()

        with driver.session(database="neo4j") as session:

            # Verify patient population.
            patient_result = session.run("""
                MATCH (p:Patient)
                RETURN
                    toString(p.patient_id) AS patient_id
                ORDER BY patient_id
            """)

            patients = [r["patient_id"] for r in patient_result]

            if len(patients) != 233 or len(set(patients)) != 233:
                raise RuntimeError(
                    f"Expected 233 unique patients; found {len(patients)}."
                )

            print(f"\nVerified patients: {len(patients)}")

            # Verify both similarity networks before analysis.
            for model in MODELS:
                count = session.run("""
                    MATCH ()-[r:SIMILAR_TO {model: $model}]->()
                    RETURN count(r) AS total
                """, model=model).single()["total"]

                expected = 860 if model == "primary" else 863

                if count != expected:
                    raise RuntimeError(
                        f"{model}: expected {expected} edges, found {count}."
                    )

                print(f"{model.capitalize()} relationships: {count}")

            # Analyse each model separately.
            for model in MODELS:

                print(f"\n{'-' * 65}")
                print(f"ANALYSING {model.upper()} NETWORK")
                print("-" * 65)

                graph_name = f"hcc_centrality_{model}"
                temp_relationship = f"SIMILAR_TO_{model.upper()}_CENTRALITY"

                # Clean up any previous temporary graph.
                exists = session.run("""
                    RETURN gds.graph.exists($name) AS exists
                """, name=graph_name).single()["exists"]

                if exists:
                    session.run("""
                        CALL gds.graph.drop($name)
                    """, name=graph_name)

                # Create temporary relationships with only the
                # similarity weight, keeping the two models separate.
                session.run(f"""
                    MATCH (a:Patient)-[r:SIMILAR_TO {{model: $model}}]->(b:Patient)
                    CREATE (a)-[:{temp_relationship} {{
                        similarity: r.similarity
                    }}]->(b)
                """, model=model)

                try:
                    # Project the graph as undirected.
                    session.run(f"""
                        CALL gds.graph.project(
                            $graph_name,
                            'Patient',
                            {{
                                {temp_relationship}: {{
                                    orientation: 'UNDIRECTED',
                                    properties: 'similarity'
                                }}
                            }}
                        )
                        YIELD graphName, nodeCount, relationshipCount
                        RETURN graphName, nodeCount, relationshipCount
                    """, graph_name=graph_name).consume()

                    graph_info = session.run("""
                        CALL gds.graph.list($name)
                        YIELD graphName, nodeCount, relationshipCount
                        RETURN graphName, nodeCount, relationshipCount
                    """, name=graph_name).single()

                    if graph_info["nodeCount"] != 233:
                        raise RuntimeError("Incorrect projected node count.")

                    print("Projected nodes:", graph_info["nodeCount"])
                    print("Projected relationships:",
                          graph_info["relationshipCount"])

                    # Degree centrality.
                    degree_result = session.run("""
                        CALL gds.degree.stream($graph_name)
                        YIELD nodeId, score
                        RETURN
                            toString(gds.util.asNode(nodeId).patient_id)
                                AS patient_id,
                            score AS degree
                        ORDER BY patient_id
                    """, graph_name=graph_name)

                    degree_df = pd.DataFrame(
                        [dict(r) for r in degree_result]
                    )

                    # Weighted PageRank.
                    pagerank_result = session.run("""
                        CALL gds.pageRank.stream($graph_name, {
                            relationshipWeightProperty: 'similarity',
                            maxIterations: 20,
                            dampingFactor: 0.85,
                            tolerance: 0.0000001
                        })
                        YIELD nodeId, score
                        RETURN
                            toString(gds.util.asNode(nodeId).patient_id)
                                AS patient_id,
                            score AS pagerank
                        ORDER BY patient_id
                    """, graph_name=graph_name)

                    pagerank_df = pd.DataFrame(
                        [dict(r) for r in pagerank_result]
                    )

                    if len(degree_df) != 233 or len(pagerank_df) != 233:
                        raise RuntimeError(
                            "Centrality results do not contain all 233 patients."
                        )

                    model_df = degree_df.merge(
                        pagerank_df,
                        on="patient_id",
                        validate="one_to_one"
                    )

                    model_df["model"] = model

                    model_df["degree_rank"] = (
                        model_df["degree"]
                        .rank(method="min", ascending=False)
                        .astype(int)
                    )

                    model_df["pagerank_rank"] = (
                        model_df["pagerank"]
                        .rank(method="min", ascending=False)
                        .astype(int)
                    )

                    all_results.append(model_df)

                    print("\nTOP 10 BY DEGREE")
                    print(
                        model_df.nlargest(10, "degree")[
                            ["patient_id", "degree", "degree_rank"]
                        ].to_string(index=False)
                    )

                    print("\nTOP 10 BY PAGERANK")
                    print(
                        model_df.nlargest(10, "pagerank")[
                            ["patient_id", "pagerank", "pagerank_rank"]
                        ].to_string(index=False)
                    )

                finally:
                    # Drop in-memory graph projection.
                    exists = session.run("""
                        RETURN gds.graph.exists($name) AS exists
                    """, name=graph_name).single()["exists"]

                    if exists:
                        session.run("""
                            CALL gds.graph.drop($name)
                        """, name=graph_name)

                    # Delete only temporary relationships.
                    session.run(f"""
                        MATCH ()-[r:{temp_relationship}]->()
                        DELETE r
                    """).consume()

        # Export results.
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        final_df = pd.concat(all_results, ignore_index=True)

        final_df = final_df[
            [
                "patient_id",
                "model",
                "degree",
                "degree_rank",
                "pagerank",
                "pagerank_rank",
            ]
        ]

        final_df.to_csv(OUTPUT_FILE, index=False)

        print("\n" + "=" * 65)
        print("CENTRALITY ANALYSIS COMPLETED")
        print("=" * 65)
        print("Patients per model:", len(patients))
        print("Models analysed:", len(MODELS))
        print("Total output rows:", len(final_df))
        print("Saved:", OUTPUT_FILE.relative_to(ROOT))

    finally:
        driver.close()


if __name__ == "__main__":
    main()
