from __future__ import annotations

import plotly.express as px
import streamlit as st

from components import (
    BRAND_COLORS,
    format_pct,
    render_empty_state,
    render_page_header,
    render_section_heading,
    money_columns,
)

from retail_bi.kpis import group_metrics, pivot_city_category

pointer = st.session_state["pointer"]
df = st.session_state["filtered_df"]
has_selection = st.session_state["has_selection"]
missing_filters = st.session_state["missing_filters"]
d_start = st.session_state["d_start"]
d_end = st.session_state["d_end"]
sel_cities = st.session_state["sel_cities"]
sel_cats = st.session_state["sel_cats"]
sel_segs = st.session_state["sel_segs"]

render_page_header(
    "Store Performance",
    "Branch revenue and gross margin by Store City (branch location), regional/store drill-down, and City × Category matrix.",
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

city_df = group_metrics(df, ["region", "store_city"]).sort_values("net_revenue", ascending=False)

c1, c2 = st.columns(2)
with c1:
    render_section_heading("Net Revenue by Store City", "city")
    fig_city = px.bar(
        city_df,
        x="store_city",
        y="net_revenue",
        color="region",
        labels={"store_city": "Store City", "net_revenue": "Net Revenue (MAD)", "region": "Region"},
    )
    st.plotly_chart(fig_city, use_container_width=True)

with c2:
    render_section_heading("Gross Margin (%) by Store City", "margin")
    fig_margin = px.bar(
        city_df.dropna(subset=["gross_margin_pct"]),
        x="store_city",
        y="gross_margin_pct",
        color_discrete_sequence=[BRAND_COLORS["secondary"]],
        labels={"store_city": "Store City", "gross_margin_pct": "Gross Margin (%)"},
    )
    st.plotly_chart(fig_margin, use_container_width=True)

render_section_heading("Store City × Category Revenue Pivot Matrix & Heatmap (MAD)", "heatmap")
pivot_df = pivot_city_category(df)
if not pivot_df.empty:
    st.dataframe(pivot_df.style.format("{:,.2f}"), use_container_width=True)

    heat_df = pivot_df.drop(index="Total", columns="Total", errors="ignore")
    if not heat_df.empty:
        fig_heat = px.imshow(
            heat_df,
            text_auto=",.0f",
            aspect="auto",
            color_continuous_scale="Blues",
            labels={"x": "Category", "y": "Store City", "color": "Net Revenue (MAD)"},
        )
        st.plotly_chart(fig_heat, use_container_width=True)

render_section_heading("Region-to-Store Comparison", "region")
region_opts = ["All Selected Regions"] + sorted(df["region"].dropna().unique().tolist())
chosen_region = st.selectbox("Select region", region_opts)
store_src = df if chosen_region == "All Selected Regions" else df[df["region"] == chosen_region]

store_df = group_metrics(store_src, ["store_id", "store_name", "store_city", "region"]).sort_values(
    "net_revenue", ascending=False
)
store_df["margin_fmt"] = store_df["gross_margin_pct"].apply(format_pct)

st.dataframe(
        money_columns(store_df, ["net_revenue", "cost", "gross_profit"])[["store_id", "store_name", "store_city", "region", "order_count", "units_sold", "net_revenue", "cost", "gross_profit", "margin_fmt"]].rename(
        columns={
            "store_id": "Store ID",
            "store_name": "Store",
            "store_city": "Store City",
            "region": "Region",
            "order_count": "Orders",
            "units_sold": "Units Sold",
            "net_revenue": "Net Revenue (MAD)",
            "cost": "COGS (MAD)",
            "gross_profit": "Gross Profit (MAD)",
            "margin_fmt": "Gross Margin",
        }
    ),
    use_container_width=True,
    hide_index=True,
)