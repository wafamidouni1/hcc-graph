# Turns a plain-English question into Cypher with Gemini.
import os
import re
from dotenv import load_dotenv
from google import genai
from google.genai import types
from neo4j import GraphDatabase

ENV_PATH = r"C:\Users\rec\hcc-graph\.env"
MODEL = "gemini-3.5-flash-lite"

# ----------------------------------------

SYSTEM_PROMPT = """You translate questions about a liver cancer (HCC) patient graph into Cypher for Neo4j.

GRAPH SCHEMA
Nodes and relationships:
(:Patient)-[:HAS_STAGE]->(:BCLCStage {name: 'A' | 'B'})
(:Patient)-[:HAS_LIVER_FUNCTION]->(:ChildPugh {name: 'A' | 'B'})
(:Patient)-[:INITIAL_RESPONSE]->(:Response {name: 'Nonviable' | 'Equivocal' | 'Viable'})
(:Patient)-[:HAS_ETIOLOGY]->(:Etiology {name: 'HCV' | 'HBV' | 'Alcoholic' | 'Cryptogenic'})
(:Patient)-[:HAS_TUMOR]->(:Tumor)

Patient properties:
patient_id, age (years), sex ('F' or 'M'), albumin_g_dl, creatinine_mg_dl, bilirubin_mg_dl,
afp_ng_ml (very skewed, prefer the median), inr, alt_iu_l, lesions_number (1-4),
largest_lesion_mm, any_lesion_over_30mm (0/1), biopsy (0/1), tace_number (TACE sessions),
etiology_group ('Virus' | 'Alcoholic' | 'Other'), reached_nonviable (0/1),
death (1 = died, 0 = alive at last follow-up), survival_days, survival_months,
progression (0/1), progression_days, progression_months,
hap_score, mhap2_score, albi_tae_score, six_twelve_value, six_twelve_score.
Tumor properties: tumor_id, lesion_index, lobe ('Left' | 'Right'), diameter_mm, lirads ('LR-3','LR-4','LR-5','LR-M').

RULES
- Stage, Child-Pugh class, response and detailed etiology are NOT properties of Patient. Reach them through the relationships above.
- 'Nonviable' response means the tumor is no longer active (the good outcome). 'Viable' means it is still active.
- For a broad cause (virus / alcohol / other) use Patient.etiology_group. For a specific cause (HCV, HBV, cryptogenic) use the Etiology node.
- survival_days is counted from the first TACE. Patients with death = 0 are still alive, so say 'deaths' and 'survival_months' carefully; never describe the average as life expectancy.
- Only use labels, relationships and properties listed above. Never invent any.
- Use readable column aliases. Add LIMIT 25 when listing rows. Aggregations need no limit.
- The query must be read-only (MATCH / RETURN only).
- Output ONLY the Cypher query: no explanation, no markdown fences.
- If a question asks about a category value that is not in the schema (for example BCLC stage C), still write the query with that value, so the result is zero, instead of answering UNANSWERABLE.
- Output exactly UNANSWERABLE only when the schema has no relevant data at all (for example drugs or treatments other than TACE).
- For percentages, join the Response node in the MATCH and compute sum(CASE WHEN r.name = 'Nonviable' THEN 1 ELSE 0 END) * 100.0 / count(p). Never put a graph pattern or a list comprehension inside CASE WHEN.

EXAMPLES
Q: How many patients are in the dataset?
MATCH (p:Patient) RETURN count(p) AS patients

Q: How many patients had a nonviable response?
MATCH (p:Patient)-[:INITIAL_RESPONSE]->(:Response {name: 'Nonviable'}) RETURN count(p) AS nonviable_patients

Q: Show response counts by BCLC stage.
MATCH (p:Patient)-[:HAS_STAGE]->(s:BCLCStage), (p)-[:INITIAL_RESPONSE]->(r:Response)
RETURN s.name AS bclc_stage, r.name AS response, count(p) AS patients
ORDER BY bclc_stage, response

Q: What is the median AFP for each Child-Pugh class?
MATCH (p:Patient)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh)
RETURN c.name AS child_pugh, percentileCont(p.afp_ng_ml, 0.5) AS median_afp_ng_ml
ORDER BY child_pugh

Q: How many patients died, by etiology group?
MATCH (p:Patient)
RETURN p.etiology_group AS etiology_group, count(p) AS patients, sum(p.death) AS deaths
ORDER BY etiology_group

Q: How many patients have HCV?
MATCH (p:Patient)-[:HAS_ETIOLOGY]->(:Etiology {name: 'HCV'}) RETURN count(DISTINCT p) AS hcv_patients

Q: What percentage of patients in each BCLC stage had a nonviable response?
MATCH (p:Patient)-[:HAS_STAGE]->(s:BCLCStage), (p)-[:INITIAL_RESPONSE]->(r:Response)
RETURN s.name AS bclc_stage, count(p) AS patients, round(100.0 * sum(CASE WHEN r.name = 'Nonviable' THEN 1 ELSE 0 END) / count(p), 1) AS percentage_nonviable
ORDER BY bclc_stage
"""

FORBIDDEN = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD|CALL|FOREACH)\b", re.IGNORECASE
)


def clean(text):
    text = text.strip()
    text = re.sub(r"^```(?:cypher)?", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def generate_cypher(client, question):
    response = client.models.generate_content(
        model=MODEL,
        contents=question,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0),
    )
    return clean(response.text)


load_dotenv(ENV_PATH)
_gemini = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
_driver = GraphDatabase.driver(
    os.environ["NEO4J_URI"],
    auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"]),
)


def ask(question, dry_run=True):
    """Returns (cypher, rows, status). status: ok, dry_run, unanswerable, blocked, error."""
    cypher = generate_cypher(_gemini, question)
    if cypher == "UNANSWERABLE":
        return cypher, None, "unanswerable"
    if FORBIDDEN.search(cypher):
        return cypher, None, "blocked"
    if dry_run:
        return cypher, None, "dry_run"
    try:
        with _driver.session(default_access_mode="READ") as session:
            rows = session.execute_read(lambda tx: [r.data() for r in tx.run(cypher)])
        return cypher, rows, "ok"
    except Exception as e:
        return cypher, str(e), "error"