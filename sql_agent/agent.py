"""Generate -> validate -> execute, with self-correction when a query fails."""
import sqlite3
from dataclasses import dataclass, field

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .llm import get_llm
from .schema_rag import SchemaRetriever
from .validator import UnsafeSQLError, validate

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You write SQLite queries. Use only the tables and columns below. Return ONLY the SQL, no explanation.\n"
     "Rules: SELECT only. Revenue = quantity * unit_price from order_items. Count only orders with "
     "status = 'completed' for revenue unless the user asks otherwise. Use JOINs on the foreign keys.\n\n"
     "Schema:\n{schema}"),
    ("human", "{feedback}Question: {question}"),
])


@dataclass
class SQLResult:
    question: str
    sql: str = ""
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    attempts: int = 0
    error: str | None = None
    tables_used: list[str] = field(default_factory=list)


class TextToSQLAgent:
    def __init__(self, db_path: str, llm=None, max_retries: int = 2):
        self.con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)  # read-only
        self.schema = SchemaRetriever(self.con)
        self.chain = PROMPT | (llm or get_llm()) | StrOutputParser()
        self.max_retries = max_retries

    def ask(self, question: str) -> SQLResult:
        result = SQLResult(question=question, tables_used=self.schema.relevant_tables(question))
        schema = self.schema.schema_context(question)
        feedback = ""
        for attempt in range(1, self.max_retries + 2):
            result.attempts = attempt
            raw = self.chain.invoke({"schema": schema, "question": question, "feedback": feedback})
            try:
                result.sql = validate(raw, self.con)
                cur = self.con.execute(result.sql)
                result.columns = [d[0] for d in cur.description]
                result.rows = cur.fetchall()
                result.error = None
                return result
            except UnsafeSQLError as exc:  # never retry around a safety rule
                result.sql, result.error = raw, str(exc)
                return result
            except sqlite3.Error as exc:
                result.sql, result.error = raw, f"{type(exc).__name__}: {exc}"
                feedback = (f"Your previous query failed.\nQuery: {raw}\nError: {result.error}\n"
                            "Fix it and return only the corrected SQL.\n\n")
        return result
