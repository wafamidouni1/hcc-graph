from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
from lifelines import KaplanMeierFitter


ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = ROOT / "data" / "processed" / "community_outcomes_primary.csv"
TABLE_FILE = ROOT / "results" / "tables" / "community_outcomes.csv"
FIGURE_FILE = ROOT / "results" / "figures" / "km_by_community.png"

RESPONSE_CATEGORIES = ["Viable", "Nonviable", "Equivocal"]


def main():
    df = pd.read_csv(INPUT_FILE)

    required = {
        "patient_id",
        "community",
        "initial_response",
        "death",
        "survival_days",
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    if df["patient_id"].duplicated().any():
        raise ValueError("Duplicate patient IDs found.")

    if df[list(required)].isnull().any().any():
        raise ValueError("Missing values found in required columns.")

    if not set(df["death"].unique()).issubset({0, 1}):
        raise ValueError("Death must be coded as 0 or 1.")

    if (df["survival_days"] < 0).any():
        raise ValueError("Negative survival times found.")

    df["death"] = df["death"].astype(int)

    TABLE_FILE.parent.mkdir(parents=True, exist_ok=True)
    FIGURE_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Build community-level outcome table.
    rows = []

    for community, group in df.groupby("community"):
        n = len(group)
        deaths = int(group["death"].sum())

        row = {
            "community": int(community),
            "n": n,
        }

        for response in RESPONSE_CATEGORIES:
            count = int((group["initial_response"] == response).sum())
            row[f"{response.lower()}_n"] = count
            row[f"{response.lower()}_pct"] = round(
                100 * count / n, 2
            )

        row["deaths"] = deaths
        row["death_pct"] = round(100 * deaths / n, 2)

        kmf = KaplanMeierFitter()
        kmf.fit(
            durations=group["survival_days"],
            event_observed=group["death"],
        )

        median = kmf.median_survival_time_
        row["median_km_survival_days"] = (
            round(float(median), 2)
            if pd.notna(median)
            else None
        )

        rows.append(row)

    outcomes = pd.DataFrame(rows).sort_values("community")
    outcomes.to_csv(TABLE_FILE, index=False)

    # Plot Kaplan-Meier survival curves.
    fig, ax = plt.subplots(figsize=(12, 8))

    for community, group in df.groupby("community"):
        kmf = KaplanMeierFitter()
        kmf.fit(
            durations=group["survival_days"],
            event_observed=group["death"],
            label=f"Community {community} (n={len(group)})",
        )

        kmf.plot_survival_function(
            ax=ax,
            ci_show=False,
            show_censors=True,
        )

    ax.set_title("Overall Survival by Primary Louvain Community")
    ax.set_xlabel("Days from first TACE")
    ax.set_ylabel("Overall survival probability")
    ax.set_ylim(0, 1.02)
    ax.grid(True, alpha=0.3)
    ax.legend(title="Community", fontsize=8)
    fig.tight_layout()

    fig.savefig(FIGURE_FILE, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print("\nCOMMUNITY OUTCOMES")
    print(outcomes.to_string(index=False))

    print(f"\nPatients analysed: {len(df)}")
    print(f"Communities: {df['community'].nunique()}")
    print(f"Total deaths: {int(df['death'].sum())}")
    print(f"\nSaved table: {TABLE_FILE.relative_to(ROOT)}")
    print(f"Saved figure: {FIGURE_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
