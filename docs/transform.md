# Transform (ETL Step B)

## 1. Purpose

Turn the raw snapshot into reliable data: clean it, set aside what cannot be
used (with the reason), and compute the financial values of each accepted line.
Input: latest folder of `data/raw/`. The original sources are never read or
modified here.

## 2. Processing steps

1. Read the raw Parquet snapshot.
2. Clean dimensions (products, customers, stores) and check their keys.
3. Prepare sales: normalize columns, strip spaces, parse types.
4. Remove exact duplicates (first copy kept).
5. Assign at most one rejection reason per line.
6. Split lines into accepted, cancelled and rejected.
7. Compute net revenue, cost and gross profit on accepted lines.
8. Write outputs.

## 3. Cleaning rules

| Rule | Implementation |
|---|---|
| Normalize column names | trim, lowercase, spaces to `_` |
| Normalize identifiers | parsed to integers; non-integer values become missing |
| Parse dates | `pd.to_datetime(errors="coerce")` |
| Parse numbers | `pd.to_numeric(errors="coerce")` |
| Strip whitespace | all text columns |
| Standardize categories | collapse spaces, title case |

A value that cannot be parsed becomes missing and is then rejected with a
reason. It is never dropped silently.

## 4. Rejection reasons

| Reason | Rule | Applies to |
|---|---|---|
| `missing_key` | a key column is missing | all lines |
| `conflicting_line_id` | `line_id` appears more than once with different content | all lines |
| `invalid_status` | status not `completed` or `cancelled` | all lines |
| `invalid_date` | date missing or unreadable | completed lines |
| `date_out_of_range` | date outside 2025-01-01 / 2026-11-30 | completed lines |
| `invalid_quantity` | quantity not an integer >= 1 | completed lines |
| `invalid_price` | unit price < 0 or missing | completed lines |
| `invalid_discount` | discount outside 0 to 1 | completed lines |
| `unknown_product_id` | product not in products | completed lines |
| `unknown_customer_id` | customer not in customers | completed lines |
| `unknown_store_id` | store not in stores | completed lines |
| `order_conflicting_customer` | lines of one order have different customers | completed lines |
| `order_conflicting_date` | lines of one order have different dates | all lines |
| `order_conflicting_store` | lines of one order have different stores | all lines |
| `order_conflicting_status` | lines of one order have different statuses | all lines |

## 5. Design decisions

1. **One rejection reason per line.** Rules are applied in the order of the
   table above and the first matching rule wins. Counts are therefore
   mutually exclusive, as required by the reconciliation rule.
2. **Order with different customers.** The whole order is quarantined
   (171 lines for 50 orders), because we cannot know which line is correct.
   The specification does not decide this case.
3. **Order coherence** is checked on customer, date, store and status. The
   whole order is quarantined if one attribute differs. Only lines without
   another rejection reason are compared, so one invalid line (e.g. unknown
   store) does not reject its healthy sibling lines.
4. **Cancelled orders** are valid operational records. They are kept in
   `cancelled_sales.parquet`, not validated further and excluded from the
   fact lines.
5. **Dimensions.** A null or duplicated key in a dimension is a critical error
   (`ValidationError`), not a quarantine, because every join depends on it.
6. **Dates** are valid between `date_start` and `date_end` (in `Config`).
7. **Derived outputs** (`processed`, `rejected`) can be rewritten. Only the raw
   snapshots are immutable.
8. **Cancelled lines** are identified after all rejection rules, so a line is
   never both cancelled and rejected.

## 6. Financial calculation

Vectorized with NumPy (no row-by-row loop).

Rounding policy: money is stored as **integer centimes**.

| Value | Formula |
|---|---|
| net_revenue_cents | round half up of quantity x unit_price_cents x (1 - discount_rate) |
| cost_cents | quantity x unit_cost_cents (exact) |
| gross_profit_cents | net_revenue_cents - cost_cents (exact) |

- The discount rate is stored with 4 decimals.
- Net revenue is rounded at line level.
- `unit_cost_mad` and `unit_cost_cents` are kept on each line (cost used in
  the transaction).
- Products are joined with `validate="many_to_one"`.

## 7. Outputs

| File | Content |
|---|---|
| `data/processed/<snapshot>/fact_lines.parquet` | accepted completed lines with money |
| `data/processed/<snapshot>/cancelled_sales.parquet` | cancelled lines |
| `data/processed/<snapshot>/products.parquet`, `customers.parquet`, `stores.parquet` | cleaned dimensions |
| `data/rejected/<snapshot>/rejected_sales.parquet` | original values + `reject_reason` |

## 8. Result on the dirty dataset (seed 42)

| Category | Lines |
|---|---:|
| Raw | 50,100 |
| Duplicates removed | 100 |
| Cancelled | 4,955 |
| Rejected | 471 |
| Accepted | 44,574 |

Check: 100 + 4,955 + 471 + 44,574 = 50,100. The result matches the expected
reconciliation of `anomaly_manifest.md`.

## 9. Not covered here

- Quality report (JSON), quality policy and publication block: Step C.
- Automated tests: Step E.
- Warehouse (DuckDB star schema): next task.