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
                            for order in rows("SELECT id FROM orders WHERE sent=0 AND status!='Pending'"):
                                channel.basic_publish("paid", "", str(order["id"]).encode(),
                                                      pika.BasicProperties(delivery_mode=2), mandatory=True)
                                with db() as c:
                                    c.execute("UPDATE orders SET sent=1 WHERE id=?", (order["id"],))
                        conn.sleep(0.5)
                else:
                    channel.basic_consume(role, consume)
                    channel.start_consuming()
        except Exception as exc:
            print("Broker retry", exc)
            time.sleep(3)


def consume(channel, method, props, body):
    oid = int(body)
    message = f"Tracking PX{oid:08}" if role == "shipping" else f"Payment received for order #{oid}"
    with app.app_context(), db() as c:
        c.execute("INSERT OR IGNORE INTO events VALUES(?,?)", (oid, message))
    channel.basic_ack(method.delivery_tag)


def start():
    threading.Thread(target=run, daemon=True).start()
