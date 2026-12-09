"""Page 8: AI Decision Centre."""

from __future__ import annotations

import streamlit as st

from src.ai_advisor import answer_natural_language_query, build_decision_feed
from src.ui.components import render_decision_card, render_kpi_card, render_page_header
from src.ui.drawer import open_drawer


def render(intel_df, expiry_df, redist_df, proc_df) -> None:
    render_page_header(
        "AI Decision Centre",
        "Explainable autonomous recommendations & interactive natural-language command console",
        badge_text="TRANSPARENT AI ADVISOR",
    )

    feed = build_decision_feed(intel_df, expiry_df, redist_df, proc_df)
    crit_decisions = sum(1 for d in feed if d["severity"] == "CRITICAL")
    trf_decisions = sum(1 for d in feed if d["type"] == "REDISTRIBUTION")
    po_decisions = sum(1 for d in feed if d["type"] == "PROCUREMENT")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Active AI Advisories", f"{len(feed)}", "Prioritized by clinical risk", "teal", "🧠", "up")
    with k2:
        render_kpi_card("Critical Actions", f"{crit_decisions}", "Immediate intervention", "red", "▲", "down")
    with k3:
        render_kpi_card("Transfer Proposals", f"{trf_decisions}", "Mesh rebalancing", "cyan")
    with k4:
        render_kpi_card("Emergency POs", f"{po_decisions}", "Supplier lead-time alerts", "amber")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    st.subheader("Interactive Supply Intelligence Console")
    st.caption(
        "Deterministic Decision Intelligence: All answers and recommendations are computed directly from "
        "SQLite inventory, Ridge ML demand forecasts, and optimization formulas (no external generative LLM or API keys)."
    )
    q_cols = st.columns(4)
    quick_prompts = [
        "Which hospital has the highest stockout risk?",
        "What batches are expiring soon?",
        "Show top redistribution transfers",
        "What should we procure urgently?",
    ]
    if "ai_query_text" not in st.session_state:
        st.session_state["ai_query_text"] = quick_prompts[0]

    for idx, prompt in enumerate(quick_prompts):
        if q_cols[idx].button(prompt, key=f"qp_{idx}", width="stretch"):
            st.session_state["ai_query_text"] = prompt

    user_q = st.text_input(
        "Ask MEDIMESH AI about any hospital, medicine, expiry risk, or transfer:",
        value=st.session_state["ai_query_text"],
    )
    if user_q:
        answer = answer_natural_language_query(user_q, intel_df, expiry_df, redist_df, proc_df)
        st.info(answer)

    st.markdown("---")
    st.subheader("Prioritized Explainable AI Action Feed")
    if not feed:
        st.success("No critical actions pending across the network.")
    else:
        for idx, item in enumerate(feed):
            c_card, c_btn = st.columns([4.4, 1.1])
            with c_card:
                render_decision_card(
                    severity=item["severity"],
                    tag=item["type"],
                    title=item["title"],
                    summary=item["summary"],
                    math_formula=item["math"],
                )
            with c_btn:
                st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
                if st.button("🔍 Explain", key=f"ai_exp_{idx}", width="stretch"):
                    open_drawer("ai_decision", item)
                    st.rerun()
