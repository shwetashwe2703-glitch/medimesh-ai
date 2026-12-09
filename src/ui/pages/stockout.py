"""Page 3: Predictive Stockout Intelligence."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.analytics import evaluate_demand_forecasting, forecast_medicine_demand_series
from src.config import COLORS
from src.database import get_db_revision
from src.ui.components import apply_command_theme, render_kpi_card, render_page_header
from src.ui.drawer import open_drawer


@st.cache_data(show_spinner=False)
def _cached_forecast_evaluation(db_rev: str, consumption_df, holdout_days: int = 14):
    _ = db_rev
    return evaluate_demand_forecasting(consumption_df, holdout_days=holdout_days)


def render(intel_df, consumption_df) -> None:
    render_page_header(
        "Predictive Stockout Intelligence",
        "Scikit-learn Ridge demand trend forecasting & lead-time stockout risk detection",
        badge_text="ML DEMAND ENGINE",
    )

    crit_df = intel_df[intel_df["stock_status"] == "CRITICAL"]
    lead_breach = intel_df[intel_df["stockout_before_lead_time"]]
    rising_df = intel_df[intel_df["trend_direction"] == "Rising"]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Critical (<5 Days)", f"{len(crit_df)}", "Immediate intervention", "red", "▲", "down")
    with c2:
        render_kpi_card("Lead-Time Breaches", f"{len(lead_breach)}", "Stocks out before delivery", "amber", "⏱", "warn")
    with c3:
        render_kpi_card("Rising Demand Signals", f"{len(rising_df)}", "ML slope > +0.8%/day", "cyan", "↗", "warn")
    with c4:
        min_dos = float(intel_df["days_of_stock"].min()) if not intel_df.empty else 0.0
        render_kpi_card("Lowest Coverage", f"{min_dos:.1f}d", "Shortest runway in network", "teal")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # Interactive Stockout Drawer Inspector
    top_risk = intel_df.head(15)
    risk_labels = [
        f"[{r['stock_status']}] {r['hospital_name']} — {r['medicine_name']} ({r['days_of_stock']}d left)"
        for _, r in top_risk.iterrows()
    ]
    sel_col, btn_col = st.columns([3.5, 1.3])
    with sel_col:
        sel_risk_idx = st.selectbox("Select Stockout Alert to Explain", range(len(risk_labels)), format_func=lambda i: risk_labels[i])
    with btn_col:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        if st.button("🔍 Explain Stockout Risk", key="open_stockout_drawer_btn", width="stretch"):
            r_sel = top_risk.iloc[sel_risk_idx]
            open_drawer("stockout_risk", {"hospital_id": r_sel["hospital_id"], "medicine_id": r_sel["medicine_id"]})
            st.rerun()

    st.subheader("Stockout Risk Watchlist")
    risk_cols = [
        "hospital_name",
        "medicine_name",
        "usable_stock",
        "adc_30d",
        "ml_forecast_adc",
        "trend_direction",
        "days_of_stock",
        "effective_lead_time_days",
        "predicted_stockout_date",
        "stockout_before_lead_time",
        "risk_score",
        "stock_status",
    ]
    st.dataframe(
        intel_df[risk_cols].head(20).rename(
            columns={
                "hospital_name": "Hospital",
                "medicine_name": "Medicine",
                "usable_stock": "Stock",
                "adc_30d": "30d ADC",
                "ml_forecast_adc": "ML Forecast ADC",
                "trend_direction": "Trend",
                "days_of_stock": "Days Left",
                "effective_lead_time_days": "Lead Time (d)",
                "predicted_stockout_date": "Est. Stockout",
                "stockout_before_lead_time": "Breaches LT?",
                "risk_score": "Risk /100",
                "stock_status": "Status",
            }
        ),
        width="stretch",
        hide_index=True,
        height=310,
    )

    st.markdown("---")
    st.subheader("Interactive ML Consumption Forecast Explorer")

    col1, col2 = st.columns(2)
    with col1:
        hosp_name = st.selectbox("Select Hospital", intel_df["hospital_name"].unique().tolist())
    sub_h = intel_df[intel_df["hospital_name"] == hosp_name]
    with col2:
        med_name = st.selectbox("Select Medicine", sub_h["medicine_name"].unique().tolist())

    row = sub_h[sub_h["medicine_name"] == med_name].iloc[0]
    series = forecast_medicine_demand_series(
        consumption_df, row["hospital_id"], row["medicine_id"], horizon_days=21
    )

    if not series.empty:
        fig = go.Figure()
        hist = series[series["segment"] == "Historical"]
        fut = series[series["segment"] == "Forecast"]

        fig.add_trace(
            go.Scatter(
                x=hist["date"],
                y=hist["actual"],
                mode="markers+lines",
                name="Actual Daily Consumption",
                line=dict(color="rgba(56, 189, 248, 0.6)", width=1.6),
                marker=dict(size=5, color=COLORS["cyan"]),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=fut["date"],
                y=fut["upper_bound"],
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=fut["date"],
                y=fut["lower_bound"],
                mode="lines",
                fill="tonexty",
                fillcolor="rgba(0, 229, 195, 0.14)",
                line=dict(width=0),
                name="80% Forecast Confidence Band",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=fut["date"],
                y=fut["forecast"],
                mode="lines",
                name="ML Trend Forecast (21d)",
                line=dict(color=COLORS["teal"], width=3),
            )
        )
        apply_command_theme(fig, height=350)
        fig.update_layout(title=f"60-Day Consumption & 21-Day ML Forecast — {med_name} @ {hosp_name}")
        st.plotly_chart(fig, width="stretch")
        st.caption(
            f"Chart Summary: 60-day actual daily consumption for {med_name} at {hosp_name} with a 21-day "
            f"Ridge regression trend forecast (ML ADC: {row['ml_forecast_adc']}/day, Trend: {row['trend_direction']})."
        )

    st.info(
        f"**Transparent Calculation:** On-hand usable stock = **{row['usable_stock']} {row['unit']}** | "
        f"ML Forecast ADC = **{row['ml_forecast_adc']} {row['unit']}/day** "
        f"(30d avg: {row['adc_30d']}/day, Trend: {row['trend_direction']}) | "
        f"Days Remaining = `{row['usable_stock']} ÷ {row['ml_forecast_adc']}` = "
        f"**{row['days_of_stock']} days** (Predicted Stockout: **{row['predicted_stockout_date']}**)."
    )

    st.markdown("---")
    st.subheader("ML Model Holdout Evaluation (Time-Based Backtest)")
    eval_res = _cached_forecast_evaluation(get_db_revision(), consumption_df, holdout_days=14)
    ev = eval_res["summary"]
    e1, e2, e3, e4 = st.columns(4)
    with e1:
        render_kpi_card("Series Evaluated", f"{ev['series_evaluated']}", f"{ev['holdout_days']}-day holdout split", "teal")
    with e2:
        render_kpi_card("Mean Absolute Error", f"{ev['mean_mae']} units/d", "Avg |Actual − Predicted|", "cyan")
    with e3:
        render_kpi_card("Root Mean Sq Error", f"{ev['mean_rmse']} units/d", "Penalizes large spikes", "amber")
    with e4:
        render_kpi_card("Mean Abs % Error", f"{ev['mean_mape']}%", "Computed on non-zero demand days", "green")

    st.caption(
        "Methodology: For each hospital-medicine series, Ridge Regression (`alpha=10.0`) is trained on the "
        "earlier historical window and evaluated out-of-sample on the most recent 14 days. "
        "MAPE excludes zero-demand days to avoid division by zero."
    )
