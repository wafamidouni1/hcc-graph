# HCC-Graph: Clinical Analysis and Results

## 1. Study Objective

The objective of this clinical analysis was to investigate associations between patient characteristics, initial treatment response, disease progression, and overall survival in patients with hepatocellular carcinoma (HCC) treated with transarterial chemoembolization (TACE).

The analysis was conducted within the HCC-Graph project using a graph-based representation of the WAW-TACE dataset. The study is exploratory and aims to identify clinically relevant patterns rather than establish causal relationships or provide treatment recommendations.

## 2. Dataset and Methodology

The study included 233 patients with HCC treated with TACE monotherapy.

Clinical information was retrieved from a Neo4j graph database using Cypher queries. Python was used for data validation, statistical analysis, survival estimation, and visualization.

The following clinical variables were investigated:

- Barcelona Clinic Liver Cancer (BCLC) stage.
- Child-Pugh liver function class.
- Underlying liver disease etiology.
- Number of tumor lesions.
- Largest described tumor diameter.
- Alpha-fetoprotein (AFP) level.
- Initial treatment response.
- Overall survival and recorded disease progression.

### 2.1 Statistical Methods

Descriptive statistics were used to summarize patient characteristics and treatment response distributions.

Associations between clinical variables and initial treatment response were evaluated using Pearson's chi-square tests, Fisher's exact tests, or Monte Carlo chi-square tests, as appropriate.

Cramér's V was calculated to quantify the strength of associations.

Overall survival was estimated using the Kaplan-Meier method. Survival distributions across clinical subgroups were compared using log-rank tests.

Holm correction was applied separately to the five response association tests and the five survival comparison tests to account for multiple testing. An adjusted p-value below 0.05 was considered statistically significant.

All statistical comparisons were exploratory and univariable.

## 3. Patient Characteristics

The cohort consisted of 233 patients.

| Characteristic | Value |
|---|---:|
| Total patients | 233 |
| Mean age | 66.1 years |
| Median age | 66 years |
| Age range | 28–86 years |
| Male patients | 185 (79.4%) |
| Female patients | 48 (20.6%) |
| BCLC stage A | 169 (72.5%) |
| BCLC stage B | 64 (27.5%) |
| Child-Pugh A | 207 (88.8%) |
| Child-Pugh B | 26 (11.2%) |
| Recorded deaths | 170 (73.0%) |
| Censored survival observations | 63 (27.0%) |

The cohort was predominantly male and consisted mainly of patients classified as BCLC stage A and Child-Pugh class A.

## 4. Initial Treatment Response

Initial treatment response following TACE was classified into three categories: Nonviable, Equivocal, and Viable.

| Initial response | Patients | Percentage |
|---|---:|---:|
| Nonviable | 76 | 32.62% |
| Equivocal | 22 | 9.44% |
| Viable | 135 | 57.94% |
| Total | 233 | 100% |

Approximately one-third of patients demonstrated an initial nonviable response, while viable tumor findings remained the most frequent response category.

![Overall treatment response](figures/overall_response.png)

### 4.1 Treatment Response by BCLC Stage

| BCLC stage | Patients | Nonviable response |
|---|---:|---:|
| A | 169 | 37.28% |
| B | 64 | 20.31% |

Patients classified as BCLC stage A demonstrated a higher observed nonviable response rate than patients classified as stage B.

![Response by BCLC stage](figures/response_by_bclc.png)

### 4.2 Treatment Response by Child-Pugh Class

| Child-Pugh class | Patients | Nonviable response |
|---|---:|---:|
| A | 207 | 34.30% |
| B | 26 | 19.23% |

Patients with Child-Pugh class A demonstrated a higher observed nonviable response rate than patients with Child-Pugh class B.

![Response by Child-Pugh class](figures/response_by_child_pugh.png)

### 4.3 Treatment Response by Etiology

| Etiology | Patients | Nonviable response |
|---|---:|---:|
| Cryptogenic | 33 | 54.55% |
| HCV | 93 | 33.33% |
| Alcoholic | 87 | 25.29% |
| HBV | 29 | 17.24% |

The cryptogenic subgroup demonstrated the highest observed nonviable response rate.

However, patients could belong to more than one etiology category, resulting in 242 patient-etiology memberships among 233 patients. Consequently, these comparisons were descriptive and were excluded from formal response significance testing.

![Response by etiology](figures/response_by_etiology.png)

### 4.4 Treatment Response by Tumor Number

| Tumor number | Patients | Nonviable response |
|---|---:|---:|
| 1 lesion | 149 | 38.26% |
| 2–3 lesions | 70 | 24.29% |
| 4 or more lesions | 14 | 14.29% |

The observed nonviable response rate decreased with increasing tumor number.

![Response by tumor number](figures/response_by_tumor_count.png)

### 4.5 Treatment Response by Tumor Size

Tumor size categories were defined using the largest described tumor diameter.

| Tumor size | Patients | Nonviable response |
|---|---:|---:|
| Small (≤30 mm) | 59 | 47.46% |
| Medium (>30–50 mm) | 70 | 31.43% |
| Large (>50 mm) | 104 | 25.00% |

Smaller tumors demonstrated higher observed nonviable response rates than larger tumors.

![Response by tumor size](figures/response_by_tumor_size.png)

### 4.6 Treatment Response by AFP Level

| AFP level (ng/mL) | Patients | Nonviable response |
|---|---:|---:|
| Low (<20) | 130 | 37.69% |
| Intermediate (20–<400) | 48 | 25.00% |
| High (≥400) | 55 | 27.27% |

Patients in the low AFP category demonstrated the highest observed nonviable response rate. However, the response rates did not exhibit a strictly monotonic relationship across AFP categories.

The AFP thresholds were selected for exploratory subgroup analysis.

![Response by AFP level](figures/response_by_afp.png)

## 5. Statistical Associations with Initial Treatment Response

| Clinical variable | Statistical test | Raw p-value | Holm-adjusted p-value | Cramér's V |
|---|---|---:|---:|---:|
| BCLC stage | Fisher's exact | 0.0183 | 0.0734 | 0.1615 |
| Child-Pugh class | Fisher's exact | 0.1817 | 0.3466 | 0.1012 |
| Tumor number | Monte Carlo chi-square | 0.0406 | 0.1217 | 0.1671 |
| Tumor size | Pearson chi-square | 0.0129 | 0.0644 | 0.1933 |
| AFP level | Pearson chi-square | 0.1733 | 0.3466 | 0.1227 |

Before multiple testing correction, BCLC stage, tumor number, and tumor size demonstrated statistically significant associations with the distribution of initial treatment response categories.

However, none of the five investigated variables remained statistically significant following Holm correction.

Therefore, the observed response differences should be interpreted as exploratory patterns rather than statistically confirmed associations.

## 6. Overall Survival Analysis

Overall survival was defined as the duration from the first TACE treatment to death or the last available survival follow-up.

Among the 233 patients, 170 deaths were recorded and 63 observations were censored.

The Kaplan-Meier analysis estimated a median overall survival of 28.61 months.

| Follow-up duration | Estimated overall survival |
|---|---:|
| 6 months | 89.70% |
| 12 months | 73.39% |
| 24 months | 53.22% |
| 36 months | 40.21% |
| 60 months | 26.74% |

The estimated probability of survival declined over time. Long-term estimates should be interpreted cautiously because the number of patients remaining at risk decreased substantially during follow-up.

![Kaplan-Meier overall survival](figures/overall_survival.png)

## 7. Survival Analysis by Clinical Subgroups

### 7.1 BCLC Stage

| BCLC stage | Patients | Median OS (months) |
|---|---:|---:|
| A | 169 | 28.81 |
| B | 64 | 27.30 |

The difference between survival distributions was not statistically significant after Holm correction (adjusted p = 0.388225).

![Survival by BCLC stage](figures/survival_by_bclc.png)

### 7.2 Child-Pugh Class

| Child-Pugh class | Patients | Median OS (months) |
|---|---:|---:|
| A | 207 | 31.44 |
| B | 26 | 9.49 |

Patients with Child-Pugh class A demonstrated substantially longer observed median survival than patients with class B.

The association remained statistically significant after Holm correction (adjusted p = 0.040059).

![Survival by Child-Pugh class](figures/survival_by_child_pugh.png)

### 7.3 Tumor Number

| Tumor number | Patients | Median OS (months) |
|---|---:|---:|
| 1 lesion | 149 | 32.95 |
| 2–3 lesions | 70 | 22.93 |
| 4 or more lesions | 14 | 11.96 |

Median survival decreased with increasing tumor number. Nevertheless, the global survival comparison did not reach statistical significance after Holm correction (adjusted p = 0.122378).

![Survival by tumor number](figures/survival_by_tumor_count.png)

### 7.4 Tumor Size

| Tumor size | Patients | Median OS (months) |
|---|---:|---:|
| Small (≤30 mm) | 59 | 47.60 |
| Medium (>30–50 mm) | 70 | 32.26 |
| Large (>50 mm) | 104 | 20.63 |

Increasing tumor size was associated with shorter observed median survival.

The global association remained statistically significant after Holm correction (adjusted p = 0.009055).

![Survival by tumor size](figures/survival_by_tumor_size.png)

### 7.5 AFP Level

| AFP level (ng/mL) | Patients | Median OS (months) |
|---|---:|---:|
| Low (<20) | 130 | 33.77 |
| Intermediate (20–<400) | 48 | 27.30 |
| High (≥400) | 55 | 16.52 |

Higher AFP categories were associated with shorter observed median survival.

AFP demonstrated the smallest adjusted p-value among the five clinical variables tested (adjusted p = 0.003930).

![Survival by AFP level](figures/survival_by_afp.png)

### 7.6 Grouped Etiology

| Etiology group | Patients | Median OS (months) |
|---|---:|---:|
| Alcoholic | 86 | 21.85 |
| Other | 33 | 34.20 |
| Virus | 114 | 32.52 |

These comparisons used the patient-level grouped etiology property rather than overlapping individual etiology relationships.

The analysis was descriptive because the underlying grouping rules require further verification.

![Survival by grouped etiology](figures/survival_by_etiology.png)

### 7.7 Initial Treatment Response

| Initial response | Patients | Median OS (months) |
|---|---:|---:|
| Nonviable | 76 | 74.15 |
| Equivocal | 22 | 19.25 |
| Viable | 135 | 17.38 |

Patients with an initial nonviable response demonstrated substantially longer observed median overall survival than patients with equivocal or viable responses.

However, initial response is assessed after treatment initiation. Grouping patients according to a post-treatment characteristic while measuring survival from the first TACE may introduce guarantee-time bias.

Consequently, this comparison was descriptive, and no formal log-rank significance test was performed.

![Survival by initial response](figures/survival_by_initial_response.png)

### 7.8 Summary of Survival Significance Tests

| Clinical variable | Log-rank p-value | Holm-adjusted p-value | Significant |
|---|---:|---:|---|
| BCLC stage | 0.388225 | 0.388225 | No |
| Child-Pugh class | 0.013353 | 0.040059 | Yes |
| Tumor number | 0.061189 | 0.122378 | No |
| Tumor size | 0.002264 | 0.009055 | Yes |
| AFP level | 0.000786 | 0.003930 | Yes |

Child-Pugh class, tumor size, and AFP level remained significantly associated with overall survival after multiple testing correction.

These results represent univariable associations and do not establish independent prognostic effects. The global tests also do not establish significance for individual pairwise subgroup comparisons.

## 8. Disease Progression Analysis

### 8.1 Recorded Progression

| Progression status | Patients | Percentage |
|---|---:|---:|
| Recorded progression | 56 | 24.03% |
| No recorded progression | 177 | 75.97% |

![Recorded disease progression](figures/progression_distribution.png)

The distribution of recorded progression and death was as follows:

| Progression status | Alive at last follow-up | Died |
|---|---:|---:|
| No recorded progression | 41 | 136 |
| Recorded progression | 22 | 34 |

Absence of recorded progression does not necessarily indicate that a patient remained progression-free throughout follow-up.

### 8.2 Exploratory Progression-or-Death Endpoint

Data validation identified several limitations affecting the reconstruction of progression-free survival:

- 125 patients had imputed progression durations.
- 136 patients died without recorded progression.
- 48 patients without recorded progression had non-imputed progression follow-up durations shorter than their overall survival durations.

An exploratory composite endpoint was reconstructed using the following assumptions:

- Patients with recorded progression experienced an event at the recorded progression time.
- Patients who died without recorded progression experienced an event at the recorded death time.
- Patients who remained alive without recorded progression were censored at their cleaned progression follow-up duration.

Under these assumptions, 192 composite events and 41 censored observations were identified.

The median exploratory progression-or-death endpoint was 19.42 months.

| Follow-up duration | Estimated event-free probability |
|---|---:|
| 6 months | 89.55% |
| 12 months | 69.37% |
| 24 months | 37.65% |
| 36 months | 18.42% |
| 60 months | 6.96% |

![Exploratory progression-or-death endpoint](figures/exploratory_progression_survival.png)

These estimates are sensitive to assumptions concerning missing progression durations, disease assessment timing, and censoring.

They must not be interpreted as validated clinical progression-free survival estimates.

## 9. Integrated Clinical Findings

| Clinical variable | Adjusted response p-value | Adjusted survival p-value |
|---|---:|---:|
| BCLC stage | 0.0734 | 0.388225 |
| Child-Pugh class | 0.3466 | 0.040059 |
| Tumor number | 0.1217 | 0.122378 |
| Tumor size | 0.0644 | 0.009055 |
| AFP level | 0.3466 | 0.003930 |

The integrated analysis identified statistically significant associations between overall survival and three clinical characteristics: Child-Pugh class, tumor size, and AFP level.

Although descriptive treatment response differences were observed across several clinical subgroups, none remained statistically significant after correction for multiple comparisons.

Initial nonviable response was also associated descriptively with longer observed survival, although the timing of response assessment limits interpretation.

## 10. Study Limitations

Several limitations should be considered when interpreting these findings:

1. **Exploratory observational design:** The analysis identifies associations but cannot establish causality or comparative treatment effectiveness.

2. **Sample size and subgroup imbalance:** Certain subgroups, particularly Child-Pugh B and patients with four or more lesions, contained relatively few patients.

3. **Confounding:** Multivariable adjustment was not performed. Clinical characteristics may be correlated with other factors affecting survival.

4. **Multiple testing:** Holm correction reduced the risk of false-positive findings within each family of statistical tests.

5. **Overlapping etiologies:** Some patients had multiple underlying etiologies, limiting the validity of conventional independent-group comparisons.

6. **Grouped etiology definitions:** The patient-level etiology grouping rules require further verification.

7. **Progression data limitations:** Missing original progression durations and differences between progression and survival follow-up prevented the reconstruction of a fully validated clinical PFS endpoint.

8. **Post-treatment response assessment:** Survival comparisons based on initial treatment response may be affected by guarantee-time bias.

9. **Tumor measurement limitations:** The largest described lesion may not represent the largest lesion in every patient because not all reported lesions were individually described.

10. **Clinical category definitions:** Tumor size and AFP thresholds were selected for exploratory analysis. The source coding used to map Child-Pugh classes also requires confirmation.

11. **Generalizability:** Results from this cohort may not generalize to other HCC populations, treatment protocols, or clinical settings.

12. **No comparison group:** The cohort consisted of patients treated with TACE monotherapy. The study cannot establish the superiority of TACE over alternative treatments.

## 11. Conclusion

This clinical analysis demonstrated the feasibility of combining Neo4j graph-based data retrieval with Python statistical methods to investigate treatment response and survival outcomes in patients with hepatocellular carcinoma.

Among the 233 patients analyzed, 32.62% demonstrated an initial nonviable response, and median overall survival was estimated at 28.61 months.

Child-Pugh class, tumor size, and AFP level demonstrated statistically significant associations with overall survival after Holm correction.

Patients with better preserved liver function, smaller described tumors, and lower AFP categories demonstrated longer observed median survival.

Although several clinical characteristics exhibited descriptive differences in initial treatment response, none remained statistically significant following multiple testing correction.

The exploratory progression analysis further highlighted the importance of validating clinical endpoint definitions and follow-up information before interpreting survival estimates.

Overall, the findings provide a clinical foundation for the graph-based patient similarity, community detection, and AI-assisted exploration components of the HCC-Graph project.

The results should be interpreted as exploratory clinical associations rather than causal conclusions, independently validated prognostic predictors, or treatment recommendations.

## 12. Reproducibility and Deliverables

The clinical analysis was implemented using:

- Neo4j and Cypher for graph-based clinical data retrieval.
- Python for data processing and analysis.
- Pandas and NumPy for data manipulation.
- SciPy for statistical significance testing.
- Lifelines for Kaplan-Meier estimation and log-rank tests.
- Matplotlib and Seaborn for scientific visualization.

### Analysis files

- `queries/clinical_analysis.cypher`
- `scripts/response_analysis.py`
- `scripts/statistical_analysis.py`
- `scripts/survival_analysis.py`
- `scripts/subgroup_survival_analysis.py`
- `scripts/progression_analysis.py`

The analysis generated 17 scientific figures and 16 statistical CSV tables, stored in the `results/figures` and `results/tables` directories, respectively.

### Data source

WAW-TACE dataset, Zenodo record 12741586.

https://zenodo.org/records/12741586
