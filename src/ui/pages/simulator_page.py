"""Page 7: What-If Simulation Laboratory."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.config import COLORS
from src.simulator import run_what_if_simulation
from src.ui.components import apply_command_theme, render_kpi_card, render_page_header


def render(hospitals_df, medicines_df, batches_df, consumption_df, distance_matrix) -> None:
    render_page_header(
        "What-If Simulation Laboratory",
        "Stress-test network resilience against demand surges, supplier delays & facility outages",
        badge_text="DIGITAL TWIN SANDBOX",
    )

    with st.container():
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1:
            demand_spike = st.slider("Demand Surge / Drop (%)", min_value=-30, max_value=150, value=35, step=5)
        with c2:
            lead_delay = st.slider("Lead-Time Delay (Days)", min_value=0, max_value=14, value=3, step=1)
        with c3:
            cats = ["ALL"] + sorted(medicines_df["category"].unique().tolist())
            target_cat = st.selectbox("Affected Category", cats)
        with c4:
            sim_h_opts = ["ALL"] + hospitals_df["hospital_id"].tolist()
            sim_h_names = {"ALL": "All Hospitals", **dict(zip(hospitals_df["hospital_id"], hospitals_df["name"]))}
            target_hosp = st.selectbox("Affected Hospital", sim_h_opts, format_func=lambda x: sim_h_names[x])
        with c5:
            hosp_opts = ["NONE"] + hospitals_df["hospital_id"].tolist()
            hosp_names = {"NONE": "None (All Donors Online)", **dict(zip(hospitals_df["hospital_id"], hospitals_df["name"]))}
            blocked_hosp = st.selectbox("Blocked Donor", hosp_opts, format_func=lambda x: hosp_names[x])

    with st.spinner("Running digital twin simulation..."):
        res = run_what_if_simulation(
            hospitals_df=hospitals_df,
            medicines_df=medicines_df,
            batches_df=batches_df,
            consumption_df=consumption_df,
            distance_matrix=distance_matrix,
            demand_spike_pct=float(demand_spike),
            lead_time_delay_days=int(lead_delay),
            target_category=target_cat,
            target_hospital_id=target_hosp,
            blocked_donor_hospital_id=blocked_hosp,
        )

    base = res["baseline_summary"]
    sim = res["simulated_summary"]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        diff_c = sim["critical_count"] - base["critical_count"]
        render_kpi_card("Critical Shortages", f"{sim['critical_count']}", f"Baseline: {base['critical_count']} ({diff_c:+d})", "red", "▲" if diff_c > 0 else "●", "down" if diff_c > 0 else "up")
    with k2:
        diff_dos = round(sim["avg_dos"] - base["avg_dos"], 1)
        render_kpi_card("Avg Days of Stock", f"{sim['avg_dos']}d", f"Baseline: {base['avg_dos']}d ({diff_dos:+.1f}d)", "cyan", "↘" if diff_dos < 0 else "↗", "warn" if diff_dos < 0 else "up")
    with k3:
        diff_lt = sim["stockout_before_lt_count"] - base["stockout_before_lt_count"]
        render_kpi_card("Lead-Time Breaches", f"{sim['stockout_before_lt_count']}", f"Baseline: {base['stockout_before_lt_count']} ({diff_lt:+d})", "amber")
    with k4:
        diff_cost = sim["proc_cost_usd"] - base["proc_cost_usd"]
        render_kpi_card("Required PO Budget", f"${sim['proc_cost_usd']:,.0f}", f"Delta: ${diff_cost:+,.0f}", "teal")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    metrics = ["Critical Items", "Warning Items", "Lead-Time Breaches", "Redistribution Transfers"]
    base_vals = [base["critical_count"], base["warning_count"], base["stockout_before_lt_count"], base["redist_transfers"]]
    sim_vals = [sim["critical_count"], sim["warning_count"], sim["stockout_before_lt_count"], sim["redist_transfers"]]

    fig = go.Figure(
        data=[
            go.Bar(name="Baseline", x=metrics, y=base_vals, marker_color=COLORS["cyan"]),
            go.Bar(name="Simulated Stress", x=metrics, y=sim_vals, marker_color=COLORS["coral"]),
        ]
    )
    fig.update_layout(barmode="group", title="Baseline vs. Simulated Network Impact")
    apply_command_theme(fig, height=340)
    st.plotly_chart(fig, width="stretch")
    st.caption(
        f"Chart Summary: Baseline vs. Simulated stress ({demand_spike:+d}% demand, +{lead_delay}d delay): "
        f"Critical items change from {base['critical_count']} to {sim['critical_count']}; "
        f"lead-time breaches change from {base['stockout_before_lt_count']} to {sim['stockout_before_lt_count']}."
    )

    st.subheader("Most Impacted Positions Under Simulated Scenario")
    sim_intel = res["simulated_intel"]
    base_intel = res["baseline_intel"][["hospital_id", "medicine_id", "days_of_stock"]].rename(
        columns={"days_of_stock": "baseline_dos"}
    )
    merged = sim_intel.merge(base_intel, on=["hospital_id", "medicine_id"], how="left")
    merged["dos_change"] = (merged["days_of_stock"] - merged["baseline_dos"]).round(1)
    st.dataframe(
        merged[
            [
                "hospital_name",
                "medicine_name",
                "usable_stock",
                "ml_forecast_adc",
                "baseline_dos",
                "days_of_stock",
                "dos_change",
                "stock_status",
            ]
        ].head(15).rename(
            columns={
                "hospital_name": "Hospital",
                "medicine_name": "Medicine",
                "usable_stock": "Stock",
                "ml_forecast_adc": "Sim ADC",
                "baseline_dos": "Base DOS (d)",
                "days_of_stock": "Sim DOS (d)",
                "dos_change": "Delta (d)",
                "stock_status": "Sim Status",
            }
        ),
        width="stretch",
        hide_index=True,
    )
