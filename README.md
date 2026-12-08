# Logistics Data Platform

Logistics Data Platform is a local batch pipeline for synthetic logistics data. It combines warehouse orders and carrier shipment records in PostgreSQL so an analyst can measure warehouse workload, late deliveries, lead time, carrier exceptions and data quality. The project includes a local dashboard, optional Airflow orchestration, a PySpark export to Parquet and local Blob Storage publishing with Azurite.

For a step-by-step introduction in Spanish, see the [beginner's guide](docs/guia-desde-cero-es.md).

```mermaid
flowchart LR
    A[Airflow DAG] -. orchestrates .-> G
    A -. orchestrates .-> P
    G[Seeded Python generator] --> O[Orders CSV]
    G --> S[Shipments JSON]
    O --> P[Python and pandas]
    S --> P
    P --> D[(PostgreSQL orders and shipments)]
    P --> R[(PostgreSQL rejected records)]
    D --> Q[SQL reports]
    R --> Q
    Q --> UI[Local dashboard]
    D --> SINK[Optional PySpark export]
    SINK --> PARQUET[(Parquet data and delivery metrics)]
    PARQUET --> BLOB[(Local Blob Storage in Azurite)]
```

## Run locally

Start Docker Desktop (or Docker Engine with Docker Compose v2 or newer). Run these commands from the project directory. Python runs inside the container.

```powershell
docker compose up -d --wait db
docker compose build etl
docker compose run --rm etl python -m logistics.generate
docker compose run --rm etl
```

The generator writes two files under `data/` using seed 42 and a fixed calendar. The ETL reads 1,002 records from each source. Expect **1,000 orders, 999 shipments and 5 rejected records**.

Run the business queries and inspect the rejected records in PowerShell.

```powershell
Get-Content sql/analytics.sql | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U logistics -d logistics
docker compose exec -T db psql -X -U logistics -d logistics -c "SELECT source_file, record_number, reason, payload FROM rejected_records ORDER BY source_file, record_number;"
```

In Bash, use `docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U logistics -d logistics < sql/analytics.sql`.

Repeat the ETL command with the same files to reproduce the same rows, including rejects. Run the tests while the database is up.

```powershell
docker compose run --rm etl python -m unittest discover -s tests -v
docker compose down
```

The tests cover malformed files, deterministic inputs, validation, duplicate handling, rerun equality and rollback on a failed insert. The database test uses an isolated schema and rolls it back. `docker compose down` stops the services and preserves the named database volume.

## Run with Airflow

The optional Airflow 3.4 service uses standalone mode for local development. It starts PostgreSQL as a dependency and serves the Airflow UI at `http://localhost:8080`.

```powershell
docker compose up --build -d airflow
docker compose exec -T airflow airflow dags list
docker compose exec -T airflow airflow dags trigger logistics_batch
docker compose exec -T airflow airflow dags list-runs logistics_batch
```

Wait for `logistics_batch` to appear in the DAG list before triggering it. The DAG runs on demand. It generates its own synthetic input files inside the Airflow container, then calls the same ETL used in the direct workflow. The Airflow state volume holds its run history and task logs. The logistics tables are still stored in PostgreSQL.

The local UI uses the generated `admin` password. To view it on your machine, run `docker compose exec -T airflow cat /opt/airflow/state/simple_auth_manager_passwords.json.generated`. To stop Airflow and PostgreSQL while keeping both volumes, run `docker compose --profile airflow down`.

## Export to Parquet with PySpark

After loading the PostgreSQL tables through the ETL or the Airflow DAG, run:

```powershell
docker compose run --build --rm spark
```

The Spark service reads accepted orders and shipments from a single PostgreSQL transaction. It writes typed Parquet datasets and calculates delivery performance from those files. Each successful export writes a new `data/parquet/snapshot-<id>/` directory with `orders`, `shipments` and `delivery_performance` datasets. Spark runs on two local threads. The export loads the source rows into the Python driver and is sized for the local demo. PostgreSQL retains the rejected records.

## Publish a snapshot to local Blob Storage

After exporting a Parquet snapshot, select it by directory name. This example publishes the most recent local export.

```powershell
$snapshot = Get-ChildItem data/parquet -Directory -Filter 'snapshot-*' |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1 -ExpandProperty Name
docker compose run --build --rm -T blob-upload $snapshot
```

Compose starts Azurite with the emulator's public test account. The uploader reads the snapshot through a read-only mount and writes its Parquet files under the snapshot ID in the `logistics-parquet` Blob container. It writes `manifest.json` last, with the path, size and SHA-256 of each file. Repeating the same upload reuses matching blobs. Azurite data persists in the `azurite_data` volume. This workflow runs entirely on the local Compose network.

## Continuous integration

The GitHub Actions workflow in `.github/workflows/ci.yml` runs the core ETL checks on pushes and pull requests. It starts PostgreSQL with Compose, runs the test suite, generates and loads the synthetic data through the public commands, checks the table counts and executes the report SQL. The optional Airflow, Spark and Azurite services are verified separately.

## Open the dashboard

After loading the PostgreSQL tables, start the optional dashboard service.

```powershell
docker compose up --build -d dashboard
```

Open [Logistics Performance](http://127.0.0.1:8501). The dashboard uses the same queries as the SQL reports. It shows the latest loaded snapshot, with a warehouse filter for delivery performance. After loading a new batch, use **Refresh data** to update the view. Stop the dashboard with `docker compose stop dashboard`.

## Data contracts and load behavior

| Table | Grain | Validation |
| --- | --- | --- |
| `orders` | One row per order ID | Known warehouse, valid dates, promise on or after order date, positive whole units |
| `shipments` | At most one row per order ID | Accepted parent order, carrier present, known status, valid delivery date for delivered orders |
| `rejected_records` | One row per source and rejected record position | First applicable reason and original field values as JSONB |

The first valid occurrence of an ID wins within each source. A valid order can have no accepted shipment. Record positions start at 1 after the CSV header or at the first JSON object. Structural input errors, such as a missing column or malformed JSON, abort extraction. Row-level errors with the expected structure go to PostgreSQL for inspection.

The database holds the latest full snapshot. One transaction replaces all three tables together, so a failed insert rolls back the replacement. PostgreSQL takes exclusive locks during the replacement. This approach targets small local batches and keeps memory usage proportional to batch size. The database stays on the Compose network and uses local development credentials.

The late rate uses delivered shipments as its denominator. A delivery is late when its actual date falls after the promised date. Lead time uses calendar days. Carrier exceptions use all accepted shipments for the carrier as the denominator.

## Scope and roadmap

The source files and results are synthetic. Codex assisted with the implementation, documentation and tests. See the Spanish walkthroughs for [the v0.1 ETL](docs/v0.1-es.md), [v0.2 Airflow orchestration](docs/v0.2-es.md), [v0.3 PySpark and Parquet](docs/v0.3-es.md), [v0.4 local Blob Storage](docs/v0.4-es.md), [v0.5 continuous integration](docs/v0.5-es.md) and [the v0.6 dashboard](docs/v0.6-es.md).

Future work includes inventory and order lines, incremental loads and deploying to Azure.
