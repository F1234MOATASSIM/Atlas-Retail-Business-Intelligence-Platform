from datetime import date

import pandas as pd
import pytest

from retail_bi.kpis import (Filters, apply_filters, compute_kpis, monthly_series,
                            pivot_city_category)


@pytest.fixture
def sales() -> pd.DataFrame:
    # Commande 1 : 2 lignes ; le client 10 a 2 commandes
    return pd.DataFrame({
        "order_id": [1, 1, 2, 3],
        "customer_id": [10, 10, 10, 20],
        "quantity": [1, 2, 1, 1],
        "net_revenue": [100.0, 200.0, 300.0, 400.0],
        "cost": [50.0, 100.0, 350.0, 200.0],
        "gross_profit": [50.0, 100.0, -50.0, 200.0],
        "date": pd.to_datetime(["2025-01-05", "2025-01-05", "2025-03-10", "2025-03-20"]),
        "store_city": ["Agadir", "Agadir", "Rabat", "Agadir"],
        "category": ["A", "B", "A", "A"],
        "segment": ["X", "X", "X", "Y"],
    })


def test_multi_line_order_and_repeat_rate(sales):
    k = compute_kpis(sales)
    assert k["order_count"] == 3
    assert k["average_order_value"] == pytest.approx(1000 / 3)
    assert k["repeat_purchase_rate_pct"] == pytest.approx(50)
    assert k["gross_margin_pct"] == pytest.approx(30)


def test_empty_gives_na(sales):
    k = compute_kpis(sales.iloc[0:0])
    assert k["net_revenue"] == 0
    assert k["gross_margin_pct"] is None
    assert k["average_order_value"] is None
    assert k["repeat_purchase_rate_pct"] is None
    assert pivot_city_category(sales.iloc[0:0]).empty


def test_filters(sales):
    f = Filters(store_cities=("Agadir",), categories=("A",))
    assert compute_kpis(apply_filters(sales, f))["net_revenue"] == 500


def test_monthly_series(sales):
    bounds = (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-03-31"))
    s = monthly_series(sales, Filters(), bounds)
    assert list(s["net_revenue"]) == [300, 0, 700]
    assert s["revenue_growth_pct"].iloc[1] == pytest.approx(-100)
    assert pd.isna(s["revenue_growth_pct"].iloc[2])  # base nulle : N/A
    # a corriger
    # partial = monthly_series(sales, Filters(start=date(2025, 3, 15)), bounds)
    # assert partial["is_partial"].iloc[0]
    partial = monthly_series(sales, Filters(start=date(2025, 3, 15)), bounds)
    assert partial["is_partial"].iloc[0]
    assert partial["net_revenue"].iloc[0] == 400   # same as the KPI cards


def test_pivot_total(sales):
    assert pivot_city_category(sales).loc["Total", "Total"] == 1000


def test_zero_revenue_gives_na(sales):
    zero = sales.assign(net_revenue=0.0, gross_profit=-sales["cost"])
    k = compute_kpis(zero)
    assert k["gross_margin_pct"] is None
