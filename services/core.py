import os, sqlite3, requests
import registry
from uuid import uuid4
from flask import Flask, request, g, has_request_context

app = Flask(__name__)
role = os.environ["SERVICE"]


def db():
    if "db" not in g:
        g.db = sqlite3.connect("/data/store.db", timeout=10)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()


def rows(sql, args=()):
    return [dict(r) for r in db().execute(sql, args)]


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


@app.after_request
def log(response):
    if not request.path.startswith("/health"):
        print(role, g.trace, request.path, response.status_code)
    return response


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
        r = requests.request("GET" if data is None else "POST",
                             registry.discover(service) + path, json=data,
                             headers={"X-Request-ID": trace},
                             timeout=1 if path == "/health" else 8)
        result = r.json()
    except (requests.RequestException, ValueError):
        raise Failure(f"{service} unavailable", 503)
    if not r.ok:
        raise Failure(result["error"], r.status_code)
    return result
