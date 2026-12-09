# 1 imports, constantes, résultats
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import pandas as pd
from pandas.api import types as pdt

from .config import EXPECTED_COLUMNS, Config
from .exceptions import QualityGateError, SourceNotFoundError
from .transform import KEY_COLUMNS, latest_snapshot
from .utils import log_event, timed

# Explicit schema of the fact table (type families: int / float / date)
FACT_SCHEMA: dict[str, str] = {
    "line_id": "int", "order_id": "int", "order_date": "date",
    "product_id": "int", "customer_id": "int", "store_id": "int",
    "quantity": "int", "unit_price_mad": "float", "discount_rate": "float",
    "unit_cost_mad": "float", "unit_price_cents": "int",
    "unit_cost_cents": "int", "net_revenue_cents": "int",
    "cost_cents": "int", "gross_profit_cents": "int",
}

DIMENSION_KEYS = {
    "products": "product_id",
    "customers": "customer_id",
    "stores": "store_id",
}

REQUIRED_COLUMNS: dict[str, set[str]] = {
    "fact": set(FACT_SCHEMA),
    "products": set(EXPECTED_COLUMNS["products"]),
    "customers": set(EXPECTED_COLUMNS["customers"]),
    "stores": set(EXPECTED_COLUMNS["stores"]),
    "cancelled": {"line_id", "status"},
    "rejected": {"reject_reason"},
}

TYPE_TESTS: dict[str, Callable] = {
    "int": pdt.is_integer_dtype,
    "float": pdt.is_float_dtype,
    "date": pdt.is_datetime64_any_dtype,
}


@dataclass(frozen=True)
class CheckResult:
    """Result of one quality check."""
    rule: str          # one of the 5 rules of the specification
    name: str
    passed: bool
    failures: int      # number of offending rows / items (0 = OK)
    detail: str = ""


@dataclass(frozen=True)
class QualityReport:
    run_id: str
    snapshot: str
    generated_at: str
    policy: dict[str, object]
    counts: dict[str, int]
    rejection_counts: dict[str, int]
    checks: list[CheckResult]
    failed_checks: list[str]
    publishable: bool          # False = warehouse publication is blocked


def _result(rule: str, name: str, failures: int, detail: str = "") -> CheckResult:
    return CheckResult(rule, name, int(failures) == 0, int(failures), detail)



# 2 règle 1, schéma et complétude
def check_columns(data: dict[str, pd.DataFrame]) -> list[CheckResult]:
    results = []
    for name, required in REQUIRED_COLUMNS.items():
        missing = sorted(required - set(data[name].columns))
        results.append(_result(
            "schema_completeness", f"{name}_required_columns", len(missing),
            f"missing: {missing}" if missing else "",
        ))
    return results


def check_types_and_keys(data: dict[str, pd.DataFrame]) -> list[CheckResult]:
    rule = "schema_completeness"
    fact = data["fact"]

    bad_types = [c for c, kind in FACT_SCHEMA.items()
                 if not TYPE_TESTS[kind](fact[c])]
    bad_dim_types = [f"{t}.{k}" for t, k in DIMENSION_KEYS.items()
                     if not pdt.is_integer_dtype(data[t][k])]
    null_dim_keys = sum(int(data[t][k].isna().sum())
                        for t, k in DIMENSION_KEYS.items())

    return [
        _result(rule, "fact_column_types", len(bad_types),
                f"wrong types: {bad_types}" if bad_types else ""),
        _result(rule, "fact_keys_not_null",
                fact[KEY_COLUMNS].isna().sum().sum()),
        _result(rule, "dimension_key_types", len(bad_dim_types),
                f"wrong types: {bad_dim_types}" if bad_dim_types else ""),
        _result(rule, "dimension_keys_not_null", null_dim_keys),
    ]



# règle 2, unicité et intégrité
def check_integrity(data: dict[str, pd.DataFrame]) -> list[CheckResult]:
    rule = "uniqueness_integrity"
    fact = data["fact"]

    results = [_result(rule, "fact_line_id_unique", fact["line_id"].duplicated().sum())]

    for table, key in DIMENSION_KEYS.items():
        results.append(_result(rule, f"{table}_{key}_unique",
                               data[table][key].duplicated().sum()))

    # Every foreign key of the fact must exist in its dimension
    for table, key in DIMENSION_KEYS.items():
        orphans = (~fact[key].isin(data[table][key])).sum()
        results.append(_result(rule, f"fact_{key}_exists_in_{table}", orphans,
                               "orphan references"))
    return results


# règle 3, validité métier
def check_business(data: dict[str, pd.DataFrame], config: Config) -> list[CheckResult]:
    rule = "business_validity"
    fact = data["fact"]
    start, end = pd.Timestamp(config.date_start), pd.Timestamp(config.date_end)

    results = [
        _result(rule, "quantity_positive_integer", (fact["quantity"] < 1).sum()),
        _result(rule, "order_date_valid_in_period",
                (~fact["order_date"].between(start, end)).sum(),
                f"{config.date_start} to {config.date_end}"),
        _result(rule, "discount_between_0_and_1",
                (~fact["discount_rate"].between(0, 1)).sum()),
        _result(rule, "unit_price_non_negative",
                (~(fact["unit_price_mad"] >= 0)).sum()),
        _result(rule, "unit_cost_non_negative",
                (~(fact["unit_cost_mad"] >= 0)).sum()),
    ]

    # Coherent order attributes: one customer, one date, one store per order
    for col in ("customer_id", "order_date", "store_id"):
        bad_orders = fact.groupby("order_id")[col].nunique().gt(1).sum()
        results.append(_result(rule, f"order_has_single_{col}", bad_orders,
                               "orders with several values"))
    return results



# règle 4, réconciliation
def check_reconciliation(data: dict[str, pd.DataFrame],
                         summary: dict, raw_rows: int) -> list[CheckResult]:
    rule = "reconciliation"
    duplicates = summary["counts"]["duplicates_removed"]
    accepted = len(data["fact"])
    cancelled = len(data["cancelled"])
    rejected = len(data["rejected"])
    total = duplicates + cancelled + rejected + accepted

    cancelled_df = data["cancelled"]
    leaked = cancelled_df["line_id"].isin(data["fact"]["line_id"]).sum()
    not_cancelled = (cancelled_df["status"] != "cancelled").sum()

    return [
        _result(rule, "raw_equals_sum_of_parts", abs(raw_rows - total),
                f"raw={raw_rows} | duplicates={duplicates} + "
                f"cancelled={cancelled} + rejected={rejected} + "
                f"accepted={accepted} = {total}"),
        _result(rule, "cancelled_excluded_from_fact", leaked + not_cancelled,
                "cancelled lines must not be in the fact table"),
        _result(rule, "rejected_rows_have_reason",
                data["rejected"]["reject_reason"].isna().sum()),
    ]



# règle 5, cohérence financière
def check_financial(data: dict[str, pd.DataFrame]) -> list[CheckResult]:
    rule = "financial_consistency"
    fact = data["fact"]

    # Line level: revenue - cost = gross profit (exact, integer centimes)
    line_mismatch = (
        fact["net_revenue_cents"] - fact["cost_cents"] != fact["gross_profit_cents"]
    ).sum()

    revenue = int(fact["net_revenue_cents"].sum())
    cost = int(fact["cost_cents"].sum())
    profit = int(fact["gross_profit_cents"].sum())

    # Independent recomputation in MAD (floats) from the line values.
    # Tolerance = maximum cumulated rounding of the centime conversion.
    units = float(fact["quantity"].sum())
    revenue_expected = float(
        (fact["quantity"] * fact["unit_price_mad"] * (1 - fact["discount_rate"])).sum()
    )
    cost_expected = float((fact["quantity"] * fact["unit_cost_mad"]).sum())
    revenue_tol = 0.005 * (units + len(fact)) + 1e-6
    cost_tol = 0.005 * units + 1e-6

    return [
        _result(rule, "line_revenue_minus_cost_equals_profit", line_mismatch),
        _result(rule, "total_profit_equals_revenue_minus_cost",
                int(profit != revenue - cost),
                f"revenue={revenue/100:,.2f} cost={cost/100:,.2f} "
                f"profit={profit/100:,.2f} MAD"),
        _result(rule, "total_revenue_matches_recomputation",
                int(abs(revenue / 100 - revenue_expected) > revenue_tol),
                f"stored={revenue/100:,.2f} recomputed={revenue_expected:,.2f}"),
        _result(rule, "total_cost_matches_recomputation",
                int(abs(cost / 100 - cost_expected) > cost_tol),
                f"stored={cost/100:,.2f} recomputed={cost_expected:,.2f}"),
    ]


# politique du taux de rejet et enchaînement des contrôles
def check_rejection_rate(data: dict[str, pd.DataFrame],
                         config: Config) -> list[CheckResult]:
    rejected, accepted = len(data["rejected"]), len(data["fact"])
    checked = rejected + accepted
    rate = rejected / checked if checked else 1.0
    return [_result(
        "quality_policy", "rejection_rate_below_threshold",
        int(rate > config.max_rejection_rate),
        f"rate={rate:.2%} (max {config.max_rejection_rate:.0%})",
    )]


def run_checks(data: dict[str, pd.DataFrame], summary: dict,
               raw_rows: int, config: Config) -> list[CheckResult]:
    # Policy 1: stop at the first schema error (next checks would be meaningless)
    results = check_columns(data)
    if all(r.passed for r in results):
        results += check_types_and_keys(data)
    if not all(r.passed for r in results):
        return results

    results += check_integrity(data)
    results += check_business(data, config)
    results += check_reconciliation(data, summary, raw_rows)
    results += check_financial(data)
    # Policy 2: too many rejected lines is a failure
    results += check_rejection_rate(data, config)
    return results



# lecture des fichiers, rapport JSON, porte de publication
def _read_json(path: Path) -> dict:
    if not path.is_file():
        raise SourceNotFoundError(
            f"file not found: {path} (run the previous ETL steps first)"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def load_outputs(config: Config, snapshot: str) -> dict[str, pd.DataFrame]:
    processed = config.processed_dir / snapshot
    files = {
        "fact": processed / "fact_lines.parquet",
        "cancelled": processed / "cancelled_sales.parquet",
        "products": processed / "products.parquet",
        "customers": processed / "customers.parquet",
        "stores": processed / "stores.parquet",
        "rejected": config.rejected_dir / snapshot / "rejected_sales.parquet",
    }
    data = {}
    for name, path in files.items():
        if not path.is_file():
            raise SourceNotFoundError(
                f"[{name}] file not found: {path} (run the transform first)"
            )
        data[name] = pd.read_parquet(path)
    return data


def report_path(config: Config, snapshot: str) -> Path:
    return config.processed_dir / snapshot / "quality_report.json"


@timed
def run_validate(config: Config, snapshot_dir: Path | None = None) -> QualityReport:
    raw_folder = snapshot_dir or latest_snapshot(config.raw_dir)
    snapshot = raw_folder.name
    log_event("validation_started", snapshot=snapshot)

    data = load_outputs(config, snapshot)
    summary = _read_json(config.processed_dir / snapshot / "transform_summary.json")
    metadata = _read_json(raw_folder / "metadata.json")
    raw_rows = next(s["row_count"] for s in metadata["sources"]
                    if s["source_name"] == "sales")

    checks = run_checks(data, summary, raw_rows, config)
    failed = [c.name for c in checks if not c.passed]

    report = QualityReport(
        run_id=metadata["run_id"],
        snapshot=snapshot,
        generated_at=datetime.now(timezone.utc).isoformat(),
        policy={
            "stop_on_schema_error": True,
            "max_rejection_rate": config.max_rejection_rate,
            "date_start": config.date_start,
            "date_end": config.date_end,
            "any_failed_check_blocks_publication": True,
        },
        counts=summary["counts"],
        rejection_counts=summary["rejection_counts"],
        checks=checks,
        failed_checks=failed,
        publishable=not failed,
    )

    report_path(config, snapshot).write_text(
        json.dumps(asdict(report), indent=2, default=str), encoding="utf-8"
    )
    log_event("validation_finished", snapshot=snapshot,
              publishable=report.publishable, failed_checks=failed)
    return report


def ensure_publishable(path: Path) -> None:
    """The quality gate. The warehouse load (next task) must call this first."""
    report = _read_json(path)
    if not report.get("publishable", False):
        raise QualityGateError(
            f"quality gate failed, publication blocked: {report.get('failed_checks')}"
        )
