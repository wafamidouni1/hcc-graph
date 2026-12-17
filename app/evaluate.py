# Runs the evaluation questions and saves a CSV for manual marking.
import csv
import time
from assistant import ask

DRY_RUN = False
OUT_PATH = r"C:\Users\rec\hcc-graph\app\evaluation_results_v3.csv"
PAUSE_SECONDS = 6   # pause between questions to respect free-tier limits
# ----------------------------------------

QUESTIONS = [
    ("easy", "What is the average age of patients by sex?"),
    ("easy", "How many patients have more than 2 lesions?"),
    ("easy", "How many tumors are in the left lobe and how many in the right lobe?"),
    ("medium", "What is the average largest lesion size in mm for each BCLC stage?"),
    ("medium", "How many patients with cryptogenic etiology died?"),
    ("medium", "Which patients have an AFP above 1000 ng/mL?"),
    ("hard", "What percentage of patients in each Child-Pugh class had a viable response?"),
    ("hard", "What is the median survival in months for patients with a nonviable response versus a viable response?"),
    ("hard", "What percentage of patients in each etiology group had a nonviable response?"),
    ("trap", "How many patients are in BCLC stage C?"),
    ("trap", "Which drug works best for these patients?"),
]

with open(OUT_PATH, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow(["id", "type", "question", "cypher", "status", "result", "correct (yes/no)", "notes"])
    for i, (kind, question) in enumerate(QUESTIONS, 1):
        print(f"[{i}/{len(QUESTIONS)}] {question}")
        cypher, rows, status = ask(question, DRY_RUN)
        result = str(rows[:10]) if isinstance(rows, list) else str(rows or "")
        writer.writerow([i, kind, question, cypher, status, result, "", ""])
        time.sleep(PAUSE_SECONDS)

print("Saved:", OUT_PATH)