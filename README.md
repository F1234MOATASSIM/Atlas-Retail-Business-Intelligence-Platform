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
├── data/
│   └── source/
│       ├── clean/
│       │   ├── products.xlsx
│       │   ├── customers.sqlite
│       │   ├── stores.json
│       │   └── sales.csv
│       │
│       └── dirty/
│           └── sales_dirty.csv
│
├── scripts/
│   ├── generate_data.py
│   ├── generate_dirty_data.py
│   └── extract_stores.py
│
├── api/
│   └── serve_api.py
│
├── docs/
│   ├── data_dictionary.md
│   └── anomaly_manifest.md
│
├── requirements.txt
├── README.md
└── .gitignore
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

The project uses FastAPI to provide store information through a REST API.

Run the extraction script:

```bash
python scripts/extract_stores.py
```

The API provides the following endpoints:

- `/` — API home page
- `/stores` — Retrieve store information
- `/docs` — Interactive API documentation


## 7. Dataset Information

The project uses the following main datasets:

| Dataset     | Format | Records |
| ----------- | ------ | ------: |
| Products    | Excel  |     100 |
| Customers   | SQLite |   1,000 |
| Stores      | JSON   |       8 |
| Sales       | CSV    |  50,000 |
| Dirty Sales | CSV    |  50,100 |

Sales transactions cover the period from January 1, 2025 to November 30, 2026.

## 8. Documentation

- `data_dictionary.md`: Description of datasets and their columns.
- `anomaly_manifest.md`: Documentation of intentionally introduced data anomalies.
