import importlib
from core import app, role

with app.app_context():
    importlib.import_module(role if role in ("orders", "gateway") else "resources")

from waitress import serve
serve(app, host="0.0.0.0", port=8000, threads=8)
