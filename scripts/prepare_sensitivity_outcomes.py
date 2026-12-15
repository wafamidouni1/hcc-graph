
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

outcomes = pd.read_csv(DATA / "community_outcomes_primary.csv")
assignments = pd.read_csv(DATA / "community_comparison.csv")

# Keep the sensitivity community assignment
assignments = assignments[
    ["patient_id", "louvain_sensitivity"]
].rename(columns={
    "louvain_sensitivity": "community"
})

# Replace primary community labels with sensitivity labels
outcomes = outcomes.drop(columns=["community"])

merged = outcomes.merge(
    assignments,
    on="patient_id",
    how="inner",
    validate="one_to_one"
)

if len(merged) != 233:
    raise ValueError(
        f"Expected 233 patients, found {len(merged)}"
    )

merged.to_csv(
    DATA / "community_outcomes_sensitivity.csv",
    index=False
)

print("Sensitivity outcome dataset created.")
print(f"Patients: {len(merged)}")
print(f"Communities: {merged['community'].nunique()}")
print("\nCommunity sizes:")
print(merged["community"].value_counts().sort_index())
print("\nSaved: community_outcomes_sensitivity.csv")
