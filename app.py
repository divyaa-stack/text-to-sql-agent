"""Streamlit UI. Run: streamlit run app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st

from sql_agent.agent import TextToSQLAgent
from sql_agent.db import create_sample_db

DB = Path("sales.db")
st.set_page_config(page_title="Text-to-SQL Agent", page_icon="🗄️")
st.title("🗄️ Ask your database in plain English")


@st.cache_resource
def get_agent() -> TextToSQLAgent:
    if not DB.exists():
        create_sample_db(DB)
    return TextToSQLAgent(str(DB))


agent = get_agent()
st.caption("Sample sales database: customers, products, orders, order_items")
examples = ["What is total revenue by category?", "Top 3 products by revenue",
            "How many customers in Atlanta?", "What is the average order value?",
            "Revenue by month", "How many cancelled orders?"]
question = st.text_input("Question", placeholder=examples[0])
cols = st.columns(3)
for i, ex in enumerate(examples):
    if cols[i % 3].button(ex, width="stretch"):
        question = ex

if question:
    r = agent.ask(question)
    st.code(r.sql, language="sql")
    st.caption(f"Tables retrieved: {', '.join(r.tables_used)} · attempts: {r.attempts}")
    if r.error:
        st.error(r.error)
    else:
        st.dataframe(pd.DataFrame(r.rows, columns=r.columns), width="stretch")
