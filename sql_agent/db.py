"""Sample SQLite sales database and schema helpers."""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

TABLE_DESCRIPTIONS = {
    "customers": "Customers who place orders: name, city, state, signup date, customer segment.",
    "products": "Products for sale: name, category, unit price.",
    "orders": "One row per order: which customer, order date, status (completed, cancelled, refunded).",
    "order_items": "Line items in each order: product, quantity, and unit price at time of sale. Revenue = quantity * unit_price.",
}

SCHEMA_SQL = """
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, city TEXT, state TEXT,
                        signup_date DATE, segment TEXT);
CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, unit_price REAL);
CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(customer_id),
                     order_date DATE, status TEXT);
CREATE TABLE order_items (item_id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(order_id),
                          product_id INTEGER REFERENCES products(product_id), quantity INTEGER, unit_price REAL);
"""


def create_sample_db(path: str | Path = "sales.db", seed: int = 7) -> Path:
    path = Path(path)
    if path.exists():
        path.unlink()
    rng = random.Random(seed)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA_SQL)
    cities = [("Atlanta", "GA"), ("Austin", "TX"), ("Dallas", "TX"), ("New York", "NY"), ("Seattle", "WA")]
    segments = ["Consumer", "Small Business", "Enterprise"]
    for i in range(1, 41):
        city, state = rng.choice(cities)
        con.execute("INSERT INTO customers VALUES (?,?,?,?,?,?)",
                    (i, f"Customer {i}", city, state, str(date(2025, 1, 1) + timedelta(days=rng.randint(0, 300))),
                     rng.choice(segments)))
    products = [("Laptop", "Electronics", 1200), ("Monitor", "Electronics", 300), ("Keyboard", "Accessories", 80),
                ("Mouse", "Accessories", 40), ("Desk", "Furniture", 450), ("Chair", "Furniture", 250)]
    for i, (n, c, p) in enumerate(products, 1):
        con.execute("INSERT INTO products VALUES (?,?,?,?)", (i, n, c, p))
    item = 1
    for o in range(1, 201):
        con.execute("INSERT INTO orders VALUES (?,?,?,?)",
                    (o, rng.randint(1, 40), str(date(2026, 1, 1) + timedelta(days=rng.randint(0, 300))),
                     rng.choices(["completed", "cancelled", "refunded"], [0.85, 0.1, 0.05])[0]))
        for _ in range(rng.randint(1, 3)):
            pid = rng.randint(1, 6)
            con.execute("INSERT INTO order_items VALUES (?,?,?,?,?)",
                        (item, o, pid, rng.randint(1, 4), products[pid - 1][2]))
            item += 1
    con.commit()
    con.close()
    return path


def table_schema(con: sqlite3.Connection, table: str) -> str:
    cols = con.execute(f"PRAGMA table_info({table})").fetchall()
    fks = con.execute(f"PRAGMA foreign_key_list({table})").fetchall()
    lines = [f"{c[1]} {c[2]}" + (" PRIMARY KEY" if c[5] else "") for c in cols]
    lines += [f"FOREIGN KEY ({f[3]}) REFERENCES {f[2]}({f[4]})" for f in fks]
    return f"TABLE {table} ({', '.join(lines)})  -- {TABLE_DESCRIPTIONS.get(table, '')}"


def list_tables(con: sqlite3.Connection) -> list[str]:
    return [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
