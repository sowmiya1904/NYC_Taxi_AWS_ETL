# app/main.py
"""
NYC Taxi Analytics — Streamlit Chat App
Run with: streamlit run app/main.py
"""
import sys
from pathlib import Path
# Add project root to sys.path so 'app' package resolves when run via streamlit
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import pandas as pd
from sqlalchemy.exc import SQLAlchemyError
from app.services.llm import generate_sql, fix_sql
from app.services.db import execute_query
from app.viz.advisor import suggest_chart

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NYC Taxi Analytics",
    page_icon="🚕",
    layout="wide",
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🚕 NYC Taxi Analytics")
    st.caption("Powered by local LLM + PostgreSQL")
    st.divider()
    st.markdown("**Data Coverage**")
    st.markdown("- Sep – Nov 2025")
    st.markdown("- ~9M trips")
    st.divider()
    st.markdown("**Try asking:**")
    examples = [
        "Total trips per day in September",
        "Which hour has the most pickups?",
        "Compare revenue: vendor 1 vs vendor 2",
        "Top 10 busiest pickup zones",
        "Average fare by day of week",
        "Daily revenue trend in October",
    ]
    for ex in examples:
        if st.button(ex, use_container_width=True, key=f"ex_{ex}"):
            st.session_state["pending_question"] = ex

    st.divider()
    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state["messages"] = []
        st.rerun()

# ── Session state ─────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state["messages"] = []

# ── Main area ─────────────────────────────────────────────────────────────────
st.title("Ask about NYC Taxi Data")

# Replay chat history
for msg in st.session_state["messages"]:
    with st.chat_message(msg["role"]):
        if msg["role"] == "user":
            st.write(msg["content"])
        else:
            if msg.get("error"):
                st.error(msg["error"])
            else:
                st.plotly_chart(msg["figure"], use_container_width=True)
                with st.expander("View generated SQL"):
                    st.code(msg["sql"], language="sql")
                st.caption(f"{msg['row_count']:,} rows returned")

# ── Input ─────────────────────────────────────────────────────────────────────
# Handle sidebar button clicks (pre-fill from pending_question)
prefill = st.session_state.pop("pending_question", None)
question = st.chat_input("Ask a question about NYC taxi data...") or prefill

if question:
    # Show user message immediately
    st.session_state["messages"].append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)

    # Generate SQL + query + chart
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Step 1: LLM → SQL
            try:
                sql = generate_sql(question)
            except RuntimeError as e:
                msg = f"Could not reach the LLM. Is Ollama running?\n\n`{e}`"
                st.error(msg)
                st.session_state["messages"].append(
                    {"role": "assistant", "error": msg, "sql": "", "row_count": 0}
                )
                st.stop()

            # Step 2: SQL → DataFrame (with one self-correction retry)
            try:
                df = execute_query(sql)
            except SQLAlchemyError as e:
                err_msg = str(e).split("\n")[0]
                # Ask the LLM to fix the bad SQL
                with st.spinner("SQL error — asking LLM to self-correct..."):
                    try:
                        sql = fix_sql(sql, err_msg, question)
                        df = execute_query(sql)
                    except (SQLAlchemyError, RuntimeError) as e2:
                        err_msg2 = str(e2).split("\n")[0]
                        error = (
                            f"SQL Error (after self-correction attempt): `{err_msg2}`\n\n"
                            f"Original error: `{err_msg}`\n\n"
                            f"Final SQL:\n```sql\n{sql}\n```"
                        )
                        st.error(error)
                        st.session_state["messages"].append(
                            {"role": "assistant", "error": error, "sql": sql, "row_count": 0}
                        )
                        st.stop()

            # Step 3: DataFrame → Chart
            fig = suggest_chart(df)
            st.plotly_chart(fig, use_container_width=True)
            with st.expander("View generated SQL"):
                st.code(sql, language="sql")
            st.caption(f"{len(df):,} rows returned")

            st.session_state["messages"].append({
                "role": "assistant",
                "figure": fig,
                "sql": sql,
                "row_count": len(df),
            })
