"""Read-only infrastructure checks and dependency edges from recent Jaeger spans."""
from concurrent.futures import ThreadPoolExecutor
import re
import socket
from time import monotonic, time

import os

import requests
import psycopg
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from storage import cache, redis

mongo = MongoClient("mongodb", connect=False, serverSelectionTimeoutMS=1500, socketTimeoutMS=1500)
DATA = {"postgres": "SELECT 1", "mongodb": "ping", "redis": "PING"}

HTTP = {
    "consul": "http://consul:8500/v1/status/leader",
    "jaeger": "http://jaeger:14269/",
    "elasticsearch": "http://elasticsearch:9200/_cluster/health",
    "kibana": "http://kibana:5601/api/status",
}
TCP = {"rabbitmq": 5672, "logstash": 5044}


def probe(name):
    start = monotonic()
    result = {"service": name, "check": "TCP" if name in TCP else "HTTP"}
    try:
        if name in DATA:
            result["check"] = DATA[name]
            if name == "postgres":
                with psycopg.connect(host="postgres", dbname="postgres", user="gateway",
                                     password=os.environ["DB_PASSWORD"], connect_timeout=2) as c:
                    ok = c.execute("SELECT 1").fetchone() == (1,)
            elif name == "mongodb":
                ok = bool(mongo.admin.command("ping")["ok"])
            else:
                ok = cache.ping()
                info = cache.info("stats")
                result.update(hits=info["keyspace_hits"], misses=info["keyspace_misses"],
                              keys=cache.dbsize())
        elif name in TCP:
            with socket.create_connection((name, TCP[name]), timeout=1):
                ok = True
        else:
            response = requests.get(HTTP[name], timeout=2)
            response.raise_for_status()
            ok = True
            if name == "consul":
                ok = bool(response.json())
            if name == "elasticsearch":
                ok = response.json()["status"] in ("green", "yellow")
        return dict(result, ok=ok, ms=round((monotonic()-start)*1000))
    except (OSError, ValueError, KeyError, psycopg.Error, PyMongoError, redis.RedisError):
        return dict(result, ok=False)


def summarize(trace):
    processes = trace["processes"]
    spans = {s["spanID"]: s for s in trace["spans"]}
    edges = set()
    root = None
    for span in spans.values():
        service = processes[span["processID"]]["serviceName"]
        op = span["operationName"]
        if service == "gateway" and op.startswith(("POST ", "GET ")):
            root = span
        for tag in span.get("tags", []):
            if tag["key"] == "db.system" and tag["value"] in ("postgresql", "mongodb", "redis"):
                target = "postgres" if tag["value"] == "postgresql" else tag["value"]
                edges.add(f"{service} {target}")
        if service == "orders" and op == "paid publish":
            edges.add("orders rabbitmq")
        for ref in span.get("references", []):
            parent = spans.get(ref["spanID"])
            if not parent or ref["refType"] != "CHILD_OF":
                continue
            caller = processes[parent["processID"]]["serviceName"]
            if op == "paid process" and parent["operationName"] == "paid publish":
                caller = "rabbitmq"
            if caller != service:
                edges.add(f"{caller} {service}")
    if not root or not edges or not re.fullmatch("[a-f0-9]{16,32}", trace["traceID"]):
        return None
    return {"id": trace["traceID"], "operation": root["operationName"],
            "start": root["startTime"] // 1000, "edges": sorted(edges)}


def recent():
    try:
        end = int(time()*1_000_000)
        r = requests.get("http://jaeger:16686/api/traces", timeout=3, params={
            "service": "gateway", "start": end-300_000_000, "end": end, "limit": 60})
        r.raise_for_status()
        traces = [summarize(t) for t in r.json()["data"] or []]
        return sorted(filter(None, traces), key=lambda t: t["start"], reverse=True)
    except (OSError, ValueError, TypeError, KeyError):
        return None


def snapshot():
    with ThreadPoolExecutor(10) as pool:
        traces = pool.submit(recent)
        checks = list(pool.map(probe, [*HTTP, *TCP, *DATA]))
        return {"checks": checks, "traces": traces.result()}
