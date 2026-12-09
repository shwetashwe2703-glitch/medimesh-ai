"""Page 4: Medicine Expiry Intelligence."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.config import COLORS
from src.ui.components import apply_command_theme, render_kpi_card, render_page_header
from src.ui.drawer import open_drawer


def render(expiry_df) -> None:
    render_page_header(
        "Medicine Expiry Intelligence",
        "FEFO batch surveillance, shelf-life erosion tracking & wastage value prevention",
        badge_text="FEFO EXPIRY RADAR",
    )

    if expiry_df.empty:
        st.info("No active inventory batches found.")
        return

    crit_b = expiry_df[expiry_df["expiry_risk"] == "CRITICAL"]
    warn_b = expiry_df[expiry_df["expiry_risk"] == "WARNING"]
    total_waste_val = float(expiry_df["wastage_value_usd"].sum())
    crit_waste_val = float(crit_b["wastage_value_usd"].sum())

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Critical Batches (≤30d)", f"{len(crit_b)}", "Immediate FEFO / transfer", "red", "▲", "down")
    with c2:
        render_kpi_card("Warning Batches (31–60d)", f"{len(warn_b)}", "Monitor consumption rate", "amber", "◆", "warn")
    with c3:
        render_kpi_card("30d Wastage at Risk", f"${crit_waste_val:,.0f}", "Unconsumed before expiry", "red")
    with c4:
        render_kpi_card("Total Projected Wastage", f"${total_waste_val:,.0f}", "Across all active batches", "cyan")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # Contextual Expiry Alert Drawer selector
    at_risk = expiry_df[expiry_df["days_to_expiry"] <= 60].head(15)
    if not at_risk.empty:
        exp_labels = [
            f"[{r['expiry_risk']}] {r['batch_id']} — {r['medicine_name']} @ {r['hospital_name']} ({r['days_to_expiry']}d left | ${r['wastage_value_usd']:,.0f} risk)"
            for _, r in at_risk.iterrows()
        ]
        e_col, eb_col = st.columns([3.5, 1.3])
        with e_col:
            sel_exp_idx = st.selectbox("Select Expiring Batch to Inspect", range(len(exp_labels)), format_func=lambda i: exp_labels[i])
        with eb_col:
            st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
            if st.button("⏳ Inspect Expiry Alert", key="open_expiry_drawer_btn", width="stretch"):
                open_drawer("expiry_alert", {"batch_id": at_risk.iloc[sel_exp_idx]["batch_id"]})
                st.rerun()

    col1, col2 = st.columns([1.1, 1.0])
    with col1:
        risk_agg = expiry_df.groupby("expiry_risk", as_index=False)["wastage_value_usd"].sum()
        color_map = {
            "EXPIRED": COLORS["red"],
            "CRITICAL": COLORS["coral"],
            "WARNING": COLORS["amber"],
            "WATCH": COLORS["cyan"],
            "HEALTHY": COLORS["teal"],
        }
        fig = px.bar(
            risk_agg,
            x="expiry_risk",
            y="wastage_value_usd",
            color="expiry_risk",
            color_discrete_map=color_map,
            text_auto="$.2s",
        )
        apply_command_theme(fig, height=340)
        fig.update_layout(showlegend=False, title="Projected Wastage Value ($) by Expiry Tier", xaxis_title="Expiry Risk Tier", yaxis_title="Wastage Value ($)")
        st.plotly_chart(fig, width="stretch")
        st.caption(f"Chart Summary: Breakdown of ${total_waste_val:,.0f} total projected wastage across expiry risk tiers.")

    with col2:
        hosp_waste = (
            expiry_df.groupby("hospital_name", as_index=False)["wastage_value_usd"]
            .sum()
            .sort_values("wastage_value_usd", ascending=True)
        )
        fig2 = px.bar(
            hosp_waste,
            x="wastage_value_usd",
            y="hospital_name",
            orientation="h",
            color_discrete_sequence=[COLORS["cyan"]],
            text_auto="$.2s",
        )
        apply_command_theme(fig2, height=340)
        fig2.update_layout(title="Projected Expiry Wastage ($) by Facility", xaxis_title="Wastage Value ($)", yaxis_title="")
        st.plotly_chart(fig2, width="stretch")
        st.caption("Chart Summary: Horizontal comparison of projected expiry wastage value ($) by hospital.")

    st.subheader("Batch Expiry & Projected Wastage Ledger")
    st.caption("Transparent formula: `Projected Wastage = max(0, Batch Quantity - floor(Facility ADC × Days to Expiry))`")
    risk_filter = st.multiselect(
        "Filter Expiry Tiers",
        ["EXPIRED", "CRITICAL", "WARNING", "WATCH", "HEALTHY"],
        default=["EXPIRED", "CRITICAL", "WARNING", "WATCH"],
    )
    filtered = expiry_df[expiry_df["expiry_risk"].isin(risk_filter)] if risk_filter else expiry_df
    st.download_button(
        "⬇ Export Expiry Report (CSV)",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="medimesh_expiry_report.csv",
        mime="text/csv",
        key="dl_expiry_csv",
    )
    st.dataframe(
        filtered[
            [
                "batch_id",
                "hospital_name",
                "medicine_name",
                "quantity",
                "unit",
                "expiry_date",
                "days_to_expiry",
                "expiry_risk",
                "facility_adc",
                "projected_wastage_units",
                "wastage_value_usd",
            ]
        ].rename(
            columns={
                "batch_id": "Batch ID",
                "hospital_name": "Hospital",
                "medicine_name": "Medicine",
                "quantity": "Qty",
                "unit": "Unit",
                "expiry_date": "Expiry Date",
                "days_to_expiry": "Days Left",
                "expiry_risk": "Risk",
                "facility_adc": "Facility ADC",
                "projected_wastage_units": "Projected Waste",
                "wastage_value_usd": "Wastage ($)",
            }
        ),
        width="stretch",
        hide_index=True,
        height=340,
    )
