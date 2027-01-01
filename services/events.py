import telemetry
from opentelemetry.trace import SpanKind
import os
import threading
import time
import pika
from core import app, db, rows, role


def run():
    while True:
        try:
            credentials = pika.PlainCredentials("parcel", os.environ["BROKER_PASSWORD"])
            with pika.BlockingConnection(pika.ConnectionParameters(
                    "rabbitmq", credentials=credentials, blocked_connection_timeout=10)) as conn:
                channel = conn.channel()
                channel.exchange_declare("paid", "fanout", durable=True)
                for queue in ("notifications", "shipping"):
                    channel.queue_declare(queue, durable=True)
                    channel.queue_bind(queue, "paid")
                if role == "orders":
                    channel.confirm_delivery()
                    while True:
                        with app.app_context():
                            for order in rows("""SELECT id,traceparent FROM orders
                                    LEFT JOIN contexts USING(id) WHERE sent=0 AND status!='Pending'"""):
                                publish(channel, order)
                        conn.sleep(0.5)
                else:
                    channel.basic_consume(role, consume)
                    channel.start_consuming()
        except Exception as exc:
            telemetry.log(f"Broker retry: {exc}", "WARNING")
            time.sleep(3)


def publish(channel, order):
    oid = order["id"]
    parent = telemetry.propagation.extract(order if order["traceparent"] else {})
    with telemetry.tracer.start_as_current_span(
            "paid publish", context=parent, kind=SpanKind.PRODUCER,
            attributes={"messaging.system": "rabbitmq", "order.id": oid}):
        props = pika.BasicProperties(delivery_mode=2, headers=telemetry.headers())
        channel.basic_publish("paid", "", str(oid).encode(), props, mandatory=True)
        with db() as c:
            c.execute("UPDATE orders SET sent=1 WHERE id=?", (oid,))
            c.execute("DELETE FROM contexts WHERE id=?", (oid,))
        telemetry.log("Payment event published", order_id=oid)


def consume(channel, method, props, body):
    with telemetry.tracer.start_as_current_span(
            "paid process", context=telemetry.propagation.extract(props.headers or {}),
            kind=SpanKind.CONSUMER, attributes={"messaging.system": "rabbitmq", "order.id": int(body)}):
        process(channel, method, body)
        telemetry.log("Payment event processed", order_id=int(body))


def process(channel, method, body):
    oid = int(body)
    message = f"Tracking PX{oid:08}" if role == "shipping" else f"Payment received for order #{oid}"
    with app.app_context(), db() as c:
        c.execute("INSERT OR IGNORE INTO events VALUES(?,?)", (oid, message))
    channel.basic_ack(method.delivery_tag)


def start():
    threading.Thread(target=run, daemon=True).start()
