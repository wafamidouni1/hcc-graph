
/*
HCC-Graph — Clinical Analysis
Role 2: Clinical Analysis
Dataset: WAW-TACE
Cohort: 233 HCC patients

Objective:
Explore associations between clinical characteristics,
initial TACE response and survival outcomes.

All queries are read-only.
*/


// ============================================
// QUERY 01: Overall TACE response distribution
// ============================================

MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response)
RETURN r.name AS response,
       count(DISTINCT p) AS patient_count
ORDER BY patient_count DESC;


// ============================================
// QUERY 02: Patient demographics
// ============================================

MATCH (p:Patient)
RETURN count(p) AS total_patients,
       round(avg(p.age), 2) AS mean_age,
       percentileCont(p.age, 0.5) AS median_age,
       min(p.age) AS youngest,
       max(p.age) AS oldest,
       round(stDev(p.age), 2) AS age_std;


// ============================================
// QUERY 03: Sex distribution
// ============================================

MATCH (p:Patient)
WITH count(p) AS total
MATCH (p:Patient)
WITH total, p.sex AS sex, count(p) AS patients
RETURN sex,
       patients,
       round(100.0 * patients / total, 2) AS percentage
ORDER BY patients DESC;


// ============================================
// QUERY 04: Initial response by BCLC stage
// ============================================

MATCH (p:Patient)-[:HAS_STAGE]->(s:BCLCStage)
MATCH (p)-[:INITIAL_RESPONSE]->(r:Response)

WITH s.name AS stage,
     count(DISTINCT p) AS total_patients,
     count(DISTINCT CASE
         WHEN r.name = 'Nonviable' THEN p
     END) AS nonviable,
     count(DISTINCT CASE
         WHEN r.name = 'Viable' THEN p
     END) AS viable,
     count(DISTINCT CASE
         WHEN r.name = 'Equivocal' THEN p
     END) AS equivocal

RETURN stage,
       total_patients,
       nonviable,
       viable,
       equivocal,
       round(100.0 * nonviable / total_patients, 2)
           AS nonviable_rate_pct
ORDER BY stage;


// ============================================
// QUERY 05: Initial response by Child-Pugh
// ============================================

MATCH (p:Patient)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh)
MATCH (p)-[:INITIAL_RESPONSE]->(r:Response)

WITH c.name AS child_pugh,
     count(DISTINCT p) AS total_patients,
     count(DISTINCT CASE
         WHEN r.name = 'Nonviable' THEN p
     END) AS nonviable,
     count(DISTINCT CASE
         WHEN r.name = 'Viable' THEN p
     END) AS viable,
     count(DISTINCT CASE
         WHEN r.name = 'Equivocal' THEN p
     END) AS equivocal

RETURN child_pugh,
       total_patients,
       nonviable,
       viable,
       equivocal,
       round(100.0 * nonviable / total_patients, 2)
           AS nonviable_rate_pct
ORDER BY child_pugh;


// ============================================
// QUERY 06: Initial response by etiology
// ============================================

// Note: Nine patients have two etiologies.
// Groups overlap and are not independent.

MATCH (p:Patient)-[:HAS_ETIOLOGY]->(e:Etiology)
MATCH (p)-[:INITIAL_RESPONSE]->(r:Response)

WITH e.name AS etiology,
     count(DISTINCT p) AS total_patients,
     count(DISTINCT CASE
         WHEN r.name = 'Nonviable' THEN p
     END) AS nonviable,
     count(DISTINCT CASE
         WHEN r.name = 'Viable' THEN p
     END) AS viable,
     count(DISTINCT CASE
         WHEN r.name = 'Equivocal' THEN p
     END) AS equivocal

RETURN etiology,
       total_patients,
       nonviable,
       viable,
       equivocal,
       round(100.0 * nonviable / total_patients, 2)
           AS nonviable_rate_pct
ORDER BY nonviable_rate_pct DESC;


// ============================================
// QUERY 07: Initial response by tumor number
// ============================================

// Use the reported total lesion count rather
// than the number of connected Tumor nodes.

MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response)

WITH p, r,
     CASE
         WHEN p.lesions_number = 1 THEN '1 lesion'
         WHEN p.lesions_number IN [2, 3]
             THEN '2-3 lesions'
         WHEN p.lesions_number >= 4
             THEN '4+ lesions'
         ELSE 'Unknown'
     END AS tumor_group

WITH tumor_group,
     count(DISTINCT p) AS total_patients,
     count(DISTINCT CASE
         WHEN r.name = 'Nonviable' THEN p
     END) AS nonviable,
     count(DISTINCT CASE
         WHEN r.name = 'Viable' THEN p
     END) AS viable,
     count(DISTINCT CASE
         WHEN r.name = 'Equivocal' THEN p
     END) AS equivocal

RETURN tumor_group,
       total_patients,
       nonviable,
       viable,
       equivocal,
       round(100.0 * nonviable / total_patients, 2)
           AS nonviable_rate_pct
ORDER BY tumor_group;

// ============================================
// QUERY 08: Initial response by tumor size
// ============================================

// Largest diameter among described lesions.
// Exploratory thresholds: 30 mm and 50 mm.

MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response)

WITH p, r,
     CASE
         WHEN p.largest_lesion_mm > 0
          AND p.largest_lesion_mm <= 30
             THEN 'Small'
         WHEN p.largest_lesion_mm > 30
          AND p.largest_lesion_mm <= 50
             THEN 'Medium'
         WHEN p.largest_lesion_mm > 50
             THEN 'Large'
         ELSE 'Unknown'
     END AS size_group

WITH size_group,
     count(DISTINCT p) AS total_patients,
     count(DISTINCT CASE
         WHEN r.name = 'Nonviable' THEN p
     END) AS nonviable,
     count(DISTINCT CASE
         WHEN r.name = 'Viable' THEN p
     END) AS viable,
     count(DISTINCT CASE
         WHEN r.name = 'Equivocal' THEN p
     END) AS equivocal

RETURN size_group,
       total_patients,
       nonviable,
       viable,
       equivocal,
       round(100.0 * nonviable / total_patients, 2)
           AS nonviable_rate_pct
ORDER BY nonviable_rate_pct DESC;


// ============================================
// QUERY 09: Initial response by AFP level
// ============================================

// AFP measured in ng/mL.
// Exploratory thresholds: 20 and 400 ng/mL.

MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response)

WITH p, r,
     CASE
         WHEN p.afp_ng_ml >= 0
          AND p.afp_ng_ml < 20
             THEN 'Low AFP'
         WHEN p.afp_ng_ml >= 20
          AND p.afp_ng_ml < 400
             THEN 'Intermediate AFP'
         WHEN p.afp_ng_ml >= 400
             THEN 'High AFP'
         ELSE 'Unknown'
     END AS afp_group

WITH afp_group,
     count(DISTINCT p) AS total_patients,
     count(DISTINCT CASE
         WHEN r.name = 'Nonviable' THEN p
     END) AS nonviable,
     count(DISTINCT CASE
         WHEN r.name = 'Viable' THEN p
     END) AS viable,
     count(DISTINCT CASE
         WHEN r.name = 'Equivocal' THEN p
     END) AS equivocal

RETURN afp_group,
       total_patients,
       nonviable,
       viable,
       equivocal,
       round(100.0 * nonviable / total_patients, 2)
           AS nonviable_rate_pct
ORDER BY nonviable_rate_pct DESC;

// ============================================
// QUERY 10: Overall survival data
// ============================================

// death: 1 = died, 0 = censored.

MATCH (p:Patient)

RETURN p.patient_id AS patient_id,
       p.survival_days AS survival_days,
       p.survival_months AS survival_months,
       p.death AS death

ORDER BY patient_id;


// ============================================
// QUERY 11: Survival by BCLC stage
// ============================================

MATCH (p:Patient)-[:HAS_STAGE]->(s:BCLCStage)

RETURN p.patient_id AS patient_id,
       s.name AS bclc_stage,
       p.survival_months AS survival_months,
       p.death AS death

ORDER BY bclc_stage, patient_id;


// ============================================
// QUERY 12: Survival by Child-Pugh class
// ============================================

MATCH (p:Patient)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh)

RETURN p.patient_id AS patient_id,
       c.name AS child_pugh,
       p.survival_months AS survival_months,
       p.death AS death

ORDER BY child_pugh, patient_id;

// ============================================
// QUERY 13: Survival by tumor burden
// ============================================

MATCH (p:Patient)

RETURN p.patient_id AS patient_id,
       p.lesions_number AS tumor_count,
       p.largest_lesion_mm AS tumor_size_mm,
       p.six_twelve_value AS six_twelve_value,
       p.six_twelve_score AS six_twelve_score,
       p.survival_months AS survival_months,
       p.death AS death

ORDER BY patient_id;


// ============================================
// QUERY 14: Progression analysis
// ============================================

// Progression and death are distinct events.
// Validate endpoint definition before PFS analysis.
// Imputed durations must be accounted for.

MATCH (p:Patient)

RETURN p.patient_id AS patient_id,
       p.progression AS progression,
       p.progression_days AS progression_days,
       p.progression_months AS progression_months,
       p.progression_days_imputed AS imputed,
       p.survival_days AS survival_days,
       p.death AS death

ORDER BY patient_id;


// ============================================
// QUERY 15: Survival by initial TACE response
// ============================================

// Exploratory comparison.
// Initial response is measured after treatment,
// so timing-related bias must be considered.

MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response)

RETURN p.patient_id AS patient_id,
       r.name AS initial_response,
       p.survival_months AS survival_months,
       p.death AS death

ORDER BY initial_response, patient_id;


// ============================================
// END OF CLINICAL QUERIES
// ============================================
