// Sanity checks to run in Neo4j Browser right after loading.
// Expected numbers are from the clean CSVs.

// 1. Node counts: Patient 233, Tumor 350, BCLCStage 2, ChildPugh 2, Response 3, Etiology 4 (CTScan 854 if loaded)
MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label;

// 2. Relationship counts: HAS_STAGE 233, HAS_LIVER_FUNCTION 233, INITIAL_RESPONSE 233, HAS_TUMOR 350, HAS_ETIOLOGY 242
MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n ORDER BY type;

// 3. Every patient has a stage, a liver function class and a response (expect 0)
MATCH (p:Patient)
WHERE NOT (p)-[:HAS_STAGE]->() OR NOT (p)-[:HAS_LIVER_FUNCTION]->() OR NOT (p)-[:INITIAL_RESPONSE]->()
RETURN count(p) AS patients_missing_links;

// 4. The schema picture (screenshot this for the README)
CALL db.schema.visualization();

// 5. One patient and everything around them
MATCH (p:Patient {patient_id: 3})-[r]->(x) RETURN p, r, x;

// 6. First real result: response after the first TACE by BCLC stage
MATCH (p:Patient)-[:HAS_STAGE]->(s:BCLCStage), (p)-[:INITIAL_RESPONSE]->(r:Response)
RETURN s.name AS bclc, r.name AS response, count(p) AS patients
ORDER BY bclc, response;
