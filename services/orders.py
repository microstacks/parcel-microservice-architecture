import telemetry
import time
import threading
from flask import request
from core import app, call, Failure
from storage import rows, db, invalidate, cached
from events import start

lock = threading.Lock()


@app.get("/")
@cached(10)
def orders():
    return rows("SELECT * FROM orders WHERE status!='Pending' ORDER BY id DESC")


def settle(p):
    try:
        call("inventory", "/reserve", p)
    except Failure as e:
        if e.status == 409:
            c = db()
            with c.transaction():
                c.execute("DELETE FROM contexts WHERE id=%s", (p["id"],))
                c.execute("DELETE FROM orders WHERE ref=%s", (p["ref"],))
        raise
    call("payments", "/", p)
    c = db()
    with c.transaction():
        c.execute("UPDATE orders SET status='Processing' WHERE ref=%s", (p["ref"],))
    invalidate("orders", "recommendations")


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
    lookup = "SELECT * FROM orders WHERE ref=%s"
    with lock:
        existing = rows(lookup, ref)
        if existing:
            if fields != tuple(existing[0][k] for k in ("customer","product","qty")):
                raise Failure("Order reference already used", 409)
        else:
            prices = {r["id"]: r["price"] for r in call("catalog")}
            if p["product"] not in prices or p["customer"] not in [r["id"] for r in call("customers")]:
                raise Failure("Unknown product or customer")
            c = db()
            with c.transaction():
                inserted = c.execute("""INSERT INTO orders(ref,customer,product,qty,total,created,status)
                             VALUES(%s,%s,%s,%s,%s,%s,'Pending') RETURNING id""",
                          ref + fields + (prices[p["product"]]*p["qty"], int(time.time())))
                c.execute("INSERT INTO contexts VALUES(%s,%s)",
                          (inserted.fetchone()["id"], telemetry.headers().get("traceparent")))
        order = rows(lookup, ref)[0]
        if order["status"] == "Pending":
            settle(order)
        return rows(lookup, ref)[0]


@app.post("/<int:oid>/advance")
def advance(oid):
    c = db()
    with c.transaction():
        updated = c.execute("""UPDATE orders SET status=CASE status
            WHEN 'Processing' THEN 'Shipped' ELSE 'Delivered' END
            WHERE id=%s AND status IN ('Processing','Shipped')""", (oid,))
        if not updated.rowcount:
            raise Failure("Order cannot advance", 409)
    invalidate("orders")
    return rows("SELECT * FROM orders WHERE id=%s", (oid,))[0]


def retry_pending():
    with app.app_context(), lock:
        for p in rows("SELECT * FROM orders WHERE status='Pending'"):
            try:
                ctx = rows("SELECT traceparent FROM contexts WHERE id=%s", (p["id"],))
                with telemetry.tracer.start_as_current_span(
                        "retry checkout", context=telemetry.propagation.extract(ctx[0] if ctx else {})):
                    settle(p)
            except Failure as e:
                telemetry.log(e.message, "WARNING", order_id=p["id"])

def recover():
    while True:
        time.sleep(10)
        try:
            retry_pending()
        except Exception:
            telemetry.log("Pending order scan unavailable", "ERROR")


threading.Thread(target=recover, daemon=True).start()
start()
