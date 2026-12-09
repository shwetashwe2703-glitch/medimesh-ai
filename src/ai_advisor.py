"""Transparent AI Decision Centre engine (zero external APIs required)."""

from __future__ import annotations

from typing import Dict, List

import pandas as pd


def build_decision_feed(
    intel_df: pd.DataFrame,
    expiry_df: pd.DataFrame,
    redist_df: pd.DataFrame,
    proc_df: pd.DataFrame,
) -> List[Dict[str, str]]:
    """Generate a prioritized, explainable list of AI decisions across the network."""
    decisions: List[Dict[str, str]] = []

    # 1. Urgent Redistribution Decisions
    if redist_df is not None and not redist_df.empty:
        for row in redist_df.head(5).to_dict("records"):
            savings_note = (
                f" Saves **${row['wastage_saved_usd']:,.2f}** in near-expiry wastage."
                if row["wastage_saved_usd"] > 0
                else ""
            )
            decisions.append(
                {
                    "severity": "CRITICAL" if row["priority"] == "URGENT" else "HIGH",
                    "type": "REDISTRIBUTION",
                    "title": (
                        f"Transfer {row['recommended_qty']} {row['unit']} of {row['medicine_name']} "
                        f"({row['from_hospital_name']} → {row['to_hospital_name']})"
                    ),
                    "summary": (
                        f"{row['to_hospital_name']} is at **{row['recipient_dos_before']} days** of stock. "
                        f"Moving Batch `{row['batch_id']}` raises recipient to **{row['recipient_dos_after']} days** "
                        f"while donor stays safely at **{row['donor_dos_after']} days**.{savings_note}"
                    ),
                    "math": (
                        f"Transit: {row['distance_km']} km ({row['transit_hours']}h) | "
                        f"Logistics Cost: ${row['estimated_cost_usd']:,.2f} | "
                        f"Batch Expiry: {row['days_to_expiry']}d remaining"
                    ),
                }
            )

    # 2. Emergency Procurement Decisions
    if proc_df is not None and not proc_df.empty:
        emerg = proc_df[proc_df["urgency"] == "EMERGENCY"].head(4)
        for row in emerg.to_dict("records"):
            decisions.append(
                {
                    "severity": "CRITICAL",
                    "type": "PROCUREMENT",
                    "title": (
                        f"Emergency PO: {row['recommended_order_qty']} {row['unit']} of {row['medicine_name']} "
                        f"for {row['hospital_name']}"
                    ),
                    "summary": (
                        f"Projected stock ({row['days_of_stock_now']}d) is shorter than supplier lead time "
                        f"({row['lead_time_days']}d), even after accounting for internal transfers."
                    ),
                    "math": row["calculation_formula"],
                }
            )

    # 3. Expiry Wastage Alerts
    if expiry_df is not None and not expiry_df.empty:
        high_waste = expiry_df[expiry_df["wastage_value_usd"] > 100].head(3)
        for row in high_waste.to_dict("records"):
            decisions.append(
                {
                    "severity": "WARNING",
                    "type": "EXPIRY_RISK",
                    "title": (
                        f"Expiry Wastage Risk: {row['projected_wastage_units']} {row['unit']} of "
                        f"{row['medicine_name']} at {row['hospital_name']}"
                    ),
                    "summary": (
                        f"Batch `{row['batch_id']}` expires in **{row['days_to_expiry']} days** "
                        f"({row['expiry_date']}). At current ADC ({row['facility_adc']}/day), "
                        f"**${row['wastage_value_usd']:,.2f}** worth of stock will go unused."
                    ),
                    "math": (
                        f"Batch Qty ({row['quantity']}) - "
                        f"(ADC {row['facility_adc']}/d × {max(0, row['days_to_expiry'])}d) = "
                        f"{row['projected_wastage_units']} excess units"
                    ),
                }
            )

    return decisions


def answer_natural_language_query(
    query: str,
    intel_df: pd.DataFrame,
    expiry_df: pd.DataFrame,
    redist_df: pd.DataFrame,
    proc_df: pd.DataFrame,
) -> str:
    """Interpret user questions and return transparent, data-backed answers."""
    q = query.strip().lower()
    if not q:
        return "Please enter a question about stockouts, expiry, redistribution, or procurement."

    # Multi-token entity matching (ignoring generic facility/unit words)
    stop_tokens = {
        "hospital", "medical", "center", "general", "clinic", "district",
        "regional", "specialty", "pediatric", "community", "trauma", "vials",
        "ampoules", "pens", "100u/ml", "1mg/ml", "4mg/4ml", "4mg/2ml", "10mg/ml", "150mg/3ml",
    }

    def _matches_entity(entity_name: str, query_text: str) -> bool:
        tokens = [
            t.strip(".,()/")
            for t in entity_name.lower().split()
            if len(t.strip(".,()/")) >= 3 and t.strip(".,()/") not in stop_tokens
        ]
        return any(tok in query_text for tok in tokens)

    matched_meds = [
        m for m in intel_df["medicine_name"].unique() if _matches_entity(m, q)
    ]
    matched_hosps = [
        h for h in intel_df["hospital_name"].unique() if _matches_entity(h, q)
    ]

    sub_intel = intel_df.copy()
    if matched_meds:
        sub_intel = sub_intel[sub_intel["medicine_name"].isin(matched_meds)]
    if matched_hosps:
        sub_intel = sub_intel[sub_intel["hospital_name"].isin(matched_hosps)]

    if any(k in q for k in ["7 day", "seven day", "within 7", "run out"]):
        soon = sub_intel[sub_intel["days_of_stock"] <= 7.0].sort_values("days_of_stock")
        if soon.empty:
            return "No medicines are projected to run out within 7 days for your filter."
        bullets = "\n".join(
            f"- **{r['medicine_name']}** @ **{r['hospital_name']}**: **{r['days_of_stock']}d left** "
            f"({r['usable_stock']} {r['unit']} ÷ {r['ml_forecast_adc']}/day, Stockout: {r['predicted_stockout_date']})"
            for r in soon.head(6).to_dict("records")
        )
        return f"**Medicines Projected to Deplete Within 7 Days ({len(soon)} total):**\n\n{bullets}"

    if any(k in q for k in ["expir", "waste", "wastage", "fefo", "spoil"]):
        exp_sub = expiry_df[expiry_df["days_to_expiry"] <= 60]
        if matched_meds:
            exp_sub = exp_sub[exp_sub["medicine_name"].isin(matched_meds)]
        if matched_hosps:
            exp_sub = exp_sub[exp_sub["hospital_name"].isin(matched_hosps)]
        if exp_sub.empty:
            return "No batches are expiring within 60 days for your filter."
        total_waste = exp_sub["wastage_value_usd"].sum()
        top = exp_sub.iloc[0]
        return (
            f"**Expiry Intelligence Summary:** There are **{len(exp_sub)} batches** expiring within 60 days, "
            f"representing **${total_waste:,.2f}** in projected wastage value.\n\n"
            f"- **Highest Risk Batch:** `{top['batch_id']}` ({top['medicine_name']} at {top['hospital_name']}) — "
            f"expires in **{top['days_to_expiry']} days** ({top['quantity']} {top['unit']}, "
            f"${top['wastage_value_usd']:,.2f} projected wastage at {top['facility_adc']}/day ADC)."
        )

    if any(k in q for k in ["transfer", "redistrib", "move", "surplus", "donate"]):
        r_sub = redist_df.copy() if redist_df is not None else pd.DataFrame()
        if not r_sub.empty and matched_meds:
            r_sub = r_sub[r_sub["medicine_name"].isin(matched_meds)]
        if r_sub.empty:
            return "No safe redistribution transfers are currently recommended for this scope."
        total_qty = int(r_sub["recommended_qty"].sum())
        total_saved = float(r_sub["wastage_saved_usd"].sum())
        top = r_sub.iloc[0]
        return (
            f"**Redistribution Plan:** MEDIMESH AI recommends **{len(r_sub)} safe transfers** totaling "
            f"**{total_qty:,} units** and saving **${total_saved:,.2f}** from expiry.\n\n"
            f"- **Top Priority:** Move **{top['recommended_qty']} {top['unit']}** of **{top['medicine_name']}** "
            f"from **{top['from_hospital_name']}** to **{top['to_hospital_name']}** "
            f"({top['distance_km']} km, {top['transit_hours']}h transit). "
            f"Recipient stock improves from **{top['recipient_dos_before']}d → {top['recipient_dos_after']}d**."
        )

    if any(k in q for k in ["order", "procure", "buy", "purchase", "po", "budget", "cost"]):
        p_sub = proc_df.copy() if proc_df is not None else pd.DataFrame()
        if not p_sub.empty and matched_meds:
            p_sub = p_sub[p_sub["medicine_name"].isin(matched_meds)]
        if p_sub.empty:
            return "All filtered items are above their reorder points; no procurement orders needed right now."
        total_cost = float(p_sub["estimated_cost_usd"].sum())
        emerg_cnt = int((p_sub["urgency"] == "EMERGENCY").sum())
        top = p_sub.iloc[0]
        return (
            f"**Procurement Summary:** **{len(p_sub)} orders** recommended (**{emerg_cnt} EMERGENCY**) "
            f"at a total estimated cost of **${total_cost:,.2f}**.\n\n"
            f"- **Most Urgent:** Order **{top['recommended_order_qty']} {top['unit']}** of **{top['medicine_name']}** "
            f"for **{top['hospital_name']}** (${top['estimated_cost_usd']:,.2f}, {top['lead_time_days']}d lead time). "
            f"Formula: `{top['calculation_formula']}`"
        )

    # Default: Stockout / Risk / Status overview
    crit = sub_intel[sub_intel["stock_status"] == "CRITICAL"]
    warn = sub_intel[sub_intel["stock_status"] == "WARNING"]
    surp = sub_intel[sub_intel["stock_status"] == "SURPLUS"]
    if sub_intel.empty:
        return "No matching hospital/medicine records found."
    top = sub_intel.iloc[0]
    return (
        f"**Network Risk Snapshot:** Found **{len(crit)} CRITICAL**, **{len(warn)} WARNING**, and "
        f"**{len(surp)} SURPLUS** positions.\n\n"
        f"- **Highest Stockout Risk:** **{top['medicine_name']}** at **{top['hospital_name']}** — "
        f"**{top['usable_stock']} {top['unit']}** on hand, ML forecast ADC **{top['ml_forecast_adc']}/day** "
        f"(Trend: {top['trend_direction']}), leaving **{top['days_of_stock']} days of stock** "
        f"(Predicted stockout: **{top['predicted_stockout_date']}**, Risk Score: **{top['risk_score']}/100**)."
    )
