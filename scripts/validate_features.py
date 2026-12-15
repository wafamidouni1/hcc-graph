
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# 1. FILE PATHS
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

FEATURES_FILE = (
    ROOT / "data" / "processed" / "patient_features.csv"
)

REFERENCE_FILE = (
    ROOT / "data" / "processed" / "patient_clinical_reference.csv"
)


# ============================================================
# 2. EXPECTED FEATURES
# ============================================================

NUMERIC_FEATURES = [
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

BINARY_FEATURES = [
    "sex_M",
    "bclc_stage_B",
    "child_pugh_B",
]

ETIOLOGY_FEATURES = [
    "etiology_Alcoholic",
    "etiology_Cryptogenic",
    "etiology_HBV",
    "etiology_HCV",
]

EXPECTED_FEATURES = (
    NUMERIC_FEATURES
    + BINARY_FEATURES
    + ETIOLOGY_FEATURES
)


# ============================================================
# 3. MAIN VALIDATION
# ============================================================

def main():

    print("=" * 60)
    print("HCC GRAPH - FEATURE MATRIX VALIDATION")
    print("=" * 60)

    # --------------------------------------------------------
    # Step 1: Load files
    # --------------------------------------------------------

    print("\n1. Loading prepared files...")

    if not FEATURES_FILE.exists():
        raise FileNotFoundError(
            f"Feature file not found: {FEATURES_FILE}"
        )

    if not REFERENCE_FILE.exists():
        raise FileNotFoundError(
            f"Clinical reference file not found: {REFERENCE_FILE}"
        )

    features_df = pd.read_csv(FEATURES_FILE)
    reference_df = pd.read_csv(REFERENCE_FILE)

    print("   Feature matrix loaded.")
    print("   Clinical reference loaded.")

    # --------------------------------------------------------
    # Step 2: Dataset dimensions
    # --------------------------------------------------------

    print("\n2. Dataset dimensions")

    print("Patients:", len(features_df))
    print("Columns including patient_id:", features_df.shape[1])
    print("Actual model features:", features_df.shape[1] - 1)

    if len(features_df) != 233:
        print(
            "WARNING: The number of patients is not 233. "
            "Check whether the local database has changed."
        )

    # --------------------------------------------------------
    # Step 3: Check expected columns
    # --------------------------------------------------------

    print("\n3. Checking expected features...")

    actual_features = [
        column
        for column in features_df.columns
        if column != "patient_id"
    ]

    missing_features = sorted(
        set(EXPECTED_FEATURES) - set(actual_features)
    )

    unexpected_features = sorted(
        set(actual_features) - set(EXPECTED_FEATURES)
    )

    if missing_features:
        raise ValueError(
            f"Missing expected features: {missing_features}"
        )

    if unexpected_features:
        raise ValueError(
            f"Unexpected features: {unexpected_features}"
        )

    print("   All 16 expected features are present.")
    print("   No unexpected features.")

    # --------------------------------------------------------
    # Step 4: Patient ID validation
    # --------------------------------------------------------

    print("\n4. Patient ID validation")

    print(
        "Unique patient IDs:",
        features_df["patient_id"].nunique(),
    )

    print(
        "Duplicate IDs:",
        features_df["patient_id"].duplicated().sum(),
    )

    if features_df["patient_id"].isna().any():
        raise ValueError("Missing patient IDs found.")

    if features_df["patient_id"].duplicated().any():
        raise ValueError("Duplicate patient IDs found.")

    if set(features_df["patient_id"]) != set(
        reference_df["patient_id"]
    ):
        raise ValueError(
            "Patient IDs do not match between the two CSV files."
        )

    # --------------------------------------------------------
    # Step 5: Missing values
    # --------------------------------------------------------

    print("\n5. Missing values")

    missing_count = int(
        features_df[EXPECTED_FEATURES].isna().sum().sum()
    )

    print("Total missing feature values:", missing_count)

    if missing_count > 0:
        raise ValueError("Missing feature values detected.")

    # --------------------------------------------------------
    # Step 6: Numerical feature statistics
    # --------------------------------------------------------

    print("\n6. Numerical feature statistics")

    numerical_df = features_df[NUMERIC_FEATURES]

    print(
        numerical_df.describe().round(3).to_string()
    )

    # StandardScaler should produce approximately zero means
    # and unit standard deviations.
    means = numerical_df.mean()
    standard_deviations = numerical_df.std(ddof=0)

    if not np.allclose(
        means.to_numpy(),
        0,
        atol=1e-8,
    ):
        raise ValueError(
            "Numerical features are not centred around zero."
        )

    if not np.allclose(
        standard_deviations.to_numpy(),
        1,
        atol=1e-8,
    ):
        raise ValueError(
            "Numerical features do not have unit population variance."
        )

    print("\n   Numerical standardization: PASSED")

    # --------------------------------------------------------
    # Step 7: Finite values
    # --------------------------------------------------------

    print("\n7. Finite values")

    finite_values = np.isfinite(
        features_df[EXPECTED_FEATURES].to_numpy(dtype=float)
    ).all()

    print(finite_values)

    if not finite_values:
        raise ValueError(
            "Infinite or non-finite values detected."
        )

    # --------------------------------------------------------
    # Step 8: Binary categorical encoding
    # --------------------------------------------------------

    print("\n8. Binary categorical encoding")

    for column in BINARY_FEATURES + ETIOLOGY_FEATURES:

        values = set(
            features_df[column].dropna().unique()
        )

        if not values.issubset({0, 1}):
            raise ValueError(
                f"{column} contains values other than 0 and 1: "
                f"{values}"
            )

        print(
            f"   {column}: "
            f"{int(features_df[column].sum())} patients with value 1"
        )

    # --------------------------------------------------------
    # Step 9: Aetiology encoding
    # --------------------------------------------------------

    print("\n9. Aetiology encoding")

    etiology_counts = features_df[
        ETIOLOGY_FEATURES
    ].sum(axis=1)

    print(
        "Patients with no recorded aetiology:",
        int((etiology_counts == 0).sum()),
    )

    print(
        "Patients with one aetiology:",
        int((etiology_counts == 1).sum()),
    )

    print(
        "Patients with multiple aetiologies:",
        int((etiology_counts > 1).sum()),
    )

    if (etiology_counts == 0).any():
        raise ValueError(
            "Some patients have no recorded aetiology."
        )

    # --------------------------------------------------------
    # Step 10: Constant features
    # --------------------------------------------------------

    print("\n10. Constant features")

    constant_features = [
        column
        for column in EXPECTED_FEATURES
        if features_df[column].nunique() <= 1
    ]

    print(
        constant_features
        if constant_features
        else "None"
    )

    if constant_features:
        raise ValueError(
            f"Constant features detected: {constant_features}"
        )

    # --------------------------------------------------------
    # Step 11: Check for outcome leakage
    # --------------------------------------------------------

    print("\n11. Checking for outcome leakage")

    forbidden_terms = [
        "death",
        "survival",
        "progression",
        "response",
        "tace_number",
        "reached_nonviable",
    ]

    suspicious_features = [
        column
        for column in actual_features
        if any(
            term in column.lower()
            for term in forbidden_terms
        )
    ]

    print(
        suspicious_features
        if suspicious_features
        else "No outcome variables found in model features."
    )

    if suspicious_features:
        raise ValueError(
            "Potential outcome leakage detected."
        )

    # --------------------------------------------------------
    # Step 12: Final result
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("FEATURE MATRIX VALIDATION COMPLETED")
    print("=" * 60)

    print("Patients:", len(features_df))
    print("Model features:", len(EXPECTED_FEATURES))
    print("Missing values:", missing_count)
    print("Duplicate patient IDs: 0")
    print("Non-finite values: 0")
    print("Constant features: 0")
    print("Outcome leakage: Not detected")

    print("\nVALIDATION PASSED")


if __name__ == "__main__":
    main()
