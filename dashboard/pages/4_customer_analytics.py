from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from components import (
    BRAND_COLORS,
    SEGMENT_COLORS,
    compute_kpis,
    format_int,
    format_mad,
    format_pct,
    render_empty_state,
    render_page_header,
    render_section_heading,
    money_columns,
)

from retail_bi.kpis import rank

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
    "Customer Analytics",
    "Active customers, repeat purchase rate, segment breakdown, residence city vs. store city, and top customers.",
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
rev_per_cust = (kpis["net_revenue"] / kpis["active_customers"]) if kpis["active_customers"] else None

c1, c2, c3 = st.columns(3)
c1.metric("Active Customers", format_int(kpis["active_customers"]))
c2.metric("Repeat Purchase Rate", format_pct(kpis["repeat_purchase_rate_pct"]))
c3.metric("Revenue per Active Customer", format_mad(rev_per_cust))

seg_rows = []
for seg, grp in df.groupby("segment", dropna=False):
    sk = compute_kpis(grp)
    seg_rows.append(
        {
            "segment": seg,
            "active_customers": sk["active_customers"],
            "order_count": sk["order_count"],
            "repeat_purchase_rate_pct": sk["repeat_purchase_rate_pct"],
            "average_order_value": sk["average_order_value"],
            "net_revenue": sk["net_revenue"],
            "gross_profit": sk["gross_profit"],
        }
    )
seg_df = pd.DataFrame(seg_rows).sort_values("net_revenue", ascending=False)

col_l, col_r = st.columns(2)
with col_l:
    render_section_heading("Net Revenue by Customer Segment", "customers")
    fig_seg = px.bar(
        seg_df,
        x="segment",
        y="net_revenue",
        color="segment",
        color_discrete_map=SEGMENT_COLORS,
        labels={"segment": "Segment", "net_revenue": "Net Revenue (MAD)"},
    )
    fig_seg.update_layout(showlegend=False)
    st.plotly_chart(fig_seg, use_container_width=True)

with col_r:
    render_section_heading("Net Revenue by Customer Residence City", "customer_city")
    res_df = (
        df.groupby("customer_city", as_index=False)
        .agg(
            net_revenue=("net_revenue", "sum"),
            active_customers=("customer_id", "nunique"),
            order_count=("order_id", "nunique"),
        )
        .sort_values("net_revenue", ascending=False)
    )
    fig_res = px.bar(
        res_df,
        x="customer_city",
        y="net_revenue",
        color_discrete_sequence=[BRAND_COLORS["primary"]],
        labels={"customer_city": "Customer Residence City", "net_revenue": "Net Revenue (MAD)"},
    )
    st.plotly_chart(fig_res, use_container_width=True)

render_section_heading("Segment Summary", "segments")
seg_disp = seg_df.copy()
seg_disp["repeat_fmt"] = seg_disp["repeat_purchase_rate_pct"].apply(format_pct)
seg_disp["aov_fmt"] = seg_disp["average_order_value"].apply(format_mad)
st.dataframe(
        money_columns(seg_disp, ["net_revenue", "gross_profit"])[["segment", "active_customers", "order_count", "repeat_fmt", "aov_fmt", "net_revenue", "gross_profit"]].rename(
        columns={
            "segment": "Segment",
            "active_customers": "Active Customers",
            "order_count": "Orders",
            "repeat_fmt": "Repeat Purchase Rate",
            "aov_fmt": "AOV",
            "net_revenue": "Net Revenue (MAD)",
            "gross_profit": "Gross Profit (MAD)",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

render_section_heading("Top 15 Customers by Net Revenue", "top_customers")
top_cust = rank(df, ["customer_id", "customer_name", "segment", "customer_city"], metric="net_revenue", n=15)
st.dataframe(
        money_columns(top_cust, ["net_revenue", "gross_profit"])[["customer_id", "customer_name", "segment", "customer_city", "order_count", "units_sold", "net_revenue", "gross_profit"]].rename(
        columns={
            "customer_id": "Customer ID",
            "customer_name": "Customer Name",
            "segment": "Segment",
            "customer_city": "Residence City",
            "order_count": "Orders",
            "units_sold": "Units Sold",
            "net_revenue": "Net Revenue (MAD)",
            "gross_profit": "Gross Profit (MAD)",
        }
    ),
    use_container_width=True,
    hide_index=True,
)