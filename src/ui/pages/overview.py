"""Page 1: Network Overview Dashboard."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import COLORS
from src.ui.components import apply_command_theme, render_kpi_card, render_page_header
from src.ui.drawer import open_drawer


def render(
    hospitals_df,
    medicines_df,
    intel_df,
    expiry_df,
    redist_df,
) -> None:
    render_page_header(
        "MEDIMESH AI — Network Command Overview",
        "Real-time multi-hospital supply intelligence, shortage telemetry & redistribution mesh",
        badge_text="SIMULATED DATASET • 6 HOSPITALS • 12 MEDICINES",
    )
    st.caption(
        "Demonstration Environment: All hospital inventories, consumption histories, and logistics routes are synthetic data (zero real patient information)."
    )

    total_val = float(intel_df["inventory_value_usd"].sum())
    crit_cnt = int((intel_df["stock_status"] == "CRITICAL").sum())
    warn_cnt = int((intel_df["stock_status"] == "WARNING").sum())
    exp_crit_val = (
        float(expiry_df[expiry_df["days_to_expiry"] <= 30]["wastage_value_usd"].sum())
        if not expiry_df.empty
        else 0.0
    )
    redist_cnt = len(redist_df) if redist_df is not None else 0
    redist_saved = float(redist_df["wastage_saved_usd"].sum()) if redist_cnt > 0 else 0.0
    readiness = max(0.0, round(100.0 - (crit_cnt * 4.5 + warn_cnt * 1.5), 1))

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Network Stock Value", f"${total_val:,.0f}", "Across 6 facilities", "cyan", "●", "up")
    with c2:
        render_kpi_card("Critical Shortages", f"{crit_cnt}", f"+{warn_cnt} in warning state", "red", "▲", "down" if crit_cnt > 0 else "up")
    with c3:
        render_kpi_card("30d Wastage Risk", f"${exp_crit_val:,.0f}", "Projected expiry loss", "amber", "◆", "warn")
    with c4:
        render_kpi_card("Smart Transfers", f"{redist_cnt}", f"Saves ${redist_saved:,.0f} expiry", "teal", "⇄", "up")
    with c5:
        render_kpi_card("Mesh Readiness", f"{readiness}%", "Composite resilience index", "green", "✓", "up" if readiness >= 70 else "warn")

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # Quick Critical Alert Strip with Slide-Over Drawer triggers
    crit_rows = intel_df[intel_df["stock_status"] == "CRITICAL"].head(4)
    if not crit_rows.empty:
        st.markdown("##### 🚨 Priority Stockout Alerts (Click to Inspect)")
        a_cols = st.columns(len(crit_rows))
        for idx, (_, row) in enumerate(crit_rows.iterrows()):
            with a_cols[idx]:
                if st.button(
                    f"CRITICAL: {row['medicine_name'].split()[0]} @ {row['hospital_name'].split()[0]} ({row['days_of_stock']}d)",
                    key=f"ov_alert_{row['hospital_id']}_{row['medicine_id']}",
                    help=f"Inspect stockout risk for {row['medicine_name']} at {row['hospital_name']} ({row['days_of_stock']} days left)",
                    width="stretch",
                ):
                    open_drawer(
                        "stockout_risk",
                        {"hospital_id": row["hospital_id"], "medicine_id": row["medicine_id"]},
                    )
                    st.rerun()

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    col_left, col_right = st.columns([1.25, 1.0])

    with col_left:
        hosp_stats = (
            intel_df.groupby("hospital_id", as_index=False)
            .agg(
                critical_items=("stock_status", lambda s: int((s == "CRITICAL").sum())),
                surplus_items=("stock_status", lambda s: int((s == "SURPLUS").sum())),
                avg_dos=("days_of_stock", "mean"),
            )
        )
        h_map = hospitals_df.merge(hosp_stats, on="hospital_id", how="left")
        coord_lookup = h_map.set_index("hospital_id")[["latitude", "longitude", "name"]].to_dict("index")

        fig_net = go.Figure()

        h_ids = h_map["hospital_id"].tolist()
        for i in range(len(h_ids)):
            for j in range(i + 1, len(h_ids)):
                p1, p2 = coord_lookup[h_ids[i]], coord_lookup[h_ids[j]]
                fig_net.add_trace(
                    go.Scatter(
                        x=[p1["longitude"], p2["longitude"]],
                        y=[p1["latitude"], p2["latitude"]],
                        mode="lines",
                        line=dict(color="rgba(56, 189, 248, 0.14)", width=1),
                        hoverinfo="skip",
                        showlegend=False,
                    )
                )

        if redist_df is not None and not redist_df.empty:
            for row in redist_df.head(8).to_dict("records"):
                p1 = coord_lookup.get(row["from_hospital_id"])
                p2 = coord_lookup.get(row["to_hospital_id"])
                if p1 and p2:
                    fig_net.add_trace(
                        go.Scatter(
                            x=[p1["longitude"], p2["longitude"]],
                            y=[p1["latitude"], p2["latitude"]],
                            mode="lines",
                            line=dict(color=COLORS["teal"], width=2.5, dash="dot"),
                            hovertext=(
                                f"Transfer: {row['recommended_qty']} {row['unit']} "
                                f"{row['medicine_name']}<br>{p1['name']} → {p2['name']}"
                            ),
                            hoverinfo="text",
                            showlegend=False,
                        )
                    )

        node_colors = [
            COLORS["coral"] if c >= 2 else (COLORS["amber"] if c == 1 else COLORS["teal"])
            for c in h_map["critical_items"]
        ]
        fig_net.add_trace(
            go.Scatter(
                x=h_map["longitude"],
                y=h_map["latitude"],
                mode="markers+text",
                text=h_map["name"].apply(lambda n: n.split()[0] + " " + n.split()[1]),
                textposition="top center",
                marker=dict(
                    size=h_map["bed_capacity"] / 18 + 14,
                    color=node_colors,
                    line=dict(color="#F1F5F9", width=2),
                    opacity=0.95,
                ),
                customdata=h_map[["name", "facility_type", "bed_capacity", "critical_items", "surplus_items", "avg_dos"]],
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Type: %{customdata[1]} (%{customdata[2]} beds)<br>"
                    "Critical Shortages: %{customdata[3]}<br>"
                    "Surplus Items: %{customdata[4]}<br>"
                    "Avg Days of Stock: %{customdata[5]:.1f}d<extra></extra>"
                ),
                showlegend=False,
            )
        )
        fig_net.update_xaxes(title_text="Longitude", showgrid=True)
        fig_net.update_yaxes(title_text="Latitude", showgrid=True)
        apply_command_theme(fig_net, height=380)
        fig_net.update_layout(title="Regional Mesh Topology (Teal Dotted = Transfers)")
        st.plotly_chart(fig_net, width="stretch")
        st.caption(
            f"Chart Summary: Spatial network of {len(h_map)} hospitals; node size reflects bed capacity and "
            f"teal dotted lines highlight the top {min(8, redist_cnt)} recommended stock transfers."
        )

    with col_right:
        status_counts = (
            intel_df["stock_status"]
            .value_counts()
            .reindex(["CRITICAL", "WARNING", "HEALTHY", "SURPLUS"], fill_value=0)
            .reset_index()
        )
        status_counts.columns = ["Status", "Count"]
        color_map = {
            "CRITICAL": COLORS["coral"],
            "WARNING": COLORS["amber"],
            "HEALTHY": COLORS["teal"],
            "SURPLUS": COLORS["cyan"],
        }
        fig_bar = px.bar(
            status_counts,
            x="Status",
            y="Count",
            color="Status",
            color_discrete_map=color_map,
            text="Count",
        )
        fig_bar.update_traces(textposition="outside")
        apply_command_theme(fig_bar, height=380)
        fig_bar.update_layout(showlegend=False, title="Hospital-Medicine Positions by Risk Tier")
        st.plotly_chart(fig_bar, width="stretch")
        st.caption(
            f"Chart Summary: {crit_cnt} CRITICAL, {warn_cnt} WARNING, "
            f"{int((intel_df['stock_status'] == 'HEALTHY').sum())} HEALTHY, and "
            f"{int((intel_df['stock_status'] == 'SURPLUS').sum())} SURPLUS hospital-medicine positions."
        )

    st.subheader("Network Days-of-Stock Heatmap (Hospitals × Medicines)")
    pivot = intel_df.pivot(
        index="hospital_name", columns="medicine_name", values="days_of_stock"
    ).fillna(0)
    fig_heat = go.Figure(
        data=go.Heatmap(
            z=pivot.values,
            x=pivot.columns.tolist(),
            y=pivot.index.tolist(),
            colorscale=[
                [0.0, "#FB7185"],
                [0.18, "#F59E0B"],
                [0.45, "#10B981"],
                [1.0, "#00E5C3"],
            ],
            zmin=0,
            zmax=45,
            text=pivot.values.round(1),
            texttemplate="%{text}d",
            hovertemplate="<b>%{y}</b><br>%{x}<br>Days of Stock: %{z:.1f}d<extra></extra>",
        )
    )
    apply_command_theme(fig_heat, height=340)
    fig_heat.update_layout(xaxis_tickangle=-25, margin=dict(l=20, r=20, t=24, b=64))
    st.plotly_chart(fig_heat, width="stretch")
    st.caption(
        "Chart Summary: Days of stock remaining across every hospital (rows) and medicine (columns). "
        "Coral indicates <5 days (critical), amber 5–10 days, green/teal >10 days."
    )
