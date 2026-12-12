# Automated tests
Install pytest : `python -m pip install pytest`
Verify the installation : `python -m pytest --version`
Run: `python -m pytest -v` (from the project root).

## Approach

Each test builds a tiny sales table (a few lines, expected results computed by
hand) and runs the real transform or validation functions. No file, API or
database is needed.

## Coverage of the specification (section 08)

| Required test | Test(s) | Status |
|---|---|---|
| Clean fixture | `test_clean_fixture_accepts_all_lines_and_computes_money` | done |
| Duplicate / conflicting key | `test_exact_duplicate_is_removed_and_counted`, `test_conflicting_line_id_is_quarantined`, `test_order_with_inconsistent_attribute_is_fully_quarantined` | done |
| Invalid numeric / date | `test_invalid_values_are_rejected_with_a_reason` | done |
| Unknown foreign key | `test_unknown_foreign_key_is_rejected`, `test_duplicated_dimension_key_is_a_critical_error` | done |
| Cancellation | `test_cancelled_orders_are_not_counted_in_revenue_or_orders` | done |
| Failed validation | `test_failed_validation_blocks_publication` (gate); preservation of the published warehouse (`test_load.py`) | done |
| Multi-line order | `test_multi_line_order_and_repeat_rate` (`test_kpis.py`) | done |
| Empty / zero revenue | `test_empty_gives_na`, `test_zero_revenue_gives_na` | done |
| KPI filter | `test_filters`, `test_monthly_series` | done |
| Idempotent reload | Idempotent warehouse loading (`test_load.py`) | done |

## Additional tests

Order coherence (customer, date, store, status), sibling lines not dragged by
an invalid line, reconciliation with mutually exclusive counts, quality checks
on corrupted data, rejection-rate policy, schema error stopping validation.

## Documented policies verified by the tests

- Unknown foreign key in sales: line quarantined with a reason.
- Null or duplicated key in a dimension: critical error.
- Cancelled lines are not validated further and never counted as rejected.
- Net revenue rounded half up at line level (502.5 centimes -> 503).
## Data Warehouse tests

The warehouse tests are implemented in `tests/test_load.py`.

They use small synthetic datasets, temporary Parquet files
and temporary DuckDB databases. No real dataset or API is required.

### Test coverage

| Test scenario | Status |
|---|---|
| Missing published warehouse | done |
| Successful warehouse creation | done |
| Idempotent loading | done |
| Quality gate enforcement | done |
| Read-only warehouse access | done |
| Invalid foreign keys | done |
| Invalid financial values | done |
| Preservation of the previous warehouse after failure | done |

### Execution

Run the warehouse tests:

```bash
python -m pytest tests/test_load.py -v
```

Run the complete test suite:

```bash
python -m pytest tests/ -v
```

### Latest test results

- Warehouse tests: 9 passed.
- Complete test suite: 39 passed.
- Failed tests: 0.
- Reported warnings: 0.

### Warehouse policies verified by the tests

- Only validated snapshots can be published.
- Reloading the same snapshot does not duplicate records.
- Row counts and financial totals remain consistent.
- Invalid foreign keys prevent warehouse publication.
- Invalid financial values prevent warehouse publication.
- A failed load preserves the previously published warehouse.
- Published databases can be accessed in read-only mode.