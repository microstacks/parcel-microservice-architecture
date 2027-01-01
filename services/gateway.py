import topology
import os
from contextvars import copy_context
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from flask import request, g
from core import app, call, Failure

services = ["catalog", "customers", "inventory", "orders", "payments",
            "shipping", "notifications", "recommendations"]


@app.get("/api/health")
def service_health():
    trace = g.trace

    def check(service):
        start = monotonic()
        try:
            result = call(service, "/health", trace=trace)
            result["ms"] = round((monotonic()-start)*1000)
            return result
        except Failure:
            return {"service": service, "ok": False}

    with ThreadPoolExecutor(8) as pool:
        tasks = [pool.submit(copy_context().run, check, name) for name in services]
        return [task.result() for task in tasks], 200, {
            "X-Jaeger-Port": os.environ["JAEGER_PORT"],
            "X-Kibana-Port": os.environ["KIBANA_PORT"],
        }


@app.get("/api/<service>")
def read(service):
    if service not in services:
        raise Failure("Unknown service", 404)
    return call(service)


@app.post("/api/orders")
def create():
    return call("orders", data=request.json), 201


@app.post("/api/orders/<int:oid>/advance")
def advance(oid):
    return call("orders", f"/{oid}/advance", {})

app.add_url_rule("/api/topology", view_func=topology.snapshot)
