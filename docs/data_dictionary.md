# Data Dictionary

## 1. Introduction

This document describes the structure, attributes, data types, keys and
constraints of the four data sources used in the Retail BI project.

General conventions:

- All monetary values are in MAD (Moroccan dirham).
- Dates use the ISO format `YYYY-MM-DD`.
- Period covered: 2025-01-01 to 2026-11-30.
- Data is synthetic and generated with a fixed random seed (42).

## 2. Sales Data

Source file: `sales.csv` (CSV) — 50,000 rows in the clean dataset.

| Column | Data Type | Description | Constraints |
|---|---|---|---|
| line_id | int | Unique identifier of a sales line | **PK**, unique, not null |
| order_id | int | Identifier of an order (repeated on every line of the same order) | not null |
| order_date | date | Date of the order | not null, between 2025-01-01 and 2026-11-30 |
| product_id | int | Product identifier | **FK** → products.product_id, not null |
| customer_id | int | Customer identifier | **FK** → customers.customer_id, not null |
| store_id | int | Store identifier | **FK** → stores.store_id, not null |
| quantity | int | Quantity sold | integer > 0 |
| unit_price_mad | float | Unit selling price in MAD | >= 0 |
| discount_rate | float | Discount rate | between 0 and 1 |
| status | str | Order status | `completed` or `cancelled` |

Business rules:

- One order has 1 to 4 lines.
- All lines of the same order share the same customer, date, store and status.

## 3. Products Data

Source file: `products.xlsx` (Excel) — 100 rows.

| Column | Data Type | Description | Constraints |
|---|---|---|---|
| product_id | int | Product identifier | **PK**, unique, not null |
| product_name | str | Product name | not null |
| category | str | Product category | `Electronics`, `Furniture`, `Clothing` or `Accessories` |
| unit_cost_mad | float | Unit cost in MAD (constant over time) | >= 0 |

## 4. Customers Data

Source file: `customers.sqlite` (SQLite, table `customers`) — 1,000 rows.

| Column | Data Type | Description | Constraints |
|---|---|---|---|
| customer_id | int | Customer identifier | **PK**, unique, not null |
| customer_name | str | Synthetic customer name | not null, unique |
| segment | str | Customer segment | `Standard`, `Fidele` or `Premium` |
| city | str | City of residence of the customer | not null |

Note: the customer city is the place of residence. It is different from the
city of the store where the purchase was made.

## 5. Stores Data

Source file: `stores.json` (JSON served by a local REST API) — 8 rows.

| Column | Data Type | Description | Constraints |
|---|---|---|---|
| store_id | int | Store identifier | **PK**, unique, not null |
| store_name | str | Store name | not null |
| city | str | City of the store | Agadir, Casablanca, Marrakech or Rabat |
| region | str | Administrative region | not null |

## 6. Relationships

| Child table | Foreign key | Parent table | Relationship |
|---|---|---|---|
| sales | product_id | products.product_id | many-to-one |
| sales | customer_id | customers.customer_id | many-to-one |
| sales | store_id | stores.store_id | many-to-one |

## 7. Valid value ranges

| Entity | Valid values |
|---|---|
| product_id | 1 to 100 |
| customer_id | 1 to 1000 |
| store_id | 1 to 8 |
| status | completed, cancelled |
| discount_rate | 0 to 1 |

Any value outside these ranges is considered invalid (see `anomaly_manifest.md`).