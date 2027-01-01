# Parcel Commerce

A local commerce operations console with independently running HTTP services, durable RabbitMQ events and a private SQLite volume per stateful service. Only Nginx is published, on loopback. Requires Docker with a recent Compose v2 supporting `start_interval`.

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

## Test

With the stack running, run the integration test through Nginx.

```sh
docker compose run --rm --no-deps test
```

The test checks API health, invalid quantities, insufficient stock, concurrent retries with one order reference, pricing, inventory, payment records, recommendations, both event consumers and fulfillment transitions. Each successful run leaves one delivered order and consumes one unit. Use a separate Compose project and port for isolated test data if desired.

```sh
PORT=8081 docker compose -p parcel-test up -d --wait
PORT=8081 docker compose -p parcel-test run --rm --no-deps test
PORT=8081 docker compose -p parcel-test down
```

Inspect correlated HTTP logs with `docker compose logs -f gateway orders inventory payments`. Stop with `docker compose down`. Named volumes persist. Adding `-v` permanently deletes the project's local data.

## Architecture

```mermaid
flowchart LR
  UI[Responsive web UI] --> N[Nginx]
  N --> G[API gateway]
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

Compose DNS resolves service names. Python services use Flask and Waitress, with separate containers and one shared image selected by SERVICE. Nginx supplies a request ID forwarded across synchronous calls. Services do not read each other's databases.

- `GET /api/health` polls the eight backend HTTP endpoints. It does not verify broker connectivity. The integration test verifies event delivery.
- `GET /api/{orders,catalog,customers,inventory,payments,shipping,notifications,recommendations}` reads the named resource.
- `POST /api/orders` accepts one line item, for example `{"customer":1,"product":2,"qty":1,"ref":"demo-request-001"}`. Use a unique reference and reuse it on retries. Prices are computed by the server in US cents.
- `POST /api/orders/{id}/advance` moves an order from Processing to Shipped to Delivered.

Orders persist pending work before reserving stock and recording payment. A background worker retries pending work every ten seconds. Reservations and charges are keyed by reference. The paid order row also serves as an outbox. Publisher confirmations precede marking events sent. Both consumers commit before acknowledging and deduplicate by order ID.

## Scope

Designed for local evaluation with one replica per service. Historical sales and initial stock are seeded separately. Only new orders generate payment, notification and shipping records. Recommendations rank available products by units sold. Payments always simulate success, shipping generates local tracking IDs and notifications stay in-app.

This console has no sign-in or authorization. Keep it on loopback. Production use would require access control, managed secrets, TLS, provider integrations, failure compensation for declined payments, database migrations, backups and monitoring. The diagram's dedicated registry, CMS, AMP delivery, centralized logging and distributed tracing infrastructure are outside this example.
