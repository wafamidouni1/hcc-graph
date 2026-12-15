
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from scipy.stats import chi2_contingency, random_table
from lifelines import KaplanMeierFitter
from lifelines.statistics import multivariate_logrank_test


# ============================================================
# HCC GRAPH - SENSITIVITY COMMUNITY OUTCOME ANALYSIS
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data" / "processed"

INPUT_FILE = DATA_DIR / "community_outcomes_sensitivity.csv"

# Separate sensitivity output directories
OUTPUT_DIR = ROOT / "outputs" / "sensitivity"
TABLE_DIR = DATA_DIR / "sensitivity"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TABLE_DIR.mkdir(parents=True, exist_ok=True)

N_SIMULATIONS = 20_000
RANDOM_SEED = 42


# ============================================================
# 1. MONTE CARLO CHI-SQUARE TEST
# ============================================================

def monte_carlo_chi_square(table, simulations=N_SIMULATIONS):
    """
    Monte Carlo chi-square test using random contingency
    tables with fixed row and column margins.
    """

    observed = table.to_numpy(dtype=int)

    # Remove rows and columns with zero totals
    observed = observed[observed.sum(axis=1) > 0]
    observed = observed[:, observed.sum(axis=0) > 0]

    if observed.shape[0] < 2 or observed.shape[1] < 2:
        return np.nan, np.nan

    chi2_observed = chi2_contingency(
        observed,
        correction=False
    )[0]

    rng = np.random.default_rng(RANDOM_SEED)

    simulated_tables = random_table.rvs(
        observed.sum(axis=1),
        observed.sum(axis=0),
        size=simulations,
        random_state=rng
    )

    simulated_statistics = np.array([
        chi2_contingency(
            simulated,
            correction=False
        )[0]
        for simulated in simulated_tables
    ])

    exceedances = np.sum(
        simulated_statistics >= chi2_observed
    )

    p_value = (exceedances + 1) / (simulations + 1)

    return chi2_observed, p_value


# ============================================================
# 2. COMMUNITY VS CATEGORICAL OUTCOME
# ============================================================

def save_contingency_analysis(data, outcome, filename):
    """
    Create community-by-outcome tables and run a
    Monte Carlo chi-square test.
    """

    table = pd.crosstab(
        data["community"],
        data[outcome],
        dropna=True
    )

    chi2, p_value = monte_carlo_chi_square(table)

    print("\n" + "=" * 60)
    print(f"COMMUNITY VS {outcome.upper()}")
    print("=" * 60)

    print("\nPatient counts:")
    print(table)

    percentages = table.div(
        table.sum(axis=1),
        axis=0
    ) * 100

    print("\nRow percentages:")
    print(percentages.round(1))

    print(f"\nMonte Carlo chi-square statistic: {chi2:.4f}")
    print(f"Monte Carlo p-value: {p_value:.5f}")

    # Save tables in sensitivity directory
    table.to_csv(
        TABLE_DIR / f"{filename}_counts.csv"
    )

    percentages.to_csv(
        TABLE_DIR / f"{filename}_percentages.csv"
    )

    results = pd.DataFrame([{
        "outcome": outcome,
        "chi_square": chi2,
        "monte_carlo_p_value": p_value,
        "simulations": N_SIMULATIONS,
        "patients": int(table.to_numpy().sum()),
        "communities": int(table.shape[0])
    }])

    results.to_csv(
        TABLE_DIR / f"{filename}_test.csv",
        index=False
    )

    return table, percentages, results


# ============================================================
# 3. KAPLAN-MEIER OVERALL SURVIVAL ANALYSIS
# ============================================================

def analyse_overall_survival(data):
    """
    Kaplan-Meier overall survival curves and
    an overall multivariate log-rank test.
    """

    survival_data = data.dropna(
        subset=["community", "survival_days", "death"]
    ).copy()

    survival_data["survival_days"] = pd.to_numeric(
        survival_data["survival_days"],
        errors="coerce"
    )

    survival_data["death"] = pd.to_numeric(
        survival_data["death"],
        errors="coerce"
    )

    survival_data = survival_data.dropna(
        subset=["survival_days", "death"]
    )

    survival_data = survival_data[
        (survival_data["survival_days"] > 0)
        & (survival_data["death"].isin([0, 1]))
    ]

    print("\n" + "=" * 60)
    print("OVERALL SURVIVAL ANALYSIS")
    print("=" * 60)

    print("Patients included:", len(survival_data))

    kmf = KaplanMeierFitter()

    plt.figure(figsize=(12, 8))

    median_results = []

    for community in sorted(
        survival_data["community"].unique()
    ):

        group = survival_data[
            survival_data["community"] == community
        ]

        kmf.fit(
            durations=group["survival_days"],
            event_observed=group["death"],
            label=f"Community {community} (n={len(group)})"
        )

        kmf.plot_survival_function(
            ci_show=False,
            linewidth=1.8
        )

        median_results.append({
            "community": community,
            "patients": len(group),
            "deaths": int(group["death"].sum()),
            "median_km_survival_days": kmf.median_survival_time_
        })

    plt.title(
        "Kaplan-Meier Overall Survival by Sensitivity Community"
    )
    plt.xlabel("Days since first TACE")
    plt.ylabel("Overall survival probability")
    plt.ylim(0, 1.02)
    plt.grid(alpha=0.25)

    plt.legend(
        title="Sensitivity communities",
        bbox_to_anchor=(1.02, 1),
        loc="upper left"
    )

    plt.tight_layout()

    # Save plot in sensitivity output directory
    plot_file = OUTPUT_DIR / "kaplan_meier_overall_survival.png"

    plt.savefig(
        plot_file,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    median_df = pd.DataFrame(median_results)

    median_df.to_csv(
        TABLE_DIR / "community_km_survival.csv",
        index=False
    )

    # Overall log-rank test across all communities
    logrank = multivariate_logrank_test(
        survival_data["survival_days"],
        survival_data["community"],
        event_observed=survival_data["death"]
    )

    print("\nOverall log-rank test")
    print("---------------------")
    print(f"Test statistic: {logrank.test_statistic:.4f}")
    print(f"P-value: {logrank.p_value:.6f}")

    logrank_df = pd.DataFrame([{
        "test": "Multivariate log-rank",
        "test_statistic": logrank.test_statistic,
        "p_value": logrank.p_value,
        "patients": len(survival_data),
        "communities": survival_data["community"].nunique()
    }])

    logrank_df.to_csv(
        TABLE_DIR / "overall_survival_logrank.csv",
        index=False
    )

    print("\nKaplan-Meier median survival by community:")
    print(median_df.to_string(index=False))

    print(f"\nSurvival plot saved to: {plot_file}")

    return median_df, logrank_df


# ============================================================
# 4. MAIN
# ============================================================

def main():

    print("=" * 60)
    print("HCC GRAPH - SENSITIVITY COMMUNITY OUTCOME ANALYSIS")
    print("=" * 60)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    data = pd.read_csv(INPUT_FILE)

    required_columns = [
        "patient_id",
        "community",
        "initial_response",
        "death",
        "survival_days",
        "progression"
    ]

    missing = [
        column for column in required_columns
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    # Validate patient records
    if data["patient_id"].duplicated().any():
        raise ValueError("Duplicate patient IDs found.")

    if len(data) != 233:
        raise ValueError(
            f"Expected 233 patients, found {len(data)}."
        )

    # Convert outcome and community columns
    data["community"] = pd.to_numeric(
        data["community"],
        errors="coerce"
    )

    data["death"] = pd.to_numeric(
        data["death"],
        errors="coerce"
    )

    data["progression"] = pd.to_numeric(
        data["progression"],
        errors="coerce"
    )

    if data["community"].isna().any():
        raise ValueError("Missing or invalid community assignments.")

    if data["community"].nunique() != 10:
        raise ValueError(
            "Expected 10 sensitivity communities."
        )

    print("\nDataset overview")
    print("----------------")
    print("Rows:", len(data))
    print("Unique patients:", data["patient_id"].nunique())
    print("Communities:", data["community"].nunique())

    print("\nCommunity sizes:")
    print(
        data.groupby("community")["patient_id"]
        .nunique()
        .sort_index()
    )

    # --------------------------------------------------------
    # INITIAL TACE RESPONSE
    # --------------------------------------------------------

    response_data = data.dropna(
        subset=["community", "initial_response"]
    ).copy()

    response_table, response_percentages, response_test = (
        save_contingency_analysis(
            response_data,
            "initial_response",
            "community_initial_response"
        )
    )

    # --------------------------------------------------------
    # PROGRESSION
    # --------------------------------------------------------

    progression_data = data.dropna(
        subset=["community", "progression"]
    ).copy()

    progression_table, progression_percentages, progression_test = (
        save_contingency_analysis(
            progression_data,
            "progression",
            "community_progression"
        )
    )

    # --------------------------------------------------------
    # OVERALL SURVIVAL
    # --------------------------------------------------------

    survival_medians, survival_test = analyse_overall_survival(
        data
    )

    # --------------------------------------------------------
    # SUMMARY OF TESTS
    # --------------------------------------------------------

    summary = pd.concat(
        [response_test, progression_test],
        ignore_index=True
    )

    summary.to_csv(
        TABLE_DIR / "community_outcome_test_summary.csv",
        index=False
    )

    print("\n" + "=" * 60)
    print("SENSITIVITY ANALYSIS COMPLETED")
    print("=" * 60)

    print("\nContingency test summary:")
    print(summary.to_string(index=False))

    print("\nSurvival log-rank result:")
    print(survival_test.to_string(index=False))

    print("\nOutput files saved in:")
    print("Tables:", TABLE_DIR)
    print("Plots:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
