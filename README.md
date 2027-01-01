# Parcel Commerce

A local commerce operations console with independently running HTTP services, durable RabbitMQ events and a private SQLite volume per stateful service. Nginx and the Consul UI/API are published on loopback. Requires Docker with a recent Compose v2 supporting `start_interval`.

![Dashboard](docs/dashboard.png)

## Run

From this directory, build the shared Python image once and start all services.

```sh
docker compose build gateway
docker compose up -d --wait
docker compose ps
```

Open [localhost:8080](http://localhost:8080). Set `PORT` in a local .env file to change the port. To override the local RabbitMQ password set `BROKER_PASSWORD` before the first run. RabbitMQ stores its initial credentials in the broker volume.

Select **New order**, choose a customer, product and quantity, and place the order. The detail view shows a tracking reference when the shipping worker processes the event. Mark the order shipped and delivered. Check inventory, payments and notifications to see the effects. Refresh the Services page to poll HTTP health and latency.

## Service registry

Open [Consul](http://localhost:8500/ui/) to inspect the gateway and eight backend APIs. Set `CONSUL_PORT` to change the host port. Consul also lists its own built-in service. The [Services page](http://localhost:8080/#Services) shows which backend instances responded.

Each API registers its container IP, port and unique instance ID. Consul probes an instance-specific HTTP endpoint every three seconds with a two-second timeout. Compose waits for the instance to pass. On shutdown the API deregisters. If it crashes, Consul excludes failing checks and schedules removal after a minute in critical state. Each API checks its registration every five seconds and restores it if missing, including after Consul restarts.

Gateway and backend HTTP clients query Consul for passing instances before each request and choose one at random. Discovery failures return 503. Compose DNS still connects Nginx to the gateway and provides the bootstrap addresses for Consul and RabbitMQ.

Consul uses one ephemeral development agent with no ACLs or TLS. Keep the management API local. A registry outage temporarily interrupts API routing.

## Test

With the stack running, run the integration test through Nginx.

```sh
docker compose run --rm --no-deps test
```

The test checks API health, invalid quantities, insufficient stock, concurrent retries with one order reference, pricing, inventory, payment records, recommendations, both event consumers and fulfillment transitions. Each successful run leaves one delivered order and consumes one unit. Use a separate Compose project and port for isolated test data if desired.

```sh
export PORT=8081 CONSUL_PORT=8501
docker compose -p parcel-test up -d --wait
docker compose -p parcel-test run --rm --no-deps test python /tests/test_registry.py
docker compose -p parcel-test run --rm --no-deps test
docker compose -p parcel-test down
unset PORT CONSUL_PORT
```

The registry test temporarily takes the catalog out of discovery, verifies that the gateway rejects traffic while the catalog remains reachable over DNS, then tests recovery and automatic re-registration. Use an isolated project for this test.

Inspect correlated HTTP logs with `docker compose logs -f gateway orders inventory payments`. Stop with `docker compose down`. Named volumes persist. Adding `-v` permanently deletes the project's local data.

## Architecture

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
```

Python services use Flask and Waitress, with separate containers and one shared image selected by SERVICE. Nginx supplies a request ID forwarded across synchronous calls. Services do not read each other's databases.

- `GET /api/health` polls the eight backend HTTP endpoints. It does not verify broker connectivity. The integration test verifies event delivery.
- `GET /api/{orders,catalog,customers,inventory,payments,shipping,notifications,recommendations}` reads the named resource.
- `POST /api/orders` accepts one line item, for example `{"customer":1,"product":2,"qty":1,"ref":"demo-request-001"}`. Use a unique reference and reuse it on retries. Prices are computed by the server in US cents.
- `POST /api/orders/{id}/advance` moves an order from Processing to Shipped to Delivered.

Orders persist pending work before reserving stock and recording payment. A background worker retries pending work every ten seconds. Reservations and charges are keyed by reference. The paid order row also serves as an outbox. Publisher confirmations precede marking events sent. Both consumers commit before acknowledging and deduplicate by order ID.

## Scope

Designed for local evaluation with one replica per service. Historical sales and initial stock are seeded separately. Only new orders generate payment, notification and shipping records. Recommendations rank available products by units sold. Payments always simulate success, shipping generates local tracking IDs and notifications stay in-app.

This console has no sign-in or authorization. Keep it on loopback. Production use would require access control, managed secrets, TLS, provider integrations, failure compensation for declined payments, database migrations, backups and monitoring. The diagram's CMS, AMP delivery, centralized logging and distributed tracing infrastructure are outside this example.
