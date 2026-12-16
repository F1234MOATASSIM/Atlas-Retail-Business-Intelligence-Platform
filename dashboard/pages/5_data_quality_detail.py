from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from components import (
    BRAND_COLORS,
    format_int,
    format_pct,
    get_cached_quality_tables,
    get_quality_metadata,
    render_empty_state,
    render_page_header,
    render_section_heading,
)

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
    "Data Quality & Detail",
    "Last ETL timestamp, accepted/rejected reconciliation, quarantined rows, searchable transactions, and CSV export.",
    d_start,
    d_end,
    pointer,
    sel_cities,
    sel_cats,
    sel_segs,
)

if not has_selection:
    render_empty_state(has_selection, missing_filters)
    st.stop()

snapshot = pointer.get("snapshot", "")
qmeta = get_quality_metadata(snapshot)
quality = qmeta["quality"]
counts = quality.get("counts", qmeta["summary"].get("counts", {}))
rejection_counts = quality.get("rejection_counts", qmeta["summary"].get("rejection_counts", {}))
rejected_df, _ = get_cached_quality_tables(snapshot)

render_section_heading("ETL Run & Reconciliation Summary", "reconciliation")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Raw Lines", format_int(counts.get("raw")))
c2.metric("Duplicates Removed", format_int(counts.get("duplicates_removed")))
c3.metric("Cancelled Lines", format_int(counts.get("cancelled")))
c4.metric("Rejected Lines", format_int(counts.get("rejected")))
c5.metric("Accepted Lines", format_int(counts.get("accepted")))

rej_n = counts.get("rejected", 0) or 0
acc_n = counts.get("accepted", 0) or 0
total_checked = rej_n + acc_n
rej_rate = (100.0 * rej_n / total_checked) if total_checked > 0 else None
max_rate_pct = float(quality.get("policy", {}).get("max_rejection_rate", 0.05)) * 100.0

m1, m2, m3 = st.columns(3)
m1.metric("Run ID", str(pointer.get("run_id", quality.get("run_id", "N/A"))))
m2.metric("Rejection Rate", format_pct(rej_rate), delta=f"Limit: {max_rate_pct:.1f}%")
m3.metric("Publishable", "Yes" if quality.get("publishable") else "No")

if rejection_counts:
    render_section_heading("Rejected Lines by Reason", "rejected")
    rej_summary = (
        pd.DataFrame([{"reject_reason": k, "count": v} for k, v in rejection_counts.items()])
        .sort_values("count", ascending=False)
    )
    fig_rej = px.bar(
        rej_summary,
        x="reject_reason",
        y="count",
        color_discrete_sequence=[BRAND_COLORS["warning"]],
        labels={"reject_reason": "Rejection Reason", "count": "Rejected Lines"},
    )
    st.plotly_chart(fig_rej, use_container_width=True)

render_section_heading("Quarantined / Rejected Records", "rejected")
with st.expander(f"View quarantined records ({len(rejected_df):,} rows)"):
    if rejected_df.empty:
        st.info("No rejected records in this snapshot.")
    else:
        reasons = ["All Reasons"] + sorted(rejected_df["reject_reason"].dropna().unique().tolist())
        sel_reason = st.selectbox("Filter rejected rows by reason", reasons)
        view_rej = rejected_df if sel_reason == "All Reasons" else rejected_df[rejected_df["reject_reason"] == sel_reason]
        # Exclude raw personal identifiers (customer_id / customer_name) from public view
        redacted_cols = [c for c in view_rej.columns if c.lower() not in {"customer_id", "customer_name"}]
        st.dataframe(view_rej[redacted_cols].head(500), use_container_width=True, hide_index=True)

render_section_heading("Searchable Filtered Transactions & CSV Export", "transactions")
if df.empty:
    render_empty_state(True, [])
    st.stop()

col_s, col_p = st.columns([3, 1.5])
search_text = col_s.text_input(
    "Search filtered rows (Order ID, Line ID, Product, Store City, Customer City, Segment)",
    placeholder="e.g., Agadir, 1024",
)
mask_pii = col_p.checkbox("Mask customer personal details", value=True)

view_df = df.copy()
if mask_pii:
    # for pii_col in ("customer_name", "customer_id"):
    for pii_col in ("customer_name",):
        if pii_col in view_df.columns:
            view_df = view_df.drop(columns=[pii_col])

if search_text.strip():
    q = search_text.strip().lower()
    search_cols = [
        c for c in ["line_id", "order_id", "product_name", "category", "store_name", "store_city", "customer_city", "segment"]
        if c in view_df.columns
    ]
    match = pd.Series(False, index=view_df.index)
    for col in search_cols:
        match |= view_df[col].astype(str).str.lower().str.contains(q, na=False)
    view_df = view_df[match]

st.caption(f"Showing up to 500 of {len(view_df):,} matching filtered rows.")
st.dataframe(view_df.head(500), use_container_width=True, hide_index=True)

st.download_button(
    label=f"Download Filtered CSV ({len(view_df):,} rows)",
    data=view_df.to_csv(index=False).encode("utf-8"),
    file_name=f"atlas_retail_filtered_{snapshot}.csv",
    mime="text/csv",
)