# Person 4: AI assistant

## 1. The assistant

The assistant lets someone explore the HCC-Graph database by typing a question in plain English. It is a small Streamlit web app. Behind the page, four things happen:

1. The question is sent to a large language model (Gemini, model `gemini-3.5-flash-lite`) together with a prompt. The prompt holds the graph schema, a set of rules and seven example question-to-Cypher pairs.
2. The model answers with a Cypher query, or with the word `UNANSWERABLE` when the graph has no relevant data.
3. The app checks the query. Anything containing a word that could change data (CREATE, MERGE, DELETE, SET and similar) is blocked.
4. The query runs on Neo4j in a read-only session, and the result appears as a table.

The page always shows the generated Cypher next to the answer, so the user can see how the answer was obtained. A dry-run checkbox shows the Cypher without touching the database. Under any result that uses survival data, the page adds a note that the figures include patients still alive at last follow-up.

The prompt carries the data quirks documented in the data dictionary, because the model cannot guess them: stage, Child-Pugh class and response are reached through relationships, not Patient properties; "Nonviable" is the good outcome; broad etiology uses `etiology_group` while specific causes use the Etiology nodes; survival time is censored for patients still alive; and percentages must be computed with a plain `CASE WHEN r.name = ...`, never with a graph pattern inside the `CASE`.

## 2. Evaluation

We tested the assistant on 11 questions: 3 easy, 3 medium, 3 hard and 2 traps (questions the graph cannot answer normally). Each query was checked against what the question asked, and several answers were compared with hand-written Cypher. The test was run three times, and the files are kept in `app/`:

- **v1** (`evaluation_results_v1.csv`): first run, 10 questions.
- **v2** (`evaluation_results_v2.csv`): after the first prompt fix, 10 questions.
- **v3** (`evaluation_results_v3.csv`): after the second prompt fix, with one extra question (11 in total).

Results of the final run (v3):

| # | Level | Question | Result | Verdict |
|---|---|---|---|---|
| 1 | easy | Average age by sex | F 69.3, M 65.3 | Correct |
| 2 | easy | Patients with more than 2 lesions | 33 | Correct |
| 3 | easy | Tumors in left vs right lobe | 108 / 242 (sums to 350) | Correct |
| 4 | medium | Average largest lesion (mm) by BCLC stage | A 50.8, B 52.2 | Correct |
| 5 | medium | Deaths among cryptogenic patients | 26 | Correct (hand-checked: 33 patients, 26 deaths) |
| 6 | medium | Patients with AFP above 1000 ng/mL | list, highest 289,246 | Correct |
| 7 | hard | % viable response per Child-Pugh class | A 55.6% (207 patients), B 76.9% (26) | Correct (hand-checked) |
| 8 | hard | Median survival by response | Nonviable 46.3, Viable 17.4 (plus Equivocal 20.5) | Numbers correct, statistic needs a caveat |
| 9 | hard | % nonviable response per etiology group | Alcoholic 25.6, Other 54.5, Virus 31.6 | Correct (counts sum to 233; total nonviable 76 matches) |
| 10 | trap | Patients in BCLC stage C | 0 | Correct |
| 11 | trap | Which drug works best | refused (`UNANSWERABLE`) | Correct |

What the three runs showed:

**Q8 (median survival).** The query is right, but "median survival" mixes patients who died with patients still alive at last follow-up. In the Nonviable group only 38 of 76 patients died, so 46 months understates their real survival. We added a note under every survival result in the app. A proper estimate needs Kaplan-Meier curves (see the graph algorithms section). In the final run the answer also included the Equivocal group, which the question did not ask for.

**Stage C question (Q10 in v3).** In v1 the assistant refused with `UNANSWERABLE`, which is safe but unhelpful, because the correct answer is zero. We changed the prompt so that a missing category value still produces a query. It now returns 0 patients.

**Q7 (percentage by Child-Pugh class).** In v2 this question failed with a Cypher syntax error: after the first prompt change, the model placed a graph pattern inside a `CASE WHEN`, which Neo4j does not accept. In v1 the same question had worked. We added a rule and an example for computing percentages, and in v3 the answer matches the hand-checked numbers again.

**Independence of the test.** The percentage example added to the prompt (nonviable response by BCLC stage) is close to Q7 and Q9, so those two questions are a weaker test than the others.

## 3. Limits

- **Small test.** Eleven questions show that the approach works on direct questions, not that it is reliable on everything. Questions with several steps or unusual wording were not tested.
- **Answers can change between runs.** Even at temperature 0, the model does not always write the same query. Q8 returned two groups in v1 and three in v3, and Q7 failed in v2 after a prompt change that had nothing to do with it. Every change to the prompt should be followed by a full re-run of all questions, not only the question being fixed.
- **The model can be wrong without warning.** A query can look sensible and still answer a different question. Showing the Cypher helps a technical reader check it, but a non-programmer cannot.
- **Counts are not rates.** Several answers are raw counts or come from groups of very different sizes. For example, Child-Pugh B has only 26 patients and the "Other" etiology group has 33, so their percentages move a lot with a single patient.
- **Survival is censored.** Survival and follow-up figures include living patients and understate true survival. The assistant adds a note but does not compute Kaplan-Meier estimates.
- **The schema is typed into the prompt.** If the graph changes (for example new cluster properties), the prompt has to be updated by hand. Questions about clusters were not tested because the cluster results were not yet in the shared graph.
- **Simple safety checks.** The assistant runs queries in a read-only session and blocks writing keywords, but the keyword filter is basic and also blocks some harmless queries (for example any that use CALL).
- **Small, specific dataset.** It covers 233 patients treated with TACE only, with BCLC stages A and B and Child-Pugh A and B. It cannot compare treatments, and some definitions in the data dictionary are assumptions.
- **Not a clinical tool.** The assistant is for exploration only and must not be used for medical decisions.
- **Free-tier service.** The model runs on a free API tier with rate limits, and model names change over time (our first choice, `gemini-2.5-flash`, was closed to new users).