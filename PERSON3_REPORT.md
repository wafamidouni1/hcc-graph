# Person 3 Technical Report: Patient Similarity and Graph Community Detection

## 1. Overview

**Project:** HCC-Graph
**Role:** Person 3 – Graph Algorithms
**Dataset:** WAW-TACE – A Hepatocellular Carcinoma Multiphase CT Dataset with Segmentations, Radiomics Features, and Clinical Data.

### Objectives

The objectives of this contribution were to:

1. Construct patient similarity networks using k-Nearest Neighbors (kNN).
2. Represent similar patients using weighted `SIMILAR_TO` relationships.
3. Identify patient communities using Louvain community detection.
4. Evaluate differences in clinical outcomes across identified communities.
5. Compare primary and sensitivity models to assess the stability of community assignments.
6. Export similarity relationships and community assignments for integration into the shared Neo4j database.

All algorithm development and graph-writing operations described here were performed on the local Neo4j database. The shared AuraDB remains under Person 1's control.

---

## 2. Data Preparation and Feature Selection

A patient-level feature matrix was prepared for 233 patients.

Only baseline or pre-treatment characteristics were considered for patient similarity modelling.

### 2.1 Primary model

The primary model contained 14 features:

**Numerical features (9):**
- Age
- AFP
- Albumin
- Bilirubin
- Creatinine
- INR
- ALT
- Number of lesions
- Largest lesion diameter

**Binary features (5):**
- Sex (male indicator)
- Alcohol-related aetiology
- Cryptogenic aetiology
- Hepatitis B
- Hepatitis C

### 2.2 Sensitivity model

The sensitivity model included the same 14 primary features, with two additional categorical indicators:

- BCLC stage B
- Child-Pugh class B

This allowed assessment of whether including these clinical classifications changed the similarity structure and detected communities.

### 2.3 Excluded variables

Outcome variables were excluded from similarity construction to prevent information leakage.

These included:
- Initial TACE response
- Death status
- Progression status
- Survival time
- Progression time
- Reached nonviable status

The total number of TACE sessions (`tace_number`) was also excluded because it represents treatment history rather than a baseline characteristic.

Derived prognostic scores were not included in the initial feature models.

### 2.4 Preprocessing

The numerical variables were transformed and standardized.

- Log1p transformation was applied to selected right-skewed variables: AFP, ALT, bilirubin, creatinine and largest lesion diameter.
- StandardScaler was applied to numerical features.
- Categorical aetiology variables were represented using binary indicators.
- Feature matrices were checked for missing values, duplicate patient IDs, non-finite values and constant features.

Final feature matrix dimensions:

| Model | Patients | Features |
|---|---:|---:|
| Primary | 233 | 14 |
| Sensitivity | 233 | 16 |

---

## 3. Patient Similarity Using k-Nearest Neighbors

Patient similarity was calculated using the Euclidean distance between standardized feature vectors.

For each patient, the five nearest other patients were identified.

**Parameters:**
- Algorithm: k-Nearest Neighbors
- k = 5
- Distance metric: Euclidean distance
- Similarity transformation: \(S = \frac{1}{1+d}\)

Where:
- \(d\) represents the Euclidean distance between two patients.
- \(S\) represents the transformed similarity score.

The similarity score ranges between 0 and 1, with higher values indicating greater similarity. It is a relative similarity measure, not a probability.

### 3.1 Primary model results

| Metric | Result |
|---|---:|
| Patients | 233 |
| Features | 14 |
| k | 5 |
| Directed neighbour links | 1,165 |
| Unique undirected edges | 860 |
| Mutual kNN edges | 305 |
| Mean similarity | 0.3021 |
| Minimum similarity | 0.1532 |
| Maximum similarity | 0.5855 |

### 3.2 Sensitivity model results

| Metric | Result |
|---|---:|
| Patients | 233 |
| Features | 16 |
| k | 5 |
| Directed neighbour links | 1,165 |
| Unique undirected edges | 863 |
| Mutual kNN edges | 302 |
| Mean similarity | 0.2977 |
| Minimum similarity | 0.1526 |
| Maximum similarity | 0.5855 |

The directed neighbour lists were converted into unique undirected edges. The `mutual_knn` property indicates whether both patients selected each other among their five nearest neighbours.

---

## 4. Neo4j Similarity Graph Construction

The similarity networks were loaded into the local Neo4j database.

The graph contains:
- `Patient` nodes.
- `SIMILAR_TO` relationships connecting similar patients.

Each relationship contains:

| Property | Description |
|---|---|
| `model` | Primary or sensitivity |
| `distance` | Euclidean distance |
| `similarity` | Transformed similarity score |
| `mutual_knn` | Whether the connection is mutual |
| `k` | Number of neighbours used |

The primary and sensitivity relationships were stored separately using the `model` property.

### 4.1 Verification

| Model | Relationships | Mean similarity | Mutual edges |
|---|---:|---:|---:|
| Primary | 860 | 0.3021 | 305 |
| Sensitivity | 863 | 0.2977 | 302 |

Both models contain all 233 patients.

The graph construction and algorithm execution were performed locally. The shared AuraDB was not modified by Person 3.

---

## 5. Louvain Community Detection

Louvain community detection was applied to identify groups of patients with relatively strong connections within the similarity network.

The GDS graph projections used:
- Patient nodes.
- Undirected similarity relationships.
- `similarity` as the relationship weight.

Two separate projections were created:

- `hcc_primary_similarity`
- `hcc_sensitivity_similarity`

The resulting community assignments were written to Patient node properties:

- `louvain_primary`
- `louvain_sensitivity`

### 5.1 Primary model

| Metric | Result |
|---|---:|
| Patients | 233 |
| Communities | 10 |
| Modularity | 0.5632 |

Community sizes:

| Community | Patients |
|---|---:|
| 34 | 16 |
| 95 | 17 |
| 96 | 31 |
| 125 | 15 |
| 142 | 15 |
| 143 | 28 |
| 162 | 22 |
| 183 | 43 |
| 191 | 23 |
| 217 | 23 |

### 5.2 Sensitivity model

| Metric | Result |
|---|---:|
| Patients | 233 |
| Communities | 10 |
| Modularity | 0.5724 |

Community sizes:

| Community | Patients |
|---|---:|
| 40 | 22 |
| 61 | 17 |
| 95 | 20 |
| 96 | 31 |
| 100 | 7 |
| 142 | 17 |
| 159 | 20 |
| 191 | 17 |
| 206 | 36 |
| 217 | 46 |

The community identifiers are algorithm-generated labels. They do not represent rankings or clinical severity.

---

## 6. Clinical Outcome Evaluation

After community detection, clinical outcomes were evaluated independently of the features used to construct the similarity networks.

The evaluation included:

1. Initial TACE response.
2. Progression status.
3. Overall survival.

### 6.1 Initial TACE response

The response categories were:

- Viable: viable tumour remained after the first TACE.
- Nonviable: no viable tumour was identified after the first TACE.
- Equivocal: response could not be clearly classified.

Overall response distribution:

| Response | Patients |
|---|---:|
| Viable | 135 |
| Nonviable | 76 |
| Equivocal | 22 |

A Monte Carlo chi-square test was used to evaluate differences in response distribution across communities.

### 6.2 Progression

Progression was evaluated using the binary progression indicator.

- 1 = progression.
- 0 = no recorded progression.

A Monte Carlo chi-square test was used to compare progression distributions across communities.

### 6.3 Overall survival

Kaplan–Meier survival analysis was used.

- Time variable: `survival_days`.
- Event variable: `death`.
- Event coding: 1 = death; 0 = alive or censored.

A multivariate log-rank test was used to compare survival distributions across communities.

The median survival values reported below are Kaplan–Meier estimates, not simple medians of observed follow-up time.

---

## 7. Primary and Sensitivity Outcome Results

### 7.1 Statistical comparison

| Outcome | Primary model p-value | Sensitivity model p-value |
|---|---:|---:|
| Initial TACE response | 0.00345 | 0.00360 |
| Progression | 0.01375 | 0.00170 |
| Overall survival | 0.000017 | 0.000004 |

All three outcome comparisons showed statistically significant differences across communities in both models at the conventional 0.05 significance level.

### 7.2 Overall survival median estimates

**Primary model**

| Community | Median survival (days) |
|---|---:|
| 34 | 609 |
| 95 | 539 |
| 96 | 529 |
| 125 | 1,051 |
| 142 | 1,207 |
| 143 | 1,916 |
| 162 | 390 |
| 183 | 759 |
| 191 | 528 |
| 217 | 1,817 |

**Sensitivity model**

| Community | Median survival (days) |
|---|---:|
| 40 | 698 |
| 61 | 560 |
| 95 | 637 |
| 96 | 459 |
| 100 | 1,333 |
| 142 | 1,207 |
| 159 | 879 |
| 191 | 582 |
| 206 | 652 |
| 217 | 2,318 |

These results indicate that the identified communities have different observed clinical outcome distributions. They do not establish that community membership causes better or worse outcomes.

---

## 8. Community Stability Analysis

The primary and sensitivity community assignments were compared using:

- Adjusted Rand Index (ARI).
- Normalized Mutual Information (NMI).

Results:

| Metric | Result |
|---|---:|
| Patients compared | 233 |
| Primary communities | 10 |
| Sensitivity communities | 10 |
| Adjusted Rand Index | 0.5867 |
| Normalized Mutual Information | 0.7373 |

The ARI indicates moderate agreement between the two partitions, while the NMI indicates considerable shared information.

The results suggest that adding BCLC stage B and Child-Pugh class B changes some patient assignments, but the two community structures retain meaningful similarities.

The community labels themselves cannot be compared directly because Louvain identifiers are arbitrary. ARI and NMI compare the underlying partitions rather than the numerical labels.

---

## 9. Interpretation and Key Findings

The graph-based analysis identified ten patient communities in both the primary and sensitivity models.

The following findings emerged:

1. Patient similarity networks can be constructed from baseline clinical characteristics using kNN.
2. Louvain community detection identified distinct groups of connected patients.
3. Initial TACE response distributions differed significantly across communities.
4. Progression proportions differed significantly across communities.
5. Overall survival distributions also differed significantly across communities.
6. The sensitivity model retained significant outcome differences after including BCLC and Child-Pugh indicators.
7. Primary and sensitivity partitions showed moderate-to-considerable agreement.

Together, these findings suggest that patient similarity communities capture clinically relevant heterogeneity within the study cohort.

However, this is exploratory analysis and should not be interpreted as a validated clinical prediction model.

---

## 10. Limitations

The following limitations should be considered when interpreting the findings.

### 10.1 Feature weighting

Euclidean distance was used after numerical standardization. Binary and categorical indicators may not contribute optimally to mixed-type patient similarity.

A mixed-data distance such as Gower distance could be investigated in future work.

### 10.2 Community size

Some communities are relatively small. In particular, sensitivity community 100 contains only seven patients. Estimates based on small groups may be unstable.

### 10.3 Clinical outcome interpretation

The outcome comparisons are unadjusted. Differences may be influenced by age, disease severity, treatment history or other confounding variables.

Statistical associations do not establish causation.

### 10.4 Survival and progression

Progression was evaluated using its binary indicator. The available progression time fields were not used to construct progression-free survival estimates because their censoring and time semantics were not sufficiently established.

### 10.5 Albumin units

The source data dictionary describes albumin in g/L, whereas observed values appear consistent with g/dL. The units should be verified against the original data source before clinical interpretation.

### 10.6 External validation

The analysis was conducted on one cohort of 233 patients. Independent external validation is required before generalizing the results.

### 10.7 Sensitivity analysis

The sensitivity model adds BCLC and Child-Pugh indicators, which overlap conceptually with some laboratory and disease-severity features already represented in the primary model. This is a robustness comparison, not a fully independent feature set.

### 10.8 Statistical comparisons

The tests assess overall differences across communities. They do not identify which specific pairs of communities differ. No pairwise post-hoc comparisons were performed.

---

## 11. Deliverables and Project Files

### 11.1 Main scripts

| Script | Purpose |
|---|---|
| `prepare_features.py` | Prepare baseline patient features |
| `validate_features.py` | Validate feature matrix |
| `build_model_matrices.py` | Generate primary and sensitivity matrices |
| `build_patient_similarity.py` | Calculate kNN similarity networks |
| `load_similarity_graph.py` | Load similarity relationships into local Neo4j |
| `analyze_communities.py` | Analyze primary community outcomes |
| `prepare_sensitivity_outcomes.py` | Prepare sensitivity community outcome data |
| `analyze_sensitivity_communities.py` | Analyze sensitivity community outcomes |
| `compare_communities.py` | Compare primary and sensitivity partitions |

### 11.2 Handover files for Person 1

The folder `handover_person1/` contains:

| File | Contents |
|---|---|
| `community_comparison.csv` | Patient IDs and both community assignments |
| `knn_edges_primary.csv` | 860 primary similarity edges |
| `knn_edges_sensitivity.csv` | 863 sensitivity similarity edges |

These files are intended for integration into the shared AuraDB by Person 1.

### 11.3 Additional analysis outputs

The `data/processed/` directory contains feature matrices, patient-level outcome exports, community statistics and similarity exports.

The `data/processed/sensitivity/` directory contains sensitivity outcome tables.

The `outputs/` and `outputs/sensitivity/` directories contain Kaplan–Meier plots.

---

## 12. Instructions for Person 1: Neo4j Integration

Person 1 is responsible for importing the handover CSVs into the shared AuraDB.

Recommended integration steps:

1. Match each CSV patient ID to the corresponding existing `Patient` node.
2. Import primary similarity relationships using `knn_edges_primary.csv`.
3. Import sensitivity similarity relationships using `knn_edges_sensitivity.csv`.
4. Preserve the `model`, `distance`, `similarity`, `mutual_knn` and `k` properties.
5. Import both community assignments from `community_comparison.csv` as:
   - `louvain_primary`
   - `louvain_sensitivity`
6. Verify that all 233 patients receive both community assignments.
7. Verify the expected relationship counts: 860 primary and 863 sensitivity.

The two similarity models should remain distinguishable through their `model` property. They should not be merged into one undifferentiated relationship set.

Person 3 has not written these results to the shared AuraDB.

---

## 13. Conclusion

The graph algorithm component successfully constructed two patient similarity networks, identified ten communities in each model, evaluated clinical outcome differences and compared the stability of community assignments.

Both models demonstrated statistically significant differences in initial TACE response, progression and overall survival across their respective communities.

The sensitivity analysis showed that these outcome associations persisted after adding BCLC and Child-Pugh indicators, while the community assignments retained moderate-to-considerable agreement with the primary model.

The resulting similarity edges and patient community assignments have been exported for integration into the shared HCC-Graph database.

**Person 3 – Graph Algorithms: Technical contribution report.**