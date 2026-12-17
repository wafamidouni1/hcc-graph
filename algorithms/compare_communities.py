
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    adjusted_rand_score,
    normalized_mutual_info_score,
)

# --------------------------------------------------
# PATHS
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = ROOT / "data" / "processed" / "community_comparison.csv"
OUTPUT_DIR = ROOT / "data" / "processed"

# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

print("=" * 60)
print("HCC GRAPH - COMMUNITY SENSITIVITY COMPARISON")
print("=" * 60)

df = pd.read_csv(INPUT_FILE)

required_columns = [
    "patient_id",
    "louvain_primary",
    "louvain_sensitivity",
]

missing_columns = [
    col for col in required_columns if col not in df.columns
]

if missing_columns:
    raise ValueError(f"Missing columns: {missing_columns}")

if df["patient_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs found.")

if df[required_columns].isna().any().any():
    raise ValueError("Missing patient IDs or community assignments found.")

if len(df) != 233:
    raise ValueError(f"Expected 233 patients, found {len(df)}.")

# --------------------------------------------------
# COMMUNITY LABELS
# --------------------------------------------------

primary = df["louvain_primary"]
sensitivity = df["louvain_sensitivity"]

# --------------------------------------------------
# COMPARISON METRICS
# --------------------------------------------------

ari = adjusted_rand_score(primary, sensitivity)

nmi = normalized_mutual_info_score(
    primary,
    sensitivity,
)

print(f"\nPatients: {len(df)}")
print(f"Primary communities: {primary.nunique()}")
print(f"Sensitivity communities: {sensitivity.nunique()}")

print("\nPARTITION AGREEMENT")
print("-" * 40)
print(f"Adjusted Rand Index (ARI): {ari:.4f}")
print(f"Normalized Mutual Information (NMI): {nmi:.4f}")

# --------------------------------------------------
# CROSS-TABULATION
# --------------------------------------------------

cross_tab = pd.crosstab(
    df["louvain_primary"],
    df["louvain_sensitivity"],
)

print("\nCOMMUNITY CROSS-TABULATION")
print("-" * 40)
print(cross_tab.to_string())

# --------------------------------------------------
# SAVE RESULTS
# --------------------------------------------------

metrics = pd.DataFrame([{
    "patients": len(df),
    "primary_communities": primary.nunique(),
    "sensitivity_communities": sensitivity.nunique(),
    "adjusted_rand_index": ari,
    "normalized_mutual_information": nmi,
}])

metrics.to_csv(
    OUTPUT_DIR / "community_comparison_metrics.csv",
    index=False,
)

cross_tab.to_csv(
    OUTPUT_DIR / "community_cross_tabulation.csv"
)

print("\nSaved:")
print("community_comparison_metrics.csv")
print("community_cross_tabulation.csv")

print("\nCOMPARISON COMPLETED.")
