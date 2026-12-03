"""CLI: python main.py "total revenue by category" """
import sys
from pathlib import Path

from sql_agent.agent import TextToSQLAgent
from sql_agent.db import create_sample_db

DB = Path("sales.db")

if __name__ == "__main__":
    if not DB.exists():
        create_sample_db(DB)
    agent = TextToSQLAgent(str(DB))
    question = " ".join(sys.argv[1:]) or "What is total revenue by category?"
    r = agent.ask(question)
    print(f"SQL: {r.sql}\n")
    if r.error:
        print(f"Error: {r.error}")
    else:
        print(" | ".join(r.columns))
        for row in r.rows[:20]:
            print(" | ".join(str(v) for v in row))
