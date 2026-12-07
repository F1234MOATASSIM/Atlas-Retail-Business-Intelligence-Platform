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
| Conflicting Order IDs | 50 | 50 completed orders, each containing one line with a different customer_id |

## Notes


- The original clean dataset remains unchanged.
- All anomalies are intentionally introduced.
- The dirty dataset is stored separately from the clean dataset.
- All anomalies are disjoint.
- Each record contains at most one intentionally introduced anomaly.
- Duplicate rows are exact copies of valid completed sales lines.
- Cancelled orders remain valid operational records.