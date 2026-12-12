from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from retail_bi.config import Config
from retail_bi.load import open_warehouse


@dataclass(frozen=True)
class Filters:
    """Filtres globaux (slice / dice). None = pas de filtre."""
    start: date | None = None
    end: date | None = None
    store_cities: tuple[str, ...] | None = None
    categories: tuple[str, ...] | None = None
    segments: tuple[str, ...] | None = None


def load_sales() -> pd.DataFrame:
    """Une ligne par ligne de vente, enrichie avec les dimensions."""
    with open_warehouse(Config()) as con:
        return con.execute("""
            SELECT f.line_id, f.order_id, f.customer_id, f.product_id, f.store_id,
                   f.quantity, f.net_revenue, f.cost, f.gross_profit,
                   d.date, p.product_name, p.category,
                   s.store_name, s.city AS store_city, s.region,
                   c.customer_name, c.segment, c.city AS customer_city
            FROM fact_sales f
            JOIN dim_date d USING (date_id)
            JOIN dim_product p USING (product_id)
            JOIN dim_store s USING (store_id)
            JOIN dim_customer c USING (customer_id)
        """).df()


def calendar_bounds() -> tuple[pd.Timestamp, pd.Timestamp]:
    """Période couverte par les données (dim_date)."""
    with open_warehouse(Config()) as con:
        first, last = con.execute("SELECT MIN(date), MAX(date) FROM dim_date").fetchone()
    return pd.Timestamp(first), pd.Timestamp(last)


def apply_filters(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    mask = np.ones(len(df), dtype=bool)
    if f.start is not None:
        mask &= (df["date"] >= pd.Timestamp(f.start)).to_numpy()
    if f.end is not None:
        mask &= (df["date"] <= pd.Timestamp(f.end)).to_numpy()
    for column, values in (("store_city", f.store_cities),
                           ("category", f.categories),
                           ("segment", f.segments)):
        if values is not None:
            mask &= df[column].isin(values).to_numpy()
    return df[mask]


def compute_kpis(df: pd.DataFrame) -> dict[str, float | int | None]:
    """Les indicateurs du cahier des charges. None = N/A."""
    revenue = round(float(df["net_revenue"].sum()), 2)
    profit = round(float(df["gross_profit"].sum()), 2)
    orders = int(df["order_id"].nunique())
    customers = int(df["customer_id"].nunique())
    repeaters = int((df.groupby("customer_id")["order_id"].nunique() >= 2).sum())
    return {
        "net_revenue": revenue,
        "cogs": round(float(df["cost"].sum()), 2),
        "gross_profit": profit,
        "gross_margin_pct": 100 * profit / revenue if revenue else None,
        "order_count": orders,
        "average_order_value": revenue / orders if orders else None,
        "units_sold": int(df["quantity"].sum()),
        "active_customers": customers,
        "repeat_purchase_rate_pct": 100 * repeaters / customers if customers else None,
    }


def group_metrics(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """CA, coût, profit, quantité et marge par groupe (drill-down)."""
    out = df.groupby(by, as_index=False).agg(
        net_revenue=("net_revenue", "sum"),
        cost=("cost", "sum"),
        gross_profit=("gross_profit", "sum"),
        units_sold=("quantity", "sum"),
        order_count=("order_id", "nunique"),
    )
    revenue = out["net_revenue"].where(out["net_revenue"] != 0)
    out["gross_margin_pct"] = 100 * out["gross_profit"] / revenue
    return out


def rank(df: pd.DataFrame, by: list[str], metric: str = "net_revenue",
         n: int = 10) -> pd.DataFrame:
    """Top produits (by=['product_id','product_name']) ou magasins."""
    return group_metrics(df, by).nlargest(n, metric).reset_index(drop=True)


def low_margin_products(df: pd.DataFrame) -> pd.DataFrame:
    """Produits vendus en grande quantité mais à faible marge (par rapport à la médiane)."""
    out = group_metrics(df, ["product_id", "product_name", "category"])
    keep = ((out["units_sold"] >= out["units_sold"].median())
            & (out["gross_margin_pct"] <= out["gross_margin_pct"].median()))
    return out[keep].sort_values("gross_margin_pct").reset_index(drop=True)


def kpis_by_period(df: pd.DataFrame, freq: str = "M") -> pd.DataFrame:
    """Roll-up : freq = 'M' (mois), 'Q' (trimestre) ou 'Y' (année)."""
    groups = df.groupby(df["date"].dt.to_period(freq))
    rows = [{"period": str(period), **compute_kpis(part)} for period, part in groups]
    return pd.DataFrame(rows)


def monthly_series(df: pd.DataFrame, f: Filters,
                   bounds: tuple[pd.Timestamp, pd.Timestamp]) -> pd.DataFrame:
    """Série mensuelle continue avec croissance. df = données NON filtrées.

    Un mois couvert par les données mais sans vente vaut 0 (vrai zéro).
    Un mois hors de la période des données n'apparaît pas (donnée absente).
    """
    first, last = bounds
    start = max(pd.Timestamp(f.start), first) if f.start else first
    end = min(pd.Timestamp(f.end), last) if f.end else last
    columns = ["month", "net_revenue", "gross_profit", "revenue_growth_pct", "is_partial"]
    if start > end:
        return pd.DataFrame(columns=columns)

    # On inclut le mois précédent pour calculer la croissance du premier mois
    previous = start.to_period("M") - 1
    extended = max(previous.start_time, first)
    # a corriger 
    # data = apply_filters(df, Filters(extended.date(), end.date(), f.store_cities,
    #                                  f.categories, f.segments))
    # months = pd.period_range(extended, end, freq="M")
    data = apply_filters(df, Filters(extended.date(), end.date(), f.store_cities,
                                     f.categories, f.segments))
    # Keep the previous month COMPLETE (growth baseline); for the other
    # months keep only the selected days, like the KPI cards
    data = data[(data["date"].dt.to_period("M") == previous)
                | (data["date"] >= start)]
    months = pd.period_range(extended, end, freq="M")
    sums = (data.groupby(data["date"].dt.to_period("M"))[["net_revenue", "gross_profit"]]
            .sum().reindex(months, fill_value=0))
    baseline = sums["net_revenue"].shift(1)
    baseline = baseline.where(baseline != 0)
    sums["revenue_growth_pct"] = 100 * (sums["net_revenue"] - baseline) / baseline
    sums["is_partial"] = ((months.start_time < start)
                          | (months.end_time.normalize() > end))
    sums = sums[months >= start.to_period("M")]
    sums.insert(0, "month", sums.index.astype(str))
    return sums.reset_index(drop=True)[columns]


def pivot_city_category(df: pd.DataFrame) -> pd.DataFrame:
    """Matrice du CA : ville du magasin x catégorie, avec totaux."""
    if df.empty:
        return pd.DataFrame()
    return df.pivot_table(index="store_city", columns="category", values="net_revenue",
                          aggfunc="sum", fill_value=0, margins=True, margins_name="Total")
