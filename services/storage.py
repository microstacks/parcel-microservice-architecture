"""Service-owned persistence. Redis caches responses but never authorizes writes."""
import json
import os
from functools import wraps

import redis
from flask import g
from opentelemetry.trace import SpanKind, get_current_span

import telemetry

role = os.environ["SERVICE"]
cache = redis.Redis(host="redis", password=os.environ["REDIS_PASSWORD"],
                    socket_connect_timeout=.3, socket_timeout=.4, decode_responses=True)


def span(system, operation):
    return telemetry.tracer.start_as_current_span(
        f"{system} {operation}", kind=SpanKind.CLIENT,
        attributes={"db.system": system, "db.operation": operation})


if role in {"customers", "orders", "inventory", "payments", "shipping"}:
    import psycopg
    from psycopg.rows import dict_row

    class Connection(psycopg.Connection):
        def execute(self, query, *args, **kwargs):
            # Background outbox scans have no parent trace.
            if not get_current_span().get_span_context().is_valid:
                return super().execute(query, *args, **kwargs)
            with span("postgresql", str(query).split()[0].upper()):
                return super().execute(query, *args, **kwargs)


if role in {"catalog", "notifications"}:
    from pymongo import MongoClient
    documents = MongoClient("mongodb", username=role, password=os.environ["DB_PASSWORD"],
                            authSource=role, serverSelectionTimeoutMS=2000,
                            socketTimeoutMS=3000)[role]


def db():
    if "db" not in g:
        g.db = Connection.connect(host="postgres", user=role, dbname=role,
                                  password=os.environ["DB_PASSWORD"], autocommit=True,
                                  connect_timeout=3, row_factory=dict_row)
    return g.db


def rows(sql, args=()):
    return db().execute(sql, args).fetchall()


def invalidate(*names):
    # A short-lived marker changes the WATCHed key even on a concurrent cold miss.
    try:
        with span("redis", "invalidate"):
            with cache.pipeline() as pipe:
                for name in names:
                    pipe.set(f"parcel:{name}", "", ex=30)
                pipe.execute()
    except redis.RedisError:
        telemetry.log("Cache invalidation unavailable", "WARNING")


def cached(ttl):
    def wrap(read):
        @wraps(read)
        def serve():
            key = f"parcel:{role}"
            result = None
            status = "BYPASS"
            try:
                with cache.pipeline() as pipe:
                    with span("redis", "GET") as op:
                        pipe.watch(key)
                        value = pipe.get(key)
                        op.set_attribute("cache.hit", bool(value))
                    if value:
                        result, status = json.loads(value), "HIT"
                    else:
                        result = read()
                        with span("redis", "SET"):
                            pipe.multi()
                            pipe.set(key, json.dumps(result), ex=ttl)
                            pipe.execute()
                        status = "MISS"
            except redis.WatchError:
                # A concurrent commit invalidated this read. Leave the cache alone.
                result = read()
            except redis.RedisError:
                if result is None:
                    result = read()
            telemetry.log("Cache read", cache_status=status)
            return result, 200, {"X-Cache": status}
        return serve
    return wrap
