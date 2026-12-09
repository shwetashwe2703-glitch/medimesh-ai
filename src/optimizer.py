"""Smart Redistribution Optimizer and Intelligent Procurement Planner."""

from __future__ import annotations

import math
from datetime import date
from typing import Dict, List, Tuple

import pandas as pd

from src.config import (
    MIN_SHELF_LIFE_ON_ARRIVAL,
    SAFETY_STOCK_DAYS,
    TARGET_STOCK_DAYS,
    WARNING_STOCK_DAYS,
)


def generate_redistribution_plan(
    intel_df: pd.DataFrame,
    batches_df: pd.DataFrame,
    distance_matrix: Dict[Tuple[str, str], Dict[str, float]],
    reference_date: date | None = None,
) -> pd.DataFrame:
    """Match shortage facilities with safe surplus/near-expiry donor batches."""
    today = reference_date or date.today()
    today_str = today.isoformat()

    # Track remaining donor stock and remaining recipient need iteratively
    state = intel_df.set_index(["hospital_id", "medicine_id"]).to_dict("index")
    batch_pool = batches_df[
        (batches_df["quantity"] > 0) & (batches_df["expiry_date"] >= today_str)
    ].copy()
    batch_pool["days_to_expiry"] = batch_pool["expiry_date"].apply(
        lambda d: (date.fromisoformat(d) - today).days
    )
    # Sort batches FEFO so near-expiry batches are considered first
    batch_pool = batch_pool.sort_values("days_to_expiry", ascending=True)
    batch_qty_map = batch_pool.set_index("batch_id")["quantity"].to_dict()

    shortages = intel_df[intel_df["stock_status"].isin(["CRITICAL", "WARNING"])].sort_values(
        ["risk_score", "days_of_stock"], ascending=[False, True]
    )

    recommendations: List[dict] = []

    for rec in shortages.to_dict("records"):
        to_h = rec["hospital_id"]
        m_id = rec["medicine_id"]
        if rec["cold_chain_required"] == 1 and rec["cold_chain_capable"] == 0:
            continue

        to_adc = float(rec["ml_forecast_adc"])
        target_units = int(math.ceil(to_adc * TARGET_STOCK_DAYS))
        need_remaining = max(0, target_units - int(state[(to_h, m_id)]["usable_stock"]))
        if need_remaining <= 0:
            continue

        # Find candidate donors for the same medicine
        candidates = intel_df[
            (intel_df["medicine_id"] == m_id)
            & (intel_df["hospital_id"] != to_h)
            & (intel_df["days_of_stock"] > SAFETY_STOCK_DAYS + 7)
        ].copy()

        if candidates.empty:
            continue

        # Score candidates: prefer closer facilities with high surplus
        scored_donors = []
        for d_rec in candidates.to_dict("records"):
            from_h = d_rec["hospital_id"]
            link = distance_matrix.get((from_h, to_h))
            if not link:
                continue
            d_state = state[(from_h, m_id)]
            d_adc = float(d_state["ml_forecast_adc"])
            # Donor must keep at least safety stock + 7 days buffer (14 days total)
            donor_min_keep = int(math.ceil(d_adc * (SAFETY_STOCK_DAYS + 7)))
            available_to_give = max(0, int(d_state["usable_stock"]) - donor_min_keep)
            if available_to_give <= 0:
                continue
            scored_donors.append((link["distance_km"], -available_to_give, from_h, link))

        scored_donors.sort()

        for dist_km, _, from_h, link in scored_donors:
            if need_remaining <= 0:
                break

            d_state = state[(from_h, m_id)]
            d_adc = float(d_state["ml_forecast_adc"])
            donor_min_keep = int(math.ceil(d_adc * (SAFETY_STOCK_DAYS + 7)))
            donor_giveable = max(0, int(d_state["usable_stock"]) - donor_min_keep)
            if donor_giveable <= 0:
                continue

            transit_days = math.ceil(link["transit_hours"] / 24.0)
            donor_batches = batch_pool[
                (batch_pool["hospital_id"] == from_h) & (batch_pool["medicine_id"] == m_id)
            ]

            for b_rec in donor_batches.to_dict("records"):
                if need_remaining <= 0 or donor_giveable <= 0:
                    break
                b_id = b_rec["batch_id"]
                b_avail = int(batch_qty_map.get(b_id, 0))
                if b_avail <= 0:
                    continue

                days_to_exp = int(b_rec["days_to_expiry"])
                shelf_life_on_arrival = days_to_exp - transit_days
                if shelf_life_on_arrival < MIN_SHELF_LIFE_ON_ARRIVAL:
                    continue

                # Recipient must be able to consume the transferred units before expiry
                max_consumable_by_rec = int(math.floor(shelf_life_on_arrival * to_adc))
                if max_consumable_by_rec <= 0:
                    continue

                qty = min(need_remaining, donor_giveable, b_avail, max_consumable_by_rec)
                if qty <= 0:
                    continue

                # Calculate transparent before/after metrics
                donor_stock_before = int(d_state["usable_stock"])
                donor_stock_after = donor_stock_before - qty
                donor_dos_before = round(donor_stock_before / d_adc, 1)
                donor_dos_after = round(donor_stock_after / d_adc, 1)

                rec_stock_before = int(state[(to_h, m_id)]["usable_stock"])
                rec_stock_after = rec_stock_before + qty
                rec_dos_before = round(rec_stock_before / to_adc, 1)
                rec_dos_after = round(rec_stock_after / to_adc, 1)
                if rec_dos_after <= rec_dos_before:
                    continue

                # Estimate wastage prevented if donor couldn't consume this batch before expiry
                donor_consumable = int(math.floor(days_to_exp * d_adc))
                donor_excess_expiring = max(0, b_avail - donor_consumable)
                wastage_saved_units = min(qty, donor_excess_expiring)
                unit_cost = float(rec["unit_cost_usd"])
                wastage_saved_usd = round(wastage_saved_units * unit_cost, 2)
                transfer_value_usd = round(qty * unit_cost, 2)
                est_cost = float(link["estimated_cost_usd"])

                # Update state
                d_state["usable_stock"] = donor_stock_after
                state[(to_h, m_id)]["usable_stock"] = rec_stock_after
                batch_qty_map[b_id] = b_avail - qty
                donor_giveable -= qty
                need_remaining -= qty

                priority = (
                    "URGENT"
                    if rec_dos_before < 5.0 or rec["stockout_before_lead_time"]
                    else "RECOMMENDED"
                )
                rationale = (
                    f"{rec['hospital_name']} has {rec_dos_before}d stock left "
                    f"(below {WARNING_STOCK_DAYS}d threshold). "
                    f"{d_state['hospital_name']} holds {donor_dos_before}d stock and stays at "
                    f"{donor_dos_after}d after donating {qty} {rec['unit']} "
                    f"(Batch {b_id}, expires in {days_to_exp}d)."
                )

                recommendations.append(
                    {
                        "priority": priority,
                        "medicine_id": m_id,
                        "medicine_name": rec["medicine_name"],
                        "category": rec["category"],
                        "unit": rec["unit"],
                        "from_hospital_id": from_h,
                        "from_hospital_name": d_state["hospital_name"],
                        "to_hospital_id": to_h,
                        "to_hospital_name": rec["hospital_name"],
                        "batch_id": b_id,
                        "batch_expiry_date": b_rec["expiry_date"],
                        "days_to_expiry": days_to_exp,
                        "recommended_qty": qty,
                        "distance_km": dist_km,
                        "transit_hours": link["transit_hours"],
                        "estimated_cost_usd": est_cost,
                        "transfer_value_usd": transfer_value_usd,
                        "wastage_saved_units": wastage_saved_units,
                        "wastage_saved_usd": wastage_saved_usd,
                        "donor_dos_before": donor_dos_before,
                        "donor_dos_after": donor_dos_after,
                        "recipient_dos_before": rec_dos_before,
                        "recipient_dos_after": rec_dos_after,
                        "rationale": rationale,
                    }
                )

    df = pd.DataFrame(recommendations)
    if df.empty:
        return df
    return df.sort_values(
        ["priority", "wastage_saved_usd", "recipient_dos_before"],
        ascending=[False, False, True],
    ).reset_index(drop=True)


def generate_procurement_plan(
    intel_df: pd.DataFrame,
    redistribution_df: pd.DataFrame,
    existing_orders_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Generate lead-time-aware procurement recommendations accounting for transfers & open POs."""
    # Sum inbound redistribution per (to_hospital_id, medicine_id)
    inbound_map: Dict[Tuple[str, str], int] = {}
    if redistribution_df is not None and not redistribution_df.empty:
        grp = redistribution_df.groupby(["to_hospital_id", "medicine_id"])["recommended_qty"].sum()
        inbound_map = grp.to_dict()

    open_po_map: Dict[Tuple[str, str], int] = {}
    if existing_orders_df is not None and not existing_orders_df.empty:
        open_pos = existing_orders_df[existing_orders_df["status"] == "ORDERED"]
        if not open_pos.empty:
            open_po_map = open_pos.groupby(["hospital_id", "medicine_id"])["quantity"].sum().to_dict()

    rows: List[dict] = []
    for rec in intel_df.to_dict("records"):
        key = (rec["hospital_id"], rec["medicine_id"])
        usable = int(rec["usable_stock"])
        inbound_trf = int(inbound_map.get(key, 0))
        open_po = int(open_po_map.get(key, 0))
        effective_stock = usable + inbound_trf + open_po

        adc = float(rec["ml_forecast_adc"])
        lead_time = int(rec["effective_lead_time_days"])
        reorder_pt = int(rec["reorder_point_units"])

        # Trigger procurement when actual on-hand + open PO stock is at or below reorder point
        if (usable + open_po) > reorder_pt:
            continue

        # Target stock covers TARGET_STOCK_DAYS + lead_time demand; offset by inbound transfers & open POs
        target_level = int(math.ceil(adc * (TARGET_STOCK_DAYS + lead_time)))
        order_qty = target_level - effective_stock
        if order_qty <= 0:
            continue
        unit_cost = float(rec["unit_cost_usd"])
        total_cost = round(order_qty * unit_cost, 2)

        projected_dos_with_inbound = round((usable + inbound_trf + open_po) / adc, 1)
        if projected_dos_with_inbound < lead_time:
            urgency = "EMERGENCY"
        elif rec["stock_status"] in ("CRITICAL", "WARNING"):
            urgency = "HIGH"
        else:
            urgency = "ROUTINE"

        formula_str = (
            f"Target ({target_level} = {adc:.1f}/d × ({TARGET_STOCK_DAYS}d + {lead_time}d LT)) "
            f"- Effective Stock ({usable} on-hand + {inbound_trf} transfer + {open_po} open PO) "
            f"= {order_qty} {rec['unit']}"
        )

        rows.append(
            {
                "urgency": urgency,
                "hospital_id": rec["hospital_id"],
                "hospital_name": rec["hospital_name"],
                "medicine_id": rec["medicine_id"],
                "medicine_name": rec["medicine_name"],
                "category": rec["category"],
                "unit": rec["unit"],
                "on_hand_stock": usable,
                "inbound_transfer_qty": inbound_trf,
                "open_po_qty": open_po,
                "reorder_point_units": reorder_pt,
                "ml_forecast_adc": adc,
                "lead_time_days": lead_time,
                "days_of_stock_now": rec["days_of_stock"],
                "recommended_order_qty": order_qty,
                "unit_cost_usd": unit_cost,
                "estimated_cost_usd": total_cost,
                "calculation_formula": formula_str,
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    urgency_rank = {"EMERGENCY": 0, "HIGH": 1, "ROUTINE": 2}
    df["_rank"] = df["urgency"].map(urgency_rank)
    return df.sort_values(["_rank", "days_of_stock_now"]).drop(columns=["_rank"]).reset_index(drop=True)
