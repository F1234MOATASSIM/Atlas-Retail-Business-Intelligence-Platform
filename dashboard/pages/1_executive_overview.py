from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components import (
    BRAND_COLORS,
    CATEGORY_COLORS,
    Filters,
    apply_filters,
    build_previous_period_filters,
    compute_kpis,
    format_int,
    format_mad,
    format_pct,
    money_columns,
    render_empty_state,
    render_kpi_card,
    render_page_header,
    render_section_heading,
    section_heading_html,
)

from retail_bi.kpis import group_metrics, kpis_by_period, monthly_series, rank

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
    "A clear view of revenue, profitability, customers and retail performance across Atlas Retail.",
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


# Primary KPIs: same calculations and values as the original dashboard.
render_section_heading("Business Performance", "business", eyebrow=True)
kpi_cols = st.columns(5, gap="small")
kpi_specs = [
    ("Net Revenue", format_mad(kpis["net_revenue"]), _delta_mad(kpis["net_revenue"], prev_kpis["net_revenue"] if prev_kpis else None), "navy", "net_revenue"),
    ("Gross Profit", format_mad(kpis["gross_profit"]), _delta_mad(kpis["gross_profit"], prev_kpis["gross_profit"] if prev_kpis else None), "negative" if kpis["gross_profit"] < 0 else "positive", "gross_profit"),
    ("Gross Margin", format_pct(kpis["gross_margin_pct"]), _delta_pct(kpis["gross_margin_pct"], prev_kpis["gross_margin_pct"] if prev_kpis else None), "negative" if (kpis["gross_margin_pct"] is not None and kpis["gross_margin_pct"] < 0) else "navy", "gross_margin"),
    ("Orders", format_int(kpis["order_count"]), _delta_int(kpis["order_count"], prev_kpis["order_count"] if prev_kpis else None), "navy", "orders"),
    ("Repeat Purchase Rate", format_pct(kpis["repeat_purchase_rate_pct"]), None, "navy", "repeat_rate"),
]
for col, (label, value, delta, tone, icon) in zip(kpi_cols, kpi_specs):
    with col:
        render_kpi_card(label, value, delta, tone, icon)

# Secondary KPIs: retained from the original dashboard.
secondary_cols = st.columns(4, gap="small")
secondary_specs = [
    ("Avg. Order Value", format_mad(kpis["average_order_value"]), None, "navy", "aov"),
    ("Units Sold", format_int(kpis["units_sold"]), _delta_int(kpis["units_sold"], prev_kpis["units_sold"] if prev_kpis else None), "navy", "units_sold"),
    ("COGS", format_mad(kpis["cogs"]), None, "navy", "cogs"),
    ("Active Customers", format_int(kpis["active_customers"]), None, "navy", "active_customers"),
]
for col, (label, value, delta, tone, icon) in zip(secondary_cols, secondary_specs):
    with col:
        render_kpi_card(label, value, delta, tone, icon)

if len(sel_cats) < full_df["category"].nunique():
    st.caption(
        "Category filter active: an order is counted if it has at least one line in the selection, "
        "and only those lines are valued. Average order value is the filtered revenue per order, "
        "not the full basket."
    )

series_filters = Filters(
    start=d_start,
    end=d_end,
    store_cities=tuple(sel_cities),
    categories=tuple(sel_cats),
    segments=tuple(sel_segs),
)
series = monthly_series(full_df, series_filters, bounds)

# Primary analytical row: monthly trend + category mix.
left_chart, right_chart = st.columns([1.85, 1], gap="medium")
with left_chart:
    with st.container(border=True):
        render_section_heading("Monthly Net Revenue & Gross Profit Trend", "trend")
        if not series.empty:
            if series["is_partial"].any():
                st.caption("Months marked '(partial)' cover only part of the calendar month in the selected date range.")

            labels = [
                f"{row['month']} (partial)" if row["is_partial"] else row["month"]
                for _, row in series.iterrows()
            ]
            trend = go.Figure()
            trend.add_trace(
                go.Scatter(
                    x=labels,
                    y=series["net_revenue"],
                    name="Net Revenue",
                    mode="lines+markers",
                    line=dict(color=BRAND_COLORS["primary"], width=3),
                    marker=dict(size=7),
                    fill="tozeroy",
                    fillcolor="rgba(21,54,91,0.08)",
                )
            )
            trend.add_trace(
                go.Scatter(
                    x=labels,
                    y=series["gross_profit"],
                    name="Gross Profit",
                    mode="lines+markers",
                    line=dict(color=BRAND_COLORS["secondary"], width=3),
                    marker=dict(size=7),
                )
            )
            trend.update_layout(
                height=340,
                margin=dict(l=12, r=12, t=28, b=10),
                xaxis_title=None,
                yaxis_title="Amount (MAD)",
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            trend.update_xaxes(showgrid=False)
            trend.update_yaxes(gridcolor="#E8EEF5", zerolinecolor="#D7E1EC")
            st.plotly_chart(trend, use_container_width=True)
        else:
            st.info("No monthly data is available for the current selection.")

with right_chart:
    with st.container(border=True):
        render_section_heading("Sales by Category", "category")
        category_df = (
            df.groupby("category", as_index=False)
            .agg(net_revenue=("net_revenue", "sum"))
            .sort_values("net_revenue", ascending=False)
        )
        if not category_df.empty:
            category_fig = px.pie(
                category_df,
                names="category",
                values="net_revenue",
                hole=0.62,
                color="category",
                color_discrete_map=CATEGORY_COLORS,
            )
            category_fig.update_traces(
                textposition="inside",
                textinfo="percent",
                hovertemplate="%{label}<br>Net Revenue: %{value:,.2f} MAD<extra></extra>",
            )
            category_fig.update_layout(
                height=340,
                margin=dict(l=5, r=5, t=20, b=5),
                legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=1.02),
                showlegend=True,
            )
            st.plotly_chart(category_fig, use_container_width=True)
        else:
            st.info("No category data is available for the current selection.")

# Supporting row: ranked products, store comparison, dynamic insights.
product_col, store_col, insight_col = st.columns([1.05, 1.35, 1], gap="medium")
with product_col:
    with st.container(border=True):
        render_section_heading("Top Products", "trophy")
        top_products = rank(df, ["product_id", "product_name", "category"], metric="net_revenue", n=5)
        if top_products.empty:
            st.info("No products match the current selection.")
        else:
            top_display = top_products[["product_name", "category", "net_revenue"]].copy()
            top_display.insert(0, "Rank", range(1, len(top_display) + 1))
            top_display = money_columns(top_display, ["net_revenue"])
            top_display = top_display.rename(
                columns={
                    "product_name": "Product",
                    "category": "Category",
                    "net_revenue": "Net Revenue",
                }
            )
            st.dataframe(top_display, use_container_width=True, hide_index=True, height=235)

with store_col:
    with st.container(border=True):
        render_section_heading("Store Performance", "store")
        store_city_df = group_metrics(df, ["store_city"]).sort_values("net_revenue", ascending=True)
        if not store_city_df.empty:
            store_fig = go.Figure(
                go.Bar(
                    x=store_city_df["net_revenue"],
                    y=store_city_df["store_city"],
                    orientation="h",
                    marker_color=BRAND_COLORS["secondary"],
                    text=[format_mad(v, 0) for v in store_city_df["net_revenue"]],
                    textposition="outside",
                    cliponaxis=False,
                )
            )
            store_fig.update_layout(
                height=260,
                margin=dict(l=8, r=65, t=10, b=8),
                xaxis_title="Net Revenue (MAD)",
                yaxis_title=None,
                showlegend=False,
            )
            store_fig.update_xaxes(showgrid=True, gridcolor="#E8EEF5")
            store_fig.update_yaxes(showgrid=False)
            st.plotly_chart(store_fig, use_container_width=True)
        else:
            st.info("No store data is available for the current selection.")

with insight_col:
    category_leader = category_df.iloc[0] if not category_df.empty else None
    store_leader = store_city_df.iloc[-1] if not store_city_df.empty else None
    total_revenue = float(kpis["net_revenue"])
    if category_leader is not None and total_revenue != 0:
        category_share = 100 * float(category_leader["net_revenue"]) / total_revenue
        category_text = (
            f"<strong>{html.escape(str(category_leader['category']))}</strong> leads category revenue "
            f"with {category_share:,.1f}% of the selected total."
        )
    else:
        category_text = "Category revenue is not available for this selection."

    if store_leader is not None and total_revenue != 0:
        store_share = 100 * float(store_leader["net_revenue"]) / total_revenue
        store_text = (
            f"<strong>{html.escape(str(store_leader['store_city']))}</strong> is the leading store city "
            f"with {store_share:,.1f}% of the selected net revenue."
        )
    else:
        store_text = "Store-city revenue is not available for this selection."

    margin_value = kpis["gross_margin_pct"]
    if margin_value is None:
        margin_text = "Gross margin is not available for this selection."
    elif margin_value < 0:
        margin_text = f"Gross margin is <strong>{margin_value:,.2f}%</strong>; costs exceed net revenue in this selection."
    else:
        margin_text = f"Gross margin is <strong>{margin_value:,.2f}%</strong> for the selected period."

    st.markdown(
        "<div class='atlas-insight-panel'>"
        f"{section_heading_html('Key Insights', 'insights')}"
        f"<div class='atlas-insight-item'>◆ &nbsp; {category_text}</div>"
        f"<div class='atlas-insight-item'>◆ &nbsp; {store_text}</div>"
        f"<div class='atlas-insight-item'>◆ &nbsp; {margin_text}</div>"
        "</div>",
        unsafe_allow_html=True,
    )

# Retain the original growth analysis and period roll-up below the new executive layout.
render_section_heading("Monthly Revenue Growth (%)", "growth")
if not series.empty:
    growth = series["revenue_growth_pct"]
    growth_fig = go.Figure(
        go.Bar(
            x=[
                f"{row['month']} (partial)" if row["is_partial"] else row["month"]
                for _, row in series.iterrows()
            ],
            y=growth,
            marker_color=[
                BRAND_COLORS["positive"] if (pd.notna(value) and value >= 0)
                else BRAND_COLORS["negative"]
                for value in growth
            ],
        )
    )
    growth_fig.update_layout(
        height=300,
        xaxis_title="Month",
        yaxis_title="vs previous month (%)",
        margin=dict(l=12, r=12, t=20, b=10),
    )
    st.plotly_chart(growth_fig, use_container_width=True)
    st.caption("Growth is N/A when the previous month is missing or zero. A month with 0 MAD inside the data period is a verified zero.")

render_section_heading("Period Roll-Up", "rollup")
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
