from flask import request
from core import app, role, call, Failure
from storage import cached, db, invalidate, rows, span

if role in ("catalog", "notifications"):
    from storage import documents

if role == "catalog":
    @app.get("/")
    @cached(300)
    def products():
        with span("mongodb", "find"):
            return list(documents.products.find({}, {"_id": 0}).sort("id", 1))

elif role == "customers":
    @app.get("/")
    @cached(120)
    def customers():
        return rows("SELECT * FROM customers ORDER BY id")

elif role == "inventory":
    @app.get("/")
    @cached(10)
    def stock():
        return rows("SELECT * FROM stock ORDER BY id")

    @app.post("/reserve")
    def reserve():
        p = request.json
        if type(p.get("qty")) is not int or p["qty"] <= 0:
            raise Failure("Invalid quantity")
        c = db()
        with c.transaction():
            inserted = c.execute("""INSERT INTO reservations VALUES(%s,%s,%s)
                                    ON CONFLICT(ref) DO NOTHING""",
                                 (p["ref"], p["product"], p["qty"]))
            if inserted.rowcount and not c.execute(
                    "UPDATE stock SET qty=qty-%s WHERE id=%s AND qty>=%s",
                    (p["qty"], p["product"], p["qty"])).rowcount:
                raise Failure("Insufficient stock", 409)
        invalidate(role, "recommendations")
        return {"reserved": True}

elif role == "payments":
    @app.post("/")
    def charge():
        db().execute("""INSERT INTO charges(ref,total) VALUES(%s,%s)
                        ON CONFLICT(ref) DO NOTHING""",
                     (request.json["ref"], request.json["total"]))
        invalidate(role)
        return {"paid": True}

    @app.get("/")
    @cached(10)
    def charges():
        return rows("SELECT ref,total FROM charges ORDER BY seq DESC")

elif role in ("shipping", "notifications"):
    from events import start

    @app.get("/")
    @cached(5)
    def events():
        if role == "shipping":
            return rows("SELECT * FROM events ORDER BY id DESC")
        with span("mongodb", "find"):
            return list(documents.events.find({}, {"_id": 0}).sort("id", -1))

    start()

elif role == "recommendations":
    @app.get("/")
    @cached(20)
    def popular():
        from collections import Counter
        counts = Counter()
        for order in call("orders"):
            counts[order["product"]] += order["qty"]
        available = {s["id"] for s in call("inventory") if s["qty"]}
        return [i for i, _ in counts.most_common() if i in available][:3]
