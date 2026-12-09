"""UI/UX integration tests for MEDIMESH AI navigation, sidebar, drawers, and controls."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_all_eight_modules_and_sidebar_collapse() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception

    modules = [
        "Network Overview",
        "Hospital Inventory",
        "Predictive Stockout",
        "Expiry Intelligence",
        "Smart Redistribution",
        "Procurement Planner",
        "What-If Simulator",
        "AI Decision Centre",
    ]
    for mod in modules:
        at.sidebar.button(key=f"nav_{mod}").click().run()
        assert not at.exception, f"Exception on module {mod}: {at.exception}"
        assert at.session_state["active_module"] == mod

    # Test sidebar collapse & expand while preserving active module
    assert at.session_state["sidebar_collapsed"] is False
    at.sidebar.button(key="sidebar_toggle_btn").click().run()
    assert not at.exception
    assert at.session_state["sidebar_collapsed"] is True
    assert at.session_state["active_module"] == "AI Decision Centre"

    at.sidebar.button(key="sidebar_toggle_btn").click().run()
    assert not at.exception
    assert at.session_state["sidebar_collapsed"] is False


def test_drawers_open_and_close_across_modules() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception

    # 1. Network Overview -> Stockout Risk drawer
    ov_btns = [b for b in at.button if b.key and b.key.startswith("ov_alert_")]
    assert len(ov_btns) >= 1
    ov_btns[0].click().run()
    assert not at.exception
    assert at.session_state["drawer"]["kind"] == "stockout_risk"
    at.button(key="drawer_close_btn").click().run()
    assert at.session_state["drawer"] is None

    # 2. Hospital Inventory -> Hospital & Medicine drawers + filter test
    at.sidebar.button(key="nav_Hospital Inventory").click().run()
    assert not at.exception
    at.button(key="btn_open_hosp_drawer").click().run()
    assert at.session_state["drawer"]["kind"] == "hospital_inventory"
    at.button(key="drawer_backdrop_close_btn").click().run()
    assert at.session_state["drawer"] is None

    at.button(key="btn_open_med_drawer").click().run()
    assert at.session_state["drawer"]["kind"] == "medicine_detail"
    at.button(key="drawer_close_btn").click().run()
    assert at.session_state["drawer"] is None

    # 3. Expiry Intelligence -> Expiry Alert drawer
    at.sidebar.button(key="nav_Expiry Intelligence").click().run()
    assert not at.exception
    at.button(key="open_expiry_drawer_btn").click().run()
    assert at.session_state["drawer"]["kind"] == "expiry_alert"
    at.button(key="drawer_close_btn").click().run()
    assert at.session_state["drawer"] is None

    # 4. Smart Redistribution -> Redistribution Proposal drawer
    at.sidebar.button(key="nav_Smart Redistribution").click().run()
    assert not at.exception
    rev_btns = [b for b in at.button if b.key and b.key.startswith("rev_trf_")]
    assert len(rev_btns) >= 1
    rev_btns[0].click().run()
    assert at.session_state["drawer"]["kind"] == "redistribution_proposal"
    at.button(key="drawer_close_btn").click().run()
    assert at.session_state["drawer"] is None

    # 5. Predictive Stockout -> Stockout Risk drawer
    at.sidebar.button(key="nav_Predictive Stockout").click().run()
    assert not at.exception
    at.button(key="open_stockout_drawer_btn").click().run()
    assert at.session_state["drawer"]["kind"] == "stockout_risk"
    at.button(key="drawer_close_btn").click().run()
    assert at.session_state["drawer"] is None

    # 6. Procurement Planner -> Procurement Rec drawer
    at.sidebar.button(key="nav_Procurement Planner").click().run()
    assert not at.exception
    proc_btns = [b for b in at.button if "Inspect PO Breakdown" in (b.label or "")]
    if proc_btns:
        proc_btns[0].click().run()
        assert at.session_state["drawer"]["kind"] == "procurement_rec"
        at.button(key="drawer_close_btn").click().run()
        assert at.session_state["drawer"] is None

    # 7. AI Decision Centre -> AI Decision drawer
    at.sidebar.button(key="nav_AI Decision Centre").click().run()
    assert not at.exception
    ai_btns = [b for b in at.button if b.key and b.key.startswith("ai_exp_")]
    assert len(ai_btns) >= 1
    ai_btns[0].click().run()
    assert at.session_state["drawer"]["kind"] == "ai_decision"
    at.button(key="drawer_close_btn").click().run()
    assert at.session_state["drawer"] is None


def test_what_if_simulator_controls() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    at.sidebar.button(key="nav_What-If Simulator").click().run()
    assert not at.exception
    assert len(at.slider) >= 2
    at.slider[0].set_value(80).run()
    assert not at.exception
    at.slider[1].set_value(7).run()
    assert not at.exception
    # Hospital selector exists and works
    assert len(at.selectbox) >= 3
    at.selectbox[1].set_value("HOSP-01").run()
    assert not at.exception
