
# ============================================
# HCC-Graph Project
# Role 2: Clinical Analysis
# Treatment Response Analysis
# ============================================

import os
from pathlib import Path

import certifi
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from neo4j import GraphDatabase
from dotenv import load_dotenv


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
    raise ValueError("Missing Neo4j credentials in .env")


# ============================================
# 2. Create output folders
# ============================================

FIGURES_DIR = PROJECT_ROOT / "results" / "figures"
TABLES_DIR = PROJECT_ROOT / "results" / "tables"

FIGURES_DIR.mkdir(parents=True, exist_ok=True)
TABLES_DIR.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")


# ============================================
# 3. Retrieve clinical data from Neo4j
# ============================================

query = """
MATCH (p:Patient)-[:INITIAL_RESPONSE]->(r:Response)
MATCH (p)-[:HAS_STAGE]->(s:BCLCStage)
MATCH (p)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh)

OPTIONAL MATCH (p)-[:HAS_ETIOLOGY]->(e:Etiology)

RETURN p.patient_id AS patient_id,
       r.name AS response,
       s.name AS bclc_stage,
       c.name AS child_pugh,
       p.lesions_number AS tumor_count,
       p.largest_lesion_mm AS tumor_size_mm,
       p.afp_ng_ml AS afp,
       collect(DISTINCT e.name) AS etiologies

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
# 4. Validate the dataset
# ============================================

print(f"\nTotal patient records: {len(df)}")

if len(df) != 233:
    raise ValueError("Unexpected number of patients.")

if df["patient_id"].duplicated().any():
    raise ValueError("Duplicate patient IDs detected.")

required_columns = [
    "response",
    "bclc_stage",
    "child_pugh",
    "tumor_count",
    "tumor_size_mm",
    "afp"
]

if df[required_columns].isna().any().any():
    raise ValueError("Missing clinical values detected.")

response_order = [
    "Nonviable",
    "Equivocal",
    "Viable"
]

if not df["response"].isin(response_order).all():
    raise ValueError("Unexpected response category.")

if (
    (df["tumor_count"] < 1).any()
    or (df["tumor_size_mm"] <= 0).any()
    or (df["afp"] < 0).any()
):
    raise ValueError("Invalid clinical measurements.")

print("Dataset validation successful!")


# ============================================
# 5. Create clinical categories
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
        "Medium (31-50 mm)",
        "Large (>50 mm)"
    ]
)

df["afp_group"] = pd.cut(
    df["afp"],
    bins=[0, 20, 400, float("inf")],
    labels=[
        "Low (<20)",
        "Intermediate (20-399)",
        "High (>=400)"
    ],
    right=False
)


# ============================================
# 6. Overall treatment response
# ============================================

overall = (
    df["response"]
    .value_counts()
    .reindex(response_order, fill_value=0)
    .rename_axis("response")
    .reset_index(name="patient_count")
)

overall["percentage"] = (
    overall["patient_count"] / len(df) * 100
).round(2)

print("\nOverall TACE Treatment Response")
print(overall.to_string(index=False))

overall.to_csv(
    TABLES_DIR / "overall_response.csv",
    index=False
)

fig, ax = plt.subplots(figsize=(8, 5))

colors = ["#2E8B57", "#E6B84A", "#C95D63"]

bars = ax.bar(
    overall["response"],
    overall["percentage"],
    color=colors
)

ax.bar_label(bars, fmt="%.1f%%", padding=4)

ax.set_title("Initial Treatment Response After TACE")
ax.set_ylabel("Patients (%)")
ax.set_xlabel("Initial response")
ax.set_ylim(0, 100)

fig.tight_layout()

fig.savefig(
    FIGURES_DIR / "overall_response.png",
    dpi=300
)

plt.close(fig)


# ============================================
# 7. Reusable subgroup analysis function
# ============================================

def analyze_response(data, column, title, filename):

    table = pd.crosstab(
        data[column],
        data["response"]
    )

    table = table.reindex(
        columns=response_order,
        fill_value=0
    )

    table["Total"] = table[response_order].sum(axis=1)

    table["Nonviable_rate"] = (
        table["Nonviable"] / table["Total"] * 100
    ).round(2)

    print("\n" + title)
    print("=" * 50)
    print(table.to_string())

    table.to_csv(
        TABLES_DIR / f"{filename}.csv"
    )

    percentages = (
        table[response_order]
        .div(table["Total"], axis=0) * 100
    )

    ax = percentages.plot(
        kind="bar",
        stacked=True,
        figsize=(10, 6),
        color=colors
    )

    ax.set_title(title)
    ax.set_ylabel("Patients (%)")
    ax.set_xlabel("")
    ax.set_ylim(0, 100)

    ax.set_xticklabels(
        [
            f"{group}\n(n={table.loc[group, 'Total']})"
            for group in table.index
        ],
        rotation=0
    )

    ax.legend(
        title="Initial response",
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=3
    )

    fig = ax.get_figure()
    fig.tight_layout()

    fig.savefig(
        FIGURES_DIR / f"{filename}.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)


# ============================================
# 8. Response by BCLC stage
# ============================================

analyze_response(
    df,
    "bclc_stage",
    "Treatment Response by BCLC Stage",
    "response_by_bclc"
)


# ============================================
# 9. Response by Child-Pugh class
# ============================================

analyze_response(
    df,
    "child_pugh",
    "Treatment Response by Child-Pugh Class",
    "response_by_child_pugh"
)


# ============================================
# 10. Response by etiology
# ============================================

# A patient may have more than one etiology.
# Etiology groups are therefore not independent.

etiology_df = df.explode("etiologies")

etiology_df = etiology_df.dropna(
    subset=["etiologies"]
)

print(
    f"\nTotal patient-etiology memberships: "
    f"{len(etiology_df)}"
)

analyze_response(
    etiology_df,
    "etiologies",
    "Treatment Response by Etiology (Overlapping Groups)",
    "response_by_etiology"
)


# ============================================
# 11. Response by tumor number
# ============================================

analyze_response(
    df,
    "tumor_count_group",
    "Treatment Response by Tumor Number",
    "response_by_tumor_count"
)


# ============================================
# 12. Response by tumor size
# ============================================

analyze_response(
    df,
    "tumor_size_group",
    "Treatment Response by Largest Described Tumor Size",
    "response_by_tumor_size"
)


# ============================================
# 13. Response by AFP level
# ============================================

analyze_response(
    df,
    "afp_group",
    "Treatment Response by AFP Level",
    "response_by_afp"
)


# ============================================
# 14. Completion message
# ============================================

print("\n" + "=" * 50)
print("Clinical response analysis completed!")
print("7 figures and 7 tables generated.")
print(f"Figures saved in: {FIGURES_DIR}")
print(f"Tables saved in: {TABLES_DIR}")
print("=" * 50)
