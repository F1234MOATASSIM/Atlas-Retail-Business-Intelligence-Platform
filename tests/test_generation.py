import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = PROJECT_ROOT / "scripts"


# 1. Generate clean and dirty datasets in a temporary folder
def generate(root: Path) -> Path:

    scripts_folder = root / "scripts"
    scripts_folder.mkdir(parents=True, exist_ok=True)

    for name in ("generate_data.py", "generate_dirty_data.py"):

        source_script = SCRIPTS / name
        target_script = scripts_folder / name

        shutil.copy2(source_script, target_script)

        subprocess.run(
            [sys.executable, str(target_script)],
            cwd=root,
            check=True,
            capture_output=True,
            text=True
        )

    return root / "data" / "source"


# 2. Read customers from SQLite
def read_customers(path: Path) -> pd.DataFrame:

    with sqlite3.connect(path) as connection:
        return pd.read_sql_query(
            "SELECT * FROM customers",
            connection
        )
# 3. Read stores from JSON
def read_stores(path: Path) -> pd.DataFrame:
    return pd.read_json(path)

# 4. Generate data once for the test module
@pytest.fixture(scope="module")
def source(tmp_path_factory) -> Path:

    root = tmp_path_factory.mktemp("generation")

    return generate(root)


# 5. Load generated sales
@pytest.fixture(scope="module")
def clean(source) -> pd.DataFrame:

    return pd.read_csv(source / "clean" / "sales.csv")


@pytest.fixture(scope="module")
def dirty(source) -> pd.DataFrame:

    return pd.read_csv(source / "dirty" / "sales_dirty.csv")


# 6. Load the four generated sources
@pytest.fixture(scope="module")
def products(source) -> pd.DataFrame:

    return pd.read_excel(source / "clean" / "products.xlsx")


@pytest.fixture(scope="module")
def customers(source) -> pd.DataFrame:

    return read_customers(source / "clean" / "customers.sqlite")


@pytest.fixture(scope="module")
def stores(source) -> pd.DataFrame:

    return read_stores(source / "clean" / "stores.json")


# 7. Reproducibility: same seed gives same data
def test_same_seed_gives_same_data(source, tmp_path):

    other = generate(tmp_path / "second_run")

    # Compare sales
    for name in ("clean/sales.csv", "dirty/sales_dirty.csv"):

        pd.testing.assert_frame_equal(
            pd.read_csv(source / name),
            pd.read_csv(other / name)
        )

    # Compare products
    pd.testing.assert_frame_equal(
        pd.read_excel(source / "clean" / "products.xlsx"),
        pd.read_excel(other / "clean" / "products.xlsx")
    )

    # Compare customers
    pd.testing.assert_frame_equal(
        read_customers(source / "clean" / "customers.sqlite"),
        read_customers(other / "clean" / "customers.sqlite")
    )

    # Compare stores
    pd.testing.assert_frame_equal(
        read_stores(source / "clean" / "stores.json"),
        read_stores(other / "clean" / "stores.json")
    )


# 8. Check dataset volumes and references
def test_source_volumes(clean, products, customers, stores):

    assert len(clean) >= 50_000
    assert clean["order_id"].nunique() >= 15_000
    assert clean["line_id"].is_unique

    assert len(products) == 100
    assert len(customers) == 1_000
    assert len(stores) == 8

    assert products["product_id"].is_unique
    assert customers["customer_id"].is_unique
    assert stores["store_id"].is_unique

    # Check that sales references exist
    assert set(clean["product_id"]).issubset(
        set(products["product_id"])
    )

    assert set(clean["customer_id"]).issubset(
        set(customers["customer_id"])
    )

    assert set(clean["store_id"]).issubset(
        set(stores["store_id"])
    )


# 9. Check period and business rules
def test_period_and_business_rules(clean, products):

    dates = pd.to_datetime(
        clean["order_date"],
        errors="coerce"
    )

    assert dates.notna().all()

    assert dates.min() >= pd.Timestamp("2025-01-01")
    assert dates.max() <= pd.Timestamp("2026-11-30")

    assert (clean["quantity"] > 0).all()
    assert (clean["quantity"] % 1 == 0).all()

    assert (clean["unit_price_mad"] >= 0).all()
    assert (products["unit_cost_mad"] >= 0).all()

    assert clean["discount_rate"].between(0, 1).all()

    assert clean["status"].isin(
        ["completed", "cancelled"]
    ).all()


# 10. Check product margins
def test_product_margins(products, clean):

    selling_prices = (
        clean.groupby("product_id")["unit_price_mad"]
        .agg(["min", "max"])
        .reset_index()
    )

    assert (
        selling_prices["min"] == selling_prices["max"]
    ).all()

    product_prices = products.merge(
        selling_prices[["product_id", "min"]],
        on="product_id",
        how="left",
        validate="one_to_one"
    )

    product_prices = product_prices.rename(
        columns={"min": "unit_price_mad"}
    )

    assert product_prices["unit_price_mad"].notna().all()

    markup = (
        product_prices["unit_price_mad"]
        / product_prices["unit_cost_mad"]
    ) - 1

    profitable = markup.between(0.195, 0.605)
    low_margin = markup.between(0.005, 0.105)

    assert profitable.sum() == 70
    assert low_margin.sum() == 30

    assert (profitable | low_margin).all()

# 11. Check order consistency
def test_lines_of_an_order_are_coherent(clean):

    columns = [
        "order_date",
        "customer_id",
        "store_id",
        "status"
    ]

    assert (
        clean.groupby("order_id")[columns].nunique() == 1
    ).all().all()


# 12. Check injected anomaly counts
def test_injected_anomaly_counts(clean, dirty):

    assert len(dirty) - len(clean) == 100
    assert dirty.duplicated().sum() == 100

    assert dirty["order_date"].isna().sum() == 50
    assert (dirty["quantity"] == 0).sum() == 50
    assert (dirty["discount_rate"] > 1).sum() == 50

    assert (dirty["product_id"] == 101).sum() == 50
    assert (dirty["customer_id"] == 1001).sum() == 50
    assert (dirty["store_id"] == 9).sum() == 50


# 13. Check conflicting customer IDs within orders
def test_conflicting_customer_ids(dirty):

    conflicting_orders = (
        dirty.groupby("order_id")["customer_id"].nunique()
    )

    assert (conflicting_orders > 1).sum() == 50
