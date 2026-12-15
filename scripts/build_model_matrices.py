
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

INPUT = DATA / "patient_features.csv"

if not INPUT.exists():
    raise FileNotFoundError(f"Missing input: {INPUT}")

df = pd.read_csv(INPUT)

numeric = [
    "numeric__age",
    "numeric__afp_ng_ml",
    "numeric__albumin_g_dl",
    "numeric__bilirubin_mg_dl",
    "numeric__creatinine_mg_dl",
    "numeric__inr",
    "numeric__alt_iu_l",
    "numeric__lesions_number",
    "numeric__largest_lesion_mm",
]

categorical = [
    "sex_M",
    "etiology_Alcoholic",
    "etiology_Cryptogenic",
    "etiology_HBV",
    "etiology_HCV",
]

clinical_scores = [
    "bclc_stage_B",
    "child_pugh_B",
]

primary_features = numeric + categorical
sensitivity_features = primary_features + clinical_scores

required = ["patient_id"] + sensitivity_features

missing = [c for c in required if c not in df.columns]
if missing:
    raise ValueError(f"Missing columns: {missing}")

if df["patient_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs found.")

X = df[sensitivity_features].to_numpy(dtype=float)

if not np.isfinite(X).all():
    raise ValueError("Non-finite values found.")

for col in categorical + clinical_scores:
    if not df[col].isin([0, 1]).all():
        raise ValueError(f"{col} must contain only 0 and 1.")

primary = df[["patient_id"] + primary_features].copy()
sensitivity = df[["patient_id"] + sensitivity_features].copy()

primary.to_csv(DATA / "patient_features_primary.csv", index=False)
sensitivity.to_csv(DATA / "patient_features_sensitivity.csv", index=False)

print("=" * 60)
print("HCC GRAPH - MODEL MATRICES")
print("=" * 60)

print("Patients:", len(df))
print("Primary model:", primary.shape)
print("Sensitivity model:", sensitivity.shape)

print("\nPrimary features:", len(primary_features))
print("Sensitivity features:", len(sensitivity_features))

print("\nFiles created:")
print("patient_features_primary.csv")
print("patient_features_sensitivity.csv")

print("\nMODEL MATRIX PREPARATION PASSED")
