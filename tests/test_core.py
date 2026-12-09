"""Unit and integration tests for MEDIMESH AI core engines."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from src.ai_advisor import answer_natural_language_query
from src.analytics import (
    compute_distance_matrix,
    compute_expiry_intelligence,
    compute_inventory_intelligence,
    evaluate_demand_forecasting,
    forecast_medicine_demand_series,
)
from src.data_generator import seed_database
from src.database import (
    add_inventory_batch,
    create_procurement_order,
    execute_redistribution_transfer,
    fetch_table_df,
    get_db_revision,
    receive_procurement_order,
    record_consumption,
)
from src.optimizer import generate_procurement_plan, generate_redistribution_plan
from src.simulator import run_what_if_simulation


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_medimesh.db"
    seed_database(force_reset=True, db_path=db_file)
    return db_file


def test_seeded_dataset_counts(temp_db: Path) -> None:
    hospitals = fetch_table_df("hospitals", db_path=temp_db)
    medicines = fetch_table_df("medicines", db_path=temp_db)
    batches = fetch_table_df("inventory_batches", db_path=temp_db)
    consumption = fetch_table_df("consumption_history", db_path=temp_db)

    assert len(hospitals) == 6
    assert len(medicines) == 12
    assert len(batches) > 50
    assert len(consumption) > 3000


def test_analytics_and_optimizer_pipeline(temp_db: Path) -> None:
    hospitals = fetch_table_df("hospitals", db_path=temp_db)
    medicines = fetch_table_df("medicines", db_path=temp_db)
    batches = fetch_table_df("inventory_batches", db_path=temp_db)
    consumption = fetch_table_df("consumption_history", db_path=temp_db)

    dist_matrix = compute_distance_matrix(hospitals)
    assert ("HOSP-01", "HOSP-02") in dist_matrix

    intel = compute_inventory_intelligence(hospitals, medicines, batches, consumption)
    assert not intel.empty
    assert (intel["stock_status"] == "CRITICAL").sum() >= 3
    assert (intel["stock_status"] == "SURPLUS").sum() >= 3

    expiry = compute_expiry_intelligence(hospitals, medicines, batches, intel)
    assert not expiry.empty
    assert (expiry["expiry_risk"] == "CRITICAL").sum() >= 1

    redist = generate_redistribution_plan(intel, batches, dist_matrix)
    assert not redist.empty
    assert (redist["recipient_dos_after"] > redist["recipient_dos_before"]).all()
    assert (redist["donor_dos_after"] >= 10.0).all()

    proc = generate_procurement_plan(intel, redist)
    assert not proc.empty
    assert (proc["recommended_order_qty"] > 0).all()


def test_ml_forecast_and_simulation(temp_db: Path) -> None:
    hospitals = fetch_table_df("hospitals", db_path=temp_db)
    medicines = fetch_table_df("medicines", db_path=temp_db)
    batches = fetch_table_df("inventory_batches", db_path=temp_db)
    consumption = fetch_table_df("consumption_history", db_path=temp_db)
    dist_matrix = compute_distance_matrix(hospitals)

    series = forecast_medicine_demand_series(consumption, "HOSP-01", "MED-03", horizon_days=21)
    assert len(series) == 60 + 21
    assert (series["forecast"] > 0).all()

    sim = run_what_if_simulation(
        hospitals,
        medicines,
        batches,
        consumption,
        dist_matrix,
        demand_spike_pct=50.0,
        lead_time_delay_days=4,
    )
    assert sim["simulated_summary"]["avg_dos"] < sim["baseline_summary"]["avg_dos"]


def test_mutations_transfer_consumption_and_po(temp_db: Path) -> None:
    hospitals = fetch_table_df("hospitals", db_path=temp_db)
    medicines = fetch_table_df("medicines", db_path=temp_db)
    batches = fetch_table_df("inventory_batches", db_path=temp_db)
    consumption = fetch_table_df("consumption_history", db_path=temp_db)
    dist_matrix = compute_distance_matrix(hospitals)
    intel = compute_inventory_intelligence(hospitals, medicines, batches, consumption)
    redist = generate_redistribution_plan(intel, batches, dist_matrix)

    top = redist.iloc[0]
    txn_id = execute_redistribution_transfer(
        from_hospital_id=top["from_hospital_id"],
        to_hospital_id=top["to_hospital_id"],
        medicine_id=top["medicine_id"],
        batch_id=top["batch_id"],
        quantity=int(top["recommended_qty"]),
        distance_km=float(top["distance_km"]),
        transit_hours=float(top["transit_hours"]),
        estimated_cost_usd=float(top["estimated_cost_usd"]),
        rationale=top["rationale"],
        db_path=temp_db,
    )
    assert txn_id.startswith("TXN-")

    bid = add_inventory_batch(
        "HOSP-01",
        "MED-01",
        25,
        (date.today() + timedelta(days=120)).isoformat(),
        db_path=temp_db,
    )
    assert bid.startswith("BCH-")

    deducted = record_consumption("HOSP-01", "MED-01", 5, db_path=temp_db)
    assert deducted == 5

    po_id = create_procurement_order("HOSP-01", "MED-03", 40, 9.20, 4, "EMERGENCY", db_path=temp_db)
    assert po_id.startswith("PO-")

    # Receive PO and verify duplicate receiving is blocked
    recv_batch = receive_procurement_order(po_id, db_path=temp_db)
    assert recv_batch.startswith("POB-")
    with pytest.raises(ValueError, match="already been received"):
        receive_procurement_order(po_id, db_path=temp_db)


def test_expired_batch_excluded_and_ml_evaluation_and_ai_matching(temp_db: Path) -> None:
    # Add an expired batch for HOSP-06 MED-12 (which HOSP-06 does not stock)
    past_date = (date.today() - timedelta(days=5)).isoformat()
    add_inventory_batch("HOSP-06", "MED-12", 20, past_date, db_path=temp_db)
    with pytest.raises(ValueError, match="Insufficient stock"):
        record_consumption("HOSP-06", "MED-12", 5, db_path=temp_db)

    hospitals = fetch_table_df("hospitals", db_path=temp_db)
    medicines = fetch_table_df("medicines", db_path=temp_db)
    batches = fetch_table_df("inventory_batches", db_path=temp_db)
    consumption = fetch_table_df("consumption_history", db_path=temp_db)
    dist_matrix = compute_distance_matrix(hospitals)

    eval_res = evaluate_demand_forecasting(consumption, holdout_days=14)
    summary = eval_res["summary"]
    assert summary["series_evaluated"] > 0
    assert summary["mean_mae"] >= 0.0
    assert summary["mean_rmse"] >= summary["mean_mae"]
    assert summary["mean_mape"] >= 0.0

    intel = compute_inventory_intelligence(hospitals, medicines, batches, consumption)
    expiry = compute_expiry_intelligence(hospitals, medicines, batches, intel)
    redist = generate_redistribution_plan(intel, batches, dist_matrix)
    proc = generate_procurement_plan(intel, redist)

    ans_med = answer_natural_language_query("Check Glargine stock", intel, expiry, redist, proc)
    assert "Insulin Glargine" in ans_med
    ans_hosp = answer_natural_language_query("Status at Crest", intel, expiry, redist, proc)
    assert "Valley Crest" in ans_hosp
    ans_7d = answer_natural_language_query("Which medicines run out within 7 days?", intel, expiry, redist, proc)
    assert "7 Days" in ans_7d


def test_cache_invalidation_across_all_mutations(temp_db: Path) -> None:
    rev0 = get_db_revision(db_path=temp_db)

    add_inventory_batch("HOSP-01", "MED-01", 10, (date.today() + timedelta(days=90)).isoformat(), db_path=temp_db)
    rev1 = get_db_revision(db_path=temp_db)
    assert rev1 != rev0

    record_consumption("HOSP-01", "MED-01", 2, db_path=temp_db)
    rev2 = get_db_revision(db_path=temp_db)
    assert rev2 != rev1

    po_id = create_procurement_order("HOSP-01", "MED-03", 50, 9.20, 4, "EMERGENCY", db_path=temp_db)
    rev3 = get_db_revision(db_path=temp_db)
    assert rev3 != rev2

    receive_procurement_order(po_id, db_path=temp_db)
    rev4 = get_db_revision(db_path=temp_db)
    assert rev4 != rev3


def test_procurement_open_po_prevents_double_order_and_cold_chain_safety(temp_db: Path) -> None:
    hospitals = fetch_table_df("hospitals", db_path=temp_db)
    medicines = fetch_table_df("medicines", db_path=temp_db)
    batches = fetch_table_df("inventory_batches", db_path=temp_db)
    consumption = fetch_table_df("consumption_history", db_path=temp_db)
    dist_matrix = compute_distance_matrix(hospitals)

    intel = compute_inventory_intelligence(hospitals, medicines, batches, consumption)
    redist = generate_redistribution_plan(intel, batches, dist_matrix)

    # Ambient-only HOSP-06 must never receive cold-chain medicines
    cold_meds = set(medicines[medicines["cold_chain_required"] == 1]["medicine_id"])
    if not redist.empty:
        hosp6_trf = redist[redist["to_hospital_id"] == "HOSP-06"]
        assert not any(m in cold_meds for m in hosp6_trf["medicine_id"])

    # Issuing the exact recommended PO prevents double-ordering on recompute
    proc_before = generate_procurement_plan(intel, redist)
    top_po = proc_before.iloc[0]
    create_procurement_order(
        top_po["hospital_id"],
        top_po["medicine_id"],
        int(top_po["recommended_order_qty"]),
        float(top_po["unit_cost_usd"]),
        int(top_po["lead_time_days"]),
        top_po["urgency"],
        db_path=temp_db,
    )
    orders = fetch_table_df("procurement_orders", db_path=temp_db)
    proc_after = generate_procurement_plan(intel, redist, orders)
    dup = proc_after[
        (proc_after["hospital_id"] == top_po["hospital_id"])
        & (proc_after["medicine_id"] == top_po["medicine_id"])
    ]
    assert dup.empty


def test_edge_cases_and_invalid_inputs(temp_db: Path) -> None:
    import pandas as pd

    # Empty dataset evaluation
    ev_empty = evaluate_demand_forecasting(pd.DataFrame())
    assert ev_empty["summary"]["series_evaluated"] == 0

    # Invalid quantities & same-hospital transfer
    with pytest.raises(ValueError):
        add_inventory_batch("HOSP-01", "MED-01", 0, (date.today() + timedelta(days=30)).isoformat(), db_path=temp_db)
    with pytest.raises(ValueError):
        record_consumption("HOSP-01", "MED-01", -5, db_path=temp_db)
    with pytest.raises(ValueError):
        execute_redistribution_transfer("HOSP-01", "HOSP-01", "MED-01", "BCH-1", 5, 10.0, 2.0, 50.0, "test", db_path=temp_db)
