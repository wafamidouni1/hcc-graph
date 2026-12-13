
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase
from sklearn.preprocessing import StandardScaler


# ============================================================
# 1. PROJECT PATHS AND DATABASE CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

import os

NEO4J_URI = os.getenv("NEO4J_URI")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")

if not all([NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD]):
    raise ValueError(
        "Neo4j configuration is incomplete. "
        "Check NEO4J_URI, NEO4J_USERNAME and NEO4J_PASSWORD in .env."
    )

OUTPUT_DIR = ROOT / "data" / "processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FEATURES_FILE = OUTPUT_DIR / "patient_features.csv"
REFERENCE_FILE = OUTPUT_DIR / "patient_clinical_reference.csv"


# ============================================================
# 2. DEFINE BASELINE FEATURES
# ============================================================

NUMERIC_FEATURES = [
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

# These variables are strongly right-skewed in the raw data.
LOG_FEATURES = [
    "afp_ng_ml",
    "alt_iu_l",
    "bilirubin_mg_dl",
    "creatinine_mg_dl",
    "largest_lesion_mm",
]

# Expected categories based on the current dataset.
EXPECTED_SEX = {"F", "M"}
EXPECTED_BCLC = {"A", "B"}
EXPECTED_CHILD_PUGH = {"A", "B"}

ETIOLOGY_CATEGORIES = [
    "Alcoholic",
    "Cryptogenic",
    "HBV",
    "HCV",
]


# ============================================================
# 3. HELPER FUNCTIONS
# ============================================================

def extract_category(properties, candidate_keys, description):
    """
    Extract a category from a Neo4j node's properties.

    First checks known property names. If none match,
    it accepts the node only when it has one unique string value.
    """

    if not properties:
        raise ValueError(
            f"Missing Neo4j node properties for {description}."
        )

    for key in candidate_keys:
        value = properties.get(key)

        if value is not None:
            return str(value).strip()

    string_values = {
        str(value).strip()
        for value in properties.values()
        if isinstance(value, str) and str(value).strip()
    }

    if len(string_values) == 1:
        return string_values.pop()

    raise ValueError(
        f"Could not identify {description} from node properties: "
        f"{properties}"
    )


def extract_etiology_categories(properties_list):
    """
    Extract all aetiology names connected to one patient.
    Supports multiple aetiologies per patient.
    """

    categories = set()

    for properties in properties_list or []:
        if not properties:
            continue

        category = extract_category(
            properties,
            candidate_keys=[
                "name",
                "etiology",
                "etiology_group",
                "group",
                "type",
                "category",
            ],
            description="aetiology",
        )

        categories.add(category)

    unknown = categories - set(ETIOLOGY_CATEGORIES)

    if unknown:
        raise ValueError(
            f"Unexpected aetiology categories: {sorted(unknown)}"
        )

    return sorted(categories)


def validate_binary_categories(series, expected, description):
    """
    Check that a categorical variable contains only
    the expected categories and has no missing values.
    """

    if series.isna().any():
        raise ValueError(
            f"Missing values found in {description}."
        )

    values = set(series.astype(str).str.strip().str.upper())
    expected_upper = {value.upper() for value in expected}

    unexpected = values - expected_upper

    if unexpected:
        raise ValueError(
            f"Unexpected {description} categories: {unexpected}. "
            f"Expected: {expected_upper}"
        )


# ============================================================
# 4. NEO4J QUERY
# ============================================================

QUERY = """
MATCH (p:Patient)

OPTIONAL MATCH (p)-[:HAS_STAGE]->(s:BCLCStage)
OPTIONAL MATCH (p)-[:HAS_LIVER_FUNCTION]->(c:ChildPugh)
OPTIONAL MATCH (p)-[:HAS_ETIOLOGY]->(e:Etiology)

RETURN
    p.patient_id AS patient_id,
    p.age AS age,
    p.sex AS sex,
    p.afp_ng_ml AS afp_ng_ml,
    p.albumin_g_dl AS albumin_g_dl,
    p.bilirubin_mg_dl AS bilirubin_mg_dl,
    p.creatinine_mg_dl AS creatinine_mg_dl,
    p.inr AS inr,
    p.alt_iu_l AS alt_iu_l,
    p.lesions_number AS lesions_number,
    p.largest_lesion_mm AS largest_lesion_mm,
    properties(s) AS bclc_properties,
    properties(c) AS child_pugh_properties,
    collect(DISTINCT properties(e)) AS etiology_properties

ORDER BY patient_id
"""


# ============================================================
# 5. MAIN FEATURE PREPARATION
# ============================================================

def main():

    print("=" * 60)
    print("HCC GRAPH - PATIENT FEATURE PREPARATION")
    print("=" * 60)

    # --------------------------------------------------------
    # Step 1: Connect to local Neo4j
    # --------------------------------------------------------

    print("\n1. Connecting to local Neo4j...")

    driver = GraphDatabase.driver(
        NEO4J_URI,
        auth=(NEO4J_USERNAME, NEO4J_PASSWORD),
    )

    try:
        driver.verify_connectivity()

        with driver.session() as session:
            records = session.run(QUERY).data()

    finally:
        driver.close()

    df = pd.DataFrame(records)

    print(f"   Retrieved patients: {len(df)}")

    if df.empty:
        raise ValueError("No patients were retrieved from Neo4j.")

    # --------------------------------------------------------
    # Step 2: Extract BCLC, Child-Pugh and aetiology
    # --------------------------------------------------------

    print("\n2. Extracting clinical categories...")

    df["bclc_stage"] = df["bclc_properties"].apply(
        lambda x: extract_category(
            x,
            ["stage", "bclc_stage", "name", "value"],
            "BCLC stage",
        )
    )

    df["child_pugh_class"] = df["child_pugh_properties"].apply(
        lambda x: extract_category(
            x,
            ["class", "child_pugh", "child_pugh_class", "name", "value"],
            "Child-Pugh class",
        )
    )

    df["etiologies"] = df["etiology_properties"].apply(
        extract_etiology_categories
    )

    df.drop(
        columns=[
            "bclc_properties",
            "child_pugh_properties",
            "etiology_properties",
        ],
        inplace=True,
    )

    # --------------------------------------------------------
    # Step 3: Check patient IDs and raw features
    # --------------------------------------------------------

    print("\n3. Checking patient IDs and raw features...")

    if df["patient_id"].isna().any():
        raise ValueError("Some patients have missing patient IDs.")

    if df["patient_id"].duplicated().any():
        raise ValueError("Duplicate patient IDs were retrieved.")

    if df[NUMERIC_FEATURES].isna().any().any():
        missing = df[NUMERIC_FEATURES].isna().sum()
        raise ValueError(
            f"Missing numerical values detected:\n{missing}"
        )

    if not np.isfinite(
        df[NUMERIC_FEATURES].to_numpy(dtype=float)
    ).all():
        raise ValueError("Non-finite numerical values detected.")

    validate_binary_categories(
        df["sex"],
        EXPECTED_SEX,
        "sex",
    )

    validate_binary_categories(
        df["bclc_stage"],
        EXPECTED_BCLC,
        "BCLC stage",
    )

    validate_binary_categories(
        df["child_pugh_class"],
        EXPECTED_CHILD_PUGH,
        "Child-Pugh class",
    )

    # Normalize category strings.
    df["sex"] = df["sex"].astype(str).str.strip().str.upper()
    df["bclc_stage"] = (
        df["bclc_stage"].astype(str).str.strip().str.upper()
    )
    df["child_pugh_class"] = (
        df["child_pugh_class"].astype(str).str.strip().str.upper()
    )

    print("   Patient IDs are valid.")
    print("   No missing numerical values.")
    print("   Categorical values are valid.")

    # --------------------------------------------------------
    # Step 4: Transform skewed numerical features
    # --------------------------------------------------------

    print("\n4. Transforming skewed numerical features...")

    numerical_data = df[NUMERIC_FEATURES].astype(float).copy()

    for feature in LOG_FEATURES:

        if (numerical_data[feature] < 0).any():
            raise ValueError(
                f"Negative values found in {feature}; "
                "log1p cannot be applied safely."
            )

        numerical_data[feature] = np.log1p(
            numerical_data[feature]
        )

        print(f"   Applied log1p: {feature}")

    # --------------------------------------------------------
    # Step 5: Standardize numerical features
    # --------------------------------------------------------

    print("\n5. Standardizing numerical features...")

    scaler = StandardScaler()

    scaled_values = scaler.fit_transform(numerical_data)

    numerical_features = pd.DataFrame(
        scaled_values,
        columns=[
            f"numeric__{feature}"
            for feature in NUMERIC_FEATURES
        ],
        index=df.index,
    )

    # --------------------------------------------------------
    # Step 6: Encode binary categorical variables
    # --------------------------------------------------------

    print("\n6. Encoding categorical variables...")

    categorical_features = pd.DataFrame(index=df.index)

    # One column per binary variable.
    categorical_features["sex_M"] = (
        df["sex"] == "M"
    ).astype(int)

    categorical_features["bclc_stage_B"] = (
        df["bclc_stage"] == "B"
    ).astype(int)

    categorical_features["child_pugh_B"] = (
        df["child_pugh_class"] == "B"
    ).astype(int)

    # --------------------------------------------------------
    # Step 7: Encode multiple aetiologies
    # --------------------------------------------------------

    print("\n7. Encoding multiple aetiologies...")

    etiology_features = pd.DataFrame(index=df.index)

    for category in ETIOLOGY_CATEGORIES:

        column_name = f"etiology_{category}"

        etiology_features[column_name] = df["etiologies"].apply(
            lambda values: int(category in values)
        )

    print(
        "   Aetiology categories:",
        ETIOLOGY_CATEGORIES,
    )

    # --------------------------------------------------------
    # Step 8: Combine the feature matrix
    # --------------------------------------------------------

    print("\n8. Combining the feature matrix...")

    feature_matrix = pd.concat(
        [
            numerical_features,
            categorical_features,
            etiology_features,
        ],
        axis=1,
    )

    # Patient ID is retained for matching, not used as a feature.
    feature_matrix.insert(
        0,
        "patient_id",
        df["patient_id"].values,
    )

    # --------------------------------------------------------
    # Step 9: Validate the prepared matrix
    # --------------------------------------------------------

    print("\n9. Validating the prepared matrix...")

    model_features = feature_matrix.drop(
        columns=["patient_id"]
    )

    if model_features.isna().any().any():
        raise ValueError(
            "Missing values found in the prepared feature matrix."
        )

    if not np.isfinite(
        model_features.to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Non-finite values found in the prepared feature matrix."
        )

    if feature_matrix["patient_id"].duplicated().any():
        raise ValueError(
            "Duplicate patient IDs in the prepared feature matrix."
        )

    expected_feature_count = (
        len(NUMERIC_FEATURES)
        + 3
        + len(ETIOLOGY_CATEGORIES)
    )

    if len(model_features.columns) != expected_feature_count:
        raise ValueError(
            "Unexpected feature count. "
            f"Expected {expected_feature_count}, "
            f"got {len(model_features.columns)}."
        )

    # --------------------------------------------------------
    # Step 10: Create baseline clinical reference file
    # --------------------------------------------------------

    reference_columns = (
        ["patient_id"]
        + NUMERIC_FEATURES
        + [
            "sex",
            "bclc_stage",
            "child_pugh_class",
        ]
    )

    clinical_reference = df[reference_columns].copy()

    clinical_reference["etiologies"] = df["etiologies"].apply(
        lambda values: "|".join(values)
    )

    # --------------------------------------------------------
    # Step 11: Save files
    # --------------------------------------------------------

    print("\n10. Saving output files...")

    feature_matrix.to_csv(
        FEATURES_FILE,
        index=False,
    )

    clinical_reference.to_csv(
        REFERENCE_FILE,
        index=False,
    )

    # --------------------------------------------------------
    # Step 12: Display summary
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("FEATURE PREPARATION COMPLETED")
    print("=" * 60)

    print(f"Patients: {len(feature_matrix)}")
    print(f"Features: {len(model_features.columns)}")
    print(
        "Missing values:",
        int(model_features.isna().sum().sum()),
    )

    print("\nPrepared features:")

    for feature in model_features.columns:
        print(f"  - {feature}")

    print("\nSaved files:")
    print(f"   {FEATURES_FILE}")
    print(f"   {REFERENCE_FILE}")

    print("\nFeature matrix preview:")
    print(feature_matrix.head().to_string(index=False))


if __name__ == "__main__":
    main()
