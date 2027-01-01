"""Check published endpoints without binding any public sockets."""
import json
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
ports = {"web": 80, "consul": 8500, "jaeger": 16686, "kibana": 5601}
for address in ("", "203.0.113.8", "127.0.0.1"):
    env = dict(os.environ, PUBLIC_IP=address, PORT="", CONSUL_PORT="", JAEGER_PORT="", KIBANA_PORT="")
    config = json.loads(subprocess.check_output(
        ["docker", "compose", "config", "--format", "json"], cwd=root, env=env))
    published = {name: service["ports"] for name, service in config["services"].items()
                 if service.get("ports")}
    assert published.keys() == ports.keys(), published
    for name, port in ports.items():
        binding, = published[name]
        assert binding["host_ip"] == (address or "0.0.0.0"), binding
        assert int(binding["published"]) == binding["target"] == port, binding
print("PASS default, explicit IPv4 and loopback bindings")
