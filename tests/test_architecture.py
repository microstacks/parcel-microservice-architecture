"""Validate the deployment diagram without starting containers."""
import subprocess
from pathlib import Path
from xml.etree import ElementTree

root = Path(__file__).resolve().parents[1]
services = subprocess.check_output(
    ["docker", "compose", "config", "--services"], cwd=root, text=True
).splitlines()
runtime = set(services) - {"db-init", "kibana-setup", "test"}
svg = ElementTree.parse(root / "docs" / "architecture.svg")
nodes = [n.get("data-node") for n in svg.iter() if "data-node" in n.attrib]
assert set(nodes) == runtime | {"browser"} and len(nodes) == len(set(nodes))

apis = "customers catalog inventory payments recommendations orders shipping notifications".split()
expected = {
    "browser web", "web gateway", "orders rabbitmq", "rabbitmq shipping",
    "rabbitmq notifications", "recommendations orders", "recommendations inventory",
    "logstash elasticsearch", "kibana elasticsearch",
}
for api in apis:
    expected.update({f"gateway {api}", f"{api} redis"})
for api in apis + ["gateway"]:
    expected.update({f"{api} consul", f"{api} jaeger", f"{api} logstash"})
for api in ("customers", "inventory", "orders", "payments", "shipping"):
    expected.add(f"{api} postgres")
for api in ("catalog", "notifications"):
    expected.add(f"{api} mongodb")
for api in ("catalog", "inventory", "payments", "customers"):
    expected.add(f"orders {api}")

paths = [p for p in svg.iter() if "data-edge" in p.attrib]
edges = {p.get("data-edge") for p in paths}
assert edges == expected, edges ^ expected
assert len(edges) == len(paths)
assert all(p.get("marker-end") and p.get("data-kind") for p in paths)
print(f"PASS {len(runtime)} running services, browser and {len(edges)} directed edges")
