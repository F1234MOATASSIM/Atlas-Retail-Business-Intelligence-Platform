import json

import pytest
import pandas as pd
from retail_bi.exceptions import QualityGateError, SourceNotFoundError
from retail_bi.validate import ensure_publishable, run_checks


def to_data(result) -> dict:
    """Tables as read by the validation step."""
    return {
        "fact": result.fact_lines,
        "cancelled": result.cancelled,
        "rejected": result.rejected,
        "products": result.products,
        "customers": result.customers,
        "stores": result.stores,
    }


def validate(result, config, data=None):
    data = data if data is not None else to_data(result)
    return run_checks(data, {"counts": result.counts},
                      result.counts["raw"], config)


def failed_names(checks) -> set[str]:
    return {c.name for c in checks if not c.passed}


@pytest.fixture
def clean_result(make_sales, transform):
    return transform(make_sales({}, {}, {"status": "cancelled"}))


# ------------------------------------------------------------------ Quality checks

def test_clean_data_passes_every_check(clean_result, config):
    assert failed_names(validate(clean_result, config)) == set()


@pytest.mark.parametrize("name, tamper", [
    ("fact_line_id_unique",
     lambda f: pd.concat([f, f.iloc[[0]]], ignore_index=True)),
    ("line_revenue_minus_cost_equals_profit",
     lambda f: f.assign(gross_profit_cents=f["gross_profit_cents"] + 1)),
    ("fact_store_id_exists_in_stores",
     lambda f: f.assign(store_id=9)),
])
def test_corrupted_fact_table_fails_a_check(clean_result, config, name, tamper):
    data = to_data(clean_result)
    data["fact"] = tamper(data["fact"].copy())

    assert name in failed_names(validate(clean_result, config, data))


def test_too_many_rejected_lines_fails_the_quality_policy(make_sales, transform, config):
    result = transform(make_sales({}, {"quantity": 0}))     # 50% rejected

    assert "rejection_rate_below_threshold" in failed_names(validate(result, config))


def test_schema_error_stops_the_validation(clean_result, config):
    data = to_data(clean_result)
    data["fact"] = data["fact"].drop(columns="quantity")
    checks = validate(clean_result, config, data)

    assert "fact_required_columns" in failed_names(checks)
    assert {c.rule for c in checks} == {"schema_completeness"}   # nothing else ran


# ----------------------------------------------------------------- Publication gate

def write_report(path, publishable: bool, failed=()):
    path.write_text(
        json.dumps({"publishable": publishable, "failed_checks": list(failed)}),
        encoding="utf-8",
    )


def test_failed_validation_blocks_publication(tmp_path):
    report = tmp_path / "quality_report.json"
    write_report(report, publishable=False, failed=["fact_line_id_unique"])

    with pytest.raises(QualityGateError):
        ensure_publishable(report)


def test_successful_validation_allows_publication(tmp_path):
    report = tmp_path / "quality_report.json"
    write_report(report, publishable=True)

    ensure_publishable(report)          # must not raise


def test_missing_report_blocks_publication(tmp_path):
    with pytest.raises(SourceNotFoundError):
        ensure_publishable(tmp_path / "quality_report.json")