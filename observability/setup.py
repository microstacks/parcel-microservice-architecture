"""Create a Kibana Discover data view on first boot."""
import requests

url = "http://kibana:5601/api/data_views/data_view"
view = {"id": "parcel-logs", "name": "Parcel services",
        "title": "parcel-logs-*", "timeFieldName": "@timestamp"}
r = requests.get(url + "/parcel-logs", timeout=20)
if r.status_code == 404:
    r = requests.post(url, headers={"kbn-xsrf": "setup"},
                      json={"data_view": view}, timeout=30)
if not r.ok:
    print(r.text)
r.raise_for_status()
print("Parcel data view ready")
