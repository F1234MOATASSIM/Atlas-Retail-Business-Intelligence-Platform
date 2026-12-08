# Anomaly Manifest  

This document describes the anomalies intentionally introduced
into the dirty sales dataset.  

Source dataset: `sales.csv`
Dirty dataset: `sales_dirty.csv`  

## Introduced Anomalies

| Anomaly Type | Expected Count | Description |
|---|---:|---|
| Duplicate Rows | 100 | Exact copies of valid completed sales records |
| Missing Dates | 50 | Missing values in order_date |
| Invalid Quantities | 50 | Quantity set to 0 |
| Invalid Discounts | 50 | Discount rate set to 1.5 |
| Invalid Product IDs | 50 | Product ID set to 101 |
| Invalid Customer IDs | 50 | Customer ID set to 1001 |
| Invalid Store IDs | 50 | Store ID set to 9 |
| Conflicting Order IDs | 50 orders (171 lines) | 50 orders where one line has a different customer_id than the other lines of the same order. All 171 lines of these orders are affected by the key conflict. |

## Notes

## Notes

- The original clean dataset remains unchanged.
- All anomalies are intentionally introduced.
- The dirty dataset is stored separately from the clean dataset.
- All anomalies are injected into different rows: they do not overlap.
- Anomalies are injected only into lines of completed orders; cancelled
  orders are untouched.
- The 100 duplicates are exact copies of rows that have no other anomaly.
- Conflicting order IDs: in 50 completed orders (3 or 4 lines each), one line
  has a different customer_id from the other lines of the same order.
  All 171 lines of these orders are quarantined.
- Invalid customer IDs (1001) are placed on single-line orders, so they do not
  create additional key conflicts.
- Dirty dataset size: 50,000 original lines + 100 duplicates = 50,100 lines.
- The numbers in this manifest are valid for seed 42. If the generators
  change, re-run `scripts/check_anomalies.py` and update this document.

## Expected Reconciliation

| Category | Lines |
|---|---:|
| Raw lines in sales_dirty.csv | 50,100 |
| Exact duplicates (removed) | 100 |
| Cancelled orders (reported separately) | 4,955 |
| Rejected (quarantined) | 471 |
| Accepted | 44,574 |

Rejected lines = 50 missing dates + 50 invalid quantities + 50 invalid
discounts + 50 invalid product IDs + 50 invalid customer IDs + 50 invalid
store IDs (= 300) + 171 lines of the 50 orders with conflicting customer IDs.

Check: 100 + 4,955 + 471 + 44,574 = 50,100.