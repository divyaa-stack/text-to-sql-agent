"""Safety checks before any generated SQL touches the database."""
import re
import sqlite3

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|truncate)\b", re.I)


class UnsafeSQLError(ValueError):
    pass


def clean_sql(text: str) -> str:
    """Strip markdown fences and trailing semicolons an LLM may add."""
    text = re.sub(r"```(?:sql)?", "", text, flags=re.I).strip()
    return text.rstrip(";").strip()


def validate(sql: str, con: sqlite3.Connection, max_rows: int = 200) -> str:
    sql = clean_sql(sql)
    if not re.match(r"^\s*(select|with)\b", sql, re.I):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    if ";" in sql:
        raise UnsafeSQLError("Only one statement is allowed.")
    if FORBIDDEN.search(sql):
        raise UnsafeSQLError("Query contains a write or admin keyword.")
    con.execute(f"EXPLAIN QUERY PLAN {sql}")  # raises sqlite3.Error on bad tables/columns/syntax
    if not re.search(r"\blimit\s+\d+", sql, re.I):
        sql = f"{sql} LIMIT {max_rows}"
    return sql
