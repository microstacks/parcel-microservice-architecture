"""Exercise a real checkout and correlate Jaeger spans with indexed Logstash events."""
import re
import time
import uuid

import requests

expected = {"gateway", "orders", "inventory", "payments", "catalog", "customers",
            "shipping", "notifications"}
api = "http://web/api/"
stock = requests.get(api+"inventory", timeout=10).json()
item = max(stock, key=lambda i: i["qty"])
r = requests.post(api+"orders", timeout=15, json={
    "ref": uuid.uuid4().hex, "product": item["id"], "customer": 1, "qty": 1})
assert r.status_code == 201, r.text
oid = r.json()["id"]
tid = r.headers["X-Trace-ID"]
assert re.fullmatch("[0-9a-f]{32}", tid)
print(f"Order {oid}, trace {tid}", flush=True)

for _ in range(60):
    result = requests.get(f"http://jaeger:16686/api/traces/{tid}", timeout=8)
    if result.ok and result.json().get("data"):
        trace = result.json()["data"][0]
        services = {p["serviceName"] for p in trace["processes"].values()}
        if expected <= services:
            break
    time.sleep(1)
else:
    raise AssertionError("Checkout spans missing in Jaeger: " + result.text[:400])

spans = trace["spans"]
producer, = [s for s in spans if s["operationName"] == "paid publish"]
consumers = [s for s in spans if s["operationName"] == "paid process"]
assert len(consumers) == 2
assert all(s["references"][0]["spanID"] == producer["spanID"] for s in consumers)
assert len([s for s in spans if not s["references"]]) == 1
print("PASS: one connected HTTP and RabbitMQ trace", sorted(services))

for _ in range(60):
    result = requests.post("http://elasticsearch:9200/parcel-logs-*/_search",
                           json={"size": 100, "query": {"match": {"trace.id": tid}}}, timeout=10)
    result.raise_for_status()
    logs = [hit["_source"] for hit in result.json()["hits"]["hits"]]
    logged = {e["service"]["name"] for e in logs if e["trace"]["id"] == tid}
    if expected <= logged:
        break
    time.sleep(1)
else:
    raise AssertionError(f"Missing centralized logs: {expected-logged}")
assert all(e["span"]["id"] in {s["spanID"] for s in spans} for e in logs)
assert any(e.get("order_id") == oid for e in logs)
view = requests.get("http://kibana:5601/api/data_views/data_view/parcel-logs", timeout=15)
assert view.json()["data_view"]["title"] == "parcel-logs-*", view.text
print("PASS: Logstash to Elasticsearch, matching span IDs and Kibana data view")

snapshot = requests.get(api+"topology", timeout=10).json()
checks = {c["service"]: c["ok"] for c in snapshot["checks"]}
assert all(checks[name] for name in ("consul", "rabbitmq", "jaeger", "logstash",
                                     "elasticsearch", "kibana", "postgres", "mongodb", "redis")), checks
checkout = next(t for t in snapshot["traces"] if t["id"] == tid)
assert {
    "gateway orders", "orders inventory", "orders payments", "orders customers",
    "orders catalog", "orders rabbitmq", "rabbitmq notifications", "rabbitmq shipping",
    "orders postgres", "inventory postgres", "payments postgres", "shipping postgres",
    "notifications mongodb", "catalog redis", "customers redis",
} <= set(checkout["edges"]), checkout
import xml.etree.ElementTree as ET
diagram = requests.get("http://web/architecture.svg", timeout=5)
diagram.raise_for_status()
svg = ET.fromstring(diagram.content)
edges = {e.get("data-edge") for e in svg.iter() if "data-edge" in e.attrib}
nodes = {e.get("data-node") for e in svg.iter() if "data-node" in e.attrib}
assert set(checkout["edges"]) <= edges
assert all(set(edge.split()) <= nodes for edge in edges)
print("PASS: infrastructure probes and checkout dependencies match the service map")
