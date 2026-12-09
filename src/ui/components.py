"""Reusable UI components and Plotly theming helpers."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st


def render_page_header(title: str, subtitle: str, badge_text: str = "MESH TELEMETRY LIVE") -> None:
    """Render a futuristic command-centre page header."""
    st.markdown(
        f"""
        <div class="cmd-header">
            <div>
                <div class="cmd-title">{title}</div>
                <div class="cmd-subtitle">{subtitle}</div>
            </div>
            <div class="live-pill">
                <span class="pulse-dot"></span>
                <span>{badge_text}</span>
            </div>
        </div>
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
    """Render a floating glassmorphic KPI card with optional trend indicator."""
    accent_class = f"kpi-accent-{accent}"
    tone_cls = {
        "up": "kpi-trend-up",
        "down": "kpi-trend-down",
        "warn": "kpi-trend-warn",
    }.get(trend_tone, "")

    icon_html = f'<span class="{tone_cls}">{trend_icon}</span>' if trend_icon else ""
    delta_html = f'<div class="kpi-delta">{icon_html}<span>{delta}</span></div>' if delta else ""
    st.markdown(
        f"""
        <div class="kpi-card {accent_class}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {delta_html}
        </div>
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

    st.markdown(
        f"""
        <div class="{card_cls}">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:6px;">
                <span style="font-weight:700; font-size:0.98rem; color:#F1F5F9;">{title}</span>
                <span>
                    <span class="badge {badge_cls}">{sev_upper}</span>
                    <span class="badge badge-surplus" style="margin-left:6px;">{tag}</span>
                </span>
            </div>
            <div style="font-size:0.88rem; color:#CBD5E1; line-height:1.48;">{summary}</div>
            <div class="math-box">∑ {math_formula}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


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
            font=dict(color="#CBD5E1", size=11),
        ),
        xaxis=dict(
            gridcolor="rgba(30, 58, 95, 0.45)",
            zerolinecolor="rgba(30, 58, 95, 0.65)",
            tickfont=dict(color="#94A3B8"),
        ),
        yaxis=dict(
            gridcolor="rgba(30, 58, 95, 0.45)",
            zerolinecolor="rgba(30, 58, 95, 0.65)",
            tickfont=dict(color="#94A3B8"),
        ),
    )
    return fig
