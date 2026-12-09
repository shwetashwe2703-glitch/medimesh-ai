"""Page 6: Intelligent Procurement Planner."""

from __future__ import annotations

from datetime import date, timedelta

import plotly.express as px
import streamlit as st

from src.config import COLORS
from src.database import create_procurement_order, receive_procurement_order
from src.ui.components import apply_command_theme, render_kpi_card, render_page_header
from src.ui.drawer import open_drawer


def render(proc_df, orders_df) -> None:
    render_page_header(
        "Intelligent Procurement Planner",
        "Lead-time & transfer-aware purchase order optimization with transparent math",
        badge_text="ROP + EOQ ENGINE",
    )

    if proc_df is None or proc_df.empty:
        st.success("No external procurement orders required — all items exceed their reorder points.")
    else:
        emerg = proc_df[proc_df["urgency"] == "EMERGENCY"]
        total_budget = float(proc_df["estimated_cost_usd"].sum())
        inbound_offset = int(proc_df["inbound_transfer_qty"].sum())

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Recommended POs", f"{len(proc_df)}", "Below reorder point", "cyan")
        with c2:
            render_kpi_card("Emergency POs", f"{len(emerg)}", "Stockout < supplier lead time", "red", "▲", "down")
        with c3:
            render_kpi_card("Estimated PO Budget", f"${total_budget:,.0f}", "Net of internal transfers", "amber")
        with c4:
            render_kpi_card("Transfer Offset", f"{inbound_offset:,} units", "Avoided duplicate buying", "teal", "✓", "up")

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

        fig = px.bar(
            proc_df.head(15),
            x="medicine_name",
            y="estimated_cost_usd",
            color="urgency",
            color_discrete_map={
                "EMERGENCY": COLORS["coral"],
                "HIGH": COLORS["amber"],
                "ROUTINE": COLORS["cyan"],
            },
            hover_data=["hospital_name", "recommended_order_qty", "lead_time_days"],
        )
        apply_command_theme(fig, height=320)
        fig.update_layout(title="Top Procurement Spend ($) by Medicine & Urgency", xaxis_title="", yaxis_title="Estimated Cost ($)")
        st.plotly_chart(fig, width="stretch")

        st.subheader("Recommended Purchase Orders")
        st.download_button(
            "⬇ Export Procurement Plan (CSV)",
            data=proc_df.to_csv(index=False).encode("utf-8"),
            file_name="medimesh_procurement_plan.csv",
            mime="text/csv",
            key="dl_proc_csv",
        )
        st.dataframe(
            proc_df[
                [
                    "urgency",
                    "hospital_name",
                    "medicine_name",
                    "on_hand_stock",
                    "inbound_transfer_qty",
                    "open_po_qty",
                    "reorder_point_units",
                    "lead_time_days",
                    "recommended_order_qty",
                    "unit",
                    "estimated_cost_usd",
                ]
            ].rename(
                columns={
                    "urgency": "Urgency",
                    "hospital_name": "Hospital",
                    "medicine_name": "Medicine",
                    "on_hand_stock": "On Hand",
                    "inbound_transfer_qty": "Inbound Trf",
                    "open_po_qty": "Open PO",
                    "reorder_point_units": "Reorder Pt",
                    "lead_time_days": "Lead Time (d)",
                    "recommended_order_qty": "Order Qty",
                    "unit": "Unit",
                    "estimated_cost_usd": "Cost ($)",
                }
            ),
            width="stretch",
            hide_index=True,
            height=300,
        )

        st.subheader("Inspect & Issue Purchase Order")
        po_options = [
            f"[{r['urgency']}] {r['hospital_name']} — {r['medicine_name']} ({r['recommended_order_qty']} {r['unit']} | ${r['estimated_cost_usd']:,.2f})"
            for _, r in proc_df.iterrows()
        ]
        sel_idx = st.selectbox("Select Recommended Order", range(len(po_options)), format_func=lambda i: po_options[i])
        sel_row = proc_df.iloc[sel_idx]
        st.code(sel_row["calculation_formula"], language="text")

        b1, b2 = st.columns(2)
        with b1:
            if st.button("🔍 Inspect PO Breakdown in Drawer", width="stretch"):
                open_drawer(
                    "procurement_rec",
                    {"hospital_id": sel_row["hospital_id"], "medicine_id": sel_row["medicine_id"]},
                )
                st.rerun()
        with b2:
            if st.button("📦 Approve & Issue Purchase Order", type="primary", width="stretch"):
                try:
                    with st.spinner("Issuing Purchase Order..."):
                        po_id = create_procurement_order(
                            hospital_id=sel_row["hospital_id"],
                            medicine_id=sel_row["medicine_id"],
                            quantity=int(sel_row["recommended_order_qty"]),
                            unit_cost_usd=float(sel_row["unit_cost_usd"]),
                            lead_time_days=int(sel_row["lead_time_days"]),
                            urgency=sel_row["urgency"],
                        )
                    st.toast(f"Purchase Order {po_id} issued!", icon="📦")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    st.markdown("---")
    st.subheader("Active Purchase Orders Ledger & Fulfillment")
    if orders_df is not None and not orders_df.empty:
        st.dataframe(orders_df.sort_values("created_at", ascending=False), width="stretch", hide_index=True)

        open_orders = orders_df[orders_df["status"] == "ORDERED"]
        if not open_orders.empty:
            st.markdown("##### 📥 Receive Open Purchase Order into Inventory")
            po_opts = [
                f"{r['order_id']} — {r['hospital_id']} | {r['medicine_id']} ({r['quantity']} units, ETA {r['expected_delivery_date']})"
                for _, r in open_orders.iterrows()
            ]
            r_col1, r_col2, r_col3 = st.columns([2.5, 1.2, 1.3])
            with r_col1:
                sel_po_idx = st.selectbox(
                    "Select Open PO to Receive",
                    range(len(po_opts)),
                    format_func=lambda i: po_opts[i],
                    key="recv_po_select",
                )
            with r_col2:
                recv_exp = st.date_input(
                    "Batch Expiry Date",
                    value=date.today() + timedelta(days=365),
                    key="recv_po_exp",
                )
            with r_col3:
                st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
                if st.button("✅ Mark PO Received", key="btn_recv_po", type="primary", width="stretch"):
                    target_po_id = open_orders.iloc[sel_po_idx]["order_id"]
                    try:
                        batch_id = receive_procurement_order(
                            order_id=target_po_id,
                            expiry_date=recv_exp.isoformat(),
                        )
                        st.toast(f"PO {target_po_id} received → Batch {batch_id} added!", icon="✅")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
    else:
        st.caption("No purchase orders issued yet.")
