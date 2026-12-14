from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
import pandas as pd

from components import (
    BRAND_COLORS,
    Filters,
    apply_filters,
    build_previous_period_filters,
    compute_kpis,
    format_int,
    format_mad,
    format_pct,
    money_columns,
    render_empty_state,
    render_page_header,
)
from retail_bi.kpis import kpis_by_period, monthly_series

pointer = st.session_state["pointer"]
bounds = st.session_state["bounds"]
full_df = st.session_state["full_df"]
df = st.session_state["filtered_df"]
f = st.session_state["filters"]
has_selection = st.session_state["has_selection"]
missing_filters = st.session_state["missing_filters"]
d_start = st.session_state["d_start"]
d_end = st.session_state["d_end"]
sel_cities = st.session_state["sel_cities"]
sel_cats = st.session_state["sel_cats"]
sel_segs = st.session_state["sel_segs"]

render_page_header(
    "Executive Overview",
    "Net revenue, gross profit, margins, order volume, and period trends across Atlas Retail.",
    d_start,
    d_end,
    pointer,
    sel_cities,
    sel_cats,
    sel_segs,
)

if not has_selection or df.empty:
    render_empty_state(has_selection, missing_filters)
    st.stop()

kpis = compute_kpis(df)
prev_f, prev_label = build_previous_period_filters(f, bounds)
prev_kpis = compute_kpis(apply_filters(full_df, prev_f)) if prev_f else None
if prev_f:
    st.caption(f"Deltas compare with the prior period: {prev_label}")
else:
    st.caption("No comparison: the prior period is outside the data period.")


def _delta_mad(cur: float, prev: float | None) -> str | None:
    if prev is None:
        return None
    diff = cur - prev
    return f"{'+' if diff >= 0 else ''}{diff:,.2f} MAD vs prior"


def _delta_pct(cur: float | None, prev: float | None) -> str | None:
    if cur is None or prev is None:
        return None
    diff = cur - prev
    return f"{'+' if diff >= 0 else ''}{diff:,.2f} pts vs prior"


def _delta_int(cur: int, prev: int | None) -> str | None:
    if prev is None:
        return None
    diff = cur - prev
    return f"{'+' if diff >= 0 else ''}{diff:,} vs prior"


c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric(
    "Net Revenue",
    format_mad(kpis["net_revenue"]),
    delta=_delta_mad(kpis["net_revenue"], prev_kpis["net_revenue"] if prev_kpis else None),
)
c2.metric(
    "Gross Profit",
    format_mad(kpis["gross_profit"]),
    delta=_delta_mad(kpis["gross_profit"], prev_kpis["gross_profit"] if prev_kpis else None),
)
c3.metric(
    "Gross Margin",
    format_pct(kpis["gross_margin_pct"]),
    delta=_delta_pct(kpis["gross_margin_pct"], prev_kpis["gross_margin_pct"] if prev_kpis else None),
)
c4.metric(
    "Orders",
    format_int(kpis["order_count"]),
    delta=_delta_int(kpis["order_count"], prev_kpis["order_count"] if prev_kpis else None),
)
c5.metric(
    "Avg. Order Value",
    format_mad(kpis["average_order_value"]),
    delta=_delta_mad(
        kpis["average_order_value"] or 0.0,
        prev_kpis["average_order_value"] if (prev_kpis and prev_kpis["average_order_value"] is not None) else None,
    ),
)
c6.metric(
    "Units Sold",
    format_int(kpis["units_sold"]),
    delta=_delta_int(kpis["units_sold"], prev_kpis["units_sold"] if prev_kpis else None),
)

r1, r2, r3 = st.columns(3)
r1.metric("COGS", format_mad(kpis["cogs"]))
r2.metric("Active Customers", format_int(kpis["active_customers"]))
r3.metric("Repeat Purchase Rate", format_pct(kpis["repeat_purchase_rate_pct"]), help=f"Prior window: {prev_label}")
# sssss
if len(sel_cats) < full_df["category"].nunique():
    st.caption("Category filter active: an order is counted if it has at least one "
               "line in the selection, and only those lines are valued. Average "
               "order value is the filtered revenue per order, not the full basket.")

st.subheader("Monthly Net Revenue & Gross Profit Trend")
series_filters = Filters(
    start=d_start,
    end=d_end,
    store_cities=tuple(sel_cities),
    categories=tuple(sel_cats),
    segments=tuple(sel_segs),
)
series = monthly_series(full_df, series_filters, bounds)

if not series.empty:
    if series["is_partial"].any():
        st.caption("Months marked '(partial)' cover only part of the calendar month in the selected date range.")

    labels = [
        f"{row['month']} (partial)" if row["is_partial"] else row["month"]
        for _, row in series.iterrows()
    ]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=labels,
            y=series["net_revenue"],
            name="Net Revenue (MAD)",
            marker_color=BRAND_COLORS["primary"],
        )
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=series["gross_profit"],
            name="Gross Profit (MAD)",
            mode="lines+markers",
            line=dict(color=BRAND_COLORS["negative"], width=2.5),
        )
    )
    fig.update_layout(
        xaxis_title="Month",
        yaxis_title="Amount (MAD)",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)
    # sss
    st.subheader("Monthly Revenue Growth (%)")
    growth = series["revenue_growth_pct"]
    fig_g = go.Figure(go.Bar(
        x=labels, y=growth,
        marker_color=[BRAND_COLORS["positive"] if (pd.notna(v) and v >= 0)
                      else BRAND_COLORS["negative"] for v in growth],
    ))
    fig_g.update_layout(xaxis_title="Month", yaxis_title="vs previous month (%)")
    st.plotly_chart(fig_g, use_container_width=True)
    st.caption("Growth is N/A when the previous month is missing or zero. "
               "A month with 0 MAD inside the data period is a verified zero.")

st.subheader("Period Roll-Up")
freq_choice = st.radio(
    "Roll-up interval",
    options=[("M", "Month"), ("Q", "Quarter"), ("Y", "Year")],
    format_func=lambda item: item[1],
    horizontal=True,
)
rollup = kpis_by_period(df, freq=freq_choice[0])
if not rollup.empty:
    rollup["gross_margin_fmt"] = rollup["gross_margin_pct"].apply(format_pct)
    rollup["aov_fmt"] = rollup["average_order_value"].apply(format_mad)
    rollup_view = money_columns(rollup, ["net_revenue", "cogs", "gross_profit"])
    st.dataframe(
        rollup_view[["period", "net_revenue", "cogs", "gross_profit", "gross_margin_fmt", "order_count", "aov_fmt", "units_sold", "active_customers"]].rename(
            columns={
                "period": "Period",
                "net_revenue": "Net Revenue (MAD)",
                "cogs": "COGS (MAD)",
                "gross_profit": "Gross Profit (MAD)",
                "gross_margin_fmt": "Gross Margin",
                "order_count": "Orders",
                "aov_fmt": "AOV",
                "units_sold": "Units Sold",
                "active_customers": "Active Customers",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )