
# ============================================
# HCC-Graph Project
# Role 2: Clinical Analysis
# Statistical Significance Testing
# ============================================

from pathlib import Path

import numpy as np
import pandas as pd

from scipy.stats import (
    chi2_contingency,
    fisher_exact,
    MonteCarloMethod
)


# ============================================
# 1. Project configuration
# ============================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TABLES_DIR = PROJECT_ROOT / "results" / "tables"

ALPHA = 0.05


# ============================================
# 2. Clinical variables to investigate
# ============================================

clinical_variables = {
    "BCLC stage": "response_by_bclc.csv",
    "Child-Pugh class": "response_by_child_pugh.csv",
    "Tumor number": "response_by_tumor_count.csv",
    "Tumor size": "response_by_tumor_size.csv",
    "AFP level": "response_by_afp.csv"
}

results = []


# ============================================
# 3. Statistical hypothesis testing
# ============================================

for variable, filename in clinical_variables.items():

    df = pd.read_csv(TABLES_DIR / filename)

    # Binary outcome:
    # Nonviable versus all other responses

    df["Other_response"] = (
        df["Equivocal"] + df["Viable"]
    )

    contingency_table = df[
        ["Nonviable", "Other_response"]
    ].to_numpy()

    if contingency_table.sum() != 233:
        raise ValueError(
            f"Unexpected patient count for {variable}"
        )

    # Check expected frequencies
    chi2, p_value, dof, expected = chi2_contingency(
        contingency_table,
        correction=False
    )

    # Select appropriate statistical test
    if contingency_table.shape == (2, 2):

        _, p_value = fisher_exact(
            contingency_table
        )

        test_name = "Fisher's exact test"

    elif (expected < 5).any():

        test_result = chi2_contingency(
            contingency_table,
            correction=False,
            method=MonteCarloMethod(
                n_resamples=100000,
                rng=np.random.default_rng(42)
            )
        )

        p_value = test_result.pvalue

        test_name = "Monte Carlo chi-square"

    else:

        test_name = "Pearson chi-square"

    # Effect size: Cramer's V
    n = contingency_table.sum()

    rows, columns = contingency_table.shape

    cramers_v = np.sqrt(
        chi2 / (n * min(rows - 1, columns - 1))
    )

    results.append({
        "Clinical_variable": variable,
        "Patients": n,
        "Test": test_name,
        "P_value": p_value,
        "Cramers_V": cramers_v
    })


# ============================================
# 4. Multiple testing correction
# ============================================

results_df = pd.DataFrame(results)

# Holm correction for five comparisons
p_values = results_df["P_value"].to_numpy()

order = np.argsort(p_values)

m = len(p_values)

adjusted_sorted = np.maximum.accumulate(
    p_values[order] * (m - np.arange(m))
)

adjusted = np.empty(m)

adjusted[order] = np.minimum(
    adjusted_sorted, 1.0
)

results_df["Adjusted_P_value"] = adjusted

results_df["Significant_unadjusted"] = (
    results_df["P_value"] < ALPHA
)

results_df["Significant_adjusted"] = (
    results_df["Adjusted_P_value"] < ALPHA
)


# ============================================
# 5. Display statistical results
# ============================================

print("\nSTATISTICAL SIGNIFICANCE ANALYSIS")
print("=" * 75)

print(
    results_df.round(4).to_string(index=False)
)

print("\nSignificance threshold: 0.05")
print("Multiple testing correction: Holm")

print(
    "\nEtiology excluded from significance testing "
    "because patients may belong to multiple "
    "etiology groups."
)


# ============================================
# 6. Save statistical results
# ============================================

output_file = (
    TABLES_DIR / "statistical_significance.csv"
)

results_df.to_csv(
    output_file,
    index=False
)

print(f"\nResults saved to: {output_file}")

print("\nStatistical analysis completed!")
