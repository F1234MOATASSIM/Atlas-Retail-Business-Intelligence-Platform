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
├── data/
│   ├── source/                 # Generated sources (not in Git)
│   │   ├── clean/
│   │   └── dirty/
│   ├── raw/                    # Immutable timestamped Parquet snapshots (not in Git)
│   ├── processed/              # Clean tables and accepted fact lines (not in Git)
│   └── rejected/               # Quarantined rows with reject_reason (not in Git) 
│
├── docs/
│   ├── data_dictionary.md
│   ├── anomaly_manifest.md
│   ├── extraction.md           # Extraction design and metadata
│   ├── transform.md            # Cleaning, quarantine and financial rules
│   └── quality.md              # Quality gate, policy and report
│
├── logs/                       # Structured run logs (not in Git)
│
├── scripts/
│   ├── generate_data.py
│   ├── extract_stores.py
│   ├── generate_dirty_data.py
│   ├── check_anomalies.py
│   ├── run_extract.py          # Runs the extraction step
│   ├── run_transform.py        # Runs the transform step
│   └── run_validate.py         # Runs the quality gate
│
├── src/
│   └── retail_bi/
│       ├── __init__.py
│       ├── config.py           # Typed configuration (paths, HTTP, chunk size)
│       ├── exceptions.py       # Custom exceptions
│       ├── extract.py          # Extractors + raw snapshots
│       ├── transform.py            # Cleaning, quarantine, financials
│       ├── utils.py            # Logging and timing decorator
│       └── validate.py             # Quality checks, report, publication gate
│
├── tests/
│   ├── conftest.py
│   ├── test_transform.py
│   └── test_validation.py       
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
pip install -r requirements.txt
```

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

## 10. Dataset Information

The project uses the following main datasets:

| Dataset     | Format | Records |
| ----------- | ------ | ------: |
| Products    | Excel  |     100 |
| Customers   | SQLite |   1,000 |
| Stores      | JSON   |       8 |
| Sales       | CSV    |  50,000 |
| Dirty Sales | CSV    |  50,100 |

Sales transactions cover the period from January 1, 2025 to November 30, 2026.

## 11. Documentation

- `data_dictionary.md`: Description of datasets and their columns.
- `anomaly_manifest.md`: Documentation of intentionally introduced data anomalies.
- `extraction.md`: Design of the extraction step (interface, retries, snapshots, metadata).
- `transform.md`: Cleaning rules, quarantine policy, rounding policy and design decisions of the transform step.
- `quality.md`: Quality policy, list of checks, quality report format and publication gate.


## 12. Tests

Run the automated tests from the project root:

```bash
python -m pytest -v
```

The tests use small hand-written fixtures (no real data file, no API needed).
They cover: clean fixture and money values, duplicate and conflicting keys,
invalid numbers and dates, unknown foreign keys, cancelled orders, order
coherence, reconciliation, quality checks and the publication gate.
See `docs/testing.md`.
