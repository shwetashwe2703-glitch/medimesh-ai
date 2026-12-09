"""Reusable UI components and Plotly theming helpers."""

from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st


def render_page_header(title: str, subtitle: str, badge_text: str = "MESH TELEMETRY LIVE") -> None:
    """Render an accessible futuristic command-centre page header with semantic H1."""
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    safe_badge = html.escape(badge_text)
    st.markdown(
        f"""
        <header class="cmd-header" role="banner">
            <div>
                <h1 class="cmd-title">{safe_title}</h1>
                <p class="cmd-subtitle" style="margin-bottom:0;">{safe_subtitle}</p>
            </div>
            <div class="live-pill" role="status" aria-label="System status: {safe_badge}">
                <span class="pulse-dot" aria-hidden="true"></span>
                <span>{safe_badge}</span>
            </div>
        </header>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    delta: str = "",
    accent: str = "teal",
    trend_icon: str = "",
    trend_tone: str = "neutral",
) -> None:
    """Render an accessible floating KPI card with optional trend indicator."""
    safe_label = html.escape(label)
    safe_value = html.escape(value)
    safe_delta = html.escape(delta)
    safe_icon = html.escape(trend_icon)
    accent_class = f"kpi-accent-{accent}"
    tone_cls = {
        "up": "kpi-trend-up",
        "down": "kpi-trend-down",
        "warn": "kpi-trend-warn",
    }.get(trend_tone, "")

    icon_html = f'<span class="{tone_cls}" aria-hidden="true">{safe_icon}</span>' if safe_icon else ""
    delta_html = f'<div class="kpi-delta">{icon_html}<span>{safe_delta}</span></div>' if safe_delta else ""
    st.markdown(
        f"""
        <section class="kpi-card {accent_class}" aria-label="{safe_label}: {safe_value}">
            <div class="kpi-label">{safe_label}</div>
            <div class="kpi-value">{safe_value}</div>
            {delta_html}
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_decision_card(
    severity: str,
    tag: str,
    title: str,
    summary: str,
    math_formula: str,
) -> None:
    """Render an explainable AI decision card with transparent math."""
    sev_upper = severity.upper()
    card_cls = "decision-card"
    badge_cls = "badge-healthy"
    if sev_upper in ("CRITICAL", "EMERGENCY", "URGENT"):
        card_cls += " decision-card-critical"
        badge_cls = "badge-critical"
    elif sev_upper in ("WARNING", "HIGH"):
        card_cls += " decision-card-warning"
        badge_cls = "badge-warning"

    safe_title = html.escape(title)
    safe_summary = html.escape(summary)
    safe_math = html.escape(math_formula)
    safe_tag = html.escape(tag)
    safe_sev = html.escape(sev_upper)

    st.markdown(
        f"""
        <article class="{card_cls}" aria-label="{safe_sev} {safe_tag}: {safe_title}">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px;">
                <span style="font-weight:700; font-size:0.98rem; color:#F1F5F9;">{safe_title}</span>
                <span>
                    <span class="badge {badge_cls}">{safe_sev}</span>
                    <span class="badge badge-surplus" style="margin-left:6px;">{safe_tag}</span>
                </span>
            </div>
            <div style="font-size:0.88rem; color:#E2E8F0; line-height:1.48;">{safe_summary}</div>
            <div class="math-box"><span aria-hidden="true">∑ </span>{safe_math}</div>
        </article>
        """,
        unsafe_allow_html=True,
    )


def render_chart_summary(summary_text: str) -> None:
    """Render a concise accessible text summary below a Plotly visualization."""
    st.caption(summary_text)


def handle_execute_transfer(row) -> bool:
    """Execute a redistribution transfer with consistent loading, toast, and error feedback."""
    from src.database import execute_redistribution_transfer

    try:
        with st.spinner("Executing atomic FEFO transfer..."):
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
        return True
    except ValueError as exc:
        st.error(str(exc))
        return False


def handle_issue_po(row) -> bool:
    """Issue a purchase order with consistent loading, toast, and error feedback."""
    from src.database import create_procurement_order

    try:
        with st.spinner("Issuing Purchase Order..."):
            po_id = create_procurement_order(
                hospital_id=row["hospital_id"],
                medicine_id=row["medicine_id"],
                quantity=int(row["recommended_order_qty"]),
                unit_cost_usd=float(row["unit_cost_usd"]),
                lead_time_days=int(row["lead_time_days"]),
                urgency=row["urgency"],
            )
        st.toast(f"Purchase Order {po_id} issued!", icon="📦")
        return True
    except ValueError as exc:
        st.error(str(exc))
        return False


def apply_command_theme(fig: go.Figure, height: int = 360) -> go.Figure:
    """Apply consistent dark-navy & electric-teal styling to Plotly figures."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(13, 27, 42, 0.72)",
        plot_bgcolor="rgba(7, 17, 31, 0.65)",
        font=dict(family="Inter, sans-serif", color="#F1F5F9", size=12),
        title_font=dict(family="Space Grotesk, sans-serif", size=15, color="#F1F5F9"),
        height=height,
        margin=dict(l=24, r=24, t=48, b=28),
        hoverlabel=dict(
            bgcolor="#122338",
            bordercolor="#00E5C3",
            font=dict(family="Inter, sans-serif", size=12, color="#F1F5F9"),
        ),
        legend=dict(
            bgcolor="rgba(7, 17, 31, 0.75)",
            bordercolor="rgba(30, 58, 95, 0.85)",
            borderwidth=1,
            font=dict(color="#E2E8F0", size=11),
        ),
        xaxis=dict(
            gridcolor="rgba(30, 58, 95, 0.45)",
            zerolinecolor="rgba(30, 58, 95, 0.65)",
            tickfont=dict(color="#CBD5E1"),
        ),
        yaxis=dict(
            gridcolor="rgba(30, 58, 95, 0.45)",
            zerolinecolor="rgba(30, 58, 95, 0.65)",
            tickfont=dict(color="#CBD5E1"),
        ),
    )
    return fig
