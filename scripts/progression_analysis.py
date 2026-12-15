
# ============================================
# HCC-Graph Project
# Role 2: Clinical Analysis
# Exploratory Progression Analysis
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
# 2. Retrieve progression data
# ============================================

query = """
MATCH (p:Patient)

RETURN p.patient_id AS patient_id,
       p.progression AS progression,
       p.progression_days AS progression_days,
       p.progression_days_imputed AS imputed,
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

        df = pd.DataFrame([
            record.data()
            for record in session.run(query)
        ])


# ============================================
# 3. Validate progression data
# ============================================

if len(df) != 233:
    raise ValueError("Unexpected patient count.")

if df["patient_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs.")

if df.isna().any().any():
    raise ValueError("Missing progression data.")

for column in ["progression", "death", "imputed"]:

    if not df[column].isin([0, 1]).all():
        raise ValueError(
            f"Invalid indicator: {column}"
        )

duration_columns = [
    "progression_days",
    "survival_days"
]

if not np.isfinite(df[duration_columns]).all().all():
    raise ValueError("Invalid durations.")

if (df[duration_columns] < 0).any().any():
    raise ValueError("Negative durations.")

if (
    df["progression_days"] > df["survival_days"]
).any():
    raise ValueError(
        "Progression duration exceeds survival."
    )

if (
    (df["imputed"] == 1)
    & (df["progression"] == 1)
).any():
    raise ValueError(
        "Unexpected imputed progression event."
    )

if (
    (df["imputed"] == 1)
    & (df["progression_days"] != df["survival_days"])
).any():
    raise ValueError(
        "Unexpected imputation rule."
    )

print("Progression data validation successful!")


# ============================================
# 4. Descriptive progression analysis
# ============================================

n = len(df)

progressed = int(df["progression"].sum())

not_progressed = n - progressed

imputed_count = int(df["imputed"].sum())

deaths_without_progression = int(
    (
        (df["progression"] == 0)
        & (df["death"] == 1)
    ).sum()
)

earlier_followup = int(
    (
        (df["progression"] == 0)
        & (df["imputed"] == 0)
        & (
            df["progression_days"]
            < df["survival_days"]
        )
    ).sum()
)

summary = pd.DataFrame([{
    "Patients": n,
    "Recorded_progression": progressed,
    "No_recorded_progression": not_progressed,
    "Progression_percentage": progressed / n * 100,
    "Imputed_durations": imputed_count,
    "Deaths_without_progression":
        deaths_without_progression,
    "Earlier_progression_followup":
        earlier_followup
}])

summary.to_csv(
    TABLES_DIR / "progression_summary.csv",
    index=False
)

print("\nDESCRIPTIVE PROGRESSION ANALYSIS")
print("=" * 60)

print(summary.to_string(index=False))


# ============================================
# 5. Progression and death distribution
# ============================================

distribution = pd.crosstab(
    df["progression"],
    df["death"]
).reindex(
    index=[0, 1],
    columns=[0, 1],
    fill_value=0
)

distribution.index = [
    "No recorded progression",
    "Recorded progression"
]

distribution.columns = [
    "Alive at last follow-up",
    "Died"
]

distribution.to_csv(
    TABLES_DIR / "progression_death_distribution.csv"
)

print("\nProgression and death distribution:")
print(distribution)


# ============================================
# 6. Generate descriptive progression figure
# ============================================

fig, ax = plt.subplots(figsize=(8, 6))

percentages = [
    progressed / n * 100,
    not_progressed / n * 100
]

bars = ax.bar(
    ["Recorded progression",
     "No recorded progression"],
    percentages,
    color=["#C75B62", "#2878B5"]
)

for bar, percentage in zip(bars, percentages):

    ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height() + 2,
        f"{percentage:.1f}%",
        ha="center"
    )

ax.set_title(
    "Recorded Disease Progression After TACE (n=233)"
)

ax.set_ylabel("Patients (%)")
ax.set_ylim(0, 100)

fig.tight_layout()

fig.savefig(
    FIGURES_DIR / "progression_distribution.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close(fig)


# ============================================
# 7. Exploratory composite endpoint
# ============================================

# Assumptions:
# Recorded progression: event at progression.
# Death without progression: event at death.
# Alive without progression: censor at the
# cleaned progression follow-up duration.
#
# Imputed follow-up and unknown assessment timing
# prevent this from being validated clinical PFS.

df["composite_event"] = (
    (df["progression"] == 1)
    | (df["death"] == 1)
).astype(int)

df["composite_days"] = np.where(
    df["progression"] == 1,
    df["progression_days"],
    np.where(
        df["death"] == 1,
        df["survival_days"],
        df["progression_days"]
    )
)

df["composite_months"] = (
    df["composite_days"] / 30.44
)

kmf = KaplanMeierFitter()

kmf.fit(
    df["composite_months"],
    event_observed=df["composite_event"],
    label="Exploratory composite endpoint"
)

median_time = kmf.median_survival_time_

events = int(df["composite_event"].sum())

print("\nEXPLORATORY PROGRESSION-OR-DEATH ENDPOINT")
print("=" * 60)

print(f"Composite events: {events}")
print(f"Censored: {n - events}")

if np.isfinite(median_time):
    print(f"Median endpoint time: {median_time:.2f} months")
else:
    print("Median endpoint time: Not reached")


# ============================================
# 8. Save exploratory endpoint estimates
# ============================================

endpoint_results = []

for month in [6, 12, 24, 36, 60]:

    if month > df["composite_months"].max():
        continue

    probability = float(kmf.predict(month))

    endpoint_results.append({
        "Time_months": month,
        "Event_free_percentage": probability * 100
    })

    print(
        f"{month}-month event-free estimate: "
        f"{probability * 100:.2f}%"
    )

pd.DataFrame(endpoint_results).to_csv(
    TABLES_DIR / "exploratory_progression_probabilities.csv",
    index=False
)

pd.DataFrame([{
    "Patients": n,
    "Composite_events": events,
    "Censored": n - events,
    "Median_months": median_time,
    "Imputed_progression_durations": imputed_count,
    "Endpoint_status": "Exploratory, not validated PFS"
}]).to_csv(
    TABLES_DIR / "exploratory_progression_summary.csv",
    index=False
)


# ============================================
# 9. Generate exploratory survival curve
# ============================================

fig, ax = plt.subplots(figsize=(10, 7))

kmf.plot_survival_function(
    ax=ax,
    ci_show=True,
    show_censors=True,
    color="#D49B48",
    linewidth=2
)

ax.set_title(
    "Exploratory Progression-or-Death Endpoint"
    "\nNot validated clinical PFS (n=233)"
)

ax.set_xlabel("Time after first TACE (months)")
ax.set_ylabel("Estimated event-free probability")

ax.set_ylim(0, 1.05)
ax.set_xlim(left=0)

add_at_risk_counts(kmf, ax=ax)

fig.tight_layout()

fig.savefig(
    FIGURES_DIR / "exploratory_progression_survival.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close(fig)


# ============================================
# 10. Completion message
# ============================================

print("\n" + "=" * 60)

print("Progression analysis completed!")
print("2 figures and 4 tables generated.")

print(
    "WARNING: The reconstructed endpoint is "
    "exploratory and is not validated clinical PFS."
)

print("=" * 60)
