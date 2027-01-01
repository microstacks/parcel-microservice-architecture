"""Run on a disposable Compose project. Temporarily disables catalog discovery."""
import time

import requests

base = "http://consul:8500/v1"
api = "http://web/api"
names = ("gateway", "catalog", "orders", "customers", "inventory", "payments",
         "shipping", "notifications", "recommendations")


def passing(name):
    r = requests.get(f"{base}/health/service/{name}?passing=true", timeout=5)
    r.raise_for_status()
    return [item["Service"] for item in r.json()]


def wait_for(check):
    for _ in range(60):
        if check():
            return
        time.sleep(.5)
    raise AssertionError("Consul convergence timed out")


for name in names:
    wait_for(lambda: passing(name))
    service, = passing(name)
    address = f"http://{service['Address']}:{service['Port']}/health"
    assert requests.get(address, timeout=4).json()["instance"] == service["ID"]

catalog = passing("catalog")[0]
endpoint = f"{base}/agent/service/maintenance/{catalog['ID']}"
try:
    requests.put(endpoint, params={"enable": "true"}, timeout=5).raise_for_status()
    wait_for(lambda: not passing("catalog"))
    assert requests.get("http://catalog:8000/health", timeout=4).ok
    assert requests.get(api+"/catalog", timeout=5).status_code == 503
    assert requests.get(api+"/inventory", timeout=5).ok
finally:
    requests.put(endpoint, params={"enable": "false"}, timeout=5).raise_for_status()

wait_for(lambda: passing("catalog"))
assert requests.get(api+"/catalog", timeout=5).ok
requests.put(f"{base}/agent/service/deregister/{catalog['ID']}", timeout=5).raise_for_status()
wait_for(lambda: passing("catalog"))
assert requests.get(api+"/catalog", timeout=5).ok
print("PASS: nine registrations, maintenance exclusion, no DNS fallback, recovery and re-registration")
