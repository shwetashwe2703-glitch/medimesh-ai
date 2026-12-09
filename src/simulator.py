"""What-If Simulation Laboratory engine for MEDIMESH AI."""

from __future__ import annotations

from typing import Dict, Optional

import pandas as pd

from src.analytics import compute_inventory_intelligence
from src.optimizer import generate_procurement_plan, generate_redistribution_plan


def run_what_if_simulation(
    hospitals_df: pd.DataFrame,
    medicines_df: pd.DataFrame,
    batches_df: pd.DataFrame,
    consumption_df: pd.DataFrame,
    distance_matrix: dict,
    demand_spike_pct: float = 0.0,
    lead_time_delay_days: int = 0,
    target_category: str = "ALL",
    target_hospital_id: str = "ALL",
    blocked_donor_hospital_id: Optional[str] = None,
) -> Dict[str, object]:
    """Compare baseline network state against a simulated stress scenario."""
    baseline_intel = compute_inventory_intelligence(
        hospitals_df, medicines_df, batches_df, consumption_df
    )
    baseline_redist = generate_redistribution_plan(
        baseline_intel, batches_df, distance_matrix
    )
    baseline_proc = generate_procurement_plan(baseline_intel, baseline_redist)

    # Apply scoped demand multiplier if filtered by hospital or category
    cons_sim = consumption_df.copy()
    multiplier = max(0.2, 1.0 + demand_spike_pct / 100.0)

    if target_category != "ALL" or target_hospital_id != "ALL":
        med_cats = medicines_df.set_index("medicine_id")["category"].to_dict()
        mask = pd.Series(True, index=cons_sim.index)
        if target_category != "ALL":
            mask &= cons_sim["medicine_id"].map(med_cats) == target_category
        if target_hospital_id != "ALL":
            mask &= cons_sim["hospital_id"] == target_hospital_id
        cons_sim.loc[mask, "quantity_consumed"] = (
            cons_sim.loc[mask, "quantity_consumed"] * multiplier
        ).round().astype(int)
        sim_mult = 1.0
    else:
        sim_mult = multiplier

    sim_intel = compute_inventory_intelligence(
        hospitals_df,
        medicines_df,
        batches_df,
        cons_sim,
        demand_multiplier=sim_mult,
        lead_time_delta_days=lead_time_delay_days,
    )

    # If a donor hospital is blocked/offline, exclude its batches from redistribution
    sim_batches = batches_df.copy()
    if blocked_donor_hospital_id and blocked_donor_hospital_id != "NONE":
        sim_batches = sim_batches[sim_batches["hospital_id"] != blocked_donor_hospital_id]

    sim_redist = generate_redistribution_plan(sim_intel, sim_batches, distance_matrix)
    sim_proc = generate_procurement_plan(sim_intel, sim_redist)

    def _summarize(intel: pd.DataFrame, redist: pd.DataFrame, proc: pd.DataFrame) -> dict:
        return {
            "critical_count": int((intel["stock_status"] == "CRITICAL").sum()),
            "warning_count": int((intel["stock_status"] == "WARNING").sum()),
            "surplus_count": int((intel["stock_status"] == "SURPLUS").sum()),
            "avg_dos": round(float(intel["days_of_stock"].mean()), 1),
            "stockout_before_lt_count": int(intel["stockout_before_lead_time"].sum()),
            "redist_units": int(redist["recommended_qty"].sum()) if not redist.empty else 0,
            "redist_transfers": int(len(redist)),
            "proc_orders": int(len(proc)),
            "proc_cost_usd": round(float(proc["estimated_cost_usd"].sum()), 2) if not proc.empty else 0.0,
        }

    return {
        "baseline_summary": _summarize(baseline_intel, baseline_redist, baseline_proc),
        "simulated_summary": _summarize(sim_intel, sim_redist, sim_proc),
        "baseline_intel": baseline_intel,
        "simulated_intel": sim_intel,
        "simulated_redist": sim_redist,
        "simulated_proc": sim_proc,
    }
