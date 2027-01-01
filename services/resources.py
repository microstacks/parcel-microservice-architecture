from flask import request
from core import app, role, rows, db, call, Failure

if role == "catalog":
    db().execute("CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name,category,price)")
    db().executemany("INSERT OR IGNORE INTO products VALUES(?,?,?,?)", [
        (1, "Arc Headphones", "Audio", 24900), (2, "Field Watch", "Wearables", 18900),
        (3, "Studio Speaker", "Audio", 12900), (4, "Shift Keyboard", "Workspace", 9900),
        (5, "Orbit Lamp", "Workspace", 7900), (6, "Transit Pack", "Travel", 14900)])
    db().commit()

    @app.get("/")
    def products():
        return rows("SELECT * FROM products")

elif role == "customers":
    db().execute("CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,name,email)")
    for i, name in enumerate(["Olivia Martin", "Jackson Lee", "Sophia Brown", "Noah Davis",
                              "Ava Wilson", "Ethan Kim", "Amelia Clarke", "Lucas Wright",
                              "Mia Chen", "James Walker", "Ella Jones", "Arjun Shah"], 1):
        db().execute("INSERT OR IGNORE INTO customers VALUES(?,?,?)",
                     (i, name, name.lower().replace(" ", ".")+"@example.com"))
    db().commit()

    @app.get("/")
    def customers():
        return rows("SELECT * FROM customers")

elif role == "inventory":
    db().executescript("""
        CREATE TABLE IF NOT EXISTS stock(id INTEGER PRIMARY KEY,qty);
        CREATE TABLE IF NOT EXISTS reservations(ref TEXT PRIMARY KEY,product,qty);
    """)
    db().executemany("INSERT OR IGNORE INTO stock VALUES(?,?)",
                     enumerate([84, 43, 8, 72, 34, 6], 1))
    db().commit()

    @app.get("/")
    def stock():
        return rows("SELECT * FROM stock")

    @app.post("/reserve")
    def reserve():
        p = request.json
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            if not rows("SELECT ref FROM reservations WHERE ref=?", (p["ref"],)):
                if not c.execute("UPDATE stock SET qty=qty-? WHERE id=? AND qty>=?",
                                 (p["qty"], p["product"], p["qty"])).rowcount:
                    raise Failure("Insufficient stock", 409)
                c.execute("INSERT INTO reservations VALUES(?,?,?)",
                          (p["ref"], p["product"], p["qty"]))
        return {"reserved": True}

elif role == "payments":
    db().execute("CREATE TABLE IF NOT EXISTS charges(ref TEXT PRIMARY KEY,total)")

    @app.post("/")
    def charge():
        with db() as c:
            c.execute("INSERT OR IGNORE INTO charges VALUES(?,?)",
                      (request.json["ref"], request.json["total"]))
        return {"paid": True}

    @app.get("/")
    def charges():
        return rows("SELECT * FROM charges ORDER BY rowid DESC")

elif role in ("shipping", "notifications"):
    from events import start
    db().execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,message)")

    @app.get("/")
    def events():
        return rows("SELECT * FROM events ORDER BY id DESC")

    start()

elif role == "recommendations":
    @app.get("/")
    def popular():
        from collections import Counter
        counts = Counter()
        for order in call("orders"):
            counts[order["product"]] += order["qty"]
        available = {s["id"] for s in call("inventory") if s["qty"]}
        return [i for i, _ in counts.most_common() if i in available][:3]
