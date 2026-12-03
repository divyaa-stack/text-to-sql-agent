"""LLM factory. ChatOpenAI when OPENAI_API_KEY is set; otherwise a small
template-based model that covers common business questions offline."""
import os
import re

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

REVENUE = "SUM(oi.quantity * oi.unit_price)"
BASE_JOIN = ("FROM orders o JOIN order_items oi ON oi.order_id = o.order_id "
             "JOIN products p ON p.product_id = oi.product_id "
             "JOIN customers c ON c.customer_id = o.customer_id WHERE o.status = 'completed'")
GROUPS = {"category": "p.category", "product": "p.name", "state": "c.state", "city": "c.city",
          "segment": "c.segment", "month": "strftime('%Y-%m', o.order_date)", "customer": "c.name"}


class TemplateSQLModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "template-sql"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        question = re.search(r"Question:\s*(.+)", messages[-1].content).group(1).strip()
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self.to_sql(question)))])

    @staticmethod
    def to_sql(q: str) -> str:
        t = q.lower()
        if m := re.search(r"top (\d+) (product|customer|categor|state|city)", t):
            key = {"categor": "category"}.get(m.group(2), m.group(2))
            col = GROUPS[key]
            return f"SELECT {col} AS {key}, ROUND({REVENUE}, 2) AS revenue {BASE_JOIN} GROUP BY {col} ORDER BY revenue DESC LIMIT {m.group(1)}"
        if "revenue" in t or "sales" in t:
            for key, col in GROUPS.items():
                if re.search(rf"\b(by|per|each) {key}", t):
                    return f"SELECT {col} AS {key}, ROUND({REVENUE}, 2) AS revenue {BASE_JOIN} GROUP BY {col} ORDER BY revenue DESC"
            return f"SELECT ROUND({REVENUE}, 2) AS total_revenue {BASE_JOIN}"
        if "average order" in t:
            return (f"SELECT ROUND(AVG(order_total), 2) AS avg_order_value FROM (SELECT o.order_id, {REVENUE} AS order_total "
                    f"{BASE_JOIN} GROUP BY o.order_id)")
        if "how many customers" in t:
            if m := re.search(r"\bin ([a-z ]+?)\??$", t):
                place = m.group(1).strip()
                return f"SELECT COUNT(*) AS customers FROM customers WHERE LOWER(city) = '{place}' OR LOWER(state) = '{place}'"
            return "SELECT COUNT(*) AS customers FROM customers"
        if "how many" in t and "order" in t:
            for status in ("cancelled", "refunded", "completed"):
                if status in t:
                    return f"SELECT COUNT(*) AS orders FROM orders WHERE status = '{status}'"
            return "SELECT COUNT(*) AS orders FROM orders"
        return "SELECT 'Set OPENAI_API_KEY to answer open-ended questions' AS note"


def get_llm():
    if os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    return TemplateSQLModel()
