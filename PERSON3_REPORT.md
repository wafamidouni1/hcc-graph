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
6. Perform degree centrality and PageRank analysis to identify highly connected patients.
7. Export similarity relationships, community assignments and analysis results for integration and reporting.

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

## 8. Baseline Clinical Characterisation of Communities

### 8.1 Objective and methods

In addition to evaluating treatment outcomes, baseline clinical characteristics were compared across the communities identified by the primary and sensitivity models.

The analysis included:
- BCLC stage (A or B).
- Child-Pugh class (A or B).
- Albumin.
- Bilirubin.
- International normalised ratio (INR).

The clinical reference data and community assignments were joined using `patient_id`. Each model was analysed separately.

Monte Carlo chi-square tests with 20,000 simulations and fixed margins were used for the categorical variables. Kruskal–Wallis tests were used for continuous variables. Continuous measurements are summarised as median (Q1–Q3).

### 8.2 Primary model

BCLC stage differed across the primary communities (Monte Carlo chi-square = 58.0764, p = 0.00005). Community 95 had the highest proportion of BCLC stage B patients (82.4%), followed by community 96 (54.8%).

Child-Pugh class also differed across communities (Monte Carlo chi-square = 46.9912, p = 0.00005). The highest proportions of Child-Pugh B were observed in community 96 (38.7%) and community 162 (31.8%).

| Community | n | BCLC B (%) | Child-Pugh B (%) | Albumin, median (IQR), g/dL | Bilirubin, median (IQR), mg/dL | INR, median (IQR) |
|---|---:|---:|---:|---:|---:|---:|
| 34 | 16 | 0.0 | 6.3 | 4.35 (4.10–4.625) | 0.640 (0.5375–0.7825) | 1.035 (1.00–1.115) |
| 95 | 17 | 82.4 | 0.0 | 4.00 (3.70–4.30) | 0.880 (0.48–1.36) | 1.15 (1.13–1.20) |
| 96 | 31 | 54.8 | 38.7 | 3.60 (3.20–3.95) | 1.45 (0.98–2.31) | 1.27 (1.185–1.41) |
| 125 | 15 | 46.7 | 0.0 | 4.00 (3.75–4.20) | 0.67 (0.425–0.865) | 1.07 (1.00–1.125) |
| 142 | 15 | 26.7 | 0.0 | 4.40 (4.25–4.60) | 0.42 (0.30–0.695) | 1.05 (1.00–1.115) |
| 143 | 28 | 25.0 | 0.0 | 4.40 (4.20–4.60) | 0.75 (0.545–1.055) | 1.14 (1.0375–1.17) |
| 162 | 22 | 18.2 | 31.8 | 3.20 (2.925–3.65) | 1.475 (1.1325–2.0275) | 1.32 (1.26–1.385) |
| 183 | 43 | 16.3 | 11.6 | 4.00 (3.65–4.30) | 0.70 (0.505–1.095) | 1.08 (1.00–1.16) |
| 191 | 23 | 8.7 | 4.3 | 3.80 (3.60–4.00) | 0.84 (0.58–1.325) | 1.16 (1.13–1.225) |
| 217 | 23 | 8.7 | 0.0 | 4.20 (4.025–4.40) | 0.70 (0.50–0.895) | 1.20 (1.09–1.30) |

The continuous variables differed significantly across primary communities:

| Variable | Kruskal–Wallis H | Reported p-value |
|---|---:|---:|
| Albumin | 96.9241 | 0.00000* |
| Bilirubin | 68.9947 | 0.00000* |
| INR | 85.1890 | 0.00000* |

### 8.3 Sensitivity model

BCLC stage differed across the sensitivity communities (Monte Carlo chi-square = 97.4936, p = 0.00005). The highest proportions of BCLC stage B were observed in community 61 (82.4%), community 95 (80.0%) and community 40 (63.6%).

Child-Pugh class also differed across communities (Monte Carlo chi-square = 75.2538, p = 0.00005). Community 96 had the highest proportion of Child-Pugh B patients (54.8%), followed by community 100 (28.6%).

| Community | n | BCLC B (%) | Child-Pugh B (%) | Albumin, median (IQR), g/dL | Bilirubin, median (IQR), mg/dL | INR, median (IQR) |
|---|---:|---:|---:|---:|---:|---:|
| 40 | 22 | 63.6 | 0.0 | 3.95 (3.80–4.15) | 0.705 (0.515–0.96) | 1.115 (1.02–1.175) |
| 61 | 17 | 82.4 | 5.9 | 4.00 (3.60–4.30) | 1.01 (0.85–1.39) | 1.24 (1.17–1.38) |
| 95 | 20 | 80.0 | 5.0 | 3.90 (3.675–4.225) | 0.915 (0.5925–1.3825) | 1.155 (1.1225–1.2025) |
| 96 | 31 | 12.9 | 54.8 | 3.10 (2.95–3.45) | 2.07 (1.325–2.515) | 1.32 (1.22–1.43) |
| 100 | 7 | 14.3 | 28.6 | 3.50 (3.15–3.95) | 1.52 (1.05–2.0555) | 1.31 (1.09–1.355) |
| 142 | 17 | 35.3 | 0.0 | 4.40 (4.20–4.50) | 0.55 (0.30–0.72) | 1.03 (1.00–1.11) |
| 159 | 20 | 0.0 | 5.0 | 4.40 (4.10–4.60) | 0.685 (0.5375–0.9325) | 1.025 (1.00–1.1025) |
| 191 | 17 | 0.0 | 5.9 | 3.80 (3.60–4.00) | 1.11 (0.64–1.53) | 1.20 (1.14–1.30) |
| 206 | 36 | 11.1 | 8.3 | 4.10 (3.70–4.30) | 0.61 (0.50–0.905) | 1.085 (1.00–1.145) |
| 217 | 46 | 10.9 | 0.0 | 4.30 (4.10–4.50) | 0.74 (0.50–1.03) | 1.15 (1.055–1.21) |

The continuous variables differed significantly across sensitivity communities:

| Variable | Kruskal–Wallis H | Reported p-value |
|---|---:|---:|
| Albumin | 102.1178 | 0.00000* |
| Bilirubin | 74.6853 | 0.00000* |
| INR | 84.4723 | 0.00000* |

\*The script's terminal output displayed these p-values rounded to five decimal places as `0.00000`. This is a rounded display, not a probability equal to zero. The exact values should be taken from the saved CSV outputs if greater numerical precision is required.

### 8.4 Interpretation

Community 96 showed a recurring pattern across both models: lower median albumin, higher median bilirubin and elevated INR. It also had the highest proportion of Child-Pugh B patients in the sensitivity model. In the primary model, community 162 also showed relatively low albumin and higher bilirubin and INR.

The distribution of BCLC stage was not identical across the two models. For example, communities 61 and 95 in the sensitivity model had high proportions of BCLC stage B patients. Community identifiers are model-specific Louvain labels and should not be treated as directly equivalent across models.

### 8.5 Important methodological considerations

These comparisons characterise the detected communities; they do not provide independent validation of the clustering. Albumin, bilirubin and INR were already included in the primary similarity features. The sensitivity model additionally included BCLC stage B and Child-Pugh class B. Therefore, differences in these variables are partly expected from the way the communities were constructed.

The tests are global comparisons across communities. No pairwise post-hoc comparisons or multiple-testing correction were performed. The results are exploratory and do not establish causation or independent predictive value.

The dataset documentation describes albumin in g/L, while the observed values appear consistent with g/dL. The unit must be verified against the original source before clinical interpretation.

---

## 9. Community Stability Analysis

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

## 10. Patient Centrality Analysis

### 10.1 Objective and methods

Centrality analysis was performed to identify patients occupying highly connected or structurally important positions in the primary and sensitivity patient similarity networks.

Two measures were calculated using Neo4j Graph Data Science (GDS):

- **Degree:** the number of direct similarity connections associated with each patient in the undirected network.
- **Weighted PageRank:** estimates the structural importance of a patient based on connections to other well-connected patients, using the similarity score as the relationship weight.

Each network was projected and analysed separately. The analysis included all 233 patients in each model.

Temporary relationships containing the similarity weights were used to create separate GDS projections. These temporary relationships and in-memory projections were removed after each analysis. The original `SIMILAR_TO` relationships were preserved.

### 10.2 Primary model results

The primary network contained 233 patients and 860 unique similarity relationships, represented by 1,720 relationships in the undirected GDS projection.

**Top 10 patients by degree**

| Patient ID | Degree | Degree rank |
|---|---:|---:|
| 368 | 17 | 1 |
| 369 | 17 | 1 |
| 382 | 15 | 3 |
| 501 | 14 | 4 |
| 533 | 14 | 4 |
| 324 | 13 | 6 |
| 335 | 13 | 6 |
| 451 | 13 | 6 |
| 48 | 13 | 6 |
| 115 | 12 | 10 |

**Top 10 patients by weighted PageRank**

| Patient ID | PageRank | PageRank rank |
|---|---:|---:|
| 368 | 2.115581 | 1 |
| 369 | 2.097826 | 2 |
| 382 | 1.856755 | 3 |
| 533 | 1.763932 | 4 |
| 501 | 1.662675 | 5 |
| 324 | 1.653048 | 6 |
| 48 | 1.642391 | 7 |
| 451 | 1.601981 | 8 |
| 24 | 1.587529 | 9 |
| 335 | 1.581884 | 10 |

### 10.3 Sensitivity model results

The sensitivity network contained 233 patients and 863 unique similarity relationships, represented by 1,726 relationships in the undirected GDS projection.

**Top 10 patients by degree**

| Patient ID | Degree | Degree rank |
|---|---:|---:|
| 368 | 19 | 1 |
| 369 | 18 | 2 |
| 48 | 16 | 3 |
| 125 | 14 | 4 |
| 533 | 14 | 4 |
| 436 | 13 | 6 |
| 451 | 13 | 6 |
| 483 | 13 | 6 |
| 493 | 13 | 6 |
| 146 | 12 | 10 |

**Top 10 patients by weighted PageRank**

| Patient ID | PageRank | PageRank rank |
|---|---:|---:|
| 368 | 2.327223 | 1 |
| 369 | 2.215342 | 2 |
| 48 | 1.950466 | 3 |
| 533 | 1.762481 | 4 |
| 436 | 1.732543 | 5 |
| 125 | 1.691739 | 6 |
| 483 | 1.663325 | 7 |
| 493 | 1.656082 | 8 |
| 451 | 1.587412 | 9 |
| 24 | 1.577989 | 10 |

### 10.4 Interpretation

Patient 368 ranked first in both degree and weighted PageRank in both models. Patient 369 ranked second in PageRank in both networks. Patient 48 also appeared among the leading patients in both models.

The repeated appearance of these patients suggests that they occupy highly connected positions in the similarity networks, including connections to other structurally important patients.

The sensitivity network produced a higher maximum degree and PageRank value than the primary network. However, absolute PageRank scores should not be interpreted as directly comparable measures of clinical importance across separately constructed networks.

Centrality measures describe network structure. They do not establish disease severity, treatment response, survival probability or causal clinical importance. Further clinical evaluation would be required to determine whether highly connected patients have distinctive clinical characteristics or outcomes.

### 10.5 Centrality deliverable

The patient-level centrality results for both models were exported to:

`results/tables/patient_centrality.csv`

The file contains 466 records: 233 patients per model, with the following columns:

- `patient_id`
- `model`
- `degree`
- `degree_rank`
- `pagerank`
- `pagerank_rank`

The analysis script is:

`algorithms/analyze_centrality.py`

---

## 11. Interpretation and Key Findings

The graph-based analysis identified ten patient communities in both the primary and sensitivity models.

The following findings emerged:

1. Patient similarity networks can be constructed from baseline clinical characteristics using kNN.
2. Louvain community detection identified distinct groups of connected patients.
3. Initial TACE response distributions differed significantly across communities.
4. Progression proportions differed significantly across communities.
5. Overall survival distributions also differed significantly across communities.
6. The sensitivity model retained significant outcome differences after including BCLC and Child-Pugh indicators.
7. Primary and sensitivity partitions showed moderate-to-considerable agreement.
8. Centrality analysis identified patients occupying highly connected positions in both similarity networks, with patient 368 ranking first in degree and PageRank in both models.

Together, these findings suggest that patient similarity communities capture clinically relevant heterogeneity within the study cohort and that centrality analysis provides an additional description of the network structure.

However, this is exploratory analysis and should not be interpreted as a validated clinical prediction model.

---

## 12. Limitations

The following limitations should be considered when interpreting the findings.

### 12.1 Feature weighting

Euclidean distance was used after numerical standardization. Binary and categorical indicators may not contribute optimally to mixed-type patient similarity.

A mixed-data distance such as Gower distance could be investigated in future work.

### 12.2 Community size

Some communities are relatively small. In particular, sensitivity community 100 contains only seven patients. Estimates based on small groups may be unstable.

### 12.3 Clinical outcome interpretation

The outcome comparisons are unadjusted. Differences may be influenced by age, disease severity, treatment history or other confounding variables.

Statistical associations do not establish causation.

### 12.4 Survival and progression

Progression was evaluated using its binary indicator. The available progression time fields were not used to construct progression-free survival estimates because their censoring and time semantics were not sufficiently established.

### 12.5 Albumin units

The source data dictionary describes albumin in g/L, whereas observed values appear consistent with g/dL. The units should be verified against the original data source before clinical interpretation.

### 12.6 External validation

The analysis was conducted on one cohort of 233 patients. Independent external validation is required before generalizing the results.

### 12.7 Sensitivity analysis

The sensitivity model adds BCLC and Child-Pugh indicators, which overlap conceptually with some laboratory and disease-severity features already represented in the primary model. This is a robustness comparison, not a fully independent feature set.

### 12.8 Statistical comparisons

The tests assess overall differences across communities. They do not identify which specific pairs of communities differ. No pairwise post-hoc comparisons or multiple-testing correction were performed.

### 12.9 Centrality interpretation

Degree and PageRank describe structural positions within the similarity networks. They do not directly measure clinical importance or predict patient outcomes.

The centrality rankings are dependent on the selected features, kNN construction, similarity weights and network structure. Further validation would be necessary before assigning clinical significance to highly ranked patients.

---

## 13. Deliverables and Project Files

### 13.1 Main algorithms

The following Person 3 analysis scripts are included in the `algorithms/` directory:

| Script | Purpose |
|---|---|
| `build_model_matrices.py` | Generate primary and sensitivity feature matrices |
| `build_patient_similarity.py` | Calculate kNN patient similarity networks |
| `load_similarity_graph.py` | Load similarity relationships into local Neo4j |
| `analyze_communities.py` | Perform primary community outcome analysis |
| `analyze_sensitivity_communities.py` | Perform sensitivity community outcome analysis |
| `compare_communities.py` | Compare primary and sensitivity community assignments |
| `analyze_clinical_communities.py` | Compare BCLC stage, Child-Pugh class and liver function markers |
| `analyze_centrality.py` | Calculate degree and weighted PageRank centrality |
| `generate_community_deliverables.py` | Generate the community outcomes table and Kaplan–Meier figure |

The original scripts in the `scripts/` directory are retained. The `algorithms/` directory contains copies of the relevant Person 3 analysis scripts for the pull request.

### 13.2 Handover files for Person 1

The folder `handover_person1/` contains:

| File | Contents |
|---|---|
| `community_comparison.csv` | Patient IDs and both community assignments |
| `knn_edges_primary.csv` | 860 primary similarity edges |
| `knn_edges_sensitivity.csv` | 863 sensitivity similarity edges |

These files are intended for integration into the shared AuraDB by Person 1.

### 13.3 Additional analysis outputs

**Primary community outcomes**

`results/tables/community_outcomes.csv`

Contains community-level response counts and percentages, deaths, and Kaplan–Meier median survival estimates for all 233 patients across ten primary communities.

**Primary Kaplan–Meier figure**

`results/figures/km_by_community.png`

Shows overall survival curves for the ten primary communities.

**Sensitivity Kaplan–Meier figure**

`results/figures/sensitivity/km_by_community.png`

Shows overall survival curves for the ten sensitivity communities.

**Patient centrality**

`results/tables/patient_centrality.csv`

Contains degree and weighted PageRank scores and rankings for all 233 patients in both similarity models.

**Sensitivity outcome tables**

`results/tables/sensitivity/`

Contains community-level initial response counts and percentages, progression counts and percentages, survival estimates, and statistical test results for the sensitivity model.

**Baseline clinical comparison tables**

`results/tables/clinical_comparison/primary/`

`results/tables/clinical_comparison/sensitivity/`

Contain BCLC stage and Child-Pugh class distributions, albumin, bilirubin and INR summaries, and corresponding statistical test results for both models.

The `algorithms/` directory contains the main Person 3 analysis scripts. Supporting preprocessing scripts remain in `scripts/`. Intermediate patient-level datasets and processing files are retained locally and are not included in the final results deliverables.
---

## 14. Instructions for Person 1: Neo4j Integration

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

## 15. Conclusion

The graph algorithm component successfully constructed two patient similarity networks, identified ten communities in each model, evaluated clinical outcome differences, compared the stability of community assignments and performed centrality analysis.

Both models demonstrated statistically significant differences in initial TACE response, progression and overall survival across their respective communities.

The sensitivity analysis showed that these outcome associations persisted after adding BCLC and Child-Pugh indicators, while the community assignments retained moderate-to-considerable agreement with the primary model.

Centrality analysis identified highly connected patients in both networks. Patient 368 ranked first in degree and weighted PageRank in both models, demonstrating a consistent structural position across the two similarity networks.

The resulting similarity edges, patient community assignments, community outcome summaries, Kaplan–Meier figure and centrality results have been exported for reporting and integration into the shared HCC-Graph project.

**Person 3 – Graph Algorithms: Technical contribution report.**