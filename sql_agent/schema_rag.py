"""Schema retrieval: only send the tables relevant to the question to the LLM.
This keeps prompts small on large databases and reduces hallucinated columns."""
import sqlite3

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from sklearn.feature_extraction.text import HashingVectorizer

from .db import list_tables, table_schema


class LocalHashEmbeddings(Embeddings):
    def __init__(self):
        self.v = HashingVectorizer(n_features=2**12, ngram_range=(1, 2), alternate_sign=False, norm="l2")

    def embed_documents(self, texts):
        return self.v.transform(texts).toarray().tolist()

    def embed_query(self, text):
        return self.embed_documents([text])[0]


class SchemaRetriever:
    def __init__(self, con: sqlite3.Connection, embeddings: Embeddings | None = None):
        self.con = con
        self.store = InMemoryVectorStore(embeddings or LocalHashEmbeddings())
        self.store.add_documents([Document(page_content=table_schema(con, t), metadata={"table": t})
                                  for t in list_tables(con)])

    def relevant_tables(self, question: str, k: int = 3) -> list[str]:
        tables = [d.metadata["table"] for d in self.store.similarity_search(question, k=k)]
        # pull in tables joined by foreign key so the LLM can write the JOIN
        for t in list(tables):
            for fk in self.con.execute(f"PRAGMA foreign_key_list({t})").fetchall():
                if fk[2] not in tables:
                    tables.append(fk[2])
        return tables

    def schema_context(self, question: str, k: int = 3) -> str:
        return "\n".join(table_schema(self.con, t) for t in self.relevant_tables(question, k))
