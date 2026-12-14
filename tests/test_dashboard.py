from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
DASHBOARD_DIR = ROOT_DIR / "dashboard"
SRC_DIR = ROOT_DIR / "src"
for p in (str(SRC_DIR), str(DASHBOARD_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from retail_bi.kpis import Filters  # noqa: E402
from components import (  # noqa: E402
    apply_strict_selections,
    build_previous_period_filters,
    format_int,
    format_mad,
    format_pct,
)


@pytest.fixture
def sample_sales() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [1, 2, 3],
            "customer_id": [10, 10, 20],
            "quantity": [2, 1, 3],
            "net_revenue": [500.0, 250.0, 750.0],
            "cost": [300.0, 200.0, 400.0],
            "gross_profit": [200.0, 50.0, 350.0],
            "date": pd.to_datetime(["2025-02-01", "2025-02-10", "2025-02-15"]),
            "store_city": ["Agadir", "Rabat", "Casablanca"],
            "category": ["Electronics", "Clothing", "Furniture"],
            "segment": ["Premium", "Standard", "Fidele"],
        }
    )


def test_formatters_handle_na_and_values():
    assert format_mad(None) == "N/A"
    assert format_mad(float("nan")) == "N/A"
    assert format_mad(1250.5) == "1,250.50 MAD"

    assert format_pct(None) == "N/A"
    assert format_pct(12.345, decimals=1) == "12.3%"

    assert format_int(None) == "N/A"
    assert format_int(1500) == "1,500"


def test_strict_selections_empty_when_any_filter_unselected(sample_sales):
    df_out, ok, missing = apply_strict_selections(
        full_df=sample_sales,
        d_start=date(2025, 1, 1),
        d_end=date(2025, 12, 31),
        selected_cities=[],
        selected_categories=["Electronics"],
        selected_segments=["Premium"],
    )
    assert not ok
    assert df_out.empty
    assert "Store City (Branch)" in missing


def test_strict_selections_filters_when_all_selected(sample_sales):
    df_out, ok, missing = apply_strict_selections(
        full_df=sample_sales,
        d_start=date(2025, 2, 1),
        d_end=date(2025, 2, 28),
        selected_cities=["Agadir"],
        selected_categories=["Electronics"],
        selected_segments=["Premium"],
    )
    assert ok
    assert missing == []
    assert len(df_out) == 1
    assert df_out["net_revenue"].iloc[0] == 500.0


def test_build_previous_period_filters():
    bounds = (pd.Timestamp("2025-01-01"), pd.Timestamp("2026-11-30"))
    cur = Filters(
        start=date(2025, 2, 1),
        end=date(2025, 2, 10),
        store_cities=("Agadir",),
        categories=("Electronics",),
        segments=("Premium",),
    )
    prev, label = build_previous_period_filters(cur, bounds)
    assert prev is not None
    assert prev.start == date(2025, 1, 22)
    assert prev.end == date(2025, 1, 31)
    assert "2025-01-22 to 2025-01-31" in label

    at_start = Filters(start=date(2025, 1, 1), end=date(2025, 1, 10))
    none_prev, _ = build_previous_period_filters(at_start, bounds)
    assert none_prev is None
    # ss
    partial_prev = Filters(start=date(2025, 1, 5), end=date(2025, 2, 4))
    assert build_previous_period_filters(partial_prev, bounds)[0] is None