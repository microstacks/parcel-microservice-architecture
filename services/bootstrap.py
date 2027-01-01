"""Provision service databases and initialize empty stores once, before APIs start."""
import os
import random
import time

import psycopg
from psycopg import sql
from pymongo import MongoClient

IMPORT = os.getenv("IMPORT_SQLITE") == "1"
SCHEMAS = {
    "customers": {"customers": "id integer primary key, name text, email text"},
    "inventory": {
        "stock": "id integer primary key, qty integer not null check(qty>=0)",
        "reservations": "ref text primary key, product integer, qty integer check(qty>0)",
    },
    "payments": {"charges": "ref text primary key, total bigint, seq bigserial"},
    "shipping": {"events": "id integer primary key, message text"},
    "orders": {
        "orders": """id serial primary key, ref text unique, customer integer,
            product integer, qty integer check(qty>0), total bigint, created bigint,
            status text, sent integer default 0""",
        "contexts": "id integer primary key, traceparent text",
    },
}
PRODUCTS = [
    ("Arc Headphones", "Audio", 24900), ("Field Watch", "Wearables", 18900),
    ("Studio Speaker", "Audio", 12900), ("Shift Keyboard", "Workspace", 9900),
    ("Orbit Lamp", "Workspace", 7900), ("Transit Pack", "Travel", 14900),
]


def seeds(table):
    if table == "products":
        for i, (name, category, price) in enumerate(PRODUCTS, 1):
            yield dict(id=i, name=name, category=category, price=price)
    if table == "customers":
        for i, name in enumerate(["Olivia Martin", "Jackson Lee", "Sophia Brown",
                                  "Noah Davis", "Ava Wilson", "Ethan Kim", "Amelia Clarke",
                                  "Lucas Wright", "Mia Chen", "James Walker", "Ella Jones",
                                  "Arjun Shah"], 1):
            yield dict(id=i, name=name, email=name.lower().replace(" ", ".")+"@example.com")
    if table == "stock":
        for i, qty in enumerate([84, 43, 8, 72, 34, 6], 1):
            yield dict(id=i, qty=qty)
    if table == "orders":
        rng = random.Random(42)
        oid = 1040
        for day in range(59, -1, -1):
            for i in range(rng.randint(2, 7) + (day < 30)):
                oid += 1
                product = rng.randint(1, 6)
                qty = rng.choice([1, 1, 2])
                yield dict(id=oid, ref=f"demo-{oid}", customer=rng.randint(1, 12),
                           product=product, qty=qty, total=PRODUCTS[product-1][2]*qty,
                           created=int(time.time())-86400*day-(10-i)*300, sent=1,
                           status="Delivered" if day > 5 else "Shipped" if day > 1 else "Processing")


def source(role, table):
    if not IMPORT:
        return list(seeds(table))
    import sqlite3
    with sqlite3.connect(f"file:/legacy/{role}/store.db?mode=ro", uri=True) as old:
        old.row_factory = sqlite3.Row
        if old.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError(f"Invalid source for {role}")
        return [dict(r) for r in old.execute(f"SELECT * FROM {table} ORDER BY rowid")]


def verify(role, table, expected, actual):
    def canonical(records):
        return sorted(tuple(sorted(row.items())) for row in records)
    if canonical(expected) != canonical(actual):
        raise RuntimeError(f"Record mismatch in {role}.{table}")
    print(f"Verified {role}.{table}: {len(expected)} records", flush=True)


def password(name):
    return os.environ[name.upper()+"_PASSWORD"]


def postgres(admin, role, tables):
    ident = sql.Identifier(role)
    if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone():
        admin.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
            ident, sql.Literal(password(role))))
    if not admin.execute("SELECT 1 FROM pg_database WHERE datname=%s", (role,)).fetchone():
        admin.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(ident, ident))
    admin.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(ident))
    with psycopg.connect(host="postgres", dbname=role, user=role, password=password(role)) as c:
        c.execute("CREATE TABLE IF NOT EXISTS schema_versions(version int PRIMARY KEY, imported boolean)")
        existing = c.execute("SELECT imported FROM schema_versions WHERE version=1").fetchone()
        if existing:
            if IMPORT and not existing[0]:
                raise RuntimeError("Refusing to import over a seeded database")
            return
        for table, schema in tables.items():
            c.execute(f"CREATE TABLE {table} ({schema})")
            records = source(role, table)
            if records:
                columns = ",".join(records[0])
                args = ",".join(["%s"]*len(records[0]))
                with c.cursor() as cur:
                    cur.executemany(f"INSERT INTO {table} ({columns}) VALUES ({args})",
                                    [tuple(r.values()) for r in records])
            result = c.execute(f"SELECT * FROM {table}", binary=False)
            names = [col.name for col in result.description]
            actual = [dict(zip(names, row)) for row in result]
            for row in actual:
                row.pop("seq", None)
            verify(role, table, records, actual)
        if role == "orders":
            c.execute("SELECT setval('orders_id_seq', coalesce(max(id), 1)) FROM orders")
        c.execute("INSERT INTO schema_versions VALUES (1,%s)", (IMPORT,))


def mongo(client, role, table):
    db = client[role]
    if not db.command("usersInfo", role)["users"]:
        db.command("createUser", role, pwd=password(role), roles=["readWrite"])
    existing = db.schema_versions.find_one({"_id": 1})
    if existing:
        if IMPORT and not existing["imported"]:
            raise RuntimeError("Refusing to import over a seeded collection")
        return
    records = source(role, table)
    for row in records:
        db[table].update_one({"_id": row["id"]}, {"$setOnInsert": row}, upsert=True)
    verify(role, table, records, list(db[table].find({}, {"_id": 0})))
    db.schema_versions.insert_one({"_id": 1, "imported": IMPORT})


if __name__ == "__main__":
    with psycopg.connect(host="postgres", user="postgres", password=os.environ["PG_ADMIN"],
                         autocommit=True) as admin:
        if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname='gateway'").fetchone():
            admin.execute(sql.SQL("CREATE ROLE gateway LOGIN PASSWORD {}").format(
                sql.Literal(password("gateway"))))
        for role, tables in SCHEMAS.items():
            postgres(admin, role, tables)
    with MongoClient("mongodb", username="root", password=os.environ["MONGO_ADMIN"]) as client:
        mongo(client, "catalog", "products")
        mongo(client, "notifications", "events")
