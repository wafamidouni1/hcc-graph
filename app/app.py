import pandas as pd
import streamlit as st
from assistant import ask

st.set_page_config(page_title="HCC-Graph Assistant")
st.title("HCC-Graph assistant")
st.caption(
    "Ask questions about 233 liver cancer patients treated with TACE. "
    "Exploratory tool, not for medical decisions."
)

question = st.text_input(
    "Your question", placeholder="e.g. How many patients had a nonviable response in each BCLC stage?"
)
dry_run = st.checkbox("Dry run: show the Cypher only, don't query the database", value=True)

if st.button("Ask") and question.strip():
    with st.spinner("Thinking..."):
        cypher, rows, status = ask(question, dry_run)

    st.subheader("Generated Cypher")
    st.code(cypher, language="cypher")

    if status == "unanswerable":
        st.warning("The assistant says this can't be answered from the graph.")
    elif status == "blocked":
        st.error("Blocked: the query contained a word that could change data.")
    elif status == "dry_run":
        st.info("Dry run: nothing was sent to the database. Untick the box to run it.")
    elif status == "error":
        st.error(f"The database rejected this query: {rows}")
    elif status == "ok":
        if rows:
            st.subheader("Result")
            st.dataframe(pd.DataFrame(rows))
            if "survival" in cypher.lower():
                st.caption(
                    "Note: survival figures include patients still alive at last follow-up, "
                    "so they understate true survival. Kaplan-Meier curves handle this properly."
                )
        else:
            st.info("The query ran but returned no rows.")