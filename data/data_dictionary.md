# Data dictionary: HCC-Graph (WAW-TACE)

Source: WAW-TACE dataset (Zenodo, record 12741586), clinical data v2 (15/07/2024), CT metadata v2 and supplementary Table S1 (variable definitions).
Clean files are produced by `scripts/clean_data.py` from the raw files in `data/raw/`.

| File | Rows | One row per | Becomes in Neo4j |
|---|---|---|---|
| `data/clean/patients_clean.csv` | 233 | patient | `Patient` nodes + links to `BCLCStage`, `ChildPugh`, `Response` |
| `data/clean/tumors_clean.csv` | 350 | described lesion | `Tumor` nodes + `HAS_TUMOR` |
| `data/clean/patient_etiology.csv` | 242 | patient-etiology pair | `HAS_ETIOLOGY` links |
| `data/clean/ct_scans_clean.csv` | 854 | CT phase scan | optional `CTScan` nodes + `HAS_SCAN` |

## patients_clean.csv

| Column | Type | Unit / values | Raw column | Notes |
|---|---|---|---|---|
| patient_id | int | | PATPRI | unique key |
| age | int | years | age | |
| sex | text | F, M | gender_woman | 1 = F |
| albumin_g_dl | float | g/dL | lab_albumin | Table S1 says g/l, but values (2.5-5.2) are g/dL |
| creatinine_mg_dl | float | mg/dL | lab_creatinine | |
| bilirubin_mg_dl | float | mg/dL | lab_bilirubin | total bilirubin |
| afp_ng_ml | float | ng/mL | lab_afp | very skewed (1 to 289,246): use log scale in plots |
| inr | float | ratio | lab_inr | |
| alt_iu_l | float | IU/L | lab_alt | |
| lesions_number | int | 1-4 | lesions_number | total HCC lesions (only up to 3 are described) |
| largest_lesion_mm | int | mm | lesion1-3_diameter | recomputed: max of described lesions |
| any_lesion_over_30mm | int | 0/1 | lesion1-3_diameter | recomputed from described lesions (raw flag `lesion1_dia_30` was inconsistent) |
| biopsy | int | 0/1 | biopsy | |
| tace_number | int | count | tace_number | total TACE sessions |
| bclc_stage | text | A, B | bclc | 0 = A, 1 = B. Becomes a `BCLCStage` node |
| child_pugh | text | A, B | cps | 1 = A, 2 = B (assumed: class A/B, inclusion was Child-Pugh A or B). Becomes a `ChildPugh` node |
| initial_response | text | Nonviable, Equivocal, Viable | initial_LR_TR | LR-TR after the first TACE: 0 = Nonviable (good), 1 = Equivocal, 2 = Viable (tumor still active). Becomes a `Response` node |
| etiology_group | text | Virus, Alcoholic, Other | etiology | grouped cause; detailed causes are in `patient_etiology.csv` |
| reached_nonviable | int | 0/1 | if_nonV | nonviable response reached at some point; 3 missing |
| death | int | 0/1 | death | 1 = died, 0 = alive at last follow-up |
| survival_days | int | days | survival_time | from first TACE to death or last follow-up |
| survival_months | float | months | | survival_days / 30.44 |
| progression | int | 0/1 | progression | 1 = progression reported |
| progression_days | int | days | progression_time | from first TACE to progression; see imputed flag |
| progression_days_imputed | int | 0/1 | | 1 = raw value was empty (all 125 are non-progressors) and was set to survival_days (censored at last follow-up) |
| progression_months | float | months | | progression_days / 30.44 |
| hap_score | int | 0-4 | hap_score | 1 missing |
| mhap2_score | int | 0-5 | mhap_2 | 1 missing |
| albi_tae_score | int | 0-3 | albi_tae | 1 missing |
| six_twelve_value | float | | 6_12 | largest tumor diameter (cm) + tumor number |
| six_twelve_score | int | 0/1/2 | 6_12_score | |

## tumors_clean.csv

| Column | Type | Values | Notes |
|---|---|---|---|
| tumor_id | text | `<patient_id>_L<index>` | unique key, e.g. `2_L1` |
| patient_id | int | | link to Patient |
| lesion_index | int | 1-3 | order in the raw file |
| lobe | text | Left, Right | |
| diameter_mm | int | mm | maximal axial diameter, portal phase CT |
| lirads | text | LR-3, LR-4, LR-5, LR-M | pre-TACE LI-RADS; 7 missing |

## patient_etiology.csv

| Column | Values | Notes |
|---|---|---|
| patient_id | | link to Patient |
| etiology | HCV, HBV, Alcoholic, Cryptogenic | one row per cause; 9 patients have 2 causes. NASH has no patients, so there is no NASH node |

## ct_scans_clean.csv (optional layer)

| Column | Values | Notes |
|---|---|---|
| scan_id | `<patient_id>_<phase_code>` | unique key, matches the CT file name |
| patient_id | | link to Patient |
| phase_code | 0-3 | raw code |
| phase | Precontrast, Arterial, Portal venous, Delayed | **assumed** from the order in the paper; not defined in Table S1 |
| tumor_masks | int | number of tumor masks drawn on that phase |
| slice_thickness_mm | float | mm |

## Known issues and decisions

- **Response:** `initial_tace_answer` and `initial_LR_TR` hold the same variable; we use `initial_LR_TR` (no missing values, 2 extra patients coded).
- **Lesion count:** 19 patients have a `lesions_number` that differs from the number of described lesions (e.g. 4 lesions but 3 described). Tumor nodes exist only for described lesions; `lesions_number` keeps the reported total.
- **Not used:** `nonv` and `time_to_nonv` (not defined in Table S1; `time_to_nonv` has negative values), `etiology_mixed` (redundant with the individual flags), `lesion1_dia_30` (inconsistent, recomputed), `initial_tace_answer` (duplicate).
- **Raw images and masks** are not used in the graph.
