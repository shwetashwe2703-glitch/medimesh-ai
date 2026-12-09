"""Page 5: Smart Redistribution Optimizer."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.config import COLORS
from src.database import execute_redistribution_transfer
from src.ui.components import (
    apply_command_theme,
    render_decision_card,
    render_kpi_card,
    render_page_header,
)
from src.ui.drawer import open_drawer


def render(redist_df, transfer_logs_df) -> None:
    render_page_header(
        "Smart Redistribution Optimizer",
        "Safety-stock, expiry & transit-time constrained inter-hospital stock rebalancing",
        badge_text="FEFO + SAFETY GUARDED",
    )

    if redist_df is None or redist_df.empty:
        st.success("All hospital facilities are balanced — no urgent internal transfers needed.")
    else:
        total_qty = int(redist_df["recommended_qty"].sum())
        total_saved = float(redist_df["wastage_saved_usd"].sum())
        total_cost = float(redist_df["estimated_cost_usd"].sum())
        total_val = float(redist_df["transfer_value_usd"].sum())

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_kpi_card("Recommended Transfers", f"{len(redist_df)}", f"{total_qty:,} total units", "teal", "⇄", "up")
        with c2:
            render_kpi_card("Stock Value Rebalanced", f"${total_val:,.0f}", "Zero new procurement needed", "cyan")
        with c3:
            render_kpi_card("Expiry Wastage Saved", f"${total_saved:,.0f}", "Near-expiry batches rescued", "green", "✓", "up")
        with c4:
            render_kpi_card("Est. Logistics Cost", f"${total_cost:,.0f}", "Cold-chain & distance based", "amber")

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

        fig = px.bar(
            redist_df,
            x="medicine_name",
            y="recommended_qty",
            color="priority",
            color_discrete_map={"URGENT": COLORS["coral"], "RECOMMENDED": COLORS["teal"]},
            hover_data=["from_hospital_name", "to_hospital_name", "transit_hours", "wastage_saved_usd"],
            text="recommended_qty",
        )
        apply_command_theme(fig, height=320)
        fig.update_layout(title="Recommended Transfer Quantities by Medicine & Priority", xaxis_title="", yaxis_title="Units")
        st.plotly_chart(fig, width="stretch")

        st.subheader("Actionable Transfer Proposals (Inspect or Execute)")
        st.download_button(
            "⬇ Export Redistribution Proposals (CSV)",
            data=redist_df.to_csv(index=False).encode("utf-8"),
            file_name="medimesh_redistribution_proposals.csv",
            mime="text/csv",
            key="dl_redist_csv",
        )
        for idx, row in redist_df.iterrows():
            with st.container():
                col_card, col_btn = st.columns([4.2, 1.3])
                with col_card:
                    render_decision_card(
                        severity="CRITICAL" if row["priority"] == "URGENT" else "WARNING",
                        tag=f"BATCH {row['batch_id']}",
                        title=(
                            f"{row['recommended_qty']} {row['unit']} of {row['medicine_name']} | "
                            f"{row['from_hospital_name']} → {row['to_hospital_name']}"
                        ),
                        summary=row["rationale"],
                        math_formula=(
                            f"Recipient DOS: {row['recipient_dos_before']}d → {row['recipient_dos_after']}d | "
                            f"Donor DOS: {row['donor_dos_before']}d → {row['donor_dos_after']}d | "
                            f"Transit: {row['distance_km']} km ({row['transit_hours']}h) | "
                            f"Cost: ${row['estimated_cost_usd']:,.2f} | "
                            f"Wastage Saved: ${row['wastage_saved_usd']:,.2f}"
                        ),
                    )
                with col_btn:
                    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
                    if st.button("🔍 Review Proposal", key=f"rev_trf_{idx}_{row['batch_id']}", width="stretch"):
                        open_drawer(
                            "redistribution_proposal",
                            {"batch_id": row["batch_id"], "to_hospital_id": row["to_hospital_id"]},
                        )
                        st.rerun()
                    if st.button("⚡ Execute", key=f"exec_trf_{idx}_{row['batch_id']}", type="primary", width="stretch"):
                        try:
                            with st.spinner("Executing transfer..."):
                                txn_id = execute_redistribution_transfer(
                                    from_hospital_id=row["from_hospital_id"],
                                    to_hospital_id=row["to_hospital_id"],
                                    medicine_id=row["medicine_id"],
                                    batch_id=row["batch_id"],
                                    quantity=int(row["recommended_qty"]),
                                    distance_km=float(row["distance_km"]),
                                    transit_hours=float(row["transit_hours"]),
                                    estimated_cost_usd=float(row["estimated_cost_usd"]),
                                    rationale=row["rationale"],
                                )
                            st.toast(f"Transfer {txn_id} executed!", icon="✅")
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))

    st.markdown("---")
    st.subheader("Executed Transfer Audit Log")
    if transfer_logs_df is not None and not transfer_logs_df.empty:
        st.dataframe(
            transfer_logs_df.sort_values("created_at", ascending=False),
            width="stretch",
            hide_index=True,
        )
    else:
        st.caption("No transfers executed yet in this session. Click 'Review Proposal' or 'Execute' above to test live SQLite rebalancing.")
