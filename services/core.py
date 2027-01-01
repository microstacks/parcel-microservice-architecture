from contextlib import nullcontext
from opentelemetry.trace import get_current_span
import os, requests
import registry
import telemetry
from opentelemetry.trace import SpanKind, StatusCode
from uuid import uuid4
from flask import Flask, request, g, has_request_context

app = Flask(__name__)
role = os.environ["SERVICE"]


@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()


class Failure(Exception):
    def __init__(self, message, status=400):
        self.message = message
        self.status = status


@app.errorhandler(Failure)
def failed(error):
    return {"error": error.message}, error.status


@app.before_request
def trace():
    g.trace = request.headers.get("X-Request-ID") or uuid4().hex


telemetry.install(app)


@app.get("/health/<instance>")
def instance_health(instance):
    if instance != registry.INSTANCE:
        raise Failure("Wrong instance", 404)
    return health()


@app.get("/health")
def health():
    return {"service": role, "ok": True, "instance": registry.INSTANCE}


def call(service, path="/", data=None, trace=None):
    trace = trace or (g.trace if has_request_context() else uuid4().hex)
    try:
        scope = nullcontext(get_current_span()) if path == "/health" else telemetry.tracer.start_as_current_span(
                f"{service} {path}", kind=SpanKind.CLIENT,
                attributes={"server.address": service})
        with scope as span:
            r = requests.request("GET" if data is None else "POST",
                                 registry.discover(service) + path, json=data,
                                 headers={"X-Request-ID": trace, **telemetry.headers()},
                                 timeout=1 if path == "/health" else 8)
            span.set_attribute("http.response.status_code", r.status_code)
            if not r.ok:
                span.set_status(StatusCode.ERROR)
            if role == "gateway" and has_request_context() and "X-Cache" in r.headers:
                g.cache_status = r.headers["X-Cache"]
            result = r.json()
    except (requests.RequestException, ValueError):
        raise Failure(f"{service} unavailable", 503)
    if not r.ok:
        raise Failure(result["error"], r.status_code)
    return result
