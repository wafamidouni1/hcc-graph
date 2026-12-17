from pathlib import Path
import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"  # .env in the repo root
DRY_RUN = False
# ----------------------------------------

CHECKS = {
    "Q5 cryptogenic patients and deaths": (
        "MATCH (p:Patient)-[:HAS_ETIOLOGY]->(:Etiology {name:'Cryptogenic'}) "
        "RETURN count(p) AS patients, sum(p.death) AS deaths"
    ),
    "Q7 full Child-Pugh x response counts": (
        "MATCH (p:Patient)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh), "
        "(p)-[:INITIAL_RESPONSE]->(r:Response) "
        "RETURN c.name AS child_pugh, r.name AS response, count(p) AS patients "
        "ORDER BY child_pugh, response"
    ),
    "Q8 survival by response, with deaths": (
        "MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response) "
        "RETURN r.name AS response, count(p) AS patients, sum(p.death) AS deaths, "
        "percentileCont(p.survival_months, 0.5) AS median_follow_up_months "
        "ORDER BY response"
    ),
}

if DRY_RUN:
    for name, query in CHECKS.items():
        print(f"[DRY RUN] {name}\n{query}\n")
else:
    load_dotenv(ENV_PATH)
    driver = GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]),
    )
    with driver.session(default_access_mode="READ") as session:
        for name, query in CHECKS.items():
            print(f"=== {name}")
            for r in session.run(query):
                print(dict(r))
            print()
    driver.close()