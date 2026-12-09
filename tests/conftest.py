import sys
from pathlib import Path

import pandas as pd
import pytest

# Make "src/" importable (same trick as in the scripts)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from retail_bi.config import Config  # noqa: E402
from retail_bi.transform import transform_sales  # noqa: E402

# A valid sales line. Each test overrides only what it wants to break.
DEFAULT_LINE = {
    "line_id": 1,
    "order_id": 1,
    "order_date": "2025-03-10",
    "product_id": 1,
    "customer_id": 1,
    "store_id": 1,
    "quantity": 2,
    "unit_price_mad": 150.0,
    "discount_rate": 0.10,
    "status": "completed",
}


@pytest.fixture
def config() -> Config:
    return Config()


@pytest.fixture
def products() -> pd.DataFrame:
    return pd.DataFrame({
        "product_id": pd.Series([1, 2], dtype="int64"),
        "product_name": ["Product_001", "Product_002"],
        "category": ["Electronics", "Clothing"],
        "unit_cost_mad": [100.0, 50.0],
    })


@pytest.fixture
def customers() -> pd.DataFrame:
    return pd.DataFrame({
        "customer_id": pd.Series([1, 2, 3], dtype="int64"),
        "customer_name": ["Ahmed Alaoui", "Sara Tazi", "Omar Fassi"],
        "segment": ["Standard", "Fidele", "Premium"],
        "city": ["Agadir", "Rabat", "Fes"],
    })


@pytest.fixture
def stores() -> pd.DataFrame:
    return pd.DataFrame({
        "store_id": pd.Series([1, 2], dtype="int64"),
        "store_name": ["Atlas Agadir Centre", "Atlas Rabat Centre"],
        "city": ["Agadir", "Rabat"],
        "region": ["Souss-Massa", "Rabat-Sale-Kenitra"],
    })


@pytest.fixture
def make_sales():
    """Build a small sales table.

    Each argument is a dict of overrides for one line. By default, line i has
    line_id = i and order_id = i (one line per order).
    """
    def build(*overrides: dict) -> pd.DataFrame:
        rows = [
            {**DEFAULT_LINE, "line_id": i, "order_id": i, **over}
            for i, over in enumerate(overrides, start=1)
        ]
        return pd.DataFrame(rows)
    return build


@pytest.fixture
def transform(products, customers, stores, config):
    """Run the transform on a small sales table."""
    def run(sales: pd.DataFrame):
        return transform_sales(sales, products, customers, stores, config)
    return run