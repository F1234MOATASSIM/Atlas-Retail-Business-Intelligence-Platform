from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from retail_bi.config import Config  # noqa: E402
from retail_bi.kpis import (  # noqa: E402
    Filters,
    apply_filters,
    calendar_bounds,
    compute_kpis,
    load_sales,
)
from retail_bi.load import POINTER_NAME  # noqa: E402

BRAND_COLORS = {
    "primary": "#1E3A8A",
    "secondary": "#0284C7",
    "positive": "#15803D",
    "negative": "#DC2626",
    "warning": "#D97706",
    "neutral": "#64748B",
}

CATEGORY_COLORS = {
    "Electronics": "#1E3A8A",
    "Furniture": "#0284C7",
    "Clothing": "#D97706",
    "Accessories": "#0D9488",
}

SEGMENT_COLORS = {
    "Premium": "#1E3A8A",
    "Fidele": "#0284C7",
    "Standard": "#64748B",
}


def format_mad(value: float | int | None, decimals: int = 2) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):,.{decimals}f} MAD"


def format_pct(value: float | None, decimals: int = 2) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):,.{decimals}f}%"


def format_int(value: int | float | None) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{int(value):,}"


def get_warehouse_pointer(config: Config | None = None) -> dict:
    cfg = config or Config()
    pointer_path = cfg.warehouse_dir / POINTER_NAME
    if not pointer_path.is_file():
        raise FileNotFoundError(
            f"Published warehouse pointer not found at {pointer_path}. "
            "Run 'python scripts/run_load.py' first."
        )
    payload = json.loads(pointer_path.read_text(encoding="utf-8"))
    payload["cache_key"] = (
        f"{payload.get('database', '')}|{payload.get('published_at', '')}|{payload.get('snapshot', '')}"
    )
    return payload


def get_quality_metadata(snapshot: str, config: Config | None = None) -> dict:
    cfg = config or Config()
    q_path = cfg.processed_dir / snapshot / "quality_report.json"
    s_path = cfg.processed_dir / snapshot / "transform_summary.json"
    m_path = cfg.raw_dir / snapshot / "metadata.json"

    quality = json.loads(q_path.read_text(encoding="utf-8")) if q_path.is_file() else {}
    summary = json.loads(s_path.read_text(encoding="utf-8")) if s_path.is_file() else {}
    raw_meta = json.loads(m_path.read_text(encoding="utf-8")) if m_path.is_file() else {}

    return {
        "quality": quality,
        "summary": summary,
        "raw_meta": raw_meta,
    }


# sss
def money_columns(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Display copy with MAD-formatted text (never use it for the CSV export)."""
    out = df.copy()
    for c in cols:
        out[c] = out[c].apply(format_mad)
    return out

@st.cache_data(show_spinner="Loading warehouse snapshot...")
def get_cached_sales_and_bounds(
    cache_key: str,
) -> tuple[pd.DataFrame, tuple[pd.Timestamp, pd.Timestamp]]:
    _ = cache_key
    df = load_sales()
    df["date"] = pd.to_datetime(df["date"])
    bounds = calendar_bounds()
    return df, bounds


@st.cache_data(show_spinner="Loading quality and operational tables...")
def get_cached_quality_tables(snapshot: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    cfg = Config()
    rej_path = cfg.rejected_dir / snapshot / "rejected_sales.parquet"
    can_path = cfg.processed_dir / snapshot / "cancelled_sales.parquet"
    rejected = pd.read_parquet(rej_path) if rej_path.is_file() else pd.DataFrame()
    cancelled = pd.read_parquet(can_path) if can_path.is_file() else pd.DataFrame()
    return rejected, cancelled


def apply_strict_selections(
    full_df: pd.DataFrame,
    d_start: date,
    d_end: date,
    selected_cities: list[str],
    selected_categories: list[str],
    selected_segments: list[str],
) -> tuple[pd.DataFrame, bool, list[str]]:
    """
    Enforce that if any multiselect has NO option selected, nothing appears
    (empty DataFrame). Returns (filtered_df, has_selection, missing_filter_labels).
    """
    missing: list[str] = []
    if not selected_cities:
        missing.append("Store City (Branch)")
    if not selected_categories:
        missing.append("Product Category")
    if not selected_segments:
        missing.append("Customer Segment")

    if missing:
        return full_df.iloc[0:0].copy(), False, missing

    f = Filters(
        start=d_start,
        end=d_end,
        store_cities=tuple(selected_cities),
        categories=tuple(selected_categories),
        segments=tuple(selected_segments),
    )
    return apply_filters(full_df, f), True, []


def build_previous_period_filters(
    f: Filters,
    bounds: tuple[pd.Timestamp, pd.Timestamp],
) -> tuple[Filters | None, str]:
    first_date = bounds[0].date()
    last_date = bounds[1].date()
    cur_start = f.start or first_date
    cur_end = f.end or last_date

    span_days = (cur_end - cur_start).days + 1
    prev_end = cur_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)

    if prev_start < first_date:
        return None, "Outside dataset period"

    label = f"{prev_start.isoformat()} to {prev_end.isoformat()}"
    return (
        Filters(
            start=prev_start,
            end=prev_end,
            store_cities=f.store_cities,
            categories=f.categories,
            segments=f.segments,
        ),
        label,
    )


def render_page_header(
    title: str,
    subtitle: str,
    d_start: date,
    d_end: date,
    pointer: dict,
    selected_cities: list[str],
    selected_categories: list[str],
    selected_segments: list[str],
) -> None:
    st.title(title)
    st.caption(subtitle)

    snapshot = pointer.get("snapshot", "N/A")
    published_at = str(pointer.get("published_at", "N/A"))
    freshness = published_at[:19].replace("T", " ") + " UTC" if "T" in published_at else published_at

    c1, c2, c3 = st.columns([2, 2.2, 1.8])
    c1.markdown(f"**Selected Period:** `{d_start.isoformat()}` to `{d_end.isoformat()}`")
    c2.markdown(f"**Data Freshness (Published):** `{freshness}`")
    c3.markdown(f"**Snapshot:** `{snapshot}`")

    st.caption(
        f"**Active Selections** — Store Cities: `{', '.join(selected_cities) if selected_cities else 'None'}` | "
        f"Categories: `{', '.join(selected_categories) if selected_categories else 'None'}` | "
        f"Segments: `{', '.join(selected_segments) if selected_segments else 'None'}`"
    )
    st.divider()


def render_empty_state(
    has_selection: bool,
    missing_filters: list[str],
) -> None:
    if not has_selection:
        st.info(
            "No option is currently selected for: **"
            + ", ".join(missing_filters)
            + "**. Select at least one option in every filter in the sidebar—or click "
            "**Reset Filters**—to display dashboard data."
        )
    else:
        st.warning(
            "No records match the selected date range and filter combination. "
            "Adjust the filters in the sidebar or click **Reset Filters**."
        )


def render_metric_definitions() -> None:
    with st.expander("Metric Definitions & Rules"):
        st.markdown(
            """
            #### Financial & Profitability
            | Metric | How It Is Calculated |
            | :--- | :--- |
            | **Net Revenue** | Quantity × Unit Price × (1 − Discount Rate), rounded per line in centimes |
            | **COGS** | Quantity × Unit Cost at the time of the transaction |
            | **Gross Profit** | Net Revenue − COGS *(excludes cancelled & rejected rows; no tax or operating expenses)* |
            | **Gross Margin (%)** | (Gross Profit ÷ Net Revenue) × 100 — shows **N/A** when Net Revenue is 0 |

            #### Orders & Customers
            | Metric | How It Is Calculated |
            | :--- | :--- |
            | **Orders** | Count of unique orders (`order_id`) in the filtered completed sales |
            | **Avg. Order Value (AOV)** | Filtered Net Revenue ÷ Orders — shows **N/A** when there are 0 orders |
            | **Units Sold** | Total quantity of items sold |
            | **Active Customers** | Count of unique customers (`customer_id`) in the filtered completed sales |
            | **Repeat Purchase Rate (%)** | Share of active customers with **2 or more** orders — **N/A** when there are 0 customers |
            | **MoM Growth (%)** | Change in revenue vs. the prior calendar month — **N/A** if baseline is missing or 0 |

            > **Location Note:** **Store City** is the branch where the purchase took place (`Agadir`, `Casablanca`, `Marrakech`, `Rabat`). 
            """
        )
