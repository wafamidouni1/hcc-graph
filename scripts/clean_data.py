"""
Clean the WAW-TACE clinical data and CT metadata into graph-ready CSV files.

Input  (data/raw/):
    clinical_data_wawtace_v2_15_07_2024.xlsx
    ct_hcc_metadata_v2.csv
Output (data/clean/):
    patients_clean.csv          one row per patient  -> Patient nodes + category links
    tumors_clean.csv            one row per described lesion -> Tumor nodes
    patient_etiology.csv        one row per patient-etiology pair -> HAS_ETIOLOGY
    ct_scans_clean.csv          one row per CT phase scan -> optional CTScan nodes

Run from the repo root:
    python scripts/clean_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

CLINICAL_FILE = RAW / "clinical_data_wawtace_v2_15_07_2024.xlsx"
CT_FILE = RAW / "ct_hcc_metadata_v2.csv"

# Code -> label mappings (from supplementary_table_s1_definitions_v2.xlsx)
RESPONSE_LABELS = {0: "Nonviable", 1: "Equivocal", 2: "Viable"}   # LR-TR after first TACE
BCLC_LABELS = {0: "A", 1: "B"}
CHILD_PUGH_LABELS = {1: "A", 2: "B"}                                # cps column
ETIOLOGY_COLUMNS = {
    "etiology_HCV": "HCV",
    "etiology_HBV": "HBV",
    "etiology_alcoholic": "Alcoholic",
    "etiology_NASH": "NASH",
    "etiology_cryptogenic": "Cryptogenic",
}
# Assumption: phases follow the order given in the WAW-TACE paper
CT_PHASE_LABELS = {0: "Precontrast", 1: "Arterial", 2: "Portal venous", 3: "Delayed"}


def to_int(series):
    """Numeric column -> nullable integer (keeps missing values as empty)."""
    return pd.to_numeric(series, errors="coerce").round().astype("Int64")


def lirads_label(value):
    """'5', 5.0, 'M' -> 'LR-5', 'LR-M'. Missing stays missing."""
    if pd.isna(value):
        return pd.NA
    text = str(value).strip().upper()
    if text.endswith(".0"):
        text = text[:-2]
    return f"LR-{text}"


def build_patients(raw: pd.DataFrame) -> pd.DataFrame:
    p = pd.DataFrame()
    p["patient_id"] = to_int(raw["PATPRI"])
    p["age"] = to_int(raw["age"])
    p["sex"] = raw["gender_woman"].map({1: "F", 0: "M"})

    # Labs (albumin is labelled g/l in the definitions, but values 2.5-5.2 are g/dL)
    p["albumin_g_dl"] = raw["lab_albumin"]
    p["creatinine_mg_dl"] = raw["lab_creatinine"]
    p["bilirubin_mg_dl"] = raw["lab_bilirubin"]
    p["afp_ng_ml"] = raw["lab_afp"]
    p["inr"] = raw["lab_inr"]
    p["alt_iu_l"] = raw["lab_alt"]

    # Disease burden and treatment
    p["lesions_number"] = to_int(raw["lesions_number"])
    # The raw flag lesion1_dia_30 matches neither "lesion 1 > 30 mm" nor "any lesion > 30 mm"
    # for every patient, so we recompute both from the described lesions instead.
    diameters = raw[["lesion1_diameter", "lesion2_diameter", "lesion3_diameter"]]
    p["largest_lesion_mm"] = to_int(diameters.max(axis=1))
    p["any_lesion_over_30mm"] = (diameters.max(axis=1) > 30).astype(int)
    p["biopsy"] = to_int(raw["biopsy"])
    p["tace_number"] = to_int(raw["tace_number"])

    # Categories that become nodes
    p["bclc_stage"] = raw["bclc"].map(BCLC_LABELS)
    p["child_pugh"] = raw["cps"].map(CHILD_PUGH_LABELS)
    p["initial_response"] = raw["initial_LR_TR"].map(RESPONSE_LABELS)
    p["etiology_group"] = raw["etiology"].str.strip().str.capitalize()

    # Outcomes
    p["reached_nonviable"] = to_int(raw["if_nonV"])
    p["death"] = to_int(raw["death"])
    p["survival_days"] = to_int(raw["survival_time"])
    p["progression"] = to_int(raw["progression"])
    # Non-progressors have no progression_time: censor them at last follow-up / death
    prog_missing = raw["progression_time"].isna() & (raw["progression"] == 0)
    p["progression_days"] = to_int(raw["progression_time"].where(~prog_missing, raw["survival_time"]))
    p["progression_days_imputed"] = prog_missing.astype(int)

    # Prognostic scores
    p["hap_score"] = to_int(raw["hap_score"])
    p["mhap2_score"] = to_int(raw["mhap_2"])
    p["albi_tae_score"] = to_int(raw["albi_tae"])
    p["six_twelve_value"] = raw["6_12"]
    p["six_twelve_score"] = to_int(raw["6_12_score"])

    # Convenience: months for plots and reports
    p["survival_months"] = (p["survival_days"] / 30.44).round(1)
    p["progression_months"] = (p["progression_days"] / 30.44).round(1)
    return p


def build_tumors(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in raw.iterrows():
        pid = int(r["PATPRI"])
        for i in (1, 2, 3):
            diameter = r[f"lesion{i}_diameter"]
            lobe = r[f"lesion{i}_localisation"]
            if pd.isna(diameter) and pd.isna(lobe):
                continue
            rows.append(
                {
                    "tumor_id": f"{pid}_L{i}",
                    "patient_id": pid,
                    "lesion_index": i,
                    "lobe": str(lobe).strip().capitalize() if pd.notna(lobe) else pd.NA,
                    "diameter_mm": int(diameter) if pd.notna(diameter) else pd.NA,
                    "lirads": lirads_label(r[f"lesion{i}_LIRADS"]),
                }
            )
    t = pd.DataFrame(rows)
    t["patient_id"] = t["patient_id"].astype("Int64")
    t["diameter_mm"] = t["diameter_mm"].astype("Int64")
    return t


def build_patient_etiology(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in raw.iterrows():
        for col, name in ETIOLOGY_COLUMNS.items():
            if r[col] == 1:
                rows.append({"patient_id": int(r["PATPRI"]), "etiology": name})
    return pd.DataFrame(rows)


def build_ct_scans(ct: pd.DataFrame) -> pd.DataFrame:
    s = pd.DataFrame()
    s["scan_id"] = ct["ct_file_name"].astype(str)
    s["patient_id"] = to_int(ct["patient_id"])
    s["phase_code"] = to_int(ct["ct_phase"])
    s["phase"] = ct["ct_phase"].map(CT_PHASE_LABELS)
    s["tumor_masks"] = to_int(ct["tumor_count"])
    s["slice_thickness_mm"] = ct["slice_thickness"].round(2)
    return s


def main():
    raw = pd.read_excel(CLINICAL_FILE)
    ct = pd.read_csv(CT_FILE)

    patients = build_patients(raw)
    tumors = build_tumors(raw)
    etiology = build_patient_etiology(raw)
    scans = build_ct_scans(ct)

    # Basic integrity checks
    assert patients["patient_id"].is_unique, "duplicate patient_id"
    assert tumors["tumor_id"].is_unique, "duplicate tumor_id"
    assert set(tumors["patient_id"]) <= set(patients["patient_id"])
    assert set(etiology["patient_id"]) <= set(patients["patient_id"])
    assert set(scans["patient_id"]) <= set(patients["patient_id"])
    assert patients["initial_response"].notna().all()
    assert patients["bclc_stage"].notna().all() and patients["child_pugh"].notna().all()

    patients.to_csv(CLEAN / "patients_clean.csv", index=False)
    tumors.to_csv(CLEAN / "tumors_clean.csv", index=False)
    etiology.to_csv(CLEAN / "patient_etiology.csv", index=False)
    scans.to_csv(CLEAN / "ct_scans_clean.csv", index=False)

    # Short report
    described = tumors.groupby("patient_id").size()
    mismatch = (patients.set_index("patient_id")["lesions_number"] != described.reindex(patients["patient_id"]).fillna(0).values)
    print(f"Patients: {len(patients)}")
    print(f"Tumors (described lesions): {len(tumors)}")
    print(f"Patient-etiology links: {len(etiology)} -> {etiology['etiology'].value_counts().to_dict()}")
    print(f"CT scans: {len(scans)}")
    print(f"Initial response: {patients['initial_response'].value_counts().to_dict()}")
    print(f"BCLC: {patients['bclc_stage'].value_counts().to_dict()}  Child-Pugh: {patients['child_pugh'].value_counts().to_dict()}")
    print(f"Patients whose lesions_number differs from lesions described: {int(mismatch.sum())}")
    print(f"Patients with no etiology flag: {len(set(patients['patient_id']) - set(etiology['patient_id']))}")
    print(f"Missing values per column (patients):\n{patients.isna().sum()[patients.isna().sum() > 0].to_string()}")


if __name__ == "__main__":
    main()
