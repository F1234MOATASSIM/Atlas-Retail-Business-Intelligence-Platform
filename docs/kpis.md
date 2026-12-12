# KPI module (`src/retail_bi/kpis.py`)

## Principle
The module is independent of Streamlit. Every metric is computed on the
filtered fact rows, never on precomputed aggregates. Source: published
warehouse (`open_warehouse`), fact_sales joined with the four dimensions.
Cancelled and rejected lines are not in the fact table.

## Indicators
| Indicator | Definition | N/A when |
|---|---|---|
| Net revenue | sum of `net_revenue` (rounded per line in the ETL) | - |
| Cost of goods sold | sum of `cost` | - |
| Gross profit | net revenue - COGS | - |
| Gross margin (%) | 100 x gross profit / net revenue | revenue = 0 |
| Order count | distinct `order_id` | - |
| Average order value | net revenue / order count | no orders |
| Units sold | sum of `quantity` | - |
| Active customers | distinct `customer_id` | - |
| Repeat purchase rate (%) | customers with >= 2 distinct orders / active customers x 100 | no customers |
| Monthly revenue growth (%) | 100 x (month - previous calendar month) / previous month | previous month missing or zero |

## Analytical operations
| Operation | Function |
|---|---|
| Slice and dice | `Filters`, `apply_filters` |
| Roll-up month / quarter / year | `kpis_by_period` |
| Drill-down category -> product, region -> store | `group_metrics` |
| Pivot store city x category with totals | `pivot_city_category` |
| Ranking by revenue or gross profit | `rank` |
| Low-margin analysis | `low_margin_products` |
| Continuous monthly series | `monthly_series` |

Store city (`store_city`, where the sale happened) and customer residence
(`customer_city`) are two different columns and are never mixed.

## Missing period vs verified zero-sales month
- A month inside the data period (`dim_date`) with no sale is a **verified
  zero**: revenue = 0. It appears in the series.
- A month outside the period covered by the data is **missing**: it is not
  shown, and nothing is assumed about it.
- Growth is N/A when the previous month is missing or equal to zero.

## Partial periods
A month is `is_partial` when the date filter cuts it (start after day 1 or
end before the last day). Its values only contain the selected days, so its
growth versus the full previous month must be read with care.

## Filter effect on average order value
Filters apply to lines, not to whole orders. With a category filter, an
order is counted if it has at least one line in that category, and only the
revenue of those lines is counted. The average order value is therefore the
average filtered revenue per order, not the full basket value.

## Verification
`tests/test_kpis.py`: multi-line order and repeat rate, empty data (N/A, no
division by zero), filters reconciling with fixture values, continuous
monthly series with growth and partial month, pivot totals.