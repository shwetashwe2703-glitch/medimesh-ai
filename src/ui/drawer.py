"""Contextual right-side slide-over drawer system for MEDIMESH AI."""

from __future__ import annotations

from typing import Any, Dict

import plotly.graph_objects as go
import streamlit as st

from src.analytics import forecast_medicine_demand_series
from src.config import COLORS
from src.database import create_procurement_order, execute_redistribution_transfer
from src.ui.components import apply_command_theme


def open_drawer(kind: str, payload: Dict[str, Any]) -> None:
    """Open a contextual right-side drawer and persist it in session state."""
    st.session_state["drawer"] = {"kind": kind, "payload": payload}


def close_drawer() -> None:
    """Close the currently open drawer without disturbing page state."""
    st.session_state["drawer"] = None


def _kv_grid(items: list[tuple[str, str]]) -> None:
    cards = "".join(
        f'<div class="drawer-kv"><div class="drawer-kv-label">{k}</div>'
        f'<div class="drawer-kv-val">{v}</div></div>'
        for k, v in items
    )
    st.markdown(f'<div class="drawer-kv-grid">{cards}</div>', unsafe_allow_html=True)


def _drawer_header(title: str, subtitle: str, badge: str, badge_tone: str = "healthy") -> None:
    st.markdown(
        f"""
        <div class="drawer-header-box">
            <span class="badge badge-{badge_tone}">{badge}</span>
            <h3 style="margin:8px 0 4px 0; color:#F1F5F9; font-size:1.25rem;">{title}</h3>
            <div style="color:#94A3B8; font-size:0.84rem;">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_active_drawer(
    hospitals_df,
    medicines_df,
    intel_df,
    expiry_df,
    redist_df,
    proc_df,
    batches_df,
    consumption_df,
) -> None:
    """Render the active right-side slide-over drawer if one is open."""
    drawer = st.session_state.get("drawer")
    if not drawer:
        return

    kind = drawer.get("kind", "")
    payload = drawer.get("payload", {})

    # Click-outside backdrop button
    with st.container():
        st.markdown('<div class="drawer-backdrop-anchor"></div>', unsafe_allow_html=True)
        if st.button("Close Backdrop", key="drawer_backdrop_close_btn"):
            close_drawer()
            st.rerun()

    # Slide-over panel
    with st.container():
        st.markdown('<div class="drawer-panel-anchor"></div>', unsafe_allow_html=True)

        top_l, top_r = st.columns([3.5, 1.3])
        with top_l:
            st.caption("MEDIMESH CONTEXTUAL INSPECTOR")
        with top_r:
            if st.button("✕ Close", key="drawer_close_btn", width="stretch"):
                close_drawer()
                st.rerun()

        if kind == "stockout_risk":
            _render_stockout_drawer(payload, intel_df, consumption_df)
        elif kind == "medicine_detail":
            _render_medicine_drawer(payload, medicines_df, intel_df)
        elif kind == "hospital_inventory":
            _render_hospital_drawer(payload, hospitals_df, intel_df, batches_df)
        elif kind == "expiry_alert":
            _render_expiry_drawer(payload, expiry_df)
        elif kind == "redistribution_proposal":
            _render_redistribution_drawer(payload, redist_df)
        elif kind == "procurement_rec":
            _render_procurement_drawer(payload, proc_df)
        elif kind == "ai_decision":
            _render_ai_decision_drawer(payload)


def _render_stockout_drawer(payload: dict, intel_df, consumption_df) -> None:
    h_id = payload.get("hospital_id")
    m_id = payload.get("medicine_id")
    sub = intel_df[(intel_df["hospital_id"] == h_id) & (intel_df["medicine_id"] == m_id)]
    if sub.empty:
        st.warning("Record no longer available.")
        return
    r = sub.iloc[0]
    tone = "critical" if r["stock_status"] == "CRITICAL" else "warning"
    _drawer_header(
        f"{r['medicine_name']}",
        f"{r['hospital_name']} • {r['category']}",
        f"{r['stock_status']} • RISK {r['risk_score']}/100",
        tone,
    )
    _kv_grid(
        [
            ("Current Usable Stock", f"{r['usable_stock']} {r['unit']}"),
            ("ML Forecast ADC", f"{r['ml_forecast_adc']} / day"),
            ("Est. Days Remaining", f"{r['days_of_stock']} days"),
            ("Predicted Stockout", f"{r['predicted_stockout_date']}"),
            ("Safety Stock Buffer", f"{r['safety_stock_units']} {r['unit']}"),
            ("Supplier Lead Time", f"{r['effective_lead_time_days']} days"),
        ]
    )
    if r["stockout_before_lead_time"]:
        st.error(
            f"Lead-Time Breach: Stock ({r['days_of_stock']}d) depletes before supplier delivery "
            f"({r['effective_lead_time_days']}d). Prioritize internal mesh transfer."
        )
    else:
        st.info("Recommended Action: Schedule replenishment before crossing reorder point.")

    st.markdown(
        f'<div class="math-box">∑ {r["usable_stock"]} {r["unit"]} ÷ {r["ml_forecast_adc"]}/day '
        f'= {r["days_of_stock"]} days (Trend: {r["trend_direction"]})</div>',
        unsafe_allow_html=True,
    )

    series = forecast_medicine_demand_series(consumption_df, h_id, m_id, horizon_days=14)
    if not series.empty:
        fig = go.Figure()
        hist = series[series["segment"] == "Historical"].tail(21)
        fut = series[series["segment"] == "Forecast"]
        fig.add_trace(
            go.Scatter(x=hist["date"], y=hist["actual"], name="Actual", line=dict(color=COLORS["cyan"], width=2))
        )
        fig.add_trace(
            go.Scatter(x=fut["date"], y=fut["forecast"], name="ML Forecast", line=dict(color=COLORS["teal"], width=2.5))
        )
        apply_command_theme(fig, height=230)
        fig.update_layout(title="21d History + 14d ML Forecast", margin=dict(l=12, r=12, t=36, b=16))
        st.plotly_chart(fig, width="stretch")


def _render_medicine_drawer(payload: dict, medicines_df, intel_df) -> None:
    m_id = payload.get("medicine_id")
    m_sub = medicines_df[medicines_df["medicine_id"] == m_id]
    if m_sub.empty:
        st.warning("Medicine not found.")
        return
    m = m_sub.iloc[0]
    net = intel_df[intel_df["medicine_id"] == m_id]
    total_stock = int(net["usable_stock"].sum())
    total_adc = round(float(net["ml_forecast_adc"].sum()), 1)

    _drawer_header(
        m["name"],
        f"{m['generic_name']} • {m['category']}",
        f"CRITICALITY {m['criticality_score']}/10",
        "surplus",
    )
    _kv_grid(
        [
            ("Network Total Stock", f"{total_stock:,} {m['unit']}"),
            ("Network Demand", f"{total_adc}/day"),
            ("Unit Cost", f"${m['unit_cost_usd']:.2f}"),
            ("Lead Time", f"{m['lead_time_days']} days"),
            ("Cold Chain", "Required ❄️" if m["cold_chain_required"] else "Ambient"),
            ("Facilities Stocked", f"{len(net)} hospitals"),
        ]
    )
    st.markdown("**Facility-by-Facility Stock Position**")
    st.dataframe(
        net[["hospital_name", "usable_stock", "days_of_stock", "stock_status"]].rename(
            columns={"hospital_name": "Hospital", "usable_stock": "Stock", "days_of_stock": "Days", "stock_status": "Status"}
        ),
        width="stretch",
        hide_index=True,
    )


def _render_hospital_drawer(payload: dict, hospitals_df, intel_df, batches_df) -> None:
    h_id = payload.get("hospital_id")
    h_sub = hospitals_df[hospitals_df["hospital_id"] == h_id]
    if h_sub.empty:
        st.warning("Hospital not found.")
        return
    h = h_sub.iloc[0]
    h_intel = intel_df[intel_df["hospital_id"] == h_id]
    crit_n = int((h_intel["stock_status"] == "CRITICAL").sum())
    surp_n = int((h_intel["stock_status"] == "SURPLUS").sum())
    val = float(h_intel["inventory_value_usd"].sum())

    _drawer_header(
        h["name"],
        f"{h['facility_type']} • {h['city']}, {h['region']}",
        "COLD-CHAIN CAPABLE" if h["cold_chain_capable"] else "AMBIENT ONLY",
        "healthy" if crit_n == 0 else "critical",
    )
    _kv_grid(
        [
            ("Bed Capacity", f"{h['bed_capacity']} beds"),
            ("Inventory Value", f"${val:,.0f}"),
            ("Critical Shortages", f"{crit_n} items"),
            ("Surplus Items", f"{surp_n} items"),
        ]
    )
    st.markdown("**Top Priority Medicines at Facility**")
    st.dataframe(
        h_intel[["medicine_name", "usable_stock", "days_of_stock", "stock_status"]].head(8).rename(
            columns={"medicine_name": "Medicine", "usable_stock": "Stock", "days_of_stock": "Days", "stock_status": "Status"}
        ),
        width="stretch",
        hide_index=True,
    )


def _render_expiry_drawer(payload: dict, expiry_df) -> None:
    b_id = payload.get("batch_id")
    sub = expiry_df[expiry_df["batch_id"] == b_id]
    if sub.empty:
        st.warning("Batch not found.")
        return
    r = sub.iloc[0]
    tone = "critical" if r["expiry_risk"] in ("EXPIRED", "CRITICAL") else "warning"
    _drawer_header(
        f"Batch {r['batch_id']} — {r['medicine_name']}",
        f"{r['hospital_name']} • Supplier: {r['supplier']}",
        f"{r['expiry_risk']} ({r['days_to_expiry']}d LEFT)",
        tone,
    )
    _kv_grid(
        [
            ("Batch Quantity", f"{r['quantity']} {r['unit']}"),
            ("Expiry Date", f"{r['expiry_date']}"),
            ("Facility ADC", f"{r['facility_adc']}/day"),
            ("Projected Wastage", f"{r['projected_wastage_units']} {r['unit']}"),
            ("Wastage Value at Risk", f"${r['wastage_value_usd']:,.2f}"),
            ("Total Batch Value", f"${r['batch_value_usd']:,.2f}"),
        ]
    )
    st.markdown(
        f'<div class="math-box">∑ Projected Waste = max(0, {r["quantity"]} - floor({r["facility_adc"]}/d × {max(0, r["days_to_expiry"])}d)) = {r["projected_wastage_units"]} {r["unit"]}</div>',
        unsafe_allow_html=True,
    )
    st.info(
        "Recommended Action: Enforce strict FEFO dispensing immediately and evaluate "
        "Smart Redistribution to a high-consumption trauma hub if excess remains."
    )


def _render_redistribution_drawer(payload: dict, redist_df) -> None:
    b_id = payload.get("batch_id")
    to_h = payload.get("to_hospital_id")
    sub = redist_df[(redist_df["batch_id"] == b_id) & (redist_df["to_hospital_id"] == to_h)]
    if sub.empty:
        st.success("This transfer has already been executed or is no longer needed.")
        return
    r = sub.iloc[0]
    tone = "critical" if r["priority"] == "URGENT" else "warning"
    _drawer_header(
        f"Transfer {r['recommended_qty']} {r['unit']} — {r['medicine_name']}",
        f"{r['from_hospital_name']} → {r['to_hospital_name']}",
        f"{r['priority']} • PENDING HUMAN APPROVAL",
        tone,
    )
    _kv_grid(
        [
            ("Donor Hospital", r["from_hospital_name"]),
            ("Receiving Hospital", r["to_hospital_name"]),
            ("Donor DOS (Before → After)", f"{r['donor_dos_before']}d → {r['donor_dos_after']}d"),
            ("Recipient DOS (Before → After)", f"{r['recipient_dos_before']}d → {r['recipient_dos_after']}d"),
            ("Batch & Expiry", f"{r['batch_id']} ({r['days_to_expiry']}d left)"),
            ("Transit Time & Distance", f"{r['transit_hours']}h ({r['distance_km']} km)"),
            ("Logistics Cost", f"${r['estimated_cost_usd']:,.2f}"),
            ("Expiry Wastage Saved", f"${r['wastage_saved_usd']:,.2f}"),
        ]
    )
    st.write(r["rationale"])
    st.markdown(
        "<div class='math-box'>∑ Safety Constraint Verified: Donor remains ≥ 14d buffer (7d safety + 7d cushion) "
        "and batch arrives with ≥ 7d usable shelf life.</div>",
        unsafe_allow_html=True,
    )
    if st.button("✅ Approve & Execute Transfer", type="primary", key="drawer_exec_trf", width="stretch"):
        try:
            with st.spinner("Executing atomic FEFO transfer..."):
                txn_id = execute_redistribution_transfer(
                    from_hospital_id=r["from_hospital_id"],
                    to_hospital_id=r["to_hospital_id"],
                    medicine_id=r["medicine_id"],
                    batch_id=r["batch_id"],
                    quantity=int(r["recommended_qty"]),
                    distance_km=float(r["distance_km"]),
                    transit_hours=float(r["transit_hours"]),
                    estimated_cost_usd=float(r["estimated_cost_usd"]),
                    rationale=r["rationale"],
                )
            st.toast(f"Transfer {txn_id} executed!", icon="✅")
            close_drawer()
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def _render_procurement_drawer(payload: dict, proc_df) -> None:
    h_id = payload.get("hospital_id")
    m_id = payload.get("medicine_id")
    sub = proc_df[(proc_df["hospital_id"] == h_id) & (proc_df["medicine_id"] == m_id)]
    if sub.empty:
        st.success("Order already issued or stock is above reorder point.")
        return
    r = sub.iloc[0]
    tone = "critical" if r["urgency"] == "EMERGENCY" else "warning"
    _drawer_header(
        f"PO Proposal: {r['medicine_name']}",
        f"{r['hospital_name']} • {r['category']}",
        f"{r['urgency']} PROCUREMENT",
        tone,
    )
    _kv_grid(
        [
            ("Recommended Order Qty", f"{r['recommended_order_qty']} {r['unit']}"),
            ("Estimated Cost", f"${r['estimated_cost_usd']:,.2f}"),
            ("On-Hand Stock", f"{r['on_hand_stock']} {r['unit']}"),
            ("Inbound Transfer Offset", f"{r['inbound_transfer_qty']} {r['unit']}"),
            ("Reorder Point", f"{r['reorder_point_units']} {r['unit']}"),
            ("Supplier Lead Time", f"{r['lead_time_days']} days"),
        ]
    )
    st.markdown(f'<div class="math-box">∑ {r["calculation_formula"]}</div>', unsafe_allow_html=True)
    if st.button("📦 Approve & Issue Purchase Order", type="primary", key="drawer_issue_po", width="stretch"):
        try:
            with st.spinner("Issuing Purchase Order..."):
                po_id = create_procurement_order(
                    hospital_id=r["hospital_id"],
                    medicine_id=r["medicine_id"],
                    quantity=int(r["recommended_order_qty"]),
                    unit_cost_usd=float(r["unit_cost_usd"]),
                    lead_time_days=int(r["lead_time_days"]),
                    urgency=r["urgency"],
                )
            st.toast(f"Purchase Order {po_id} issued!", icon="📦")
            close_drawer()
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def _render_ai_decision_drawer(payload: dict) -> None:
    sev = payload.get("severity", "INFO")
    tone = "critical" if sev == "CRITICAL" else "warning"
    _drawer_header(
        payload.get("title", "AI Decision"),
        f"Decision Type: {payload.get('type', 'ADVISORY')}",
        sev,
        tone,
    )
    st.markdown(payload.get("summary", ""))
    st.markdown(f'<div class="math-box">∑ {payload.get("math", "")}</div>', unsafe_allow_html=True)
