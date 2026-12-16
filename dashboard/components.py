from __future__ import annotations

import html
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import plotly.io as pio
import streamlit as st
import base64
 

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
    "primary": "#15365B",
    "secondary": "#0C9BA8",
    "positive": "#16836F",
    "negative": "#C84C57",
    "warning": "#D18A2F",
    "neutral": "#667A91",
}

CATEGORY_COLORS = {
    "Electronics": "#173F70",
    "Furniture": "#0C9BA8",
    "Clothing": "#7B70C9",
    "Accessories": "#E39A3B",
}

SEGMENT_COLORS = {
    "Premium": "#173F70",
    "Fidele": "#0C9BA8",
    "Standard": "#7A8DA5",
}


def inject_dashboard_styles() -> None:
    """Apply the shared Atlas Retail corporate presentation without changing data logic."""
    pio.templates.default = "plotly_white"
   
    image_path = Path(__file__).parent / "assets" / "shopping_cart.jpeg"

    with open(image_path, "rb") as image_file:
        image_base64 = base64.b64encode(image_file.read()).decode("utf-8")

    st.markdown(
        """
        <style>
        :root {
            --atlas-navy: #142F50;
            --atlas-navy-2: #1C446A;
            --atlas-teal: #0C9BA8;
            --atlas-teal-light: #E7F6F7;
            --atlas-bg: #F2F6FB;
            --atlas-card: #FFFFFF;
            --atlas-ink: #183451;
            --atlas-muted: #71839A;
            --atlas-border: #E1E9F2;
            --atlas-red: #C84C57;
            --atlas-green: #16836F;
        }

        html, body, [data-testid="stAppViewContainer"] {
            background: var(--atlas-bg);
            color: var(--atlas-ink);
            font-family: Inter, "Segoe UI", Arial, sans-serif;
        }
        [data-testid="stHeader"] { background: rgba(242,246,251,.92); }
        [data-testid="stMainBlockContainer"] {
            width: 100% !important;
            max-width: none !important;
            min-height: 100vh !important;
            padding-top: 1.55rem;
            padding-bottom: 3rem;
            box-sizing: border-box;
        }
        [data-testid="stToolbar"] { right: 1.5rem; }

        /* Navy sidebar and navigation */
        section[data-testid="stSidebar"],
        section[data-testid="stSidebar"] > div {
            background: linear-gradient(180deg, #102A48 0%, #163A5D 100%);
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid rgba(255,255,255,.08);
        }
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
            padding-top: .8rem;
        }
        /* Custom page links: the default Streamlit navigation is hidden. */
        section[data-testid="stSidebar"] [data-testid="stPageLink"],
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {
            width: 100%;
            box-sizing: border-box;
            border-radius: 10px;
            color: #E6EFF8 !important;
            margin: .07rem 0;
            padding: .50rem .72rem;
            font-weight: 650;
            text-decoration: none !important;
            transition: background .15s ease, color .15s ease;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink"]:hover,
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {
            background: rgba(255,255,255,.10) !important;
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"],
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][aria-current="page"] {
            background: linear-gradient(90deg, #0C718D, #176A83) !important;
            color: #FFFFFF !important;
            box-shadow: inset 3px 0 0 #21C2C6;
        }
        section[data-testid="stSidebar"] [data-testid="stPageLink"] p,
        section[data-testid="stSidebar"] [data-testid="stPageLink"] span {
            color: inherit !important;
            font-weight: 650;
        }
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] [data-testid="stWidgetLabel"],
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
            color: #ECF3FA !important;
        }
        section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
            color: #D4E3F1 !important;
            font-size: .82rem;
            font-weight: 600;
        }
        section[data-testid="stSidebar"] [data-baseweb="select"] > div,
        section[data-testid="stSidebar"] [data-baseweb="input"] > div,
        section[data-testid="stSidebar"] [data-testid="stDateInput"] input {
            background: #203F60 !important;
            color: #FFFFFF !important;
            border: 1px solid #355979 !important;
            border-radius: 9px !important;
        }
        section[data-testid="stSidebar"] [data-baseweb="tag"] {
            background: #0C718D !important;
            border: 0 !important;
            color: #FFFFFF !important;
        }
        section[data-testid="stSidebar"] button {
            border-radius: 9px !important;
            border: 1px solid rgba(255,255,255,.18) !important;
            background: #214666 !important;
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }
        section[data-testid="stSidebar"] button:hover {
            background: #0C718D !important;
            border-color: #2BC0C2 !important;
        }
        section[data-testid="stSidebar"] hr {
            border-color: rgba(255,255,255,.18);
            margin: .58rem 0 .72rem;
        }

        /* Atlas mountain logo and brand block at the very top of the sidebar. */
        .atlas-brand {
            display: flex;
            flex-direction: column;
            align-items: center;
            text-align: center;
            gap: 1px;
            padding: 1px 8px 10px;
            margin: 0 0 7px;
            border-bottom: 1px solid rgba(255,255,255,.20);
        }
        .atlas-brand-logo {
            width: 100%;
            height: 56px;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 0;
        }
        .atlas-brand-logo svg {
            width: 96px;
            height: 56px;
            overflow: visible;
            filter: drop-shadow(0 2px 4px rgba(0,0,0,.12));
        }
        .atlas-brand-name {
            color: #FFFFFF;
            font-weight: 800;
            letter-spacing: .065em;
            font-size: 21px;
            line-height: 1.15;
        }
        .atlas-brand-tag {
            color: #B8D0E4;
            font-size: 13px;
            margin-top: 1px;
        }
        .atlas-sidebar-note {
            color: #BCD0E2;
            font-size: .72rem;
            line-height: 1.45;
            padding: 12px 8px 4px;
        }

        /* Page hero and status metadata */
        .atlas-hero {
            position: relative;
            overflow: hidden;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 1rem;
            min-height: 142px;
            padding: 27px 32px;
            margin: 0 0 13px 0;
            border: 1px solid #DDE8F3;
            border-left: 5px solid var(--atlas-teal);
            border-radius: 19px;
            background-image: url("data:image/jpeg;base64,IMAGE_BASE64_PLACEHOLDER");
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            box-shadow: 0 7px 24px rgba(25,55,88,.055);
        }
        .atlas-hero:after {
            content: "";
            position: absolute;
            width: 210px;
            height: 210px;
            right: 8%;
            top: -112px;
            border: 22px solid rgba(12,155,168,.065);
            border-radius: 50%;
            pointer-events: none;
        }
        .atlas-hero-copy, .atlas-hero-status { position: relative; z-index: 1; }
        .atlas-page-title-row {
            display: flex;
            align-items: center;
            gap: 14px;
        }
        .atlas-page-title-icon {
            width: 54px;
            height: 54px;
            flex: 0 0 54px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            border-radius: 14px;
            background: rgba(12,155,168,.09);
        }
        .atlas-page-title-icon svg { width: 44px; height: 44px; display: block; }
        .atlas-page-title-block { min-width: 0; }
        .atlas-eyebrow {
            color: #0B8794;
            font-size: .68rem;
            font-weight: 800;
            letter-spacing: .16em;
            text-transform: uppercase;
            margin-bottom: 8px;
        }
        .atlas-hero-title {
            color: var(--atlas-navy);
            font-size: clamp(1.65rem, 2.8vw, 2.4rem);
            line-height: 1.08;
            letter-spacing: -.035em;
            font-weight: 800;
            margin: 0;
        }
        .atlas-hero-subtitle {
            color: #294968;
            font-size: .91rem;
            margin-top: 9px;
            max-width: 780px;
        }
        .atlas-hero-status {
            color: #FFFFFF;
            background: var(--atlas-navy);
            border-radius: 999px;
            padding: 10px 15px;
            font-size: .72rem;
            font-weight: 700;
            white-space: nowrap;
            box-shadow: 0 5px 14px rgba(20,47,80,.15);
        }
        .atlas-meta-grid {
            display: grid;
            grid-template-columns: 1fr 1.35fr 1.2fr;
            gap: 10px;
            margin-bottom: 9px;
        }
        .atlas-meta-item {
            background: rgba(255,255,255,.82);
            border: 1px solid var(--atlas-border);
            border-radius: 11px;
            padding: 10px 13px;
            min-width: 0;
        }
        .atlas-meta-label {
            display: block;
            color: #8191A5;
            font-size: .61rem;
            font-weight: 800;
            letter-spacing: .10em;
            text-transform: uppercase;
            margin-bottom: 4px;
        }
        .atlas-meta-value {
            display: block;
            color: #294762;
            font-size: .76rem;
            font-weight: 700;
            overflow-wrap: anywhere;
        }
        .atlas-filter-summary {
            color: #73859A;
            font-size: .72rem;
            padding: 3px 3px 12px;
            border-bottom: 1px solid #DCE5EF;
            margin-bottom: 13px;
        }

        /* KPI cards */
        .atlas-kpi-card {
            height: 100%;
            min-height: 116px;
            box-sizing: border-box;
            background: #FFFFFF;
            border: 1px solid #E1EAF3;
            border-radius: 15px;
            padding: 15px 16px 13px;
            box-shadow: 0 5px 18px rgba(24,52,81,.055);
            border-top: 3px solid var(--kpi-accent, var(--atlas-teal));
        }
        .atlas-kpi-heading {
            display: flex;
            align-items: center;
            gap: 9px;
            min-width: 0;
            min-height: 34px;
            margin-bottom: 10px;
        }
        .atlas-kpi-icon {
            width: 34px;
            height: 34px;
            flex: 0 0 34px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            border-radius: 11px;
            background: var(--kpi-icon-bg, #EAF1F8);
            color: var(--kpi-icon-color, var(--atlas-navy));
        }
        .atlas-kpi-icon svg {
            width: 21px;
            height: 21px;
            display: block;
        }
        .atlas-kpi-label {
            color: #294968;
            text-transform: uppercase;
            letter-spacing: .065em;
            font-size: .62rem;
            line-height: 1.25;
            font-weight: 800;
            margin: 0;
            min-width: 0;
            overflow-wrap: anywhere;
        }
        .atlas-kpi-value {
            color: var(--atlas-navy);
            font-size: clamp(1.03rem, 1.35vw, 1.42rem);
            line-height: 1.2;
            font-weight: 800;
            letter-spacing: -.035em;
            overflow-wrap: anywhere;
            font-variant-numeric: tabular-nums;
        }
        .atlas-kpi-value.negative { color: var(--atlas-red); }
        .atlas-kpi-value.positive { color: var(--atlas-green); }
        .atlas-kpi-delta {
            color: #8291A3;
            font-size: .66rem;
            line-height: 1.3;
            margin-top: 8px;
        }
        .atlas-kpi-delta.negative { color: var(--atlas-red); }
        .atlas-kpi-delta.positive { color: var(--atlas-green); }
        .atlas-kpi-row { margin-bottom: 10px; }

        /* Section headings with Atlas navy/teal line icons. */
        .atlas-section-heading {
            display: flex;
            align-items: center;
            gap: 9px;
            color: var(--atlas-navy);
            font-size: 1.02rem;
            line-height: 1.35;
            font-weight: 800;
            margin: 0 0 10px 0;
        }
        .atlas-section-heading--eyebrow {
            color: #0B8794;
            font-size: .68rem;
            font-weight: 800;
            letter-spacing: .16em;
            text-transform: uppercase;
            margin: 0 0 11px 0;
            gap: 7px;
        }
        .atlas-section-icon {
            width: 29px;
            height: 29px;
            flex: 0 0 29px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
        }
        .atlas-section-icon svg {
            display: block;
            width: 27px;
            height: 27px;
        }
        .atlas-section-heading--eyebrow .atlas-section-icon {
            width: 22px;
            height: 22px;
            flex-basis: 22px;
        }
        .atlas-section-heading--eyebrow .atlas-section-icon svg {
            width: 22px;
            height: 22px;
        }
        .atlas-insight-title {
            display: flex;
            align-items: center;
            gap: 9px;
            color: var(--atlas-navy);
            font-size: 1rem;
            font-weight: 800;
            margin-bottom: 15px;
        }

        /* Content panels, charts and tables */
        .atlas-panel-title {
            color: var(--atlas-navy);
            font-size: 1.02rem;
            line-height: 1.35;
            font-weight: 800;
            margin: 0 0 10px 0;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: #FFFFFF;
            border: 1px solid var(--atlas-border) !important;
            border-radius: 16px !important;
            box-shadow: 0 5px 18px rgba(24,52,81,.045);
        }
        div[data-testid="stPlotlyChart"] {
            background: #FFFFFF;
            border: 1px solid #E5ECF4;
            border-radius: 14px;
            padding: 7px 7px 1px;
            box-shadow: 0 4px 14px rgba(24,52,81,.035);
        }
        [data-testid="stDataFrame"], [data-testid="stTable"] {
            border: 1px solid #E1EAF3;
            border-radius: 12px;
            overflow: hidden;
            background: #FFFFFF;
        }
        [data-testid="stSubheader"] {
            color: var(--atlas-navy);
            font-weight: 800;
            letter-spacing: -.02em;
            border-left: 3px solid var(--atlas-teal);
            padding-left: 10px;
            margin-top: 1.2rem;
        }
        h1, h2, h3 { color: var(--atlas-navy); }
        [data-testid="stCaptionContainer"] { color: #71839A; }
        [data-testid="stMetric"] {
            background: #FFFFFF;
            border: 1px solid #E1EAF3;
            border-radius: 13px;
            padding: 12px 14px;
        }
        [data-testid="stMetricLabel"] { color: #6F8298; }
        [data-testid="stMetricValue"] { color: var(--atlas-navy); }
        [data-testid="stBaseButton-primary"] {
            background: var(--atlas-navy);
            border-color: var(--atlas-navy);
            border-radius: 9px;
        }
        [data-testid="stBaseButton-primary"]:hover { background: #0C718D; border-color: #0C718D; }
        [data-testid="stDownloadButton"] button { border-radius: 9px; }
        [data-testid="stAlert"] { border-radius: 12px; }
        hr { border-color: #E0E8F1 !important; }

        /* Insight panel */
        .atlas-insight-panel {
            height: 100%;
            min-height: 250px;
            border: 1px solid #D5EBED;
            border-radius: 16px;
            padding: 18px;
            background: linear-gradient(145deg, #E8F7F7 0%, #F5FBFC 100%);
            box-shadow: 0 5px 18px rgba(24,52,81,.04);
        }
        .atlas-insight-item {
            color: #456176;
            font-size: .78rem;
            line-height: 1.45;
            padding: 9px 0;
            border-bottom: 1px solid rgba(12,117,133,.12);
        }
        .atlas-insight-item:last-child { border-bottom: 0; }
        .atlas-insight-item strong { color: #087F8D; }

        @media (max-width: 900px) {
            .atlas-hero { align-items: flex-start; flex-direction: column; padding: 22px; }
            .atlas-page-title-icon { width: 46px; height: 46px; flex-basis: 46px; }
            .atlas-page-title-icon svg { width: 38px; height: 38px; }
            .atlas-page-title-row { gap: 10px; }
            .atlas-meta-grid { grid-template-columns: 1fr; }
            .atlas-hero-status { white-space: normal; }
            [data-testid="stMainBlockContainer"] { padding-left: 1rem; padding-right: 1rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    
    st.markdown(
        f"""
        <style>
        .atlas-hero {{
            background-image: url("data:image/jpeg;base64,{image_base64}") !important;
            background-size: cover !important;
            background-position: center !important;
            background-repeat: no-repeat !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


SECTION_ICON_SVGS = {
    "business": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M4 27V16M12 27V10M20 27V18M28 27V5" fill="none" stroke="#15365B" stroke-width="2.6" stroke-linecap="round"/><path d="M3.5 12.5 11.5 7l7 4 9-7" fill="none" stroke="#0C9BA8" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M23 4h4.5v4.5" fill="none" stroke="#0C9BA8" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "trend": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M4 27V5M4 27h25" fill="none" stroke="#15365B" stroke-width="2.5" stroke-linecap="round"/><path d="m7 21 6-7 5 3 8-10" fill="none" stroke="#0C9BA8" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 7h5v5" fill="none" stroke="#0C9BA8" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "category": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="m16 3 12 6.5v13L16 29 4 22.5v-13L16 3Z" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linejoin="round"/><path d="m4.5 9.7 11.5 6.5 11.5-6.5M16 16.2V29" fill="none" stroke="#0C9BA8" stroke-width="2.2" stroke-linejoin="round"/><path d="m16 3 12 6.5-12 6.7L4 9.5 16 3Z" fill="#0C9BA8" opacity=".14"/></svg>""",
    "trophy": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M9 5h14v7.5a7 7 0 0 1-14 0V5Z" fill="none" stroke="#15365B" stroke-width="2.3" stroke-linejoin="round"/><path d="M9 8H4v3a6 6 0 0 0 6 6M23 8h5v3a6 6 0 0 1-6 6M16 20v5m-6 3h12m-10-3h8" fill="none" stroke="#0C9BA8" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/><path d="m16 7 1.2 2.4 2.6.4-1.9 1.8.5 2.6-2.4-1.3-2.3 1.3.4-2.6-1.9-1.8 2.6-.4L16 7Z" fill="#E39A3B"/></svg>""",
    "store": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 13v14h22V13M3 13l3-8h20l3 8" fill="none" stroke="#15365B" stroke-width="2.3" stroke-linejoin="round"/><path d="M3 13a4 4 0 0 0 7 2.7A4 4 0 0 0 17 15a4 4 0 0 0 7 0 4 4 0 0 0 5-2" fill="none" stroke="#0C9BA8" stroke-width="2.3" stroke-linecap="round"/><path d="M12 27v-8h8v8" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linejoin="round"/><path d="M7 5h18l2 5H5l2-5Z" fill="#0C9BA8" opacity=".18"/></svg>""",
    "revenue": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 26V15h6v11M13 26V9h6v17M21 26V4h6v22" fill="none" stroke="#15365B" stroke-width="2.3" stroke-linejoin="round"/><path d="m5 11 7-5 6 2 9-6" fill="none" stroke="#0C9BA8" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M23 2h4v4" fill="none" stroke="#0C9BA8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "profit": """<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="4" y="9" width="24" height="18" rx="3" fill="none" stroke="#15365B" stroke-width="2.3"/><path d="M4 13h24M8 9V6h15" fill="none" stroke="#0C9BA8" stroke-width="2.3" stroke-linecap="round"/><circle cx="21" cy="20" r="3" fill="#0C9BA8"/><path d="M21 18.3v3.4m-1.1-2.7h2.2" stroke="#FFFFFF" stroke-width="1.3" stroke-linecap="round"/></svg>""",
    "margin": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 24a11 11 0 1 1 22 0" fill="none" stroke="#15365B" stroke-width="2.5" stroke-linecap="round"/><path d="m16 19 7-7" fill="none" stroke="#0C9BA8" stroke-width="2.6" stroke-linecap="round"/><circle cx="16" cy="19" r="2.4" fill="#E39A3B"/><path d="M8 24h16" stroke="#15365B" stroke-width="2.2" stroke-linecap="round"/></svg>""",
    "growth": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M4 27V5M4 27h25" fill="none" stroke="#15365B" stroke-width="2.3" stroke-linecap="round"/><path d="m7 21 6-6 5 3 8-11" fill="none" stroke="#0C9BA8" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M21 7h5v5" fill="none" stroke="#0C9BA8" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "rollup": """<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="4" y="7" width="24" height="21" rx="3" fill="none" stroke="#15365B" stroke-width="2.2"/><path d="M4 13h24M10 4v6m12-6v6" fill="none" stroke="#0C9BA8" stroke-width="2.3" stroke-linecap="round"/><path d="M10 18h4m4 0h4m-12 5h4m4 0h4" stroke="#15365B" stroke-width="2.1" stroke-linecap="round"/></svg>""",
    "low_margin": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 3 29 27H3L16 3Z" fill="none" stroke="#15365B" stroke-width="2.3" stroke-linejoin="round"/><path d="M16 11v8" stroke="#0C9BA8" stroke-width="2.6" stroke-linecap="round"/><circle cx="16" cy="23" r="1.5" fill="#E39A3B"/></svg>""",
    "drilldown": """<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="3" y="4" width="11" height="9" rx="2" fill="none" stroke="#15365B" stroke-width="2.1"/><rect x="18" y="19" width="11" height="9" rx="2" fill="none" stroke="#0C9BA8" stroke-width="2.1"/><path d="M14 8h5a4 4 0 0 1 4 4v7M19 16l4 4 4-4" fill="none" stroke="#0C9BA8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "city": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 27V13l7-4v18M12 27V5l8 4v18M20 27V14l7-4v17" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linejoin="round"/><path d="M8 17h1m6-6h1m-1 5h1m-1 5h1m7-4h1m-1 5h1" stroke="#0C9BA8" stroke-width="2.3" stroke-linecap="round"/></svg>""",
    "heatmap": """<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="4" y="4" width="10" height="10" rx="1.5" fill="#0C9BA8" opacity=".22" stroke="#15365B" stroke-width="1.8"/><rect x="18" y="4" width="10" height="10" rx="1.5" fill="#0C9BA8" opacity=".65" stroke="#15365B" stroke-width="1.8"/><rect x="4" y="18" width="10" height="10" rx="1.5" fill="#E39A3B" opacity=".45" stroke="#15365B" stroke-width="1.8"/><rect x="18" y="18" width="10" height="10" rx="1.5" fill="#0C9BA8" opacity=".12" stroke="#15365B" stroke-width="1.8"/></svg>""",
    "region": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 7 13 4l7 3 7-3v21l-7 3-7-3-8 3V7Z" fill="none" stroke="#15365B" stroke-width="2.1" stroke-linejoin="round"/><path d="M13 4v21m7-18v21" stroke="#0C9BA8" stroke-width="2.1"/><path d="m8 14 3-3m-3 3 3 3m13-5 3 3-3 3" fill="none" stroke="#E39A3B" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "customers": """<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="12" cy="10" r="4" fill="none" stroke="#15365B" stroke-width="2.2"/><circle cx="23" cy="12" r="3" fill="none" stroke="#0C9BA8" stroke-width="2.1"/><path d="M4 27c.5-5 3.5-8 8-8s7.5 3 8 8M20 21c3.7-.8 6.6 1.1 7.5 5" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linecap="round"/></svg>""",
    "customer_city": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 29s10-9.2 10-17a10 10 0 1 0-20 0c0 7.8 10 17 10 17Z" fill="none" stroke="#15365B" stroke-width="2.2"/><circle cx="16" cy="12" r="3.5" fill="none" stroke="#0C9BA8" stroke-width="2.2"/><path d="M3 27h7m12 0h7" stroke="#0C9BA8" stroke-width="2" stroke-linecap="round"/></svg>""",
    "segments": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 4 28 10l-12 6L4 10 16 4Z" fill="#0C9BA8" opacity=".2" stroke="#15365B" stroke-width="2" stroke-linejoin="round"/><path d="m4 16 12 6 12-6M4 22l12 6 12-6" fill="none" stroke="#0C9BA8" stroke-width="2.1" stroke-linejoin="round"/></svg>""",
    "top_customers": """<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="12" cy="10" r="4" fill="none" stroke="#15365B" stroke-width="2.2"/><path d="M4 26c.5-4.5 3.5-7 8-7 2.7 0 4.7 1 6 3" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linecap="round"/><path d="m23 4 2 4 4 .6-3 3 .7 4.2-3.7-2-3.7 2 .7-4.2-3-3 4-.6 2-4Z" fill="#E39A3B" stroke="#0C9BA8" stroke-width="1"/></svg>""",
    "reconciliation": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M9 5h14a2 2 0 0 1 2 2v21H7V7a2 2 0 0 1 2-2Z" fill="none" stroke="#15365B" stroke-width="2.2"/><path d="M12 4h8v4h-8z" fill="#0C9BA8" opacity=".28" stroke="#0C9BA8" stroke-width="1.7"/><path d="m11 17 3 3 7-8" fill="none" stroke="#0C9BA8" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    "rejected": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 3 27 7v8c0 7-4.5 11.5-11 14-6.5-2.5-11-7-11-14V7l11-4Z" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linejoin="round"/><path d="m12 12 8 8m0-8-8 8" stroke="#C84C57" stroke-width="2.5" stroke-linecap="round"/></svg>""",
    "transactions": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M6 5h14l6 6v16H6V5Z" fill="none" stroke="#15365B" stroke-width="2.1" stroke-linejoin="round"/><path d="M20 5v7h6M10 16h11m-11 5h7" stroke="#0C9BA8" stroke-width="2.1" stroke-linecap="round"/><circle cx="23" cy="23" r="4" fill="#FFFFFF" stroke="#0C9BA8" stroke-width="1.8"/><path d="m26 26 3 3" stroke="#15365B" stroke-width="2" stroke-linecap="round"/></svg>""",
    "insights": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M10 20.5a9 9 0 1 1 12 0c-1.4 1-2 2.1-2 3.5h-8c0-1.4-.6-2.5-2-3.5Z" fill="none" stroke="#15365B" stroke-width="2.3" stroke-linejoin="round"/><path d="M12.5 27h7m-6 2.5h5M16 1.5V0M4.5 6 2.8 4.3M27.5 6l1.7-1.7M3 16H1m30 0h-2" fill="none" stroke="#0C9BA8" stroke-width="2.3" stroke-linecap="round"/><path d="m13 15 2.2 2 4-4.5" fill="none" stroke="#0C9BA8" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
}


def section_heading_html(title: str, icon: str, eyebrow: bool = False) -> str:
    """Return a small Atlas navy/teal icon heading for dashboard sections."""
    icon_svg = SECTION_ICON_SVGS.get(icon, SECTION_ICON_SVGS["business"])
    css_class = "atlas-section-heading atlas-section-heading--eyebrow" if eyebrow else "atlas-section-heading"
    return (
        f'<div class="{css_class}">'
        f'<span class="atlas-section-icon">{icon_svg}</span>'
        f'<span>{html.escape(title)}</span>'
        "</div>"
    )


def render_section_heading(title: str, icon: str, eyebrow: bool = False) -> None:
    """Render an icon-led section heading using the Atlas corporate palette."""
    st.markdown(section_heading_html(title, icon, eyebrow), unsafe_allow_html=True)


def render_sidebar_brand() -> None:
    """Render the mountain mark and Atlas Retail name above page navigation."""
    st.markdown(
        """
        <div class="atlas-brand">
            <div class="atlas-brand-logo" aria-label="Atlas Retail mountain logo">
                <svg viewBox="0 0 132 76" role="img" aria-hidden="true">
                    <defs>
                        <linearGradient id="atlasMountainTeal" x1="0" y1="0" x2="1" y2="1">
                            <stop offset="0%" stop-color="#39D0D0"/>
                            <stop offset="100%" stop-color="#0C8FA8"/>
                        </linearGradient>
                        <linearGradient id="atlasMountainWhite" x1="0" y1="0" x2="1" y2="1">
                            <stop offset="0%" stop-color="#FFFFFF"/>
                            <stop offset="100%" stop-color="#D5EAF4"/>
                        </linearGradient>
                    </defs>
                    <!-- Compact, filled mountain mark inspired by the approved Atlas logo. -->
                    <path d="M8 65 L38 15 L65 54 L53 65 Z" fill="url(#atlasMountainTeal)"/>
                    <path d="M43 65 L82 7 L124 65 L105 65 L82 33 L62 65 Z" fill="url(#atlasMountainWhite)"/>
                    <path d="M28 65 L48 39 L66 65 Z" fill="#0B829A"/>
                    <path d="M82 7 L94 26 L82 20 L71 37 Z" fill="#EAF5FA"/>
                </svg>
            </div>
            <div class="atlas-brand-name">ATLAS RETAIL</div>
            <div class="atlas-brand-tag">Business Intelligence Platform</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


KPI_CARD_ICONS = {
    "net_revenue": {
        "color": "#173F70", "background": "#EAF1F8",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="3.5" y="8" width="25" height="17" rx="3" fill="none" stroke="#173F70" stroke-width="2.2"/><path d="M4 13h24M9 8V5h14v3" fill="none" stroke="#0C9BA8" stroke-width="2.1" stroke-linecap="round"/><circle cx="21" cy="18" r="3.1" fill="#0C9BA8"/><path d="M21 16.3v3.4m-1.1-2.6h2.2" stroke="#FFFFFF" stroke-width="1.2" stroke-linecap="round"/><path d="M8 18h5" stroke="#173F70" stroke-width="2" stroke-linecap="round"/></svg>""",
    },
    "gross_profit": {
        "color": "#C84C57", "background": "#FCEDEF",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 25V7m0 18h23" fill="none" stroke="#15365B" stroke-width="2.1" stroke-linecap="round"/><path d="m8 21 6-6 5 2 8-9" fill="none" stroke="#C84C57" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M22 8h5v5" fill="none" stroke="#C84C57" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>""",
    },
    "gross_margin": {
        "color": "#0C9BA8", "background": "#E5F6F7",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M5 24a11 11 0 1 1 22 0" fill="none" stroke="#15365B" stroke-width="2.4" stroke-linecap="round"/><path d="m16 20 7-8" stroke="#0C9BA8" stroke-width="2.6" stroke-linecap="round"/><circle cx="16" cy="20" r="2.5" fill="#E39A3B"/><path d="M9 24h14" stroke="#15365B" stroke-width="2.1" stroke-linecap="round"/></svg>""",
    },
    "orders": {
        "color": "#24639A", "background": "#EAF2FA",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M4 6h3l3 15h14l4-11H9" fill="none" stroke="#24639A" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/><circle cx="13" cy="26" r="2.2" fill="#0C9BA8"/><circle cx="23" cy="26" r="2.2" fill="#0C9BA8"/><path d="M12 14h12" stroke="#0C9BA8" stroke-width="2" stroke-linecap="round"/></svg>""",
    },
    "repeat_rate": {
        "color": "#7662C7", "background": "#F0EDFB",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M25 11a10 10 0 0 0-17-3L5 11m0-6v6h6M7 21a10 10 0 0 0 17 3l3-3m0 6v-6h-6" fill="none" stroke="#7662C7" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M11 16h10" stroke="#0C9BA8" stroke-width="2.2" stroke-linecap="round"/></svg>""",
    },
    "aov": {
        "color": "#0C8F9D", "background": "#E5F6F7",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M7 4h13l6 6v18H7V4Z" fill="none" stroke="#15365B" stroke-width="2.2" stroke-linejoin="round"/><path d="M20 4v7h6M11 16h11m-11 5h8" stroke="#0C9BA8" stroke-width="2.2" stroke-linecap="round"/><path d="M11 10h4" stroke="#E39A3B" stroke-width="2.2" stroke-linecap="round"/></svg>""",
    },
    "units_sold": {
        "color": "#735FC2", "background": "#F0EDFB",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><path d="m16 3 12 6.5v13L16 29 4 22.5v-13L16 3Z" fill="none" stroke="#15365B" stroke-width="2.1" stroke-linejoin="round"/><path d="m4.5 9.7 11.5 6.5 11.5-6.5M16 16.2V29" fill="none" stroke="#0C9BA8" stroke-width="2.2" stroke-linejoin="round"/><path d="m16 3 12 6.5-12 6.7L4 9.5 16 3Z" fill="#735FC2" opacity=".13"/></svg>""",
    },
    "cogs": {
        "color": "#C08028", "background": "#FBF2E5",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><ellipse cx="16" cy="8" rx="10" ry="4" fill="none" stroke="#C08028" stroke-width="2.2"/><path d="M6 8v7c0 2.2 4.5 4 10 4 2 0 3.8-.2 5.3-.7M26 8v5" fill="none" stroke="#15365B" stroke-width="2.1"/><path d="M6 15v7c0 2.2 4.5 4 10 4 1.5 0 3-.1 4.3-.4" fill="none" stroke="#C08028" stroke-width="2.2"/><circle cx="24" cy="22" r="5" fill="#FBF2E5" stroke="#0C9BA8" stroke-width="2"/><path d="M24 19.5v5m-1.5-3.8h3" stroke="#0C9BA8" stroke-width="1.5" stroke-linecap="round"/></svg>""",
    },
    "active_customers": {
        "color": "#16836F", "background": "#E7F5F0",
        "svg": """<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="12" cy="10" r="4" fill="none" stroke="#15365B" stroke-width="2.2"/><circle cx="23" cy="12" r="3" fill="none" stroke="#0C9BA8" stroke-width="2.1"/><path d="M4 27c.5-5 3.5-8 8-8s7.5 3 8 8M20 21c3.7-.8 6.6 1.1 7.5 5" fill="none" stroke="#16836F" stroke-width="2.2" stroke-linecap="round"/></svg>""",
    },
}


def render_kpi_card(
    label: str,
    value: str,
    delta: str | None = None,
    tone: str = "navy",
    icon: str | None = None,
) -> None:
    safe_label = html.escape(str(label))
    safe_value = html.escape(str(value))
    safe_delta = html.escape(str(delta)) if delta else ""
    value_class = "negative" if tone == "negative" else "positive" if tone == "positive" else ""
    delta_class = ""
    if delta:
        if str(delta).lstrip().startswith("-"):
            delta_class = "negative"
        elif str(delta).lstrip().startswith("+"):
            delta_class = "positive"

    icon_config = KPI_CARD_ICONS.get(icon or "")
    icon_html = ""
    card_style = ""
    if icon_config:
        icon_color = icon_config["color"]
        icon_bg = icon_config["background"]
        icon_svg = icon_config["svg"]
        card_style = f' style="--kpi-accent:{icon_color};"'
        icon_html = (
            f'<span class="atlas-kpi-icon" style="--kpi-icon-color:{icon_color};'
            f'--kpi-icon-bg:{icon_bg};">{icon_svg}</span>'
        )

    st.markdown(
        f"""
        <div class="atlas-kpi-card"{card_style}>
            <div class="atlas-kpi-heading">
                {icon_html}
                <div class="atlas-kpi-label">{safe_label}</div>
            </div>
            <div class="atlas-kpi-value {value_class}">{safe_value}</div>
            <div class="atlas-kpi-delta {delta_class}">{safe_delta or '&nbsp;'}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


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
    snapshot = pointer.get("snapshot", "N/A")
    published_at = str(pointer.get("published_at", "N/A"))
    freshness = published_at[:19].replace("T", " ") + " UTC" if "T" in published_at else published_at

    safe_title = html.escape(str(title))
    safe_subtitle = html.escape(str(subtitle))
    page_icon_key = {
        "Executive Overview": "business",
        "Product Performance": "category",
        "Store Performance": "store",
        "Customer Analytics": "customers",
        "Data Quality & Detail": "reconciliation",
    }.get(title, "business")
    page_icon_svg = SECTION_ICON_SVGS.get(page_icon_key, SECTION_ICON_SVGS["business"])
    safe_freshness = html.escape(freshness)
    safe_snapshot = html.escape(str(snapshot))
    safe_period = html.escape(f"{d_start.isoformat()} to {d_end.isoformat()}")
    cities = html.escape(", ".join(selected_cities) if selected_cities else "None")
    categories = html.escape(", ".join(selected_categories) if selected_categories else "None")
    segments = html.escape(", ".join(selected_segments) if selected_segments else "None")

    st.markdown(
        f"""
        <div class="atlas-hero">
            <div class="atlas-hero-copy">
                <div class="atlas-page-title-row">
                    <span class="atlas-page-title-icon">{page_icon_svg}</span>
                    <div class="atlas-page-title-block">
                        <div class="atlas-hero-title">{safe_title}</div>
                        <div class="atlas-hero-subtitle">{safe_subtitle}</div>
                    </div>
                </div>
            </div>
        </div>
        <div class="atlas-meta-grid">
            <div class="atlas-meta-item">
                <span class="atlas-meta-label">Selected period</span>
                <span class="atlas-meta-value">{safe_period}</span>
            </div>
            <div class="atlas-meta-item">
                <span class="atlas-meta-label">Data freshness (published)</span>
                <span class="atlas-meta-value">{safe_freshness}</span>
            </div>
            <div class="atlas-meta-item">
                <span class="atlas-meta-label">Snapshot</span>
                <span class="atlas-meta-value">{safe_snapshot}</span>
            </div>
        </div>
        <div class="atlas-filter-summary">
            <strong>Active selections</strong> &nbsp; Store cities: {cities}
            &nbsp; | &nbsp; Categories: {categories}
            &nbsp; | &nbsp; Segments: {segments}
        </div>
        """,
        unsafe_allow_html=True,
    )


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
    with st.expander(":material/menu_book: Metric Definitions & Rules"):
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

