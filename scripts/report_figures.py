import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import pandas as pd

from retail_bi.config import Config
from retail_bi.kpis import (Filters, apply_filters, calendar_bounds,
                            compute_kpis, group_metrics, load_sales,
                            monthly_series)
from retail_bi.load import open_warehouse

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", None)
pd.set_option("display.float_format", lambda v: f"{v:,.2f}")

sales = load_sales()
bounds = calendar_bounds()

print("=== 1. Global ===")
print(compute_kpis(sales))

print("\n=== 2. Margin by discount band ===")
with open_warehouse(Config()) as con:
    bands = con.execute("""
        SELECT CASE WHEN discount_rate < 0.25 THEN '1: < 25%'
                    WHEN discount_rate < 0.50 THEN '2: 25-50%'
                    WHEN discount_rate < 0.75 THEN '3: 50-75%'
                    ELSE '4: >= 75%' END AS band,
               COUNT(*) AS lines,
               SUM(net_revenue) AS net_revenue,
               SUM(gross_profit) AS gross_profit,
               100 * SUM(gross_profit) / NULLIF(SUM(net_revenue), 0) AS margin_pct
        FROM fact_sales GROUP BY 1 ORDER BY 1""").df()
    avg_discount = con.execute("SELECT AVG(discount_rate) FROM fact_sales").fetchone()[0]
print(bands)
print(f"Average discount: {100 * float(avg_discount):.1f} %")

print("\n=== 3. Categories ===")
cat = group_metrics(sales, ["category"]).sort_values("net_revenue", ascending=False)
cat["share_pct"] = 100 * cat["net_revenue"] / cat["net_revenue"].sum()
print(cat[["category", "net_revenue", "gross_profit", "gross_margin_pct", "share_pct"]])

print("\n=== 4. Store cities ===")
print(group_metrics(sales, ["store_city"]).sort_values("net_revenue", ascending=False)
      [["store_city", "net_revenue", "gross_profit", "gross_margin_pct"]])

agadir = apply_filters(sales, Filters(store_cities=("Agadir",)))

print("\n=== 5. Agadir ===")
k = compute_kpis(agadir)
print({key: k[key] for key in ("net_revenue", "gross_margin_pct", "active_customers",
                               "repeat_purchase_rate_pct", "average_order_value")})
agadir_cat = group_metrics(agadir, ["category"])
agadir_cat["share_pct"] = 100 * agadir_cat["net_revenue"] / agadir_cat["net_revenue"].sum()
print(agadir_cat[["category", "net_revenue", "share_pct"]])

print("\n=== 6. Agadir monthly growth ===")
series = monthly_series(sales, Filters(store_cities=("Agadir",)), bounds)
print(series[["month", "net_revenue", "revenue_growth_pct", "is_partial"]].to_string(index=False))

print("\n=== 7. Worst products (Agadir, by gross profit) ===")
prod = group_metrics(agadir, ["product_id", "product_name"])
print(f"Median units (Agadir): {prod['units_sold'].median():.0f}")
print(prod.sort_values("gross_profit").head(5)
      [["product_name", "units_sold", "net_revenue", "gross_profit", "gross_margin_pct"]])
low = prod[(prod["units_sold"] >= prod["units_sold"].median()) & (prod["gross_margin_pct"] <= 10)]
print(f"\nAgadir: {len(low)} products with units >= median and margin <= 10 %")

print("\n=== 8. Loss-making products (whole company) ===")
allp = group_metrics(sales, ["product_id", "product_name"])
print(f"{(allp['gross_profit'] < 0).sum()} of {len(allp)} products have a negative gross profit")