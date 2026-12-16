
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, kruskal


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

CLINICAL_FILE = ROOT / "data/processed/patient_clinical_reference.csv"

MODELS = {
    "primary": ROOT / "data/processed/community_outcomes_primary.csv",
    "sensitivity": ROOT / "data/processed/community_outcomes_sensitivity.csv",
}

OUTPUT_DIR = ROOT / "data/processed/clinical_comparison"

N_PERMUTATIONS = 20000
RANDOM_SEED = 42

CATEGORICAL_VARIABLES = [
    "bclc_stage",
    "child_pugh_class",
]

CONTINUOUS_VARIABLES = [
    "albumin_g_dl",
    "bilirubin_mg_dl",
    "inr",
]


# ============================================================
# MONTE CARLO CHI-SQUARE TEST
# Preserves community sizes and category frequencies.
# ============================================================

def monte_carlo_chi_square(table, rng):

    observed = table.to_numpy(dtype=int)

    chi2_observed = chi2_contingency(
        observed, correction=False
    )[0]

    row_totals = observed.sum(axis=1)
    column_totals = observed.sum(axis=0)
    total = observed.sum()

    expected = np.outer(row_totals, column_totals) / total

    # Repeat the test only when the table is valid.
    if np.any(expected == 0):
        return chi2_observed, np.nan

    # Preserve the original community sizes and category counts.
    community_labels = np.repeat(
        np.arange(len(row_totals)), row_totals
    )

    category_labels = np.repeat(
        np.arange(len(column_totals)), column_totals
    )

    extreme = 0

    for _ in range(N_PERMUTATIONS):

        shuffled = rng.permutation(community_labels)

        simulated = np.zeros_like(observed)

        np.add.at(
            simulated,
            (shuffled, category_labels),
            1
        )

        statistic = np.sum(
            (simulated - expected) ** 2 / expected
        )

        if statistic >= chi2_observed:
            extreme += 1

    p_value = (extreme + 1) / (N_PERMUTATIONS + 1)

    return chi2_observed, p_value


# ============================================================
# DATA VALIDATION
# ============================================================

def load_data():

    clinical = pd.read_csv(CLINICAL_FILE)

    required_clinical = [
        "patient_id",
        *CATEGORICAL_VARIABLES,
        *CONTINUOUS_VARIABLES,
    ]

    missing_columns = set(required_clinical) - set(clinical.columns)

    if missing_columns:
        raise ValueError(
            f"Missing clinical columns: {missing_columns}"
        )

    if clinical["patient_id"].duplicated().any():
        raise ValueError("Duplicate patient IDs in clinical file.")

    if clinical[required_clinical].isna().any().any():
        raise ValueError("Missing values in required clinical data.")

    return clinical


# ============================================================
# CATEGORICAL ANALYSIS
# ============================================================

def analyze_categorical(df, variable, output_dir, rng):

    table = pd.crosstab(
        df["community"],
        df[variable]
    )

    # Counts
    table.to_csv(
        output_dir / f"{variable}_counts.csv"
    )

    # Percentages within each community
    percentages = table.div(
        table.sum(axis=1), axis=0
    ) * 100

    percentages.to_csv(
        output_dir / f"{variable}_percentages.csv"
    )

    statistic, p_value = monte_carlo_chi_square(
        table, rng
    )

    result = pd.DataFrame([{
        "variable": variable,
        "test": "Monte Carlo chi-square",
        "chi_square": statistic,
        "p_value": p_value,
        "permutations": N_PERMUTATIONS,
        "patients": len(df),
        "communities": df["community"].nunique(),
    }])

    result.to_csv(
        output_dir / f"{variable}_test.csv",
        index=False
    )

    print(f"\n{variable.upper()}")
    print("\nCounts:")
    print(table)

    print("\nPercentages:")
    print(percentages.round(1))

    print(
        f"\nChi-square = {statistic:.4f}, "
        f"Monte Carlo p = {p_value:.5f}"
    )

    return result


# ============================================================
# CONTINUOUS ANALYSIS
# ============================================================

def analyze_continuous(df, variable, output_dir):

    groups = []

    rows = []

    for community, group in df.groupby("community", sort=True):

        values = group[variable].dropna()

        groups.append(values.to_numpy())

        q1 = values.quantile(0.25)
        median = values.median()
        q3 = values.quantile(0.75)

        rows.append({
            "community": community,
            "n": len(values),
            "median": median,
            "q1": q1,
            "q3": q3,
            "median_iqr": f"{median:.3f} ({q1:.3f}-{q3:.3f})",
        })

    summary = pd.DataFrame(rows)

    summary.to_csv(
        output_dir / f"{variable}_summary.csv",
        index=False
    )

    statistic, p_value = kruskal(*groups)

    result = pd.DataFrame([{
        "variable": variable,
        "test": "Kruskal-Wallis",
        "statistic": statistic,
        "p_value": p_value,
        "patients": len(df),
        "communities": df["community"].nunique(),
    }])

    result.to_csv(
        output_dir / f"{variable}_test.csv",
        index=False
    )

    print(f"\n{variable.upper()}")
    print(summary.to_string(index=False))

    print(
        f"\nKruskal-Wallis H = {statistic:.4f}, "
        f"p = {p_value:.5f}"
    )

    return result


# ============================================================
# ANALYZE ONE MODEL
# ============================================================

def analyze_model(clinical, model, outcomes_file):

    print("\n" + "=" * 65)
    print(f"ANALYSING {model.upper()} COMMUNITIES")
    print("=" * 65)

    outcomes = pd.read_csv(outcomes_file)

    required = ["patient_id", "community"]

    if not set(required).issubset(outcomes.columns):
        raise ValueError(
            f"{model}: missing patient_id or community column."
        )

    if outcomes["patient_id"].duplicated().any():
        raise ValueError(
            f"{model}: duplicate patient IDs."
        )

    if outcomes["community"].isna().any():
        raise ValueError(
            f"{model}: missing community assignments."
        )

    if set(outcomes["patient_id"]) != set(clinical["patient_id"]):
        raise ValueError(
            f"{model}: patient IDs do not match clinical data."
        )

    df = clinical.merge(
        outcomes[["patient_id", "community"]],
        on="patient_id",
        how="inner",
        validate="one_to_one"
    )

    output_dir = OUTPUT_DIR / model
    output_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(RANDOM_SEED)

    all_results = []

    print("\nPatients:", len(df))
    print("Communities:", df["community"].nunique())
    print("\nCommunity sizes:")
    print(df["community"].value_counts().sort_index())

    for variable in CATEGORICAL_VARIABLES:

        result = analyze_categorical(
            df, variable, output_dir, rng
        )

        all_results.append(result)

    for variable in CONTINUOUS_VARIABLES:

        result = analyze_continuous(
            df, variable, output_dir
        )

        all_results.append(result)

    combined = pd.concat(
        all_results,
        ignore_index=True
    )

    combined.to_csv(
        output_dir / "clinical_test_summary.csv",
        index=False
    )

    print("\nSaved results to:", output_dir)


# ============================================================
# MAIN
# ============================================================

def main():

    clinical = load_data()

    for model, outcomes_file in MODELS.items():

        if not outcomes_file.exists():
            raise FileNotFoundError(outcomes_file)

        analyze_model(
            clinical,
            model,
            outcomes_file
        )

    print("\n" + "=" * 65)
    print("CLINICAL COMMUNITY ANALYSIS COMPLETED")
    print("=" * 65)


if __name__ == "__main__":
    main()
