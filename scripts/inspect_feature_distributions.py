
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

FILE = ROOT / "data" / "processed" / "patient_clinical_reference.csv"

if not FILE.exists():
    raise FileNotFoundError(f"Dataset not found: {FILE}")

df = pd.read_csv(FILE)

print("=" * 65)
print("HCC GRAPH - RAW BASELINE FEATURE DISTRIBUTIONS")
print("=" * 65)

print("\nDataset dimensions:")
print("Patients:", len(df))
print("Columns:", len(df.columns))

numeric_features = [
    "age",
    "afp_ng_ml",
    "albumin_g_dl",
    "bilirubin_mg_dl",
    "creatinine_mg_dl",
    "inr",
    "alt_iu_l",
    "lesions_number",
    "largest_lesion_mm",
]

available = [col for col in numeric_features if col in df.columns]
missing_columns = [col for col in numeric_features if col not in df.columns]

if missing_columns:
    print("\nVariables not found:", missing_columns)

print("\nRAW NUMERICAL FEATURE STATISTICS")
print("-" * 65)

for col in available:
    values = pd.to_numeric(df[col], errors="coerce")

    print(f"\n{col}")
    print("  Missing/invalid:", values.isna().sum())

    valid = values.dropna()

    if valid.empty:
        print("  No valid numerical observations.")
        continue

    print("  Minimum:", round(valid.min(), 3))
    print("  Median:", round(valid.median(), 3))
    print("  75th percentile:", round(valid.quantile(0.75), 3))
    print("  95th percentile:", round(valid.quantile(0.95), 3))
    print("  99th percentile:", round(valid.quantile(0.99), 3))
    print("  Maximum:", round(valid.max(), 3))
    print("  Skewness:", round(valid.skew(), 3))

print("\nDISTRIBUTION INSPECTION COMPLETED")
