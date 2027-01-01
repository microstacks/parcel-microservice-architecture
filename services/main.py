import importlib
import signal

from waitress import serve
from core import app, role
import registry


def terminate(*_):
    raise SystemExit(0)


with app.app_context():
    importlib.import_module(role if role in ("orders", "gateway") else "resources")

signal.signal(signal.SIGTERM, terminate)
worker = registry.start()
try:
    serve(app, host="0.0.0.0", port=8000, threads=8)
finally:
    registry.shutdown(worker)
