# Data Dictionary

## 1. Introduction

This document describes the structure, attributes, data types, keys and
constraints of the four data sources and the DuckDB Data Warehouse
used in the Retail BI project.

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
## 8. Warehouse (DuckDB Star Schema)

The Data Warehouse contains one fact table and four dimension tables.

Grain of `fact_sales`: one valid completed order line.

Money is in MAD, stored as DECIMAL(18,2).

| Table | Column | Type | Key / constraint |
|---|---|---|---|
| dim_date | date_id | INTEGER | **PK**, format YYYYMMDD |
| dim_date | date | DATE | one row per day, 2025-01-01 to 2026-11-30 |
| dim_date | year, quarter, month, day | SMALLINT / TINYINT | not null |
| dim_date | weekday | TINYINT | ISO number, 1 = Monday ... 7 = Sunday |
| dim_product | product_id | INTEGER | **PK** |
| dim_product | product_name, category | VARCHAR | not null |
| dim_product | unit_cost_mad | DECIMAL(18,2) | not null, >= 0 |
| dim_customer | customer_id | INTEGER | **PK** |
| dim_customer | customer_name, segment, city | VARCHAR | not null (city = residence) |
| dim_store | store_id | INTEGER | **PK** |
| dim_store | store_name, city, region | VARCHAR | not null (city = store location) |
| fact_sales | line_id | BIGINT | **PK** |
| fact_sales | order_id | BIGINT | not null |
| fact_sales | date_id | INTEGER | **FK** -> dim_date.date_id |
| fact_sales | product_id | INTEGER | **FK** -> dim_product.product_id |
| fact_sales | customer_id | INTEGER | **FK** -> dim_customer.customer_id |
| fact_sales | store_id | INTEGER | **FK** -> dim_store.store_id |
| fact_sales | quantity | INTEGER | >= 1 |
| fact_sales | unit_price_mad | DECIMAL(18,2) | >= 0 |
| fact_sales | discount_rate | DECIMAL(5,4) | between 0 and 1 |
| fact_sales | unit_cost_mad | DECIMAL(18,2) | unit cost used in the transaction |
| fact_sales | net_revenue | DECIMAL(18,2) | quantity x unit price x (1 - discount), rounded per line |
| fact_sales | cost | DECIMAL(18,2) | quantity x unit cost |
| fact_sales | gross_profit | DECIMAL(18,2) | net_revenue - cost |

### 8.1. Warehouse Relationships

| Child table | Foreign key | Parent table | Relationship |
|---|---|---|---|
| fact_sales | date_id | dim_date.date_id | many-to-one |
| fact_sales | product_id | dim_product.product_id | many-to-one |
| fact_sales | customer_id | dim_customer.customer_id | many-to-one |
| fact_sales | store_id | dim_store.store_id | many-to-one |

Primary keys are declared in the DDL.

Foreign keys are logical: integrity is enforced by validation
(quality gate and `verify_warehouse`), as required by the
specification.

### 8.2. Business Rules

- Only valid completed sales lines are stored in fact_sales.
- Cancelled and rejected sales are excluded.
- Each sales line has a unique line_id.
- Every foreign key must reference an existing dimension record.
- Quantity must be a positive integer.
- Prices and costs must be non-negative.
- Discount rates must be between 0 and 1.
- Financial calculations use integer centimes during transformation.
- Negative gross profit is allowed when a sale generates a loss.

### 8.3. Financial Calculations

- Net Revenue = Quantity x Unit Price x (1 - Discount Rate)
- Cost = Quantity x Unit Cost
- Gross Profit = Net Revenue - Cost

Financial values are stored in MAD with two decimal places.

For additional information about warehouse loading, validation,
publication and read/write coordination, see `warehouse.md`.