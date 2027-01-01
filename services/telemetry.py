"""W3C trace propagation and bounded, asynchronous JSON log delivery."""
import json
import logging
import os
import queue
import socket
import threading
import time
from datetime import datetime, timezone

from flask import g, request
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

service = os.environ["SERVICE"]
provider = TracerProvider(resource=Resource.create({"service.name": service}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(timeout=3)))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("parcel")
propagation = TraceContextTextMapPropagator()
pending = queue.Queue(maxsize=1000)


def headers():
    carrier = {}
    propagation.inject(carrier)
    return carrier


def send_logs():
    # Never make checkout wait on Logstash. Retry the current record on reconnect.
    connection = None
    while True:
        record = pending.get()
        while True:
            try:
                if connection is None:
                    connection = socket.create_connection((os.environ["LOGSTASH_HOST"], 5044), 3)
                connection.sendall(record)
                break
            except OSError:
                if connection:
                    connection.close()
                connection = None
                time.sleep(2)


def log(message, level="INFO", **fields):
    ctx = trace.get_current_span().get_span_context()
    event = {"@timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
             "service": {"name": service}, "message": message,
             "log": {"level": level}, **fields}
    if ctx.is_valid:
        event.update(trace={"id": format(ctx.trace_id, "032x")},
                     span={"id": format(ctx.span_id, "016x")})
    line = json.dumps(event)
    print(line)
    try:
        pending.put_nowait((line + "\n").encode())
    except queue.Full:
        pass  # stdout remains available when the central sink is offline.


class ApplicationLogs(logging.Handler):
    def emit(self, record):
        log(self.format(record), record.levelname)


def install(app):
    threading.Thread(target=send_logs, daemon=True).start()
    logging.basicConfig(level=logging.INFO, handlers=[ApplicationLogs()])
    logging.getLogger("pika").setLevel(logging.WARNING)

    @app.before_request
    def begin():
        if request.path.startswith("/health") or request.path in ("/api/health", "/api/topology"):
            return
        route = request.url_rule.rule if request.url_rule else "unmatched"
        carrier = {key.lower(): value for key, value in request.headers.items()}
        g.scope = tracer.start_as_current_span(
            f"{request.method} {route}", kind=SpanKind.SERVER,
            context=propagation.extract(carrier),
            attributes={"http.request.method": request.method, "http.route": route})
        g.active_span = g.scope.__enter__()

    @app.after_request
    def finish(response):
        if "active_span" in g:
            span = g.active_span
            span.set_attribute("http.response.status_code", response.status_code)
            if response.status_code >= 500:
                span.set_status(StatusCode.ERROR)
            response.headers["X-Trace-ID"] = format(span.get_span_context().trace_id, "032x")
            if "cache_status" in g:
                response.headers["X-Cache"] = g.cache_status
            log(f"{request.method} {request.path}", status=response.status_code,
                request_id=g.trace, level="ERROR" if response.status_code >= 500 else "INFO")
        return response

    @app.teardown_request
    def close(error):
        if "scope" in g:
            scope = g.pop("scope")
            if error:
                g.active_span.record_exception(error)
                g.active_span.set_status(StatusCode.ERROR)
            scope.__exit__(None, None, None)
