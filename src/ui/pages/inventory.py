"""Page 2: Hospital Inventory Management."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from src.database import add_inventory_batch, record_consumption
from src.ui.components import render_kpi_card, render_page_header
from src.ui.drawer import open_drawer


def render(hospitals_df, medicines_df, batches_df, intel_df) -> None:
    render_page_header(
        "Hospital Inventory Management",
        "Live facility stock levels, FEFO batch tracking & operational stock transactions",
        badge_text="SQLITE PERSISTENCE ACTIVE",
    )

    total_units = int(intel_df["usable_stock"].sum())
    total_val = float(intel_df["inventory_value_usd"].sum())
    active_batches = int((batches_df["quantity"] > 0).sum())
    surplus_n = int((intel_df["stock_status"] == "SURPLUS").sum())

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Total Usable Units", f"{total_units:,}", "Across all facilities", "teal", "●", "up")
    with k2:
        render_kpi_card("Inventory Valuation", f"${total_val:,.0f}", "Active usable stock", "cyan")
    with k3:
        render_kpi_card("Active Batches", f"{active_batches}", "FEFO-tracked lots", "green")
    with k4:
        render_kpi_card("Surplus Positions", f"{surplus_n}", "Available for mesh balancing", "amber")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    f1, f2, f3 = st.columns(3)
    with f1:
        hosp_opts = ["All Hospitals"] + hospitals_df["name"].tolist()
        sel_hosp = st.selectbox("Filter by Hospital", hosp_opts)
    with f2:
        cat_opts = ["All Categories"] + sorted(medicines_df["category"].unique().tolist())
        sel_cat = st.selectbox("Filter by Category", cat_opts)
    with f3:
        stat_opts = ["All Statuses", "CRITICAL", "WARNING", "HEALTHY", "SURPLUS"]
        sel_stat = st.selectbox("Filter by Stock Status", stat_opts)

    # Contextual Drawer Inspectors (Hospital & Medicine)
    ins1, ins2 = st.columns(2)
    hosp_map = dict(zip(hospitals_df["name"], hospitals_df["hospital_id"]))
    med_map = dict(zip(medicines_df["name"], medicines_df["medicine_id"]))
    with ins1:
        inspect_h = st.selectbox("Inspect Hospital Profile", hospitals_df["name"].tolist(), key="inv_ins_h")
        if st.button("🏥 Open Hospital Details Drawer", key="btn_open_hosp_drawer", width="stretch"):
            open_drawer("hospital_inventory", {"hospital_id": hosp_map[inspect_h]})
            st.rerun()
    with ins2:
        inspect_m = st.selectbox("Inspect Medicine Network Profile", medicines_df["name"].tolist(), key="inv_ins_m")
        if st.button("💊 Open Medicine Details Drawer", key="btn_open_med_drawer", width="stretch"):
            open_drawer("medicine_detail", {"medicine_id": med_map[inspect_m]})
            st.rerun()

    view_df = intel_df.copy()
    if sel_hosp != "All Hospitals":
        view_df = view_df[view_df["hospital_name"] == sel_hosp]
    if sel_cat != "All Categories":
        view_df = view_df[view_df["category"] == sel_cat]
    if sel_stat != "All Statuses":
        view_df = view_df[view_df["stock_status"] == sel_stat]

    display_cols = [
        "hospital_name",
        "medicine_name",
        "category",
        "usable_stock",
        "unit",
        "ml_forecast_adc",
        "days_of_stock",
        "safety_stock_units",
        "reorder_point_units",
        "stock_status",
        "earliest_expiry_date",
        "inventory_value_usd",
    ]
    st.dataframe(
        view_df[display_cols].rename(
            columns={
                "hospital_name": "Hospital",
                "medicine_name": "Medicine",
                "category": "Category",
                "usable_stock": "On Hand",
                "unit": "Unit",
                "ml_forecast_adc": "ADC (ML)",
                "days_of_stock": "Days Left",
                "safety_stock_units": "Safety Stock",
                "reorder_point_units": "Reorder Pt",
                "stock_status": "Status",
                "earliest_expiry_date": "Next Expiry",
                "inventory_value_usd": "Value ($)",
            }
        ),
        width="stretch",
        hide_index=True,
        height=340,
    )

    st.markdown("---")
    st.subheader("Live Operational Transactions")
    tab_cons, tab_add, tab_batches = st.tabs(
        ["📉 Record Consumption (FEFO)", "📦 Receive New Stock Batch", "🔍 Batch-Level Ledger"]
    )

    with tab_cons:
        with st.form("record_consumption_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                c_hosp = st.selectbox("Hospital", hospitals_df["name"].tolist(), key="cons_h")
            with c2:
                c_med = st.selectbox("Medicine", medicines_df["name"].tolist(), key="cons_m")
            with c3:
                c_qty = st.number_input("Quantity Consumed", min_value=1, max_value=5000, value=10)
            submitted = st.form_submit_button("Deduct Consumption (FEFO)")
            if submitted:
                try:
                    record_consumption(hosp_map[c_hosp], med_map[c_med], int(c_qty))
                    st.toast(f"Recorded {c_qty} units consumed at {c_hosp}", icon="📉")
                    st.success(f"Recorded {c_qty} units consumed at {c_hosp} using FEFO.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    with tab_add:
        with st.form("add_batch_form"):
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                a_hosp = st.selectbox("Hospital", hospitals_df["name"].tolist(), key="add_h")
            with c2:
                a_med = st.selectbox("Medicine", medicines_df["name"].tolist(), key="add_m")
            with c3:
                a_qty = st.number_input("Batch Quantity", min_value=1, max_value=10000, value=50)
            with c4:
                a_exp = st.date_input("Expiry Date", value=date.today() + timedelta(days=180))
            a_sup = st.text_input("Supplier Name", value="MedCore Pharma Distributors")
            add_sub = st.form_submit_button("Add Inventory Batch")
            if add_sub:
                try:
                    if a_exp <= date.today():
                        st.error("Expiry date must be in the future.")
                    else:
                        bid = add_inventory_batch(
                            hosp_map[a_hosp],
                            med_map[a_med],
                            int(a_qty),
                            a_exp.isoformat(),
                            supplier=a_sup.strip() or "Direct Restock",
                        )
                        st.toast(f"Added batch {bid}", icon="📦")
                        st.success(f"Added batch `{bid}` ({a_qty} units) to {a_hosp}.")
                        st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    with tab_batches:
        b_view = batches_df[batches_df["quantity"] > 0].merge(
            hospitals_df[["hospital_id", "name"]].rename(columns={"name": "Hospital"}),
            on="hospital_id",
            how="left",
        ).merge(
            medicines_df[["medicine_id", "name", "unit"]].rename(columns={"name": "Medicine"}),
            on="medicine_id",
            how="left",
        )
        if sel_hosp != "All Hospitals":
            b_view = b_view[b_view["Hospital"] == sel_hosp]
        st.dataframe(
            b_view[["batch_id", "Hospital", "Medicine", "quantity", "unit", "expiry_date", "supplier"]]
            .sort_values("expiry_date"),
            width="stretch",
            hide_index=True,
        )
