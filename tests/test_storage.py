"""Run in an isolated stack. The default mode creates one simulated order."""
import sys
import time
import uuid
import requests


def get(name, expect=None):
    response = requests.get("http://web/api/" + name, timeout=15)
    response.raise_for_status()
    if expect:
        assert response.headers.get("X-Cache") == expect, (name, response.headers)
    return response.json()


if "offline" in sys.argv:
    for name in ("catalog", "customers", "inventory", "payments", "orders",
                 "recommendations", "shipping", "notifications"):
        get(name, "BYPASS")
    print("PASS Redis offline fallback")
    sys.exit()

for name in ("catalog", "customers", "inventory", "orders", "recommendations"):
    assert get(name) == get(name, "HIT")

def snapshot():
    return {name: get(name) for name in ("orders", "payments", "inventory", "shipping",
                                         "notifications", "recommendations")}


before = snapshot()
product = max(before["inventory"], key=lambda p: p["qty"])
payload = dict(ref=uuid.uuid4().hex, product=product["id"], customer=1, qty=1)
response = requests.post("http://web/api/orders", json=payload, timeout=15)
assert response.status_code == 201, response.text
order = response.json()
for name in ("inventory", "payments", "recommendations"):
    get(name, "MISS")
for _ in range(30):
    after = snapshot()
    if all(any(x["id"] == order["id"] for x in after[name])
           for name in ("notifications", "shipping")):
        break
    time.sleep(.4)
else:
    raise AssertionError("Consumer caches not invalidated")

assert len(after["orders"]) == len(before["orders"]) + 1
assert len(after["payments"]) == len(before["payments"]) + 1
assert next(p for p in after["inventory"] if p["id"] == product["id"])["qty"] == product["qty"]-1
assert get("inventory", "HIT") == after["inventory"]
print("PASS Redis hits, checkout invalidation, async consumers and recommendations")
