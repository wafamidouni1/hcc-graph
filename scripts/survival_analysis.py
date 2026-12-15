
# ============================================
# HCC-Graph Project
# Role 2: Clinical Analysis
# Kaplan-Meier Overall Survival Analysis
# ============================================

import os
from pathlib import Path

import certifi
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from neo4j import GraphDatabase
from dotenv import load_dotenv
from lifelines import KaplanMeierFitter
from lifelines.plotting import add_at_risk_counts


# ============================================
# 1. Project configuration
# ============================================

os.environ["SSL_CERT_FILE"] = certifi.where()

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")

URI = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")

if not all([URI, USERNAME, PASSWORD]):
    raise ValueError("Missing Neo4j credentials.")

FIGURES_DIR = PROJECT_ROOT / "results" / "figures"
TABLES_DIR = PROJECT_ROOT / "results" / "tables"

FIGURES_DIR.mkdir(parents=True, exist_ok=True)
TABLES_DIR.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")


# ============================================
# 2. Retrieve survival data
# ============================================

query = """
MATCH (p:Patient)

RETURN p.patient_id AS patient_id,
       p.survival_days AS survival_days,
       p.death AS death

ORDER BY patient_id
"""

with GraphDatabase.driver(
    URI,
    auth=(USERNAME, PASSWORD)
) as driver:

    driver.verify_connectivity()

    print("Successfully connected to Neo4j!")

    with driver.session() as session:

        records = session.run(query)

        df = pd.DataFrame(
            [record.data() for record in records]
        )


# ============================================
# 3. Validate survival data
# ============================================

if len(df) != 233:
    raise ValueError("Unexpected patient count.")

if df["patient_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs.")

if df[["survival_days", "death"]].isna().any().any():
    raise ValueError("Missing survival values.")

if not np.isfinite(df["survival_days"]).all():
    raise ValueError("Invalid survival duration.")

if (df["survival_days"] < 0).any():
    raise ValueError("Negative survival duration.")

if not df["death"].isin([0, 1]).all():
    raise ValueError("Invalid death indicator.")

# Convert days to months without early rounding
df["survival_months"] = (
    df["survival_days"] / 30.44
)

total_patients = len(df)
deaths = int(df["death"].sum())
censored = total_patients - deaths

print("\nSURVIVAL DATA VALIDATION")
print("=" * 50)

print(f"Total patients: {total_patients}")
print(f"Recorded deaths: {deaths}")
print(f"Censored patients: {censored}")

print("Survival data validation successful!")


# ============================================
# 4. Fit Kaplan-Meier estimator
# ============================================

kmf = KaplanMeierFitter()

kmf.fit(
    durations=df["survival_months"],
    event_observed=df["death"],
    label="Overall survival"
)

median_survival = kmf.median_survival_time_

print("\nKAPLAN-MEIER OVERALL SURVIVAL")
print("=" * 50)

if np.isfinite(median_survival):

    print(
        f"Median overall survival: "
        f"{median_survival:.2f} months"
    )

else:

    print("Median overall survival: Not reached")


# ============================================
# 5. Calculate survival probabilities
# ============================================

time_points = [6, 12, 24, 36, 60]

survival_results = []

for month in time_points:

    if month > df["survival_months"].max():
        continue

    probability = float(kmf.predict(month))

    print(
        f"{month}-month survival: "
        f"{probability * 100:.2f}%"
    )

    survival_results.append({
        "Time_months": month,
        "Survival_probability": probability,
        "Survival_percentage": probability * 100
    })

survival_table = pd.DataFrame(survival_results)

survival_table.to_csv(
    TABLES_DIR / "overall_survival_probabilities.csv",
    index=False
)


# ============================================
# 6. Save survival summary
# ============================================

summary = pd.DataFrame([{
    "Patients": total_patients,
    "Deaths": deaths,
    "Censored": censored,
    "Median_OS_months": (
        median_survival
        if np.isfinite(median_survival)
        else None
    )
}])

summary.to_csv(
    TABLES_DIR / "overall_survival_summary.csv",
    index=False
)


# ============================================
# 7. Generate Kaplan-Meier figure
# ============================================

fig, ax = plt.subplots(figsize=(10, 7))

kmf.plot_survival_function(
    ax=ax,
    ci_show=True,
    show_censors=True,
    color="#2878B5",
    linewidth=2
)

if np.isfinite(median_survival):

    ax.axhline(
        0.5,
        color="gray",
        linestyle="--",
        linewidth=1
    )

    ax.axvline(
        median_survival,
        color="gray",
        linestyle="--",
        linewidth=1,
        label=f"Median OS: {median_survival:.1f} months"
    )

ax.set_title(
    "Kaplan-Meier Overall Survival After TACE (n=233)"
)

ax.set_xlabel("Time after first TACE (months)")
ax.set_ylabel("Survival probability")

ax.set_ylim(0, 1.05)
ax.set_xlim(left=0)

ax.legend()

add_at_risk_counts(kmf, ax=ax)

fig.tight_layout()

fig.savefig(
    FIGURES_DIR / "overall_survival.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close(fig)


# ============================================
# 8. Completion message
# ============================================

print("\n" + "=" * 50)

print("Overall survival analysis completed!")
print("1 survival figure and 2 tables generated.")

print("=" * 50)
