import pandas as pd
import pytest

from retail_bi.exceptions import ValidationError
from retail_bi.transform import clean_stores


def reasons_by_line(result) -> dict:
    """{line_id: reject_reason} for the quarantined lines."""
    return dict(zip(result.rejected["line_id"], result.rejected["reject_reason"]))


# ---------------------------------------------------------------- Clean fixture

def test_clean_fixture_accepts_all_lines_and_computes_money(make_sales, transform):
    sales = make_sales(
        {},                                                    # line 1
        {"product_id": 2, "quantity": 1,
         "unit_price_mad": 80.0, "discount_rate": 0.0},        # line 2
        {"quantity": 1, "unit_price_mad": 10.05,
         "discount_rate": 0.5},                                # line 3 (rounding)
    )
    result = transform(sales)

    assert result.counts == {
        "raw": 3, "duplicates_removed": 0, "cancelled": 0,
        "rejected": 0, "accepted": 3,
    }

    fact = result.fact_lines.set_index("line_id")

    # Line 1: 2 x 150.00 x (1 - 0.10) = 270.00 MAD ; cost 2 x 100.00 = 200.00
    assert fact.loc[1, "net_revenue_cents"] == 27_000
    assert fact.loc[1, "cost_cents"] == 20_000
    assert fact.loc[1, "gross_profit_cents"] == 7_000

    # Line 2: 1 x 80.00 = 80.00 MAD ; cost 50.00
    assert fact.loc[2, "net_revenue_cents"] == 8_000
    assert fact.loc[2, "gross_profit_cents"] == 3_000

    # Line 3: 10.05 x 0.5 = 5.025 MAD = 502.5 centimes -> half up -> 503
    assert fact.loc[3, "net_revenue_cents"] == 503

    # Unit cost used in the transaction is kept on the line
    assert fact.loc[1, "unit_cost_mad"] == 100.0
    assert fact.loc[1, "unit_cost_cents"] == 10_000

    # Revenue - cost = gross profit on every line
    assert (fact["net_revenue_cents"] - fact["cost_cents"]
            == fact["gross_profit_cents"]).all()


# ------------------------------------------------ Duplicate / conflicting key

def test_exact_duplicate_is_removed_and_counted(make_sales, transform):
    line = make_sales({})
    sales = pd.concat([line, line], ignore_index=True)   # same row twice
    result = transform(sales)

    assert result.counts["raw"] == 2
    assert result.counts["duplicates_removed"] == 1
    assert result.counts["accepted"] == 1
    assert result.counts["rejected"] == 0


def test_conflicting_line_id_is_quarantined(make_sales, transform):
    # Same line_id, different content: we cannot know which one is right
    sales = make_sales({"line_id": 1, "order_id": 1},
                       {"line_id": 1, "order_id": 2})
    result = transform(sales)

    assert result.counts["accepted"] == 0
    assert set(result.rejected["reject_reason"]) == {"conflicting_line_id"}
    assert len(result.rejected) == 2


@pytest.mark.parametrize("column, value_a, value_b, reason", [
    ("customer_id", 1, 2, "order_conflicting_customer"),
    ("store_id", 1, 2, "order_conflicting_store"),
    ("order_date", "2025-03-10", "2025-03-11", "order_conflicting_date"),
    ("status", "completed", "cancelled", "order_conflicting_status"),
])
def test_order_with_inconsistent_attribute_is_fully_quarantined(
        make_sales, transform, column, value_a, value_b, reason):
    # Two lines of the SAME order that disagree on one attribute
    sales = make_sales({"order_id": 1, column: value_a},
                       {"order_id": 1, column: value_b},
                       {})                                # line 3: healthy order
    result = transform(sales)

    assert reasons_by_line(result) == {1: reason, 2: reason}
    assert list(result.fact_lines["line_id"]) == [3]
    assert result.counts["cancelled"] == 0     # never both cancelled and rejected


def test_invalid_line_does_not_drag_its_healthy_sibling(make_sales, transform):
    # Line 1 has an unknown store, line 2 (same order) is fine
    sales = make_sales({"order_id": 1, "store_id": 9},
                       {"order_id": 1, "store_id": 1})
    result = transform(sales)

    assert reasons_by_line(result) == {1: "unknown_store_id"}
    assert list(result.fact_lines["line_id"]) == [2]


# ------------------------------------------------------- Invalid numeric / date

INVALID_CASES = [
    ({"quantity": 0}, "invalid_quantity"),
    ({"quantity": 2.5}, "invalid_quantity"),            # not an integer
    ({"order_date": None}, "invalid_date"),             # missing date
    ({"order_date": "not-a-date"}, "invalid_date"),     # unreadable date
    ({"order_date": "2024-12-31"}, "date_out_of_range"),
    ({"unit_price_mad": -5.0}, "invalid_price"),
    ({"discount_rate": 1.5}, "invalid_discount"),
]


@pytest.mark.parametrize("override, reason", INVALID_CASES)
def test_invalid_values_are_rejected_with_a_reason(make_sales, transform,
                                                   override, reason):
    sales = make_sales(override, {})          # line 1 is bad, line 2 is valid
    result = transform(sales)

    assert reasons_by_line(result) == {1: reason}
    assert list(result.fact_lines["line_id"]) == [2]       # no invalid fact row
    assert (result.fact_lines["quantity"] >= 1).all()
    assert result.fact_lines["discount_rate"].between(0, 1).all()


# ---------------------------------------------------------- Unknown foreign key

@pytest.mark.parametrize("override, reason", [
    ({"product_id": 101}, "unknown_product_id"),
    ({"customer_id": 1001}, "unknown_customer_id"),
    ({"store_id": 9}, "unknown_store_id"),
])
def test_unknown_foreign_key_is_rejected(make_sales, transform, override, reason):
    # Documented policy: orphan references are quarantined with a reason
    result = transform(make_sales(override, {}))

    assert reasons_by_line(result) == {1: reason}
    assert list(result.fact_lines["line_id"]) == [2]


def test_duplicated_dimension_key_is_a_critical_error():
    # Documented policy: a bad dimension stops the run (ValidationError)
    stores = pd.DataFrame({
        "store_id": [1, 1],
        "store_name": ["A", "B"],
        "city": ["Agadir", "Agadir"],
        "region": ["Souss-Massa", "Souss-Massa"],
    })
    with pytest.raises(ValidationError):
        clean_stores(stores)


# ------------------------------------------------------------------ Cancellation

def test_cancelled_orders_are_not_counted_in_revenue_or_orders(make_sales, transform):
    sales = make_sales(
        {},                                          # line 1: completed
        {"status": "cancelled"},                     # line 2: cancelled
        {"status": "cancelled", "quantity": 0},      # line 3: cancelled, not validated
    )
    result = transform(sales)
    fact = result.fact_lines

    assert result.counts["cancelled"] == 2
    assert result.counts["rejected"] == 0
    assert len(result.cancelled) == 2                # reported separately
    assert list(fact["line_id"]) == [1]
    assert fact["order_id"].nunique() == 1           # cancelled orders not counted
    assert fact["net_revenue_cents"].sum() == 27_000  # cancelled revenue not counted


# ---------------------------------------------------------------- Reconciliation

def test_reconciliation_parts_are_mutually_exclusive(make_sales, transform):
    base = make_sales(
        {},                          # 1 accepted
        {"order_id": 2},             # 2 accepted (2-line order)
        {"status": "cancelled"},     # 3 cancelled
        {"quantity": 0},             # 4 rejected
        {"store_id": 9},             # 5 rejected
    )
    sales = pd.concat([base, base.iloc[[0]]], ignore_index=True)  # + 1 duplicate
    result = transform(sales)
    c = result.counts

    assert c["raw"] == 6
    assert (c["duplicates_removed"], c["cancelled"], c["rejected"], c["accepted"]) \
        == (1, 1, 2, 2)
    assert c["duplicates_removed"] + c["cancelled"] + c["rejected"] + c["accepted"] \
        == c["raw"]