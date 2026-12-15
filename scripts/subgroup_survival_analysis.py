
# ============================================
# HCC-Graph Project
# Role 2: Clinical Analysis
# Subgroup Survival Analysis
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
from lifelines.statistics import multivariate_logrank_test
from lifelines.plotting import add_at_risk_counts
from lifelines.utils import median_survival_times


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
# 2. Retrieve clinical and survival data
# ============================================

query = """
MATCH (p:Patient)-[:HAS_STAGE]->(s:BCLCStage)
MATCH (p)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh)
MATCH (p)-[:INITIAL_RESPONSE]->(r:Response)

RETURN p.patient_id AS patient_id,
       p.survival_days AS survival_days,
       p.death AS death,
       s.name AS bclc_stage,
       c.name AS child_pugh,
       r.name AS initial_response,
       p.lesions_number AS tumor_count,
       p.largest_lesion_mm AS tumor_size_mm,
       p.afp_ng_ml AS afp,
       p.etiology_group AS etiology_group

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
# 3. Validate the dataset
# ============================================

if len(df) != 233:
    raise ValueError("Unexpected patient count.")

if df["patient_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs.")

if df.isna().any().any():
    raise ValueError(
        f"Missing values:\n{df.isna().sum()}"
    )

if not df["death"].isin([0, 1]).all():
    raise ValueError("Invalid death indicator.")

numeric_columns = [
    "survival_days",
    "tumor_count",
    "tumor_size_mm",
    "afp"
]

if not np.isfinite(df[numeric_columns]).all().all():
    raise ValueError("Invalid numeric values.")

if (
    (df["survival_days"] < 0).any()
    or (df["tumor_count"] < 1).any()
    or (df["tumor_size_mm"] <= 0).any()
    or (df["afp"] < 0).any()
):
    raise ValueError("Invalid clinical measurements.")

df["survival_months"] = (
    df["survival_days"] / 30.44
)

print(f"\nTotal patients: {len(df)}")
print(f"Deaths: {int(df['death'].sum())}")
print("Dataset validation successful!")

print("\nEtiology group distribution:")
print(df["etiology_group"].value_counts())


# ============================================
# 4. Create clinical categories
# ============================================

df["tumor_count_group"] = pd.cut(
    df["tumor_count"],
    bins=[0, 1, 3, float("inf")],
    labels=["1 lesion", "2-3 lesions", "4+ lesions"]
)

df["tumor_size_group"] = pd.cut(
    df["tumor_size_mm"],
    bins=[0, 30, 50, float("inf")],
    labels=[
        "Small (<=30 mm)",
        "Medium (>30-50 mm)",
        "Large (>50 mm)"
    ]
)

df["afp_group"] = pd.cut(
    df["afp"],
    bins=[0, 20, 400, float("inf")],
    labels=[
        "Low (<20)",
        "Intermediate (20-<400)",
        "High (>=400)"
    ],
    right=False
)


# ============================================
# 5. Store analysis results
# ============================================

survival_results = []
logrank_results = []


# ============================================
# 6. Reusable Kaplan-Meier analysis function
# ============================================

def analyze_survival(
    data,
    column,
    title,
    filename,
    inferential=True
):

    if data[column].isna().any():
        raise ValueError(
            f"Missing subgroup values: {column}"
        )

    fig, ax = plt.subplots(figsize=(11, 8))

    fitters = []

    print("\n" + title)
    print("=" * 60)

    for group, subset in data.groupby(
        column,
        observed=True
    ):

        kmf = KaplanMeierFitter()

        kmf.fit(
            durations=subset["survival_months"],
            event_observed=subset["death"],
            label=f"{group} (n={len(subset)})"
        )

        kmf.plot_survival_function(
            ax=ax,
            ci_show=True,
            show_censors=True,
            linewidth=2
        )

        fitters.append(kmf)

        median_os = kmf.median_survival_time_

        median_ci = median_survival_times(
            kmf.confidence_interval_
        )

        ci_lower = float(median_ci.iloc[0, 0])
        ci_upper = float(median_ci.iloc[0, 1])

        deaths = int(subset["death"].sum())

        row = {
            "Clinical_variable": column,
            "Group": str(group),
            "Patients": len(subset),
            "Deaths": deaths,
            "Censored": len(subset) - deaths,
            "Median_OS_months": median_os,
            "Median_OS_CI_lower": ci_lower,
            "Median_OS_CI_upper": ci_upper
        }

        for month in [12, 24, 36, 60]:

            if month <= subset["survival_months"].max():

                row[f"OS_{month}m_percent"] = (
                    float(kmf.predict(month)) * 100
                )

            else:

                row[f"OS_{month}m_percent"] = np.nan

        survival_results.append(row)

        median_text = (
            f"{median_os:.2f} months"
            if np.isfinite(median_os)
            else "Not reached"
        )

        print(
            f"{group}: n={len(subset)}, "
            f"deaths={deaths}, "
            f"median OS={median_text}"
        )

    # Global log-rank test
    if inferential:

        test = multivariate_logrank_test(
            event_durations=data["survival_months"],
            groups=data[column].astype(str),
            event_observed=data["death"]
        )

        p_value = float(test.p_value)

        logrank_results.append({
            "Clinical_variable": column,
            "Patients": len(data),
            "Test_statistic": test.test_statistic,
            "P_value": p_value
        })

        print(f"Log-rank p-value: {p_value:.6f}")

    else:

        print(
            "Descriptive comparison only; "
            "no inferential test performed."
        )

    ax.set_title(title)
    ax.set_xlabel("Time after first TACE (months)")
    ax.set_ylabel("Survival probability")

    ax.set_ylim(0, 1.05)
    ax.set_xlim(left=0)

    ax.legend()

    add_at_risk_counts(
        *fitters,
        ax=ax,
        rows_to_show=["At risk"]
    )

    fig.tight_layout()

    fig.savefig(
        FIGURES_DIR / f"{filename}.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)


# ============================================
# 7. Survival by BCLC stage
# ============================================

analyze_survival(
    df,
    "bclc_stage",
    "Overall Survival by BCLC Stage",
    "survival_by_bclc"
)


# ============================================
# 8. Survival by Child-Pugh class
# ============================================

analyze_survival(
    df,
    "child_pugh",
    "Overall Survival by Child-Pugh Class",
    "survival_by_child_pugh"
)


# ============================================
# 9. Survival by tumor number
# ============================================

analyze_survival(
    df,
    "tumor_count_group",
    "Overall Survival by Tumor Number",
    "survival_by_tumor_count"
)


# ============================================
# 10. Survival by tumor size
# ============================================

analyze_survival(
    df,
    "tumor_size_group",
    "Overall Survival by Largest Described Tumor Size",
    "survival_by_tumor_size"
)


# ============================================
# 11. Survival by AFP level
# ============================================

analyze_survival(
    df,
    "afp_group",
    "Overall Survival by AFP Level",
    "survival_by_afp"
)


# ============================================
# 12. Survival by grouped etiology
# ============================================

# Use the patient-level etiology_group property
# rather than overlapping Etiology relationships.
# Keep descriptive until grouping rules are verified.

analyze_survival(
    df,
    "etiology_group",
    "Overall Survival by Grouped Etiology",
    "survival_by_etiology",
    inferential=False
)


# ============================================
# 13. Survival by initial treatment response
# ============================================

# Initial response is measured after TACE.
# This comparison may introduce timing-related bias.
# Therefore, it is descriptive only.

analyze_survival(
    df,
    "initial_response",
    "Overall Survival by Initial Response (Exploratory)",
    "survival_by_initial_response",
    inferential=False
)


# ============================================
# 14. Holm multiple testing correction
# ============================================

logrank_df = pd.DataFrame(logrank_results)

p_values = logrank_df["P_value"].to_numpy()

order = np.argsort(p_values)

m = len(p_values)

adjusted_sorted = np.maximum.accumulate(
    p_values[order] * (m - np.arange(m))
)

adjusted = np.empty(m)

adjusted[order] = np.minimum(
    adjusted_sorted, 1.0
)

logrank_df["Adjusted_P_value"] = adjusted

logrank_df["Significant_unadjusted"] = (
    logrank_df["P_value"] < 0.05
)

logrank_df["Significant_adjusted"] = (
    logrank_df["Adjusted_P_value"] < 0.05
)


# ============================================
# 15. Save statistical tables
# ============================================

survival_df = pd.DataFrame(survival_results)

survival_df.to_csv(
    TABLES_DIR / "subgroup_survival_summary.csv",
    index=False
)

logrank_df.to_csv(
    TABLES_DIR / "survival_logrank_tests.csv",
    index=False
)

print("\nLOG-RANK TEST RESULTS")
print("=" * 75)

print(
    logrank_df.round(6).to_string(index=False)
)

print("\nMultiple testing correction: Holm")


# ============================================
# 16. Completion message
# ============================================

print("\n" + "=" * 60)
print("Subgroup survival analysis completed!")
print("7 survival figures and 2 tables generated.")
print("=" * 60)
