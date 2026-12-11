import json
import os
import uuid
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import duckdb
import pandas as pd

from .config import Config
from .exceptions import SourceNotFoundError, WarehouseError
from .transform import latest_snapshot
from .utils import log_event, timed, setup_logging
from .validate import ensure_publishable, report_path

POINTER_NAME = "current.json"

TABLES = (
    "dim_date",
    "dim_product",
    "dim_customer",
    "dim_store",
    "fact_sales",
)

# Star schema
DDL = (
    """CREATE TABLE dim_date (
        date_id INTEGER PRIMARY KEY,
        "date" DATE NOT NULL,
        "year" SMALLINT NOT NULL,
        "quarter" TINYINT NOT NULL,
        "month" TINYINT NOT NULL,
        "day" TINYINT NOT NULL,
        weekday TINYINT NOT NULL
    )""",

    """CREATE TABLE dim_product (
        product_id INTEGER PRIMARY KEY,
        product_name VARCHAR NOT NULL,
        category VARCHAR NOT NULL,
        unit_cost_mad DECIMAL(18,2) NOT NULL
    )""",
    """CREATE TABLE dim_customer (
        customer_id INTEGER PRIMARY KEY,
        customer_name VARCHAR NOT NULL,
        segment VARCHAR NOT NULL,
        city VARCHAR NOT NULL
    )""",
    """CREATE TABLE dim_store (
        store_id INTEGER PRIMARY KEY,
        store_name VARCHAR NOT NULL,
        city VARCHAR NOT NULL,
        region VARCHAR NOT NULL
    )""",
    """CREATE TABLE fact_sales (
        line_id BIGINT PRIMARY KEY,
        order_id BIGINT NOT NULL,
        date_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        customer_id INTEGER NOT NULL,
        store_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price_mad DECIMAL(18,2) NOT NULL,
        discount_rate DECIMAL(5,4) NOT NULL,
        unit_cost_mad DECIMAL(18,2) NOT NULL,
        net_revenue DECIMAL(18,2) NOT NULL,
        cost DECIMAL(18,2) NOT NULL,
        gross_profit DECIMAL(18,2) NOT NULL
    )""",
)


@dataclass(frozen=True)
class LoadResult:
    """Result of one warehouse load."""
    snapshot: str
    run_id: str
    database: Path
    published_at: str
    row_counts: dict[str, int]
    totals_mad: dict[str, str]


def read_inputs(config: Config, snapshot: str) -> dict[str, pd.DataFrame]:
    """Read the cleaned Parquet tables written by the transform step."""
    folder = config.processed_dir / snapshot
    files = {
        "fact": "fact_lines.parquet",
        "products": "products.parquet",
        "customers": "customers.parquet",
        "stores": "stores.parquet",
    }
    tables = {}
    for name, filename in files.items():
        path = folder / filename
        if not path.is_file():
            raise SourceNotFoundError(
                f"[{name}] file not found: {path} (run the transform first)"
            )
        tables[name] = pd.read_parquet(path)
    return tables


def build_dim_date(config: Config) -> pd.DataFrame:
    """Build the complete date dimension."""
    dates = pd.date_range(
        start=config.date_start,
        end=config.date_end,
        freq="D",
    )

    return pd.DataFrame({
        "date_id": dates.strftime("%Y%m%d").astype(int),
        "date": dates.date,
        "year": dates.year,
        "quarter": dates.quarter,
        "month": dates.month,
        "day": dates.day,
        "weekday": dates.day_of_week + 1,
    })


def build_warehouse(con: duckdb.DuckDBPyConnection,
                    tables: dict[str, pd.DataFrame], config: Config) -> None:
    for statement in DDL:
        con.execute(statement)

    con.register("src_date", build_dim_date(config))
    con.register("src_products", tables["products"])
    con.register("src_customers", tables["customers"])
    con.register("src_stores", tables["stores"])
    con.register("src_fact", tables["fact"])
    con.execute("""
        INSERT INTO dim_date
        SELECT date_id, CAST("date" AS DATE), "year",
               "quarter", "month", "day", weekday
        FROM src_date""")
    con.execute("""
        INSERT INTO dim_product
        SELECT product_id, product_name, category, unit_cost_mad
        FROM src_products""")
    con.execute("""
        INSERT INTO dim_customer
        SELECT customer_id, customer_name, segment, city
        FROM src_customers""")
    con.execute("""
        INSERT INTO dim_store
        SELECT store_id, store_name, city, region
        FROM src_stores""")
    con.execute("""
        INSERT INTO fact_sales
        SELECT line_id, order_id,
               CAST(strftime(CAST(order_date AS DATE), '%Y%m%d') AS INTEGER),
               product_id, customer_id, store_id,
               quantity,
               unit_price_cents / 100.0,
               discount_rate,
               unit_cost_cents / 100.0,
               net_revenue_cents / 100.0,
               cost_cents / 100.0,
               gross_profit_cents / 100.0
        FROM src_fact""")


def verify_warehouse(con: duckdb.DuckDBPyConnection) -> None:
    """Verify referential integrity of the star schema."""

    relationships = {
        "date_id": "dim_date",
        "product_id": "dim_product",
        "customer_id": "dim_customer",
        "store_id": "dim_store",
    }
    for key, dimension in relationships.items():
        missing = con.execute(f"""
            SELECT COUNT(*)
            FROM fact_sales AS f
            LEFT JOIN {dimension} AS d
                ON f.{key} = d.{key}
            WHERE d.{key} IS NULL
        """).fetchone()[0]

        if missing > 0:
            raise WarehouseError(
                f"{missing} invalid references for {key}"
            )
    invalid_financial = con.execute("""
        SELECT COUNT(*)
        FROM fact_sales
        WHERE gross_profit <> net_revenue - cost
    """).fetchone()[0]

    if invalid_financial > 0:
        raise WarehouseError(
            f"{invalid_financial} inconsistent financial rows"
        )


def get_row_counts(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Return the number of rows in each warehouse table."""

    return {
        table: con.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]
        for table in TABLES
    }


def get_totals(con: duckdb.DuckDBPyConnection) -> dict[str, str]:
    """Return the financial totals of the warehouse."""

    row = con.execute("""
        SELECT
            COALESCE(SUM(net_revenue), 0),
            COALESCE(SUM(cost), 0),
            COALESCE(SUM(gross_profit), 0)
        FROM fact_sales
    """).fetchone()

    return {
        "net_revenue": str(row[0]),
        "cost": str(row[1]),
        "gross_profit": str(row[2]),
    }


def _write_pointer(path: Path, payload: dict) -> None:
    """Atomic write of the warehouse pointer."""
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def verify_row_counts(
    row_counts: dict[str, int],
    tables: dict[str, pd.DataFrame],
    config: Config,
) -> None:
    expected = {
        "dim_date": len(build_dim_date(config)),
        "dim_product": len(tables["products"]),
        "dim_customer": len(tables["customers"]),
        "dim_store": len(tables["stores"]),
        "fact_sales": len(tables["fact"]),
    }

    for table, count in expected.items():
        if row_counts[table] != count:
            raise WarehouseError(
                f"Row count mismatch for {table}"
            )


def verify_totals(
    totals: dict[str, str],
    fact: pd.DataFrame,
) -> None:
    from decimal import Decimal

    for column in ("net_revenue", "cost", "gross_profit"):
        expected = Decimal(
            int(fact[f"{column}_cents"].sum())
        ) / Decimal("100")

        actual = Decimal(totals[column])

        if actual != expected:
            raise WarehouseError(
                f"Financial total mismatch for {column}"
            )

@timed
def load_warehouse(
    config: Config,
    snapshot: str | None = None,
) -> LoadResult:
    """Build and publish a validated Data Warehouse."""
    setup_logging(config.logs_dir)

    if snapshot is None:
     snapshot = latest_snapshot(config.processed_dir).name
    quality_path = report_path(config, snapshot)
    ensure_publishable(quality_path)
    tables = read_inputs(config, snapshot)
    config.warehouse_dir.mkdir(parents=True, exist_ok=True)
    run_id = json.loads(
        quality_path.read_text(encoding="utf-8")
    ).get("run_id", "")
    if not run_id:
        raise WarehouseError("Missing run_id in quality report")
    staging_dir = config.warehouse_dir / "staging"
    staging_dir.mkdir(parents=True, exist_ok=True)

    name = f"retail_{uuid.uuid4().hex}.duckdb"
    staging = staging_dir / name
    database = config.warehouse_dir / name

    try:
        with closing(duckdb.connect(str(staging))) as con:
            build_warehouse(con, tables, config)
            verify_warehouse(con)
            row_counts = get_row_counts(con)
            verify_row_counts(row_counts, tables, config)
            totals = get_totals(con)
            verify_totals(totals, tables["fact"])

        # The connection is closed before moving the file
        os.replace(staging, database)

    except Exception:
        staging.unlink(missing_ok=True)
        staging.with_name(name + ".wal").unlink(missing_ok=True)
        raise

    published_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "snapshot": snapshot,
        "run_id": run_id,
        "database": database.name,
        "published_at": published_at,
        "row_counts": row_counts,
        "totals_mad": totals,
    }
    _write_pointer(config.warehouse_dir / POINTER_NAME, payload)
    log_event(
        "warehouse_published",
        snapshot=snapshot,
        run_id=run_id,
        database=database.name,
        published_at=published_at,
        row_counts=row_counts,
        totals_mad=totals,
    )
    return LoadResult(
        snapshot=snapshot,
        run_id=run_id,
        database=database,
        published_at=published_at,
        row_counts=row_counts,
        totals_mad=totals,
    )
def current_database(config: Config) -> Path:
    """Return the currently published warehouse."""
    pointer = config.warehouse_dir / POINTER_NAME

    if not pointer.is_file():
        raise WarehouseError("No published warehouse found")

    payload = json.loads(pointer.read_text(encoding="utf-8"))
    database = config.warehouse_dir / payload["database"]

    if not database.is_file():
        raise WarehouseError(f"Warehouse not found: {database}")

    return database


@contextmanager
def open_warehouse(config: Config) -> Iterator[duckdb.DuckDBPyConnection]:
    """Open the published warehouse in read-only mode."""
    database = current_database(config)

    with closing(duckdb.connect(str(database), read_only=True)) as con:
        yield con