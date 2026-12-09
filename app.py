"""MEDIMESH AI — Futuristic Healthcare Medicine Supply Intelligence Platform."""

from __future__ import annotations

import streamlit as st

from src.analytics import (
    compute_distance_matrix,
    compute_expiry_intelligence,
    compute_inventory_intelligence,
)
from src.data_generator import seed_database
from src.database import fetch_table_df, get_db_revision
from src.optimizer import generate_procurement_plan, generate_redistribution_plan
from src.ui.drawer import close_drawer, render_active_drawer
from src.ui.pages import (
    ai_centre,
    expiry,
    inventory,
    overview,
    procurement,
    redistribution,
    simulator_page,
    stockout,
)
from src.ui.styles import inject_custom_css

st.set_page_config(
    page_title="MEDIMESH AI | Supply Command Centre",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize persistent UI state
if "sidebar_collapsed" not in st.session_state:
    st.session_state["sidebar_collapsed"] = False
if "active_module" not in st.session_state:
    st.session_state["active_module"] = "Network Overview"
if "drawer" not in st.session_state:
    st.session_state["drawer"] = None

collapsed = bool(st.session_state["sidebar_collapsed"])
inject_custom_css(sidebar_collapsed=collapsed)
seed_database(force_reset=False)


@st.cache_data(show_spinner=False)
def _load_cached_network_state(db_rev: str):
    """Load SQLite tables and compute network intelligence, keyed by SQLite revision."""
    _ = db_rev  # Used as cache key across all sessions
    hospitals = fetch_table_df("hospitals")
    medicines = fetch_table_df("medicines")
    batches = fetch_table_df("inventory_batches")
    consumption = fetch_table_df("consumption_history")
    transfers = fetch_table_df("transfer_logs")
    orders = fetch_table_df("procurement_orders")

    dist_mat = compute_distance_matrix(hospitals)
    intel = compute_inventory_intelligence(hospitals, medicines, batches, consumption)
    expiry_rep = compute_expiry_intelligence(hospitals, medicines, batches, intel)
    redist = generate_redistribution_plan(intel, batches, dist_mat)
    proc = generate_procurement_plan(intel, redist, orders)
    return hospitals, medicines, batches, consumption, transfers, orders, dist_mat, intel, expiry_rep, redist, proc


db_rev = get_db_revision()
(
    hospitals_df,
    medicines_df,
    batches_df,
    consumption_df,
    transfer_logs_df,
    orders_df,
    distance_matrix,
    intel_df,
    expiry_df,
    redist_df,
    proc_df,
) = _load_cached_network_state(db_rev)

MODULES = [
    ("Network Overview", "🌐", "Network topology, risk heatmap & global KPIs"),
    ("Hospital Inventory", "🏥", "Facility stock levels, FEFO consumption & batch receiving"),
    ("Predictive Stockout", "📉", "ML demand trend forecasting & stockout risk alerts"),
    ("Expiry Intelligence", "⏳", "Batch expiry surveillance & wastage prevention"),
    ("Smart Redistribution", "🔄", "Inter-hospital transfer optimizer & 1-click execution"),
    ("Procurement Planner", "📦", "Lead-time-aware purchase order sizing & PO issuance"),
    ("What-If Simulator", "🧪", "Stress-test demand surges, delays & facility outages"),
    ("AI Decision Centre", "🧠", "Explainable AI recommendations & NL command console"),
]

# Collapsible Sidebar Navigation
with st.sidebar:
    if collapsed:
        st.markdown(
            "<div style='text-align:center; font-size:1.55rem; color:#00E5C3; margin-bottom:6px;'>⚡</div>",
            unsafe_allow_html=True,
        )
        if st.button("»", key="sidebar_toggle_btn", help="Expand navigation sidebar", width="stretch"):
            st.session_state["sidebar_collapsed"] = False
            st.rerun()
    else:
        b_col, t_col = st.columns([3.8, 1.1])
        with b_col:
            st.markdown(
                """
                <div style="padding: 0.15rem 0 0.45rem 0;">
                    <div style="font-family:'Space Grotesk',sans-serif; font-size:1.35rem; font-weight:700; color:#00E5C3; letter-spacing:-0.02em;">
                        ⚡ MEDIMESH AI
                    </div>
                    <div style="font-size:0.74rem; color:#94A3B8;">
                        Healthcare Supply Command
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with t_col:
            if st.button("«", key="sidebar_toggle_btn", help="Collapse sidebar to icons", width="stretch"):
                st.session_state["sidebar_collapsed"] = True
                st.rerun()

    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

    for name, icon, desc in MODULES:
        is_active = st.session_state["active_module"] == name
        label = icon if collapsed else f"{icon}  {name}"
        if st.button(
            label,
            key=f"nav_{name}",
            type="primary" if is_active else "secondary",
            help=desc,
            width="stretch",
        ):
            st.session_state["active_module"] = name
            st.rerun()

    st.markdown("---")
    crit_n = int((intel_df["stock_status"] == "CRITICAL").sum())
    exp_n = int((expiry_df["expiry_risk"] == "CRITICAL").sum()) if not expiry_df.empty else 0
    trf_n = len(redist_df) if redist_df is not None else 0

    if collapsed:
        st.markdown(
            f"""
            <div style="text-align:center; font-size:0.74rem; line-height:1.7; background:rgba(18,35,56,0.75); border:1px solid rgba(30,58,95,0.85); border-radius:10px; padding:0.45rem 0.2rem;" title="Critical: {crit_n} | Expiring ≤30d: {exp_n} | Transfers: {trf_n}">
                <div>🔴 <b>{crit_n}</b></div>
                <div>🟠 <b>{exp_n}</b></div>
                <div>🟢 <b>{trf_n}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        if st.button("🔄", key="reset_demo_btn", help="Reset Demo Data", width="stretch"):
            seed_database(force_reset=True)
            close_drawer()
            st.toast("Demo data reset to initial state.", icon="🔄")
            st.rerun()
    else:
        st.markdown(
            f"""
            <div style="background:rgba(18,35,56,0.82); border:1px solid rgba(30,58,95,0.85); border-radius:12px; padding:0.85rem; font-size:0.8rem;">
                <div style="color:#00E5C3; font-weight:700; font-size:0.68rem; letter-spacing:0.06em; margin-bottom:4px;">SIMULATED DATASET • NO PHI</div>
                <div style="color:#94A3B8; font-weight:600; font-size:0.72rem; letter-spacing:0.06em; margin-bottom:6px;">LIVE TELEMETRY</div>
                <div style="margin-bottom:3px;">🔴 Critical Shortages: <b>{crit_n}</b></div>
                <div style="margin-bottom:3px;">🟠 Expiring ≤30d: <b>{exp_n} batches</b></div>
                <div>🟢 Safe Transfers Ready: <b>{trf_n}</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        if st.button("🔄 Reset Demo Data", key="reset_demo_btn", width="stretch"):
            seed_database(force_reset=True)
            close_drawer()
            st.toast("Database reset to initial scenario.", icon="🔄")
            st.rerun()

# Route to active module
active = st.session_state["active_module"]
if active == "Network Overview":
    overview.render(hospitals_df, medicines_df, intel_df, expiry_df, redist_df)
elif active == "Hospital Inventory":
    inventory.render(hospitals_df, medicines_df, batches_df, intel_df)
elif active == "Predictive Stockout":
    stockout.render(intel_df, consumption_df)
elif active == "Expiry Intelligence":
    expiry.render(expiry_df)
elif active == "Smart Redistribution":
    redistribution.render(redist_df, transfer_logs_df)
elif active == "Procurement Planner":
    procurement.render(proc_df, orders_df)
elif active == "What-If Simulator":
    simulator_page.render(
        hospitals_df, medicines_df, batches_df, consumption_df, distance_matrix
    )
elif active == "AI Decision Centre":
    ai_centre.render(intel_df, expiry_df, redist_df, proc_df)

# Render active sliding right-side drawer (persists across reruns)
render_active_drawer(
    hospitals_df=hospitals_df,
    medicines_df=medicines_df,
    intel_df=intel_df,
    expiry_df=expiry_df,
    redist_df=redist_df,
    proc_df=proc_df,
    consumption_df=consumption_df,
)
