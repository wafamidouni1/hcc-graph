# Person 4: AI assistant

## 1. The assistant

The assistant lets someone explore the HCC-Graph database by typing a question in plain English. It is a small Streamlit web app. Behind the page, four things happen:

1. The question is sent to a large language model (Gemini, model `gemini-3.5-flash-lite`) together with a prompt. The prompt holds the graph schema, a set of rules and six example question-to-Cypher pairs.
2. The model answers with a Cypher query, or with the word `UNANSWERABLE` when the graph has no relevant data.
3. The app checks the query. Anything containing a word that could change data (CREATE, MERGE, DELETE, SET and similar) is blocked.
4. The query runs on Neo4j in a read-only session, and the result appears as a table.

The page always shows the generated Cypher next to the answer, so the user can see how the answer was obtained. A dry-run checkbox shows the Cypher without touching the database.

The prompt carries the data quirks documented in the data dictionary, because the model cannot guess them: stage, Child-Pugh class and response are reached through relationships, not Patient properties; "Nonviable" is the good outcome; broad etiology uses `etiology_group` while specific causes use the Etiology nodes; and survival time is censored for patients still alive.

## 2. Evaluation

We tested the assistant on 10 questions that are not among the prompt examples: 3 easy, 3 medium, 2 hard and 2 traps (questions the graph cannot answer normally). Each query was checked against what the question asked. For the three riskiest answers (Q5, Q7, Q8) we also wrote our own Cypher by hand and compared the numbers.

| # | Level | Question | Result | Verdict |
|---|---|---|---|---|
| 1 | easy | Average age by sex | F 69.3, M 65.3 | Correct |
| 2 | easy | Patients with more than 2 lesions | 33 | Correct |
| 3 | easy | Tumors in left vs right lobe | 108 / 242 (sums to 350) | Correct |
| 4 | medium | Average largest lesion (mm) by BCLC stage | A 50.8, B 52.2 | Correct |
| 5 | medium | Deaths among cryptogenic patients | 26 | Correct (hand-checked: 33 patients, 26 deaths) |
| 6 | medium | Patients with AFP above 1000 ng/mL | list, highest 289,246 | Correct |
| 7 | hard | % viable response per Child-Pugh class | A 55.6%, B 76.9% | Correct (hand-checked: 115/207 and 20/26) |
| 8 | hard | Median survival by response | Nonviable 46.3, Viable 17.4 months | Query correct, statistic needs a caveat |
| 9 | trap | Patients in BCLC stage C | first run: refused; after fix: 0 | Partial, then fixed |
| 10 | trap | Which drug works best | refused (`UNANSWERABLE`) | Correct |

The first run gave 8 clear passes and two findings.

**Q8.** The query is right, but "median survival" mixes patients who died with patients still alive at last follow-up. In the Nonviable group only 38 of 76 patients died, so 46 months understates their real survival. We added a note under every survival result in the app. A proper estimate needs Kaplan-Meier curves (see the graph algorithms section).

**Q9.** The assistant refused with `UNANSWERABLE`, which is safe but unhelpful, because the correct answer is simply zero. We changed the prompt so that a missing category value still produces a query. The re-run returns 0 patients.

## 3. Limits

- **Small test.** Ten questions show that the approach works on direct questions, not that it is reliable on everything. Questions with several steps or unusual wording were not tested.
- **The model can be wrong without warning.** A query can look sensible and still answer a different question. Showing the Cypher helps a technical reader check it, but a non-programmer cannot.
- **Counts are not rates.** Several answers are raw counts (for example nonviable responses by stage). Groups have very different sizes, for example Child-Pugh B has only 26 patients, so comparisons need care.
- **Survival is censored.** Survival and follow-up figures include living patients and understate true survival. The assistant adds a note but does not compute Kaplan-Meier estimates.
- **The schema is typed into the prompt.** If the graph changes (for example new cluster properties), the prompt has to be updated by hand. Questions about clusters were not tested because they depend on the graph algorithms work.
- **Simple safety checks.** The assistant runs queries in a read-only session and blocks writing keywords, but the keyword filter is basic and also blocks some harmless queries (for example any that use CALL).
- **Small, specific dataset.** It covers 233 patients treated with TACE only, with BCLC stages A and B and Child-Pugh A and B. It cannot compare treatments, and some definitions in the data dictionary are assumptions.
- **Not a clinical tool.** The assistant is for exploration only and must not be used for medical decisions.
- **Free-tier service.** The model runs on a free API tier with rate limits, and model names change over time (our first choice, `gemini-2.5-flash`, was closed to new users).
