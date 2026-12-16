from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components import (
    CATEGORY_COLORS,
    format_mad,
    format_pct,
    render_empty_state,
    render_page_header,
    render_section_heading,
    money_columns,
)

from retail_bi.kpis import group_metrics, low_margin_products, rank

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
    "Product Performance",
    "Revenue and gross profit by category, top 10 products, quantity vs. margin analysis, and drill-down.",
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

cat_df = group_metrics(df, ["category"]).sort_values("net_revenue", ascending=False)

c1, c2 = st.columns(2)
with c1:
    render_section_heading("Net Revenue by Category", "revenue")
    fig_rev = px.bar(
        cat_df,
        x="category",
        y="net_revenue",
        color="category",
        color_discrete_map=CATEGORY_COLORS,
        labels={"category": "Category", "net_revenue": "Net Revenue (MAD)"},
    )
    fig_rev.update_layout(showlegend=False)
    st.plotly_chart(fig_rev, use_container_width=True)

with c2:
    render_section_heading("Gross Profit by Category", "profit")
    fig_gp = px.bar(
        cat_df,
        x="category",
        y="gross_profit",
        color="category",
        color_discrete_map=CATEGORY_COLORS,
        labels={"category": "Category", "gross_profit": "Gross Profit (MAD)"},
    )
    fig_gp.update_layout(showlegend=False)
    st.plotly_chart(fig_gp, use_container_width=True)

render_section_heading("Top 10 Products by Net Revenue", "trophy")
top10 = rank(df, ["product_id", "product_name", "category"], metric="net_revenue", n=10)
fig_top10 = go.Figure(
    go.Bar(
        x=top10["net_revenue"][::-1],
        y=top10["product_name"][::-1],
        orientation="h",
        marker_color=[CATEGORY_COLORS.get(c, "#1E3A8A") for c in top10["category"][::-1]],
        text=[format_mad(v, 0) for v in top10["net_revenue"][::-1]],
        textposition="auto",
    )
)
fig_top10.update_layout(xaxis_title="Net Revenue (MAD)", yaxis_title="Product")
st.plotly_chart(fig_top10, use_container_width=True)

render_section_heading("Quantity Sold vs. Gross Margin (%)", "margin")
prod_metrics = group_metrics(df, ["product_id", "product_name", "category"])
scatter_df = prod_metrics.dropna(subset=["gross_margin_pct"])

fig_scatter = px.scatter(
    scatter_df,
    x="units_sold",
    y="gross_margin_pct",
    color="category",
    size="net_revenue",
    hover_name="product_name",
    color_discrete_map=CATEGORY_COLORS,
    labels={
        "units_sold": "Units Sold",
        "gross_margin_pct": "Gross Margin (%)",
        "net_revenue": "Net Revenue (MAD)",
    },
)
fig_scatter.add_hline(y=0, line_dash="dash", line_color="red", annotation_text="0% Margin")
st.plotly_chart(fig_scatter, use_container_width=True)

render_section_heading("High-Volume, Low-Margin Products", "low_margin")
low_df = low_margin_products(df).copy()
if low_df.empty:
    st.info("No products match the high-volume / low-margin criteria under current filters.")
else:
    low_df["margin_fmt"] = low_df["gross_margin_pct"].apply(format_pct)
    st.dataframe(
        money_columns(low_df, ["net_revenue", "gross_profit"])[["product_id", "product_name", "category", "units_sold", "net_revenue", "gross_profit", "margin_fmt"]].rename(
            columns={
                "product_id": "Product ID",
                "product_name": "Product",
                "category": "Category",
                "units_sold": "Units Sold",
                "net_revenue": "Net Revenue (MAD)",
                "gross_profit": "Gross Profit (MAD)",
                "margin_fmt": "Gross Margin",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

render_section_heading("Category-to-Product Drill-Down", "drilldown")
drill_options = ["All Selected Categories"] + sorted(df["category"].dropna().unique().tolist())
chosen_cat = st.selectbox("Select category to drill down", drill_options)
drill_df = prod_metrics if chosen_cat == "All Selected Categories" else prod_metrics[prod_metrics["category"] == chosen_cat]
drill_df = drill_df.sort_values("net_revenue", ascending=False).copy()
drill_df["margin_fmt"] = drill_df["gross_margin_pct"].apply(format_pct)

st.dataframe(
    drill_df[["product_id", "product_name", "category", "order_count", "units_sold", "net_revenue", "cost", "gross_profit", "margin_fmt"]].rename(
        columns={
            "product_id": "Product ID",
            "product_name": "Product",
            "category": "Category",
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