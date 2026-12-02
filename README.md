# HCC-Graph: Exploring TACE outcomes in liver cancer patients with Neo4j and AI

M2 Health AI team project. We model the WAW-TACE dataset (233 HCC patients treated with TACE) as a Neo4j knowledge graph, analyse response and survival with Cypher and graph algorithms, and add a plain-English assistant (text-to-Cypher).

## Repo layout

```
data/raw/        original WAW-TACE files (clinical Excel, CT metadata, Table S1 definitions)
data/clean/      graph-ready CSVs (made by scripts/clean_data.py)
data/data_dictionary.md   what every column means, units, codes, cleaning decisions  <- read this first
scripts/         clean_data.py
load/            load_graph.py (CSV -> Neo4j)
queries/         Cypher queries (check_graph.cypher + clinical analysis)
algorithms/      GDS notebooks / scripts (similarity, Louvain, survival curves)
app/             Streamlit text-to-Cypher assistant
```

## Graph schema v1

| Node | Key | Count |
|---|---|---|
| Patient | patient_id | 233 |
| Tumor | tumor_id (`<patient_id>_L<n>`) | 350 |
| BCLCStage | name: A, B | 2 |
| ChildPugh | name: A, B | 2 |
| Response | name: Nonviable, Equivocal, Viable | 3 |
| Etiology | name: HCV, HBV, Alcoholic, Cryptogenic | 4 |
| CTScan (optional) | scan_id | 854 |

```
(:Patient)-[:HAS_TUMOR]->(:Tumor)
(:Patient)-[:HAS_STAGE]->(:BCLCStage)
(:Patient)-[:HAS_LIVER_FUNCTION]->(:ChildPugh)
(:Patient)-[:HAS_ETIOLOGY]->(:Etiology)
(:Patient)-[:INITIAL_RESPONSE]->(:Response)
(:Patient)-[:HAS_SCAN]->(:CTScan)              optional
(:Patient)-[:SIMILAR_TO {score}]->(:Patient)   added later by the graph algorithms
```
![Graph schema]:(visualisation.png)
Naming: labels in PascalCase, relationships in UPPER_SNAKE_CASE, properties in snake_case with the unit in the name (`diameter_mm`, `survival_days`). Patient properties are listed in `data/data_dictionary.md`.

## Setup (everyone)

```bash
git clone <repo-url>
cd hcc-graph
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then put the Neo4j URI and password in .env (sent privately, never committed)
```

## Rebuild everything

```bash
python scripts/clean_data.py          # raw files -> data/clean/*.csv
python load/load_graph.py --reset     # CSVs -> Neo4j (add --with-scans for the CT layer)
```

Then open Neo4j Browser and run `queries/check_graph.cypher` to check the counts.

## Who uses what

- **Shared AuraDB (cloud):** the team graph. Person 1 is the only one who writes to it; the others read (queries, app).
- **Local Neo4j Desktop + GDS plugin:** graph algorithms (GDS is not available on AuraDB Free). Run `load_graph.py` with a `.env` pointing to the local database (`neo4j://localhost:7687`) to get the same graph locally. Results (clusters, similarity links) are exported as CSV and loaded into AuraDB by Person 1.
- **AuraDB Free pauses when unused:** if you cannot connect, resume it from console.neo4j.io.

## Rules

1. Schema changes go through Person 1 and are announced to the team.
2. `.env` (passwords) is never committed.
3. All code lives in this repo.
