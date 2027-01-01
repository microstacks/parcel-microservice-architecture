from concurrent.futures import ThreadPoolExecutor
import time
import uuid
import requests

url = "http://web/api/"


def get(name):
    r = requests.get(url+name, timeout=10)
    r.raise_for_status()
    return r.json()


def post(name, data, expected=201):
    r = requests.post(url+name, json=data, timeout=10)
    assert r.status_code == expected, (r.status_code, r.text)
    return r.json()


assert "Parcel" in requests.get("http://web", timeout=5).text
assert all(s["ok"] for s in get("health"))
item = max(get("inventory"), key=lambda i: i["qty"])
price = next(p["price"] for p in get("catalog") if p["id"] == item["id"])
order = dict(customer=1, product=item["id"], qty=1, ref=uuid.uuid4().hex)
post("orders", dict(order, qty=-1), 400)
post("orders", dict(order, qty=999), 409)
with ThreadPoolExecutor(4) as pool:
    attempts = list(pool.map(lambda _: post("orders", order), range(4)))
assert len({o["id"] for o in attempts}) == 1
result = attempts[0]
oid = result["id"]
assert result["total"] == price and result["status"] == "Processing"
assert post("orders", order)["id"] == oid
assert next(i["qty"] for i in get("inventory") if i["id"] == item["id"]) == item["qty"]-1
assert [c["total"] for c in get("payments") if c["ref"] == order["ref"]] == [price]
assert get("recommendations")
for _ in range(40):
    if all(any(e["id"] == oid for e in get(name)) for name in ("shipping", "notifications")):
        break
    time.sleep(.5)
else:
    raise AssertionError("Missing consumer event")
path = f"orders/{oid}/advance"
for state in ("Shipped", "Delivered"):
    assert post(path, {}, 200)["status"] == state
post(path, {}, 409)
print("PASS: gateway, stock, pricing, idempotency, payments, recommendations, RabbitMQ consumers and fulfillment")
