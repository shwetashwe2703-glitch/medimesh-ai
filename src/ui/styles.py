"""Custom CSS, animations, collapsible sidebar, and slide-over drawer styling."""

from __future__ import annotations

import streamlit as st


def inject_custom_css(sidebar_collapsed: bool = False) -> None:
    """Inject dark navy & electric teal command centre CSS into Streamlit."""
    sidebar_width = "84px" if sidebar_collapsed else "272px"
    sidebar_align = "center" if sidebar_collapsed else "flex-start"
    sidebar_pad = "0.75rem 0.45rem" if sidebar_collapsed else "1.1rem 0.9rem"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Space+Grotesk:wght@500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', sans-serif;
            color: #F1F5F9;
        }}

        h1, h2, h3, .command-title {{
            font-family: 'Space Grotesk', sans-serif !important;
            letter-spacing: -0.02em;
            color: #F1F5F9;
        }}

        .stApp {{
            background: radial-gradient(circle at 10% 8%, rgba(0, 229, 195, 0.09) 0%, transparent 34%),
                        radial-gradient(circle at 90% 14%, rgba(56, 189, 248, 0.08) 0%, transparent 38%),
                        linear-gradient(180deg, #07111F 0%, #0A1728 100%);
        }}

        /* Screen-reader only helper */
        .sr-only {{
            position: absolute;
            width: 1px;
            height: 1px;
            padding: 0;
            margin: -1px;
            overflow: hidden;
            clip: rect(0, 0, 0, 0);
            white-space: nowrap;
            border: 0;
        }}

        /* Keyboard Focus Visibility (WCAG 2.2 AA) */
        button:focus-visible,
        [role="button"]:focus-visible,
        input:focus-visible,
        select:focus-visible,
        textarea:focus-visible,
        a:focus-visible,
        [tabindex]:focus-visible {{
            outline: 2px solid #00E5C3 !important;
            outline-offset: 2px !important;
            box-shadow: 0 0 0 4px rgba(0, 229, 195, 0.28) !important;
        }}

        /* Hide default Streamlit chrome */
        #MainMenu {{visibility: hidden;}}
        footer {{visibility: hidden;}}
        header[data-testid="stHeader"] {{
            background: rgba(7, 17, 31, 0.45);
            backdrop-filter: blur(8px);
        }}

        /* Smooth fade-in for main workspace */
        section.main .block-container {{
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            animation: fadeInUp 0.32s ease-out;
        }}

        @keyframes fadeInUp {{
            from {{ opacity: 0; transform: translateY(8px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}

        /* Collapsible Sidebar */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #091526 0%, #0D1B2A 100%);
            border-right: 1px solid rgba(0, 229, 195, 0.18);
            width: {sidebar_width} !important;
            min-width: {sidebar_width} !important;
            max-width: {sidebar_width} !important;
            transition: width 0.28s cubic-bezier(0.4, 0, 0.2, 1),
                        min-width 0.28s cubic-bezier(0.4, 0, 0.2, 1),
                        max-width 0.28s cubic-bezier(0.4, 0, 0.2, 1);
            overflow-x: hidden !important;
        }}

        section[data-testid="stSidebar"] > div:first-child {{
            padding: {sidebar_pad};
        }}

        /* Sidebar Navigation Buttons */
        section[data-testid="stSidebar"] .stButton > button {{
            width: 100%;
            justify-content: {sidebar_align};
            border-radius: 12px;
            padding: 0.58rem 0.78rem;
            font-size: 0.87rem;
            font-weight: 500;
            transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
            margin-bottom: 2px;
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
            background: rgba(18, 35, 56, 0.45);
            border: 1px solid rgba(30, 58, 95, 0.55);
            color: #94A3B8;
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {{
            background: rgba(18, 35, 56, 0.95);
            border-color: rgba(0, 229, 195, 0.55);
            color: #F1F5F9;
            transform: translateX(2px);
        }}

        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, rgba(0, 229, 195, 0.22) 0%, rgba(56, 189, 248, 0.16) 100%);
            border: 1px solid #00E5C3;
            color: #00E5C3;
            font-weight: 700;
            box-shadow: 0 0 18px rgba(0, 229, 195, 0.24), inset 0 0 12px rgba(0, 229, 195, 0.08);
        }}

        /* Command Header */
        .cmd-header {{
            background: linear-gradient(135deg, rgba(18, 35, 56, 0.92) 0%, rgba(13, 27, 42, 0.96) 100%);
            border: 1px solid rgba(0, 229, 195, 0.25);
            border-radius: 16px;
            padding: 1.25rem 1.6rem;
            margin-bottom: 1.35rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.05);
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 1rem;
            flex-wrap: wrap;
        }}

        .cmd-title {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.55rem;
            font-weight: 700;
            color: #F1F5F9;
            margin: 0;
        }}

        .cmd-subtitle {{
            font-size: 0.9rem;
            color: #CBD5E1;
            margin-top: 0.25rem;
        }}

        .live-pill {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(0, 229, 195, 0.12);
            border: 1px solid rgba(0, 229, 195, 0.38);
            color: #00E5C3;
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            font-family: 'JetBrains Mono', monospace;
        }}

        .pulse-dot {{
            width: 8px;
            height: 8px;
            background-color: #00E5C3;
            border-radius: 50%;
            box-shadow: 0 0 8px #00E5C3;
            animation: pulseGlow 1.8s infinite ease-in-out;
        }}

        @keyframes pulseGlow {{
            0%, 100% {{ opacity: 1; transform: scale(1); }}
            50% {{ opacity: 0.45; transform: scale(1.3); }}
        }}

        /* Floating KPI Cards */
        .kpi-card {{
            background: linear-gradient(160deg, #122338 0%, #0D1B2A 100%);
            border: 1px solid rgba(56, 189, 248, 0.18);
            border-radius: 16px;
            padding: 1.15rem 1.25rem;
            position: relative;
            overflow: hidden;
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.32);
            margin-bottom: 0.4rem;
        }}

        .kpi-card:hover {{
            transform: translateY(-3px);
            border-color: rgba(0, 229, 195, 0.55);
            box-shadow: 0 12px 28px rgba(0, 229, 195, 0.14);
        }}

        .kpi-accent-teal {{ border-top: 3px solid #00E5C3; }}
        .kpi-accent-red {{ border-top: 3px solid #FB7185; }}
        .kpi-accent-amber {{ border-top: 3px solid #F59E0B; }}
        .kpi-accent-cyan {{ border-top: 3px solid #38BDF8; }}
        .kpi-accent-green {{ border-top: 3px solid #10B981; }}

        .kpi-label {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #CBD5E1;
            font-weight: 600;
            margin-bottom: 0.42rem;
        }}

        .kpi-value {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.95rem;
            font-weight: 700;
            color: #F1F5F9;
            line-height: 1.12;
        }}

        .kpi-delta {{
            font-size: 0.8rem;
            margin-top: 0.48rem;
            color: #CBD5E1;
            display: flex;
            align-items: center;
            gap: 6px;
        }}

        .kpi-trend-up {{ color: #00E5C3; font-weight: 600; }}
        .kpi-trend-down {{ color: #FB7185; font-weight: 600; }}
        .kpi-trend-warn {{ color: #F59E0B; font-weight: 600; }}

        /* Section Containers */
        .section-card {{
            background: rgba(13, 27, 42, 0.72);
            border: 1px solid rgba(30, 58, 95, 0.75);
            border-radius: 16px;
            padding: 1.1rem 1.25rem;
            margin-bottom: 1rem;
        }}

        /* Decision / Explanation Cards */
        .decision-card {{
            background: linear-gradient(145deg, rgba(18, 35, 56, 0.9) 0%, rgba(13, 27, 42, 0.94) 100%);
            border: 1px solid rgba(30, 58, 95, 0.9);
            border-left: 4px solid #00E5C3;
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.85rem;
            transition: transform 0.18s ease, border-color 0.18s ease;
        }}

        .decision-card:hover {{
            transform: translateY(-2px);
            border-color: rgba(0, 229, 195, 0.45);
        }}

        .decision-card-critical {{ border-left-color: #FB7185; }}
        .decision-card-warning {{ border-left-color: #F59E0B; }}

        .math-box {{
            background: rgba(7, 17, 31, 0.9);
            border: 1px solid rgba(56, 189, 248, 0.25);
            border-radius: 8px;
            padding: 0.55rem 0.85rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
            color: #38BDF8;
            margin-top: 0.55rem;
        }}

        /* Status Badges */
        .badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            font-family: 'JetBrains Mono', monospace;
        }}
        .badge-critical {{ background: rgba(251, 113, 133, 0.18); color: #FDA4AF; border: 1px solid rgba(251, 113, 133, 0.5); }}
        .badge-warning {{ background: rgba(245, 158, 11, 0.18); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.48); }}
        .badge-surplus {{ background: rgba(56, 189, 248, 0.18); color: #7DD3FC; border: 1px solid rgba(56, 189, 248, 0.48); }}
        .badge-healthy {{ background: rgba(0, 229, 195, 0.16); color: #5EEAD4; border: 1px solid rgba(0, 229, 195, 0.45); }}

        /* Main Workspace Buttons (adequate target size) */
        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            min-height: 40px;
            border: 1px solid rgba(0, 229, 195, 0.35);
            transition: all 0.2s ease;
        }}
        .stButton > button:hover {{
            border-color: #00E5C3;
            box-shadow: 0 0 14px rgba(0, 229, 195, 0.24);
        }}

        /* =========================================================
           SLIDING RIGHT-SIDE DRAWER & BACKDROP (NATIVE STREAMLIT)
           ========================================================= */
        div[data-testid="stVerticalBlock"]:has(> div.element-container .drawer-backdrop-anchor) {{
            position: fixed !important;
            inset: 0 !important;
            width: 100vw !important;
            height: 100vh !important;
            z-index: 99990 !important;
            pointer-events: auto !important;
        }}

        div[data-testid="stVerticalBlock"]:has(> div.element-container .drawer-backdrop-anchor) button {{
            position: fixed !important;
            inset: 0 !important;
            width: 100vw !important;
            height: 100vh !important;
            background: rgba(4, 9, 18, 0.72) !important;
            backdrop-filter: blur(5px) !important;
            border: none !important;
            border-radius: 0 !important;
            color: transparent !important;
            box-shadow: none !important;
            cursor: pointer !important;
        }}

        div[data-testid="stVerticalBlock"]:has(> div.element-container .drawer-panel-anchor) {{
            position: fixed !important;
            top: 0 !important;
            right: 0 !important;
            width: min(500px, 94vw) !important;
            height: 100vh !important;
            max-height: 100vh !important;
            overflow-y: auto !important;
            background: linear-gradient(180deg, #0D1B2A 0%, #07111F 100%) !important;
            border-left: 1px solid rgba(0, 229, 195, 0.38) !important;
            box-shadow: -16px 0 48px rgba(0, 0, 0, 0.65) !important;
            padding: 1.5rem 1.45rem 2.5rem 1.45rem !important;
            z-index: 99999 !important;
            animation: slideInRight 0.28s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }}

        @keyframes slideInRight {{
            from {{ transform: translateX(100%); opacity: 0.4; }}
            to {{ transform: translateX(0); opacity: 1; }}
        }}

        .drawer-header-box {{
            border-bottom: 1px solid rgba(30, 58, 95, 0.85);
            padding-bottom: 0.85rem;
            margin-bottom: 1rem;
        }}

        .drawer-kv-grid {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
            margin: 0.75rem 0 1rem 0;
        }}

        .drawer-kv {{
            background: #122338;
            border: 1px solid rgba(56, 189, 248, 0.2);
            border-radius: 12px;
            padding: 0.7rem 0.85rem;
        }}

        .drawer-kv-label {{
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #CBD5E1;
        }}

        .drawer-kv-val {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.15rem;
            font-weight: 700;
            color: #F1F5F9;
            margin-top: 2px;
        }}

        /* Responsive Layout (Mobile & Tablet) */
        @media (max-width: 768px) {{
            .cmd-header {{
                padding: 1rem 1.1rem;
            }}
            .cmd-title {{
                font-size: 1.28rem !important;
            }}
            .kpi-value {{
                font-size: 1.55rem;
            }}
        }}

        @media (max-width: 640px) {{
            .drawer-kv-grid {{
                grid-template-columns: 1fr;
            }}
        }}

        /* Reduced Motion Preference (WCAG 2.2 AA) */
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
