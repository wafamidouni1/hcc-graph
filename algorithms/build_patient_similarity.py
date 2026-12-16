
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.neighbors import NearestNeighbors

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"

K = 5

MODELS = {
    "primary": DATA / "patient_features_primary.csv",
    "sensitivity": DATA / "patient_features_sensitivity.csv",
}


def build_knn(file_path, model_name):
    print(f"\nProcessing {model_name.upper()} model...")

    df = pd.read_csv(file_path, dtype={"patient_id": str})

    if df["patient_id"].duplicated().any():
        raise ValueError("Duplicate patient IDs found.")

    patient_ids = df["patient_id"].tolist()
    feature_df = df.drop(columns=["patient_id"])

    X = feature_df.to_numpy(dtype=float)

    if not np.isfinite(X).all():
        raise ValueError("Non-finite feature values found.")

    if len(df) <= K:
        raise ValueError("Not enough patients for selected k.")

    # Find the 5 nearest neighbours, plus the patient itself.
    model = NearestNeighbors(
        n_neighbors=K + 1,
        metric="euclidean",
        algorithm="brute"
    )

    model.fit(X)

    distances, indices = model.kneighbors(X)

    directed_edges = []
    selected_pairs = {}

    # Each patient selects its five nearest other patients.
    for i, patient_id in enumerate(patient_ids):

        for distance, neighbour_index in zip(
            distances[i][1:],
            indices[i][1:]
        ):
            neighbour_id = patient_ids[neighbour_index]

            similarity = 1.0 / (1.0 + float(distance))

            directed_edges.append({
                "source_patient_id": patient_id,
                "target_patient_id": neighbour_id,
                "distance": float(distance),
                "similarity": similarity,
                "model": model_name
            })

            # Store each undirected pair only once.
            pair = tuple(sorted([patient_id, neighbour_id]))

            selected_pairs.setdefault(pair, set()).add(
                patient_id
            )

    # Build the union kNN graph.
    # A pair is included if either patient selected the other.
    undirected_edges = []

    for (patient_a, patient_b), selectors in selected_pairs.items():

        i = patient_ids.index(patient_a)
        j = patient_ids.index(patient_b)

        distance = float(
            np.linalg.norm(X[i] - X[j])
        )

        similarity = 1.0 / (1.0 + distance)

        mutual = (
            patient_a in selectors
            and patient_b in selectors
        )

        undirected_edges.append({
            "patient_id_1": patient_a,
            "patient_id_2": patient_b,
            "distance": distance,
            "similarity": similarity,
            "mutual_knn": mutual,
            "model": model_name
        })

    directed_df = pd.DataFrame(directed_edges)
    undirected_df = pd.DataFrame(undirected_edges)

    directed_file = DATA / f"knn_directed_{model_name}.csv"
    undirected_file = DATA / f"knn_edges_{model_name}.csv"

    directed_df.to_csv(directed_file, index=False)
    undirected_df.to_csv(undirected_file, index=False)

    print("Patients:", len(patient_ids))
    print("Features:", X.shape[1])
    print("K:", K)
    print("Directed neighbour links:", len(directed_df))
    print("Unique undirected edges:", len(undirected_df))
    print(
        "Mutual kNN edges:",
        int(undirected_df["mutual_knn"].sum())
    )
    print(
        "Mean similarity:",
        round(undirected_df["similarity"].mean(), 4)
    )
    print(
        "Minimum similarity:",
        round(undirected_df["similarity"].min(), 4)
    )
    print(
        "Maximum similarity:",
        round(undirected_df["similarity"].max(), 4)
    )

    print("Saved:", directed_file.name)
    print("Saved:", undirected_file.name)


def main():
    print("=" * 60)
    print("HCC GRAPH - PATIENT kNN SIMILARITY")
    print("=" * 60)

    for model_name, file_path in MODELS.items():

        if not file_path.exists():
            raise FileNotFoundError(file_path)

        build_knn(file_path, model_name)

    print("\nPATIENT SIMILARITY COMPLETED")


if __name__ == "__main__":
    main()
