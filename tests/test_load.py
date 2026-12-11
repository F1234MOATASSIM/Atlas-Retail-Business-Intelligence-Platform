import json
from dataclasses import replace
from decimal import Decimal

import pandas as pd
import pytest

from retail_bi.exceptions import QualityGateError, WarehouseError
from retail_bi.load import (
    load_warehouse,
    current_database,
    open_warehouse,
)


@pytest.fixture
def warehouse_config(config, tmp_path):
    return replace(
        config,
        processed_dir=tmp_path / "processed",
        warehouse_dir=tmp_path / "warehouse",
        logs_dir=tmp_path / "logs",
    )


@pytest.fixture
def prepared_snapshot(warehouse_config, products, customers, stores):
    snapshot = "test_snapshot"
    folder = warehouse_config.processed_dir / snapshot
    folder.mkdir(parents=True, exist_ok=True)

    fact = pd.DataFrame({
        "line_id": [1],
        "order_id": [1],
        "order_date": ["2025-03-10"],
        "product_id": [1],
        "customer_id": [1],
        "store_id": [1],
        "quantity": [2],
        "unit_price_mad": [150.0],
        "discount_rate": [0.10],
        "unit_cost_mad": [100.0],
        "unit_price_cents": [15000],
        "unit_cost_cents": [10000],
        "net_revenue_cents": [27000],
        "cost_cents": [20000],
        "gross_profit_cents": [7000],
    })

    fact.to_parquet(folder / "fact_lines.parquet", index=False)
    products.to_parquet(folder / "products.parquet", index=False)
    customers.to_parquet(folder / "customers.parquet", index=False)
    stores.to_parquet(folder / "stores.parquet", index=False)

    report = {
        "run_id": "test_run",
        "publishable": True,
        "failed_checks": [],
    }

    (folder / "quality_report.json").write_text(
        json.dumps(report),
        encoding="utf-8",
    )

    return snapshot


def test_no_published_warehouse(warehouse_config):
    with pytest.raises(WarehouseError):
        current_database(warehouse_config)


def test_load_warehouse(warehouse_config, prepared_snapshot):
    result = load_warehouse(warehouse_config, prepared_snapshot)

    assert result.database.is_file()
    assert result.row_counts["dim_date"] == 699
    assert result.row_counts["dim_product"] == 2
    assert result.row_counts["dim_customer"] == 3
    assert result.row_counts["dim_store"] == 2
    assert result.row_counts["fact_sales"] == 1

    assert Decimal(result.totals_mad["net_revenue"]) == Decimal("270.00")
    assert Decimal(result.totals_mad["cost"]) == Decimal("200.00")
    assert Decimal(result.totals_mad["gross_profit"]) == Decimal("70.00")

    # le staging doit être vide après un chargement réussi
    staging = warehouse_config.warehouse_dir / "staging"
    assert list(staging.iterdir()) == []


def fact_rows(config):
    with open_warehouse(config) as con:
        return con.execute(
            "SELECT * FROM fact_sales ORDER BY line_id"
        ).fetchall()


def test_idempotence(warehouse_config, prepared_snapshot):
    first = load_warehouse(warehouse_config, prepared_snapshot)
    rows_1 = fact_rows(warehouse_config)

    second = load_warehouse(warehouse_config, prepared_snapshot)
    rows_2 = fact_rows(warehouse_config)

    assert first.row_counts == second.row_counts
    assert first.totals_mad == second.totals_mad
    assert rows_1 == rows_2
    assert len(rows_2) == 1


def test_quality_gate(warehouse_config, prepared_snapshot):
    load_warehouse(warehouse_config, prepared_snapshot)
    old_database = current_database(warehouse_config)

    report_path = (
        warehouse_config.processed_dir
        / prepared_snapshot
        / "quality_report.json"
    )

    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["publishable"] = False
    report["failed_checks"] = ["test_failure"]

    report_path.write_text(
        json.dumps(report),
        encoding="utf-8",
    )

    with pytest.raises(QualityGateError):
        load_warehouse(warehouse_config, prepared_snapshot)

    assert current_database(warehouse_config) == old_database


def test_open_warehouse(warehouse_config, prepared_snapshot):
    load_warehouse(warehouse_config, prepared_snapshot)

    with open_warehouse(warehouse_config) as con:
        count = con.execute(
            "SELECT COUNT(*) FROM fact_sales"
        ).fetchone()[0]

    assert count == 1
def test_invalid_foreign_key(warehouse_config, prepared_snapshot):
    folder = warehouse_config.processed_dir / prepared_snapshot
    fact_path = folder / "fact_lines.parquet"

    fact = pd.read_parquet(fact_path)
    fact.loc[0, "product_id"] = 99999
    fact.to_parquet(fact_path, index=False)

    with pytest.raises(WarehouseError):
        load_warehouse(warehouse_config, prepared_snapshot)
def test_invalid_financial_values(warehouse_config, prepared_snapshot):
    folder = warehouse_config.processed_dir / prepared_snapshot
    fact_path = folder / "fact_lines.parquet"

    fact = pd.read_parquet(fact_path)
    fact.loc[0, "gross_profit_cents"] = 9000
    fact.to_parquet(fact_path, index=False)

    with pytest.raises(WarehouseError):
        load_warehouse(warehouse_config, prepared_snapshot)
def test_failed_load_preserves_warehouse(
    warehouse_config, prepared_snapshot
):
    load_warehouse(warehouse_config, prepared_snapshot)
    old_database = current_database(warehouse_config)

    folder = warehouse_config.processed_dir / prepared_snapshot
    fact_path = folder / "fact_lines.parquet"

    fact = pd.read_parquet(fact_path)
    fact.loc[0, "product_id"] = 99999
    fact.to_parquet(fact_path, index=False)

    with pytest.raises(WarehouseError):
        load_warehouse(warehouse_config, prepared_snapshot)

    assert current_database(warehouse_config) == old_database
    assert old_database.is_file()
def test_failed_database_is_removed(
    warehouse_config, prepared_snapshot
):
    load_warehouse(warehouse_config, prepared_snapshot)

    before = set(warehouse_config.warehouse_dir.glob("*.duckdb"))

    folder = warehouse_config.processed_dir / prepared_snapshot
    fact_path = folder / "fact_lines.parquet"

    fact = pd.read_parquet(fact_path)
    fact.loc[0, "product_id"] = 99999
    fact.to_parquet(fact_path, index=False)

    with pytest.raises(WarehouseError):
        load_warehouse(warehouse_config, prepared_snapshot)

    after = set(warehouse_config.warehouse_dir.glob("*.duckdb"))

    assert before == after


    # le staging doit aussi être vide après un chargement échoué
    staging = warehouse_config.warehouse_dir / "staging"
    assert list(staging.iterdir()) == []