import sqlite3

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from sql_agent.agent import TextToSQLAgent
from sql_agent.db import create_sample_db
from sql_agent.llm import TemplateSQLModel
from sql_agent.schema_rag import SchemaRetriever
from sql_agent.validator import UnsafeSQLError, clean_sql, validate


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    return str(create_sample_db(tmp_path_factory.mktemp("d") / "sales.db"))


def test_clean_sql_strips_fences():
    assert clean_sql("```sql\nSELECT 1;\n```") == "SELECT 1"


@pytest.mark.parametrize("bad", ["DELETE FROM orders", "SELECT 1; DROP TABLE orders", "PRAGMA table_info(orders)"])
def test_validator_blocks_unsafe_sql(db, bad):
    with pytest.raises(UnsafeSQLError):
        validate(bad, sqlite3.connect(db))


def test_validator_adds_limit(db):
    assert validate("SELECT * FROM customers", sqlite3.connect(db)).endswith("LIMIT 200")


def test_schema_retrieval_pulls_joined_tables(db):
    tables = SchemaRetriever(sqlite3.connect(db)).relevant_tables("revenue by product category")
    assert {"order_items", "products", "orders"} <= set(tables)


def test_end_to_end_revenue_by_category(db):
    r = TextToSQLAgent(db, llm=TemplateSQLModel()).ask("What is total revenue by category?")
    assert r.error is None
    assert r.columns == ["category", "revenue"]
    assert {row[0] for row in r.rows} == {"Electronics", "Furniture", "Accessories"}


def test_self_correction_after_bad_column(db):
    llm = FakeListChatModel(responses=["SELECT nme FROM customers", "SELECT name FROM customers"])
    r = TextToSQLAgent(db, llm=llm).ask("List customer names")
    assert r.attempts == 2 and r.error is None and len(r.rows) == 40


def test_unsafe_llm_output_is_not_executed(db):
    r = TextToSQLAgent(db, llm=FakeListChatModel(responses=["DROP TABLE orders"])).ask("delete everything")
    assert "Only SELECT" in r.error
    assert sqlite3.connect(db).execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 200


def test_connection_is_read_only(db):
    agent = TextToSQLAgent(db, llm=TemplateSQLModel())
    with pytest.raises(sqlite3.OperationalError):
        agent.con.execute("DELETE FROM orders")
