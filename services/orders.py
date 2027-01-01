import telemetry
import random
import time
import threading
from flask import request
from core import app, rows, db, call, Failure
from events import start

lock = threading.Lock()
db().execute("""CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY, ref TEXT UNIQUE, customer, product, qty, total,
    created, status, sent DEFAULT 0)""")

# Keep trace context private and transactionally paired with the outbox.
db().execute("CREATE TABLE IF NOT EXISTS contexts(id INTEGER PRIMARY KEY, traceparent TEXT)")

# Historical sample data represents already settled orders.
if not rows("SELECT id FROM orders LIMIT 1"):
    rng = random.Random(42)
    with db() as c:
        oid = 1040
        for day in range(59, -1, -1):
            for i in range(rng.randint(2, 7) + (day < 30)):
                oid += 1
                product = rng.randint(1, 6)
                qty = rng.choice([1, 1, 2])
                total = [249,189,129,99,79,149][product-1]*qty*100
                status = "Delivered" if day > 5 else "Shipped" if day > 1 else "Processing"
                c.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,1)",
                          (oid, f"demo-{oid}", rng.randint(1,12), product, qty,
                           total, int(time.time())-86400*day-(10-i)*300, status))


@app.get("/")
def orders():
    return rows("SELECT * FROM orders WHERE status!='Pending' ORDER BY id DESC")


def settle(p):
    try:
        call("inventory", "/reserve", p)
    except Failure as e:
        if e.status == 409:
            with db() as c:
                c.execute("DELETE FROM contexts WHERE id=?", (p["id"],))
                c.execute("DELETE FROM orders WHERE ref=?", (p["ref"],))
        raise
    call("payments", "/", p)
    with db() as c:
        c.execute("UPDATE orders SET status='Processing' WHERE ref=?", (p["ref"],))


@app.post("/")
def create():
    p = request.json
    if (not isinstance(p, dict) or not isinstance(p.get("ref"), str)
            or not 8 <= len(p["ref"]) <= 64
            or any(type(p.get(k)) is not int for k in ("customer", "product", "qty"))
            or not 1 <= p["qty"] <= 999):
        raise Failure("Invalid order")
    fields = (p["customer"], p["product"], p["qty"])
    ref = (p["ref"],)
    lookup = "SELECT * FROM orders WHERE ref=?"
    with lock:
        existing = rows(lookup, ref)
        if existing:
            if fields != tuple(existing[0][k] for k in ("customer","product","qty")):
                raise Failure("Order reference already used", 409)
        else:
            prices = {r["id"]: r["price"] for r in call("catalog")}
            if p["product"] not in prices or p["customer"] not in [r["id"] for r in call("customers")]:
                raise Failure("Unknown product or customer")
            with db() as c:
                c.execute("""INSERT INTO orders(ref,customer,product,qty,total,created,status)
                             VALUES(?,?,?,?,?,?,'Pending')""",
                          ref + fields + (prices[p["product"]]*p["qty"], int(time.time())))
                c.execute("INSERT OR REPLACE INTO contexts VALUES(last_insert_rowid(),?)",
                          (telemetry.headers().get("traceparent"),))
        order = rows(lookup, ref)[0]
        if order["status"] == "Pending":
            settle(order)
        return rows(lookup, ref)[0]


@app.post("/<int:oid>/advance")
def advance(oid):
    with db() as c:
        updated = c.execute("""UPDATE orders SET status=CASE status
            WHEN 'Processing' THEN 'Shipped' ELSE 'Delivered' END
            WHERE id=? AND status IN ('Processing','Shipped')""", (oid,))
        if not updated.rowcount:
            raise Failure("Order cannot advance", 409)
    return rows("SELECT * FROM orders WHERE id=?", (oid,))[0]


def recover():
    while True:
        time.sleep(10)
        with app.app_context(), lock:
            for p in rows("SELECT * FROM orders WHERE status='Pending'"):
                try:
                    ctx = rows("SELECT traceparent FROM contexts WHERE id=?", (p["id"],))
                    with telemetry.tracer.start_as_current_span(
                            "retry checkout", context=telemetry.propagation.extract(ctx[0] if ctx else {})):
                        settle(p)
                except Failure as e:
                    telemetry.log(e.message, "WARNING", order_id=p["id"])


threading.Thread(target=recover, daemon=True).start()
start()
