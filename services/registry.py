import logging
"""Consul registration, recovery and passing-only discovery for the HTTP APIs."""
import os
import random
import socket
import threading
from ipaddress import IPv4Address

import requests

BASE = os.getenv("CONSUL_HTTP_ADDR", "http://consul:8500") + "/v1"
NAME = os.environ["SERVICE"]
INSTANCE = f"{NAME}-{socket.gethostname()}"
PORT = 8000
stop = threading.Event()


def passing(name):
    response = requests.get(f"{BASE}/health/service/{name}",
                            params={"passing": "true"}, timeout=2)
    response.raise_for_status()
    return [entry["Service"] for entry in response.json()]


def discover(name):
    instances = passing(name)
    if not instances:
        raise requests.ConnectionError(f"No passing instance for {name}")
    service = random.choice(instances)
    return f"http://{IPv4Address(service['Address'])}:{int(service['Port'])}"


def maintain():
    address = socket.gethostbyname(socket.gethostname())
    registration = {
        "Name": NAME, "ID": INSTANCE, "Address": address, "Port": PORT,
        "Check": {
            "HTTP": f"http://{address}:{PORT}/health/{INSTANCE}",
            "Interval": "3s", "Timeout": "2s",
            "DeregisterCriticalServiceAfter": "1m",
        },
    }
    while not stop.is_set():
        try:
            response = requests.get(f"{BASE}/agent/service/{INSTANCE}", timeout=2)
            if response.status_code == 404:
                requests.put(f"{BASE}/agent/service/register", json=registration,
                             timeout=2).raise_for_status()
                logging.info("Registered %s %s", INSTANCE, address)
            else:
                response.raise_for_status()
        except requests.RequestException as exc:
            logging.warning("Consul registration retry %s", exc)
        stop.wait(5)


def start():
    worker = threading.Thread(target=maintain, daemon=True)
    worker.start()
    return worker


def shutdown(worker):
    stop.set()
    worker.join(timeout=5)
    try:
        requests.put(f"{BASE}/agent/service/deregister/{INSTANCE}",
                     timeout=2).raise_for_status()
        logging.info("Deregistered %s", INSTANCE)
    except requests.RequestException as exc:
        logging.warning("Consul deregistration failed %s", exc)


if __name__ == "__main__":
    # Compose readiness requires this instance, not just a healthy sibling.
    raise SystemExit(0 if any(s["ID"] == INSTANCE for s in passing(NAME)) else 1)
