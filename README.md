# Atlas Retail — Business Intelligence

## 1. Project Description

Atlas Retail is a Business Intelligence project based on a fictional Moroccan retail company selling Electronics, Furniture, Clothing, and Accessories.

The project aims to generate, process, analyze, and visualize retail data using Python and different data technologies.

## 2. Technologies Used

- Python 3.11 / 3.12
- Pandas
- NumPy
- PyArrow
- DuckDB
- openpyxl (Excel read/write)
- Streamlit
- Plotly
- FastAPI
- Uvicorn
- Requests
- Prefect
- Pytest

## 3. Project Structure

```text
Retail_BI/
│
├── api/
│   └── serve_api.py            # Local REST API serving stores.json
│
├── dashboard/
│   ├── app.py
│   ├── components.py
│   ├── pages/
│   │   ├── 1_executive_overview.py
│   │   ├── 2_product_performance.py
│   │   ├── 3_store_performance.py
│   │   ├── 4_customer_analytics.py
│   │   └── 5_data_quality_detail.py
│   └── assets/
│       └── shopping_cart.jpeg
├── data/
│   ├── source/                 # Generated sources 
│   │   ├── clean/
│   │   └── dirty/
│   ├── raw/                    # Immutable timestamped Parquet snapshots
│   ├── processed/              # Clean tables and accepted fact lines
│   └── rejected/               # Quarantined rows with reject_reason
│
├── docs/
│   ├── contribution_log.md
│   ├── presentation/
│   │   └── Atlas_Retail_Presentation.pdf
│   └── Rapport du projet/
│       └── Atlas_Retail_rapport.pdf
│   ├── data_dictionary.md
│   ├── anomaly_manifest.md
│   ├── extraction.md           # Extraction design and metadata
│   ├── transform.md            # Cleaning, quarantine and financial rules
│   ├── quality.md              # Quality gate, policy and report
│   ├── warehouse.md            # DuckDB warehouse and star schema
│   ├── kpis.md                 # KPI definitions and analytical operations
│   └── testing.md              # Automated tests and coverage
│
├── logs/                       # Structured run logs (not in Git)
│
├── warehouse/                  # Versioned DuckDB databases (not in Git)
│
├── scripts/
│   ├── generate_data.py
│   └── benchmark.py
│   ├── extract_stores.py
│   ├── generate_dirty_data.py
│   ├── check_anomalies.py
│   ├── run_extract.py          # Runs the extraction step
│   ├── run_transform.py        # Runs the transform step
│   ├── run_validate.py         # Runs the quality gate
│   └── run_load.py             # Runs the warehouse loading step
│
├── src/
│   └── retail_bi/
│       ├── __init__.py
│       ├── config.py           # Typed configuration
│       ├── exceptions.py       # Custom exceptions
│       ├── extract.py          # Extractors and raw snapshots
│       ├── transform.py        # Cleaning, quarantine and financials
│       ├── utils.py            # Logging and timing decorator
│       ├── validate.py         # Quality checks and publication gate
│       ├── kpis.py             # KPI and OLAP functions
│       └── load.py             # DuckDB loading and safe publication
│
├── tests/
│   ├── test_generation.py
│   ├── conftest.py
│   ├── test_transform.py
│   ├── test_validate.py
│   ├── test_kpis.py
│   └── test_load.py            # Warehouse automated tests
│
├── .gitignore
├── pytest.ini
├── README.md
└── requirements.txt
```

## 4. Installation

* Make sure Python 3.11 or 3.12 is installed.

* Activate your preferred Python environment.

* Install the project dependencies:
```bash
python -m pip install -r requirements.txt
```

Open the project root folder in VS Code.
The workspace settings configure the source directory for Python imports.

## 5. Data Generation

Generate the clean datasets:

```bash
python scripts/generate_data.py
```

This script generates:

- `products.xlsx`
- `customers.sqlite`
- `stores.json`
- `sales.csv`

Generate the dirty sales dataset:

```bash
python scripts/generate_dirty_data.py
```

The resulting file is:

- `sales_dirty.csv`

### Generation Rules

- Fixed random seed: 42 for reproducibility.
- Sales period: January 1, 2025 to November 30, 2026.
- 70 profitable products and 30 low-margin products.
- Profitable products have selling prices 20% to 60% above unit cost.
- Low-margin products have selling prices 1% to 10% above unit cost.
- Discounts are generated using a weighted distribution, with values between 0 and 1.
- Seasonal variations include Ramadan, Eid al-Fitr, Eid al-Adha,
  summer and back-to-school periods.

## 6. REST API

The project uses FastAPI to serve store information (`stores.json`).

Start the API alone:

```bash
python api/serve_api.py
```

The API runs on `http://127.0.0.1:8000`. Stop it with `Ctrl+C`.

Endpoints:

- `/` — API home page
- `/stores` — Retrieve store information
- `/docs` — Interactive API documentation

<!-- Run the extraction script (it starts the API, retrieves the stores with
Requests, then prints the number of stores):

```bash
python scripts/extract_stores.py
``` -->

## 7. ETL — Step A: Extraction
The extraction step reads the four sources and saves an immutable raw
snapshot in Parquet format.

| Source | Format | Extractor |
|---|---|---|
| sales_dirty.csv | CSV | `CsvExtractor` |
| products.xlsx | Excel | `ExcelExtractor` |
| customers.sqlite | SQLite | `SqliteExtractor` |
| stores | REST API (HTTP) | `HttpExtractor` |

**Prerequisite:** the source data must exist (see section 5) and the API
must be running.

Run it with two terminals, from the project root:

```bash
# Terminal 1: start the API (keep it open)
python api/serve_api.py

# Terminal 2: run the extraction
python scripts/run_extract.py
```

Expected output:

```text
Run ID: <8 characters>
Snapshot: ...\data\raw\<timestamp>_<run_id>
  sales        50100 rows
  products       100 rows
  customers     1000 rows
  stores           8 rows
```

Each run creates a **new** folder `data/raw/<YYYYMMDDTHHMMSSZ>_<run_id>/`
containing:

- `sales.parquet`, `products.parquet`, `customers.parquet`, `stores.parquet`
- `metadata.json` (run ID, source name, extraction timestamp, row count)

Snapshots are never overwritten. Logs are written to `logs/etl.log`.

By default the extraction reads the **dirty** sales file. To read the clean
file instead, change `sales_file` in `src/retail_bi/config.py`.

If a source is missing, incompatible or unreachable, the run stops with a
clear message (`EXTRACTION FAILED: [source] ...`) and no snapshot is written.
See `docs/extraction.md` for details.

## 8. ETL — Step B: Transform
The transform step reads the **latest raw snapshot** (never the original
source files), cleans it and computes the financial values.

**Prerequisite:** run the extraction first (section 7).

```bash
python scripts/run_transform.py
```

What it does:

- normalizes column names and identifiers, parses dates and numbers, strips
  spaces and standardizes category labels;
- removes exact duplicates;
- quarantines invalid and conflicting records, each with a `reject_reason`;
- validates dimension keys and detects orphan references before joining;
- sets cancelled orders aside and reports them separately;
- computes `net_revenue`, `cost` and `gross_profit` per line, in integer
  centimes.

Expected result with the dirty dataset (seed 42):

| Category | Lines |
|---|---:|
| Raw lines | 50,100 |
| Duplicates removed | 100 |
| Cancelled (reported separately) | 4,955 |
| Rejected (quarantined) | 471 |
| Accepted | 44,574 |

Rejections by reason: `invalid_date` 50, `invalid_quantity` 50,
`invalid_discount` 50, `unknown_product_id` 50, `unknown_customer_id` 50,
`unknown_store_id` 50, `order_conflicting_customer` 171.

Outputs:

- `data/processed/<snapshot>/`: `fact_lines.parquet`,
  `cancelled_sales.parquet`, `products.parquet`, `customers.parquet`,
  `stores.parquet`
- `data/rejected/<snapshot>/rejected_sales.parquet`

See `docs/transform.md` for the rules and design decisions.


## 9. ETL — Step C: Validate (quality gate)

The validation step re-reads the files written by the transform step and
checks them independently. It writes a machine-readable quality report and
decides whether the warehouse may be published.

**Prerequisite:** run the transform first (section 8).

```bash
python scripts/run_validate.py
```

Checks (33 in total), grouped by the rules of the specification:

| Rule | Examples |
|---|---|
| Schema / completeness | required columns, explicit types, non-null keys |
| Uniqueness / integrity | unique `line_id` and dimension IDs, all foreign keys resolve |
| Business validity | quantity >= 1, valid date and discount, price and cost >= 0, one customer / date / store per order |
| Reconciliation | raw = duplicates + cancelled + rejected + accepted |
| Financial consistency | revenue − cost = gross profit, totals match an independent recomputation |
| Quality policy | rejection rate below the configured threshold (5%) |

Expected result with the dirty dataset (seed 42):

```text
33/33 checks passed
QUALITY GATE: PASSED (warehouse publication allowed)
```

Output: `data/processed/<snapshot>/quality_report.json`
(`"publishable": true` or `false`).

If any check fails, `publishable` is `false`, the script exits with code 1
and the warehouse publication is blocked. See `docs/quality.md`.
## 10. ETL — Step D: Load (Data Warehouse)

The loading step creates a DuckDB data warehouse using
a star schema based on the validated processed snapshot.

**Prerequisite:** the quality gate must pass (section 9).

Run the loading step from the project root:

```bash
python scripts/run_load.py
```

The warehouse contains five tables:

| Table | Description | Expected rows |
|---|---|---:|
| dim_date | Date dimension | 699 |
| dim_product | Product dimension | 100 |
| dim_customer | Customer dimension | 1000 |
| dim_store | Store dimension | 8 |
| fact_sales | Accepted sales lines | 44574 |

The loading process ensures:

- Primary and foreign key integrity.
- Consistency of row counts and financial totals.
- Idempotent full refresh without duplicate records.
- Safe publication using versioned DuckDB databases.
- Preservation of the previous warehouse if loading fails.
- Read-only access for downstream analytics.

Expected final output:

```text
WAREHOUSE PUBLICATION: SUCCESS
```

Generated database files are stored in `warehouse/`
and excluded from Git.

See `docs/warehouse.md` for the architecture,
loading process and warehouse access instructions.

## 11. KPI module

Reusable analytics layer (no Streamlit dependency), built on the published
warehouse:

```python
from retail_bi.kpis import Filters, load_sales, apply_filters, compute_kpis

df = apply_filters(load_sales(), Filters(store_cities=("Agadir",)))
print(compute_kpis(df))
```

Tests: `python -m pytest tests/test_kpis.py -v`. See `docs/kpis.md`.

## 12. Dataset Information

The project uses the following main datasets:

| Dataset     | Format | Records |
| ----------- | ------ | ------: |
| Products    | Excel  |     100 |
| Customers   | SQLite |   1,000 |
| Stores      | JSON   |       8 |
| Sales       | CSV    |  50,000 |
| Dirty Sales | CSV    |  50,100 |

Sales transactions cover the period from January 1, 2025 to November 30, 2026.

## 13. Documentation

- `data_dictionary.md`: Description of datasets and their columns.
- `anomaly_manifest.md`: Documentation of intentionally introduced data anomalies.
- `extraction.md`: Design of the extraction step (interface, retries, snapshots, metadata).
- `transform.md`: Cleaning rules, quarantine policy, rounding policy and design decisions of the transform step.
- `quality.md`: Quality policy, list of checks, quality report format and publication gate.
- `warehouse.md`: DuckDB warehouse architecture, star schema, loading process and safe publication.
- `testing.md`: Automated tests, test coverage and verified policies
- `kpis.md`: KPI definitions, analytical operations, partial periods and filter effects.


## 14. Tests

Run the automated tests from the project root:

```bash
python -m pytest -v
```

The tests use small hand-written fixtures (no real data file, no API needed).
They cover: clean fixture and money values, duplicate and conflicting keys,
invalid numbers and dates, unknown foreign keys, cancelled orders, order
coherence, reconciliation, quality checks and the publication gate.
See `docs/testing.md`.
Warehouse tests also cover idempotent loading, foreign key integrity,
financial consistency, read-only access and preservation of the
previous warehouse after a failed load.

Latest test results: **57 tests passed.**

## 15. Dashboard (Streamlit + Plotly)

Prerequisite: the warehouse is published (section 10).

```bash
streamlit run dashboard/app.py
```

Five pages: Executive overview, Product performance, Store performance,
Customer analytics, Data quality & detail. Global filters (period, store
city, category, segment) apply to every card, chart and table. All KPIs come
from `retail_bi.kpis`. The data is cached and refreshes when a new warehouse
is published. Tests: `python -m pytest tests/test_dashboard.py -v`.


## 16. Project Deliverables

The final project documents are available in the `docs/` directory:

- **Technical Report (PDF):** [View Technical Report](docs/Rapport%20du%20projet/Atlas_Retail_rapport.pdf)
- **Project Presentation (PDF):** [View Project Presentation](docs/presentation/Atlas_Retail_Presentation.pdf)
- **Team Contribution Log:** [View Contribution Log](docs/contribution_log.md)
