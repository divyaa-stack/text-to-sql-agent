# Text-to-SQL AI Agent

Ask a database questions in plain English. The agent finds the relevant tables, has an LLM write the SQL, **validates it for safety**, runs it, and **fixes its own query** if the database returns an error. Built with **LangChain**, SQLite, and Streamlit.

## Pipeline

```
question ──► schema RAG (relevant tables + FK-joined tables) ──► prompt with schema ──► LLM ──► SQL
                                                                                         │
           ┌──────────── error fed back to the LLM (self-correction, max 2 retries) ◄────┤
           ▼                                                                             │
     validate: SELECT-only, single statement, no write/admin keywords, EXPLAIN check, auto LIMIT
           │
           ▼
     execute on a read-only connection ──► columns + rows ──► table in the UI
```

| Piece | What it does |
|---|---|
| Schema RAG | Table schemas + descriptions are embedded in a vector store; only the top-k relevant tables (plus tables they join to) go into the prompt |
| Prompt | SQLite dialect, business rules (revenue = quantity × unit_price, completed orders only), "return only SQL" |
| Validation | Blocks INSERT/UPDATE/DELETE/DROP/PRAGMA/ATTACH, multi-statement injection, and non-SELECT queries; checks tables/columns with `EXPLAIN QUERY PLAN`; adds a row limit |
| Self-correction | On a SQL error, the failed query and the error message go back to the LLM for a fix |
| Defense in depth | The database is opened **read-only** (`mode=ro`), so even a missed check can't change data |
| UI | Streamlit page shows the generated SQL, the tables retrieved, the attempt count, and the results |

## Run

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=...     # optional: without it, a template model answers the example questions offline
streamlit run app.py          # creates sales.db on first run
python main.py "Top 3 products by revenue"
pytest -q                     # 10 tests
```

Example:

```
Q: Top 3 products by revenue
SQL: SELECT p.name AS product, ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue
     FROM orders o JOIN order_items oi ... WHERE o.status = 'completed'
     GROUP BY p.name ORDER BY revenue DESC LIMIT 3
→ Laptop 171600 | Desk 60300 | Monitor 38700
```

## Layout

```
sql_agent/db.py          sample sales database + schema helpers
sql_agent/schema_rag.py  vector search over table schemas
sql_agent/validator.py   SQL safety checks
sql_agent/llm.py         ChatOpenAI or offline template model
sql_agent/agent.py       generate -> validate -> execute -> retry loop
app.py / main.py         Streamlit UI and CLI
tests/                   pytest suite
```
