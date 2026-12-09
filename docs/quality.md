# Quality gate (ETL Step C)

## 1. Purpose

Check that the transformed data is reliable before it is published to the
warehouse. The validation does not trust the transform step: it re-reads the
files written on disk and checks them independently. For example, the number
of raw lines comes from `metadata.json` (written at extraction), not from the
transform calculation.

## 2. Quality policy

| Policy | Behaviour |
|---|---|
| Schema error | Validation stops immediately (later checks would be meaningless) |
| Failed check | Any failed check sets `publishable = false` |
| Rejection rate | Must stay below `max_rejection_rate` (5%, in `Config`) |
| Publication | Blocked if the report is missing, unreadable or not publishable |

The 5% threshold is an implementation choice: the specification speaks of an
"excessive rejection rate" without a value. Rejection rate = rejected /
(rejected + accepted). Duplicates and cancelled lines are not in the
denominator.

## 3. Checks

| Rule | Check |
|---|---|
| Schema / completeness | required columns for each table; explicit types of the fact table; dimension key types; non-null fact keys and dimension keys |
| Uniqueness / integrity | `line_id` unique; dimension IDs unique; every `product_id`, `customer_id`, `store_id` of the fact exists in its dimension |
| Business validity | quantity integer >= 1; date inside the period; discount between 0 and 1; price >= 0; cost >= 0; one customer, one date and one store per order |
| Reconciliation | raw = duplicates + cancelled + rejected + accepted; no cancelled line in the fact table; every rejected line has a reason |
| Financial consistency | revenue − cost = gross profit on each line and in total; total revenue and cost match an independent recomputation in MAD |
| Quality policy | rejection rate below threshold |

Financial check: totals in centimes are compared with a recomputation in
floating point MAD. The tolerance equals the maximum cumulated rounding of the
centime conversion.

## 4. Quality report

File: `data/processed/<snapshot>/quality_report.json`

| Field | Content |
|---|---|
| `run_id`, `snapshot` | identify the extraction run |
| `generated_at` | UTC timestamp of the validation |
| `policy` | rules applied (threshold, period, stop on schema error) |
| `counts` | raw, duplicates removed, cancelled, rejected, accepted |
| `rejection_counts` | rejected lines by reason |
| `checks` | list of checks: rule, name, passed, failures, detail |
| `failed_checks` | names of failed checks |
| `publishable` | `true` if all checks passed |

## 5. Publication gate

`ensure_publishable(path)` in `validate.py` reads the report and raises
`QualityGateError` if `publishable` is not `true`. The warehouse load step
must call it before publishing. A failed critical check therefore prevents
publication.

## 6. Result on the dirty dataset (seed 42)

- 33/33 checks passed, `publishable = true`.
- Reconciliation: 100 + 4,955 + 471 + 44,574 = 50,100.
- Rejection rate: 1.05% (maximum 5%).

## 7. Failure demonstrations

| Test | Change | Result |
|---|---|---|
| Excessive rejection rate | `max_rejection_rate = 0.005` | `rejection_rate_below_threshold` fails, `publishable = false` |
| Data outside period | `date_end = "2026-06-30"` | `order_date_valid_in_period` fails, `publishable = false` |

Configuration restored after each test, validation re-run, `publishable = true`.

## 8. Known limitation

Discount rates are generated uniformly between 0 and 1 (mean about 50%), as
allowed by the specification. As a result, the global gross margin is
negative (about -57%: revenue 326.2 M MAD, cost 512.2 M MAD). This comes from
the synthetic data, not from the ETL: the financial consistency checks pass.

## 9. Not covered here

- Automated tests: Step E.
- Warehouse load (DuckDB star schema): next task.