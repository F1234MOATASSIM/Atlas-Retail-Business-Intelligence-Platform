from __future__ import annotations

from datetime import date
from pathlib import Path
import streamlit as st
import calendar

from retail_bi.exceptions import RetailBIError
from components import (
    Filters,
    apply_strict_selections,
    get_cached_sales_and_bounds,
    get_warehouse_pointer,
    render_metric_definitions,
)

st.set_page_config(
    page_title="Atlas Retail BI Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGES_DIR = Path(__file__).parent / "pages"

pages = [
    st.Page(str(PAGES_DIR / "1_executive_overview.py"), title="1. Executive Overview", default=True),
    st.Page(str(PAGES_DIR / "2_product_performance.py"), title="2. Product Performance"),
    st.Page(str(PAGES_DIR / "3_store_performance.py"), title="3. Store Performance"),
    st.Page(str(PAGES_DIR / "4_customer_analytics.py"), title="4. Customer Analytics"),
    st.Page(str(PAGES_DIR / "5_data_quality_detail.py"), title="5. Data Quality & Detail"),
]

nav = st.navigation(pages)


def _init_state(
    min_d: date,
    max_d: date,
    cities: list[str],
    categories: list[str],
    segments: list[str],
) -> None:
    if "filter_date_range" not in st.session_state:
        st.session_state["filter_date_range"] = (min_d, max_d)
    if "filter_store_cities" not in st.session_state:
        st.session_state["filter_store_cities"] = list(cities)
    if "filter_categories" not in st.session_state:
        st.session_state["filter_categories"] = list(categories)
    if "filter_segments" not in st.session_state:
        st.session_state["filter_segments"] = list(segments)


# ssss
def _apply_year_month(min_d: date, max_d: date) -> None:
    year = st.session_state.get("quick_year", "All")
    month = st.session_state.get("quick_month", "All")
    if year == "All":
        start, end = min_d, max_d
    elif month == "All":
        start, end = date(year, 1, 1), date(year, 12, 31)
    else:
        start = date(year, month, 1)
        end = date(year, month, calendar.monthrange(year, month)[1])
    start, end = max(start, min_d), min(end, max_d)
    if start > end:
        start, end = min_d, max_d
    st.session_state["filter_date_range"] = (start, end)

def _reset_all(
    min_d: date,
    max_d: date,
    cities: list[str],
    categories: list[str],
    segments: list[str],
) -> None:
    st.session_state["filter_date_range"] = (min_d, max_d)
    st.session_state["filter_store_cities"] = list(cities)
    st.session_state["filter_categories"] = list(categories)
    st.session_state["filter_segments"] = list(segments)
    # ssss
    st.session_state["quick_year"] = "All"
    st.session_state["quick_month"] = "All"


def _clear_selections() -> None:
    st.session_state["filter_store_cities"] = []
    st.session_state["filter_categories"] = []
    st.session_state["filter_segments"] = []


try:
    pointer = get_warehouse_pointer()
    full_df, bounds = get_cached_sales_and_bounds(pointer["cache_key"])
    min_date, max_date = bounds[0].date(), bounds[1].date()

    city_opts = sorted(full_df["store_city"].dropna().unique().tolist())
    cat_opts = sorted(full_df["category"].dropna().unique().tolist())
    seg_opts = sorted(full_df["segment"].dropna().unique().tolist())

    _init_state(min_date, max_date, city_opts, cat_opts, seg_opts)

    with st.sidebar:
        st.header("Global Filters")


        # ssss   
        years = list(range(min_date.year, max_date.year + 1))
        st.selectbox("Year", ["All"] + years, key="quick_year",
                     on_change=_apply_year_month, args=(min_date, max_date))
        st.selectbox("Month", ["All"] + list(range(1, 13)), key="quick_month",
                     format_func=lambda m: m if m == "All" else calendar.month_name[m],
                     on_change=_apply_year_month, args=(min_date, max_date))

        date_val = st.date_input(
            "Order Date Range",
            min_value=min_date,
            max_value=max_date,
            key="filter_date_range",
        )
        if isinstance(date_val, tuple) and len(date_val) == 2:
            d_start, d_end = date_val
        elif isinstance(date_val, tuple) and len(date_val) == 1:
            d_start = d_end = date_val[0]
        else:
            d_start = d_end = date_val

        if d_start > d_end:
            d_start, d_end = d_end, d_start

        st.multiselect(
            "Store City (Branch)",
            options=city_opts,
            key="filter_store_cities",
        )
        st.multiselect(
            "Product Category",
            options=cat_opts,
            key="filter_categories",
        )
        st.multiselect(
            "Customer Segment",
            options=seg_opts,
            key="filter_segments",
        )

        col_r, col_c = st.columns(2)
        col_r.button(
            "Reset Filters",
            use_container_width=True,
            on_click=_reset_all,
            args=(min_date, max_date, city_opts, cat_opts, seg_opts),
        )
        col_c.button(
            "Clear All",
            use_container_width=True,
            on_click=_clear_selections,
        )

        st.divider()
        render_metric_definitions()

    sel_cities = list(st.session_state["filter_store_cities"])
    sel_cats = list(st.session_state["filter_categories"])
    sel_segs = list(st.session_state["filter_segments"])

    filtered_df, has_selection, missing_filters = apply_strict_selections(
        full_df=full_df,
        d_start=d_start,
        d_end=d_end,
        selected_cities=sel_cities,
        selected_categories=sel_cats,
        selected_segments=sel_segs,
    )

    active_filters = Filters(
        start=d_start,
        end=d_end,
        store_cities=tuple(sel_cities) if sel_cities else (),
        categories=tuple(sel_cats) if sel_cats else (),
        segments=tuple(sel_segs) if sel_segs else (),
    )

    st.session_state["pointer"] = pointer
    st.session_state["bounds"] = bounds
    st.session_state["full_df"] = full_df
    st.session_state["filtered_df"] = filtered_df
    st.session_state["has_selection"] = has_selection
    st.session_state["missing_filters"] = missing_filters
    st.session_state["filters"] = active_filters
    st.session_state["d_start"] = d_start
    st.session_state["d_end"] = d_end
    st.session_state["sel_cities"] = sel_cities
    st.session_state["sel_cats"] = sel_cats
    st.session_state["sel_segs"] = sel_segs

except (FileNotFoundError, RetailBIError, OSError, ValueError) as exc:
    st.error(f"Unable to load dashboard data: {exc}")
    st.stop()

nav.run()