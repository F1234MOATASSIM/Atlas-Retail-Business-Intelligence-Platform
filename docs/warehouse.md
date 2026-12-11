# Data Warehouse — DuckDB and Star Schema

## 1. Objective

The Data Warehouse is the final storage layer of the ETL pipeline.

It stores validated retail data in a dimensional model designed
for Business Intelligence, KPI calculations and OLAP analysis.

DuckDB is used as the analytical database.

## 2. Input Data

The loading step reads the processed snapshot containing:

- fact_lines.parquet
- products.parquet
- customers.parquet
- stores.parquet
- quality_report.json

Only snapshots that successfully pass the quality gate
can be published.

## 3. Star Schema

The warehouse uses a star schema composed of one fact table
and four dimension tables.

```text
                  dim_date
                      |
                      |
dim_product ----- fact_sales ----- dim_customer
                      |
                      |
                  dim_store
```

The grain of fact_sales is one valid completed sales line.

## 4. Dimension Tables

| Table | Primary Key | Description |
|---|---|---|
| dim_date | date_id | Calendar information |
| dim_product | product_id | Product information |
| dim_customer | customer_id | Customer information |
| dim_store | store_id | Store and geographical information |

The date dimension covers every day from January 1, 2025
to November 30, 2026, including days without sales.

## 5. Fact Table

The fact_sales table contains:

- line_id: primary key
- order_id: order identifier
- date_id: foreign key to dim_date
- product_id: foreign key to dim_product
- customer_id: foreign key to dim_customer
- store_id: foreign key to dim_store
- quantity
- unit_price_mad
- discount_rate
- unit_cost_mad
- net_revenue
- cost
- gross_profit

Cancelled and rejected sales are excluded from the fact table.

Financial values are calculated during transformation using
integer centimes and stored in MAD in the warehouse.

## 6. Loading Process

The loading process performs the following operations:

1. Select the processed snapshot.
2. Read the quality report.
3. Check whether publication is allowed.
4. Read the processed Parquet files.
5. Create a new DuckDB database in `warehouse/staging/`.
6. Build the dimension tables and fact table.
7. Verify warehouse integrity.
8. Compare row counts with the processed data.
9. Verify financial totals.
10. Close the write connection.
11. Move the validated database to `warehouse/`.
12. Publish the validated database by updating `current.json`.

## 7. Safe Publication and Read / Write Coordination

**Staging and publication**

- Every load builds a NEW database in `warehouse/staging/`.
- The database is verified in staging (integrity, row counts,
  financial totals).
- Only after success is it moved to `warehouse/` and published
  by updating the pointer `warehouse/current.json`.
- On failure during construction or verification, the staging
  file is deleted and the pointer is not touched:
  the previous warehouse stays available.

**Versioned snapshots**

- Each publication has a unique file name (`retail_<uuid>.duckdb`).
- A published database is never modified or replaced.

**Closing connections**

- The write connection is closed (context manager `closing`)
  before the file is moved out of staging.

**Atomic pointer**

- `current.json` is written to a temporary file and then replaced
  with `os.replace`, so a reader sees either the old pointer
  or the new one, never a half-written file.

**Readers**

- Readers use `open_warehouse()`: it reads the pointer and opens
  the published database in read-only mode (`read_only=True`).
- The connection is automatically closed afterwards.
- A reader still using an old version is not disturbed.
- It sees the new version at its next call to `open_warehouse()`.

**Overlapping writes**

- Each load builds its own uniquely named database file,
  reducing the risk of conflicts between database files.
- Concurrent publication must be prevented because loads
  share the same `current.json` pointer.
- Preventing overlapping runs will be handled by the
  orchestration layer (Prefect, week 4).

## 8. Idempotence

The warehouse uses a full refresh strategy.

Loading the same processed snapshot multiple times produces:

- Identical fact rows.
- Identical row counts.
- Identical financial totals.
- No duplicate sales records.

The automated idempotence test compares the complete contents
of fact_sales after two successful loads using:

```sql
SELECT * FROM fact_sales ORDER BY line_id
```

The physical database filename changes between publications,
but the analytical results remain identical.

## 9. Execution

Prerequisite: extraction, transformation and validation
must have been completed successfully.

Run the following command from the project root:

```bash
python scripts/run_load.py
```

Expected final message:

```text
WAREHOUSE PUBLICATION: SUCCESS
```

## 10. Warehouse Results

Results obtained with the current dirty dataset:

| Table | Row Count |
|---|---:|
| dim_date | 699 |
| dim_product | 100 |
| dim_customer | 1000 |
| dim_store | 8 |
| fact_sales | 44574 |

Financial totals:

| Indicator | Amount (MAD) |
|---|---:|
| Net Revenue | 326236959.10 |
| Cost | 512209206.11 |
| Gross Profit | -185972247.01 |

The negative gross profit is mathematically consistent
with the generated revenue and cost values.

However, the realism of the synthetic pricing, cost and
discount generation should be reviewed by the team.

## 11. Access for Analytics and KPIs

The analytics module should use the published warehouse
instead of hardcoding a DuckDB filename.

```python
from retail_bi.config import Config
from retail_bi.load import open_warehouse

with open_warehouse(Config()) as con:
    print(con.execute("SHOW TABLES").fetchall())
```

This interface opens the currently published database
in read-only mode and closes the connection automatically.

## 12. Logging and Monitoring

The loading process uses structured logging.

The logs include:

- Snapshot identifier
- Run identifier
- Database filename
- Publication timestamp
- Row counts
- Financial totals
- Execution duration
- Execution status

Logs are written to `logs/etl.log`.

## 13. Automated Tests

The warehouse tests cover:

- Missing published warehouse.
- Successful warehouse creation.
- Idempotent loading.
- Comparison of complete fact rows after two successful loads.
- Comparison of row counts and financial totals.
- Quality gate enforcement.
- Read-only warehouse access.
- Invalid foreign keys.
- Invalid financial values.
- Preservation of the previous warehouse after failure.

Run the warehouse tests:

```bash
python -m pytest tests/test_load.py -v
```

Run the complete test suite:

```bash
python -m pytest tests/ -v
```

The previous complete test execution returned 39 passed tests
with no reported warnings.

The complete test suite must be executed again after the
staging and idempotence improvements.

## 14. Design Decisions

- DuckDB for local analytical storage.
- Star schema for dimensional analysis.
- Parquet files as validated input.
- Full refresh instead of incremental loading.
- Dedicated staging directory for database construction.
- Warehouse verification before publication.
- Versioned databases for safe publication.
- Atomic publication pointer using `os.replace`.
- Write connections closed before publication.
- Read-only connections for downstream analytics.
- Quality gate enforcement before publication.
- Preservation of the previous warehouse on failure.
- Generated warehouse files excluded from Git.
- Prevention of overlapping runs delegated to orchestration.
