# Parcel Commerce

A local commerce operations console with independently running HTTP services, durable RabbitMQ events, PostgreSQL and MongoDB databases owned by individual services, and Redis caching. Nginx, Consul, Jaeger and Kibana listen on all host IPv4 interfaces by default. Requires Docker with a recent Compose v2 supporting `start_interval`.

![Dashboard](docs/dashboard.png)

## Network access

Before starting on a Droplet, apply a DigitalOcean Cloud Firewall. The demo has no sign-in or TLS. Limit SSH and the management ports to trusted operator IPs. Only allow public HTTP for an intentional demo with disposable data. Anyone with access to the dashboard can place and advance simulated orders.

| Endpoint | Default TCP port | Recommended access |
|---|---:|---|
| Parcel and its API | 80 | Demo audience |
| Consul UI and management API | 8500 | Operators only |
| Jaeger | 16686 | Operators only |
| Kibana | 5601 | Operators only |

To bind only to the Droplet's public IPv4 address, set `PUBLIC_IP` in the repository's `.env` file to that address. It must be assigned to a host interface. The default `0.0.0.0` also accepts connections on private interfaces. Use `PUBLIC_IP=127.0.0.1` for a local-only deployment. PostgreSQL, MongoDB, Redis, RabbitMQ, Elasticsearch and Logstash stay on the internal Docker network.

## Run

For a new deployment, build the shared Python image and start the stack. **For an existing SQLite deployment, follow the migration steps below before the first start.**

```sh
docker compose build gateway
docker compose up -d --wait
docker compose wait kibana-setup
docker compose ps
```

Open `http://YOUR_DROPLET_IP/` or [localhost](http://localhost/) for local testing. Set `PORT` in a local .env file to change the port. To override the local RabbitMQ password set `BROKER_PASSWORD` before the first run. RabbitMQ stores its initial credentials in the broker volume.

Select **New order**, choose a customer, product and quantity, and place the order. The detail view shows a tracking reference when the shipping worker processes the event. Mark the order shipped and delivered. Check inventory, payments and notifications to see the effects. Refresh the Services page to poll HTTP health and latency.

## Databases and cache

The **Data stores** filter on the Services page highlights all 15 database and cache connections. Select a database or Redis to see its clients. The gateway runs a PostgreSQL query, MongoDB ping and Redis ping. Redis displays server-wide key counts, hits and misses since startup, including other Redis operations. Trace filtering shows observed database and cache calls alongside service calls.

| Service | Source of truth | Redis read TTL |
| --- | --- | --- |
| Customers | PostgreSQL | 120 s |
| Orders and event outbox | PostgreSQL | 10 s |
| Inventory and reservations | PostgreSQL | 10 s |
| Payments | PostgreSQL | 10 s |
| Shipping | PostgreSQL | 5 s |
| Catalog | MongoDB | 300 s |
| Notifications | MongoDB | 5 s |
| Recommendations | Orders and inventory APIs | 20 s |

One PostgreSQL server and one MongoDB server host seven logical databases. Each has its own service account. The one-shot `db-init` job provisions credentials, applies the initial schema and seeds new stores only once. All three data ports are internal. Local credentials in Compose are development defaults. Set overrides in .env before initialization. Existing accounts require separate password rotation.

The eight backend services share a Redis credential and use service-prefixed keys. Redis is disposable. It uses a 64 MB LRU limit and stores one expiring JSON list per service. Check the `X-Cache` response header for HIT, MISS or BYPASS. A committed write invalidates affected lists, including recommendation dependencies. Redis WATCH prevents an overlapping read from restoring a stale entry. On Redis failure reads fall back to the source. If invalidation fails while an old entry survives, it can be stale until TTL expiry. Stock checks, idempotency, event deduplication and payment records remain authoritative in the databases.

### Import from SQLite once

Stop the previous deployment with its original Compose file. Keep the project name and all seven old volumes. Back them up before switching versions. From the new checkout, before seeding the new databases, run

```sh
docker compose build gateway
docker compose up -d --wait postgres mongodb
docker compose -f compose.yaml -f compose.migrate.yaml run --rm --no-deps db-init
docker compose up -d --wait
```

The override mounts the seven legacy volumes read-only. The importer checks integrity, copies data, verifies each table or collection, and advances the order sequence. It skips previously imported databases and refuses to import over seeded databases. Review the verification output before startup. Normal operation uses no SQLite files. The previous volumes are point-in-time copies and receive no new writes.

## Service registry

Open `http://YOUR_DROPLET_IP:8500/ui/` or [local Consul](http://localhost:8500/ui/) to inspect the gateway and eight backend APIs. Set `CONSUL_PORT` to change the host port. Consul also lists its own built-in service. The [Services page](http://localhost/#Services) shows which backend instances responded.

Each API registers its container IP, port and unique instance ID. Consul probes an instance-specific HTTP endpoint every three seconds with a two-second timeout. Compose waits for the instance to pass. On shutdown the API deregisters. If it crashes, Consul excludes failing checks and schedules removal after a minute in critical state. Each API checks its registration every five seconds and restores it if missing, including after Consul restarts.

Gateway and backend HTTP clients query Consul for passing instances before each request and choose one at random. Discovery failures return 503. Compose DNS still connects Nginx to the gateway and provides the bootstrap addresses for Consul and RabbitMQ.

Consul uses one ephemeral development agent with no ACLs or TLS. Restrict its management API in the cloud firewall. A registry outage temporarily interrupts API routing.

## Interactive service map

Open [Services](http://localhost/#Services). The single diagram shows the browser, all 19 running Compose services and 63 directed connections. Select a node to highlight incoming and outgoing connections. Use the trace selector to isolate one request, or select **Observability** to highlight tracing and logging paths on the same canvas. The map uses the same SVG as the documentation. Generate it with `python3 tools/architecture.py` and verify it with `python3 tests/test_architecture.py`. Its `data-node` and `data-edge` attributes identify the services and directed connections.

The browser polls `/api/health` and `/api/topology` every ten seconds while the page is open. Backend timings include Consul discovery. The web and gateway indicators reflect successful API access, and the browser indicator uses its network status. RabbitMQ and Logstash probes check TCP listeners only. The other infrastructure probes use HTTP. Unknown indicates missing check data.

Moving dots replay dependencies found in up to 60 recent Jaeger traces from the gateway over five minutes. They indicate recorded calls, including failed attempts, not current throughput. Registration and telemetry arrows describe configuration. A quiet map can mean no recent requests or missing traces.

## Distributed tracing and centralized logging

Open **Services** for Jaeger and Kibana links using the current browser hostname. Override `JAEGER_PORT` or `KIBANA_PORT` in .env if needed. The first start downloads large images and Kibana may take several minutes to initialize.

1. Create an order and wait a few seconds for ingestion. Open **View trace** or **View logs** in its detail panel. The browser remembers these links until the page reloads.
2. For API requests copy the `X-Trace-ID` response header. Paste it into Jaeger or search the **Parcel services** data view in Discover with `trace.id : "your-id"`. Expand the time picker for older orders.
3. Inspect the gateway, orders, catalog, customers, inventory and payments spans. The orders outbox saves W3C trace context in PostgreSQL. Its publisher injects that context into RabbitMQ messages for the shipping and notification workers.

All nine Python services send OpenTelemetry spans via OTLP/HTTP. Jaeger keeps up to 3,000 traces in memory. Restarting it clears traces. Application logs go to stdout and a background TCP sender that feeds Logstash. Structured events include service, level, timestamp and, within a span, trace and span IDs. Infrastructure container logs remain available through Docker. The per-process log queue holds 1,000 records. Outages and restarts can lose telemetry. No request bodies are logged.

Logstash creates daily `parcel-logs-*` indices in a private Elasticsearch volume. The one-time Kibana setup creates a data view. The stack has no automatic log expiry. Development endpoints have no authentication or TLS. Restrict access at the network edge.

## Test

With the stack running, run the integration test through Nginx.

```sh
docker compose run --rm --no-deps test
docker compose run --rm --no-deps test python /tests/test_observability.py
```

The observability test places one additional paid order and matches its Jaeger trace, producer and consumer relationships, indexed logs and Kibana view. The commerce test checks API health, invalid quantities, insufficient stock, concurrent retries with one order reference, pricing, inventory, payment records, recommendations, both event consumers and fulfillment transitions. Each successful run leaves one delivered order and consumes one unit. Use a separate Compose project and port for isolated test data if desired.

```sh
export PORT=8081 CONSUL_PORT=8501
docker compose -p parcel-test up -d --wait web catalog inventory orders payments customers recommendations shipping notifications redis
docker compose -p parcel-test run --rm --no-deps test python /tests/test_registry.py
docker compose -p parcel-test run --rm --no-deps test
docker compose -p parcel-test run --rm --no-deps test python /tests/test_storage.py
docker compose -p parcel-test stop redis
docker compose -p parcel-test run --rm --no-deps test python /tests/test_storage.py offline
docker compose -p parcel-test down
unset PORT CONSUL_PORT
```

The registry test temporarily takes the catalog out of discovery, verifies that the gateway rejects traffic while the catalog remains reachable over DNS, then tests recovery and automatic re-registration. Use an isolated project for this test.

Inspect correlated HTTP logs with `docker compose logs -f gateway orders inventory payments`. Stop with `docker compose down`. Named volumes persist. Adding `-v` permanently deletes the project's local data.

## Architecture

![Microservice Architecture and Modular Architecture](docs/architecture-comparison.png)

[Microservice Architecture PNG](docs/microservice-architecture.png) · [Portrait SVG](docs/microservice-architecture.svg) · [Side-by-side PNG](docs/architecture-comparison.png)

### Original service map

![Parcel Commerce services and protocol flows](docs/architecture.png)

[Editable SVG](docs/architecture.svg) · [Full-resolution PNG](docs/architecture.png)

```mermaid
flowchart LR
  UI[Responsive web UI] --> N[Nginx]
  N --> G[API gateway]
  G -. discovery .-> D[Consul registry]
  O -. discovery .-> D
  R -. discovery .-> D
  G --> O[Orders]
  G --> C[Catalog]
  G --> U[Customers]
  G --> I[Inventory]
  G --> P[Payments]
  G --> R[Recommendations]
  G --> S[Shipping]
  G --> A[Notifications]
  R --> O
  R --> I
  O --> C
  O --> U
  O --> I
  O --> P
  O --> Q{RabbitMQ}
  Q --> S
  Q --> A
  O & I & U & P & S --> PG[(PostgreSQL)]
  A & C --> M[(MongoDB)]
  O & I & U & P & S & A & C & R --> Cache[(Redis)]
  APIs[All Python APIs] -->|OTLP| J[Jaeger]
  APIs -->|JSON over TCP| L[Logstash]
  L --> E[Elasticsearch]
  K[Kibana] --> E
```

Python services use Flask and Waitress, with separate containers and one shared image selected by SERVICE. Nginx supplies a request ID forwarded across synchronous calls. Services do not read each other's databases.

- `GET /api/health` polls the eight backend HTTP endpoints. It does not verify broker connectivity. The integration test verifies event delivery.
- `GET /api/{orders,catalog,customers,inventory,payments,shipping,notifications,recommendations}` reads the named resource.
- `POST /api/orders` accepts one line item, for example `{"customer":1,"product":2,"qty":1,"ref":"demo-request-001"}`. Use a unique reference and reuse it on retries. Prices are computed by the server in US cents.
- `POST /api/orders/{id}/advance` moves an order from Processing to Shipped to Delivered.

Orders persist pending work before reserving stock and recording payment. A background worker retries pending work every ten seconds. Reservations and charges are keyed by reference. The paid order row also serves as an outbox. Publisher confirmations precede marking events sent. Both consumers commit before acknowledging and deduplicate by order ID.

## Scope

Designed for local evaluation with one replica per service. Historical sales and initial stock are seeded separately. Only new orders generate payment, notification and shipping records. Recommendations rank available products by units sold. Payments always simulate success, shipping generates local tracking IDs and notifications stay in-app.

This console has no sign-in or authorization. Keep it on loopback. Production use would require access control, managed secrets, TLS, provider integrations, failure compensation for declined payments, database migrations, backups and monitoring. The diagram's CMS and AMP delivery are outside this example.

## License

[MIT License](LICENSE)
