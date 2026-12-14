# Interactive BI Dashboard (`dashboard/`)

## 1. Purpose and Architecture

The dashboard provides an interactive Streamlit and Plotly interface for Atlas Retail executives and analysts to inspect net sales revenue, gross profitability, order activity, branch and category performance, customer behavior, and ETL data quality across **Agadir**, **Casablanca**, **Marrakech**, and **Rabat** for the period **2025-01-01 to 2026-11-30**[cite: 1, 17, 18, 22].

Presentation logic lives strictly inside `dashboard/`:
- `dashboard/app.py`: Configures page navigation across five pages, initializes and persists sidebar filter state in `st.session_state`, provides **Reset Filters** and **Clear All** actions, and computes the single filtered dataset used across pages[cite: 11, 22].
- `dashboard/components.py`: Provides formatting helpers (`MAD`, `%`, integers, and `N/A`), snapshot-aware caching helpers, prior-period comparison filter construction, strict selection gating, empty-state rendering, page freshness headers, and metric definitions[cite: 11, 15, 21, 22].
- `dashboard/pages/1_executive_overview.py`: Displays core KPI cards with prior-period comparison deltas, a continuous monthly revenue and gross profit chart (marking partial periods), and a monthly/quarterly/yearly roll-up table[cite: 11, 21, 22].
- `dashboard/pages/2_product_performance.py`: Displays net revenue and gross profit by category (`Electronics`, `Furniture`, `Clothing`, `Accessories`), top 10 products, a quantity-sold vs. gross-margin scatter plot, high-volume/low-margin products, and a category-to-product drill-down[cite: 1, 11, 22].
- `dashboard/pages/3_store_performance.py`: Compares branch performance by **Store City** (`store_city`, branch location) vs. **Customer City** (`customer_city`, residence), renders a **Store City × Category** revenue pivot matrix and heatmap, and provides region-to-store drill-down[cite: 1, 11, 22].
- `dashboard/pages/4_customer_analytics.py`: Shows active customers, repeat purchase rate, segment breakdown (`Standard`, `Fidele`, `Premium`), customer residence city revenue, and top customers by net revenue[cite: 1, 11, 22].
- `dashboard/pages/5_data_quality_detail.py`: Displays ETL snapshot freshness and reconciliation counts (`raw`, `duplicates_removed`, `cancelled`, `rejected`, `accepted`), rejection reason counts, quarantined records, and a searchable filtered transaction table with CSV export[cite: 7, 22].

## 2. Filtering, Empty States, and Metric Rules

- **Strict filter selections:** When a multiselect filter (`Store City (Branch)`, `Product Category`, or `Customer Segment`) has no selected options, no sales charts or tables are shown until options are selected or filters are reset.
- **Consistent filtering and `N/A` handling:** All KPIs and analytical views derive from the same filtered dataset via `retail_bi.kpis` (`Filters`, `apply_filters`, `compute_kpis`, `group_metrics`, `rank`, `low_margin_products`, `kpis_by_period`, `monthly_series`, `pivot_city_category`). Zero-denominator ratios display `N/A` rather than dividing by zero[cite: 11, 21, 22].
- **Cache invalidation:** `@st.cache_data` keys are derived from `warehouse/current.json` (`database` filename, `published_at` timestamp, and `snapshot`), so publishing a new warehouse snapshot automatically invalidates stale cached data[cite: 15, 22].
- **Privacy and redaction:** Customer personal identifiers (`customer_id`, `customer_name`) are masked by default in the transaction table/CSV export and excluded from quarantined row inspection.

## 3. Observed Dataset Characteristics and Limitations

- In the current published warehouse snapshot (`20261208T230248Z_aa3448a5`, 44,574 accepted lines), total net revenue is `326,236,959.10` MAD and cost of goods sold is `512,209,206.11` MAD, resulting in negative gross profit (`-185,972,247.01` MAD) due to heavy synthetic discounting and low-margin/loss-making items—an artifact of synthetic data generation rather than an operational accounting error[cite: 2, 18, 21].
- All analytics are descriptive and diagnostic only (no forecasting, tax, returns, or operating expenses modeled)[cite: 17, 21].