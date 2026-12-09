"""Core supply chain analytics, ML demand forecasting, and expiry intelligence."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from src.config import (
    AVG_SPEED_KMH,
    BASE_DISPATCH_FEE_USD,
    BASE_HANDLING_HOURS,
    COST_PER_KM_USD,
    CRITICAL_STOCK_DAYS,
    EXPIRY_CRITICAL_DAYS,
    EXPIRY_WARNING_DAYS,
    EXPIRY_WATCH_DAYS,
    SAFETY_STOCK_DAYS,
    SURPLUS_STOCK_DAYS,
    TARGET_STOCK_DAYS,
    WARNING_STOCK_DAYS,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_distance_matrix(
    hospitals_df: pd.DataFrame,
) -> Dict[Tuple[str, str], Dict[str, float]]:
    """Precompute pairwise distance, transit hours, and logistics cost between hospitals."""
    matrix: Dict[Tuple[str, str], Dict[str, float]] = {}
    records = hospitals_df.to_dict("records")
    for src in records:
        for dst in records:
            if src["hospital_id"] == dst["hospital_id"]:
                continue
            dist = haversine_km(
                src["latitude"], src["longitude"], dst["latitude"], dst["longitude"]
            )
            # Road factor 1.25x over straight-line Haversine
            road_km = round(dist * 1.25, 1)
            transit_hours = round(BASE_HANDLING_HOURS + (road_km / AVG_SPEED_KMH), 1)
            cost_usd = round(BASE_DISPATCH_FEE_USD + (road_km * COST_PER_KM_USD), 2)
            matrix[(src["hospital_id"], dst["hospital_id"])] = {
                "distance_km": road_km,
                "transit_hours": transit_hours,
                "estimated_cost_usd": cost_usd,
            }
    return matrix


def _fit_demand_trend(daily_quantities: np.ndarray) -> Tuple[float, float, str]:
    """Fit a Ridge regression on daily consumption to estimate trend slope and 14d forecast."""
    n = len(daily_quantities)
    if n < 7:
        mean_val = float(np.mean(daily_quantities)) if n > 0 else 0.5
        return 0.0, max(0.1, mean_val), "Stable"

    x = np.arange(n, dtype=float).reshape(-1, 1)
    y = daily_quantities.astype(float)
    model = Ridge(alpha=10.0)
    model.fit(x, y)
    slope = float(model.coef_[0])

    # Forecast average over next 14 days
    future_x = np.arange(n, n + 14, dtype=float).reshape(-1, 1)
    forecast_mean = float(np.mean(model.predict(future_x)))
    hist_mean = float(np.mean(y[-30:])) if n >= 30 else float(np.mean(y))
    # Blend 60% recent 30d mean + 40% ML trend projection for stability
    blended = max(0.2, 0.6 * hist_mean + 0.4 * max(0.1, forecast_mean))

    rel_slope = slope / max(0.5, hist_mean)
    if rel_slope > 0.008:
        direction = "Rising"
    elif rel_slope < -0.008:
        direction = "Declining"
    else:
        direction = "Stable"

    return round(slope, 4), round(blended, 2), direction


def compute_inventory_intelligence(
    hospitals_df: pd.DataFrame,
    medicines_df: pd.DataFrame,
    batches_df: pd.DataFrame,
    consumption_df: pd.DataFrame,
    demand_multiplier: float = 1.0,
    lead_time_delta_days: int = 0,
    reference_date: date | None = None,
) -> pd.DataFrame:
    """Compute stock levels, ADC, ML forecasts, stockout dates, and status for all pairs."""
    today = reference_date or date.today()
    today_str = today.isoformat()

    # Aggregate usable stock (not expired) and total stock
    batches = batches_df.copy()
    batches["is_usable"] = batches["expiry_date"] >= today_str
    usable_batches = batches[batches["is_usable"]]

    stock_agg = (
        usable_batches.groupby(["hospital_id", "medicine_id"], as_index=False)["quantity"]
        .sum()
        .rename(columns={"quantity": "usable_stock"})
    )
    earliest_exp = (
        usable_batches[usable_batches["quantity"] > 0]
        .groupby(["hospital_id", "medicine_id"], as_index=False)["expiry_date"]
        .min()
        .rename(columns={"expiry_date": "earliest_expiry_date"})
    )

    # Consumption stats
    cons = consumption_df.copy()
    cons["date_dt"] = pd.to_datetime(cons["date"])
    cons = cons.sort_values(["hospital_id", "medicine_id", "date_dt"])

    cutoff_30 = pd.Timestamp(today - timedelta(days=30))
    cutoff_7 = pd.Timestamp(today - timedelta(days=7))

    h_clean = hospitals_df.rename(columns={"name": "hospital_name"})
    m_clean = medicines_df.rename(columns={"name": "medicine_name"})

    pairs = (
        cons[["hospital_id", "medicine_id"]]
        .drop_duplicates()
        .merge(h_clean, on="hospital_id", how="left")
        .merge(m_clean, on="medicine_id", how="left")
        .merge(stock_agg, on=["hospital_id", "medicine_id"], how="left")
        .merge(earliest_exp, on=["hospital_id", "medicine_id"], how="left")
    )
    pairs["usable_stock"] = pairs["usable_stock"].fillna(0).astype(int)

    # Pre-group consumption series for fast lookup
    cons_groups = {
        (h_id, m_id): grp
        for (h_id, m_id), grp in cons.groupby(["hospital_id", "medicine_id"])
    }

    rows = []
    for rec in pairs.to_dict("records"):
        key = (rec["hospital_id"], rec["medicine_id"])
        grp = cons_groups.get(key)

        if grp is not None and len(grp) > 0:
            last_30 = grp[grp["date_dt"] >= cutoff_30]["quantity_consumed"].to_numpy()
            last_7 = grp[grp["date_dt"] >= cutoff_7]["quantity_consumed"].to_numpy()
            adc_30d = float(np.mean(last_30)) if len(last_30) > 0 else float(grp["quantity_consumed"].mean())
            adc_7d = float(np.mean(last_7)) if len(last_7) > 0 else adc_30d
            demand_std = float(np.std(last_30)) if len(last_30) > 1 else 0.0
            slope, ml_adc, trend_dir = _fit_demand_trend(grp["quantity_consumed"].to_numpy())
        else:
            adc_30d, adc_7d, demand_std, slope, ml_adc, trend_dir = 1.0, 1.0, 0.2, 0.0, 1.0, "Stable"

        adc_30d_adj = round(max(0.1, adc_30d * demand_multiplier), 2)
        adc_7d_adj = round(max(0.1, adc_7d * demand_multiplier), 2)
        effective_adc = round(max(0.1, ml_adc * demand_multiplier), 2)

        usable_stock = int(rec["usable_stock"])
        days_of_stock = round(usable_stock / effective_adc, 1)

        eff_lead_time = max(1, int(rec["lead_time_days"]) + int(lead_time_delta_days))
        safety_stock = int(math.ceil(effective_adc * SAFETY_STOCK_DAYS))
        reorder_point = int(math.ceil(effective_adc * eff_lead_time + safety_stock))

        if days_of_stock < 180:
            stockout_date = (today + timedelta(days=int(math.floor(days_of_stock)))).isoformat()
        else:
            stockout_date = "180+ days"

        stockout_before_lead = days_of_stock < eff_lead_time

        if days_of_stock < CRITICAL_STOCK_DAYS:
            status = "CRITICAL"
        elif days_of_stock < WARNING_STOCK_DAYS:
            status = "WARNING"
        elif days_of_stock > SURPLUS_STOCK_DAYS:
            status = "SURPLUS"
        else:
            status = "HEALTHY"

        # Surplus units available to donate without dropping below safety/target buffer
        min_keep = max(safety_stock, int(math.ceil(effective_adc * 21)))
        surplus_units = max(0, usable_stock - min_keep) if status == "SURPLUS" else 0
        shortage_units = (
            max(0, int(math.ceil(effective_adc * TARGET_STOCK_DAYS)) - usable_stock)
            if status in ("CRITICAL", "WARNING")
            else 0
        )

        # Composite risk score (0-100)
        dos_risk = max(0.0, min(1.0, (WARNING_STOCK_DAYS - days_of_stock) / WARNING_STOCK_DAYS))
        crit_weight = rec["criticality_score"] / 10.0
        lead_penalty = 0.2 if stockout_before_lead else 0.0
        risk_score = round(min(100.0, (dos_risk * 70.0 + crit_weight * 15.0 + lead_penalty * 100.0)), 1)

        inventory_value = round(usable_stock * float(rec["unit_cost_usd"]), 2)

        rows.append(
            {
                "hospital_id": rec["hospital_id"],
                "hospital_name": rec["hospital_name"],
                "city": rec["city"],
                "facility_type": rec["facility_type"],
                "cold_chain_capable": int(rec["cold_chain_capable"]),
                "medicine_id": rec["medicine_id"],
                "medicine_name": rec["medicine_name"],
                "category": rec["category"],
                "unit": rec["unit"],
                "unit_cost_usd": float(rec["unit_cost_usd"]),
                "cold_chain_required": int(rec["cold_chain_required"]),
                "criticality_score": int(rec["criticality_score"]),
                "usable_stock": usable_stock,
                "inventory_value_usd": inventory_value,
                "adc_30d": adc_30d_adj,
                "adc_7d": adc_7d_adj,
                "ml_forecast_adc": effective_adc,
                "demand_std": round(demand_std * demand_multiplier, 2),
                "trend_slope": round(slope * demand_multiplier, 4),
                "trend_direction": trend_dir,
                "days_of_stock": days_of_stock,
                "safety_stock_units": safety_stock,
                "reorder_point_units": reorder_point,
                "effective_lead_time_days": eff_lead_time,
                "predicted_stockout_date": stockout_date,
                "stockout_before_lead_time": stockout_before_lead,
                "stock_status": status,
                "surplus_units": surplus_units,
                "shortage_units": shortage_units,
                "risk_score": risk_score,
                "earliest_expiry_date": rec.get("earliest_expiry_date") or "N/A",
            }
        )

    df = pd.DataFrame(rows)
    # Fix medicine_name column cleanly from medicines_df
    med_map = medicines_df.set_index("medicine_id")["name"].to_dict()
    hosp_map = hospitals_df.set_index("hospital_id")["name"].to_dict()
    df["medicine_name"] = df["medicine_id"].map(med_map)
    df["hospital_name"] = df["hospital_id"].map(hosp_map)
    return df.sort_values(["risk_score", "days_of_stock"], ascending=[False, True]).reset_index(drop=True)


def compute_expiry_intelligence(
    hospitals_df: pd.DataFrame,
    medicines_df: pd.DataFrame,
    batches_df: pd.DataFrame,
    intel_df: pd.DataFrame,
    reference_date: date | None = None,
) -> pd.DataFrame:
    """Analyze batch-level expiry risk and projected wastage before consumption."""
    today = reference_date or date.today()
    active = batches_df[batches_df["quantity"] > 0].copy()

    med_map = medicines_df.set_index("medicine_id").to_dict("index")
    hosp_map = hospitals_df.set_index("hospital_id")["name"].to_dict()
    adc_map = intel_df.set_index(["hospital_id", "medicine_id"])["ml_forecast_adc"].to_dict()

    rows = []
    for rec in active.to_dict("records"):
        exp_date = date.fromisoformat(rec["expiry_date"])
        days_to_exp = (exp_date - today).days
        med = med_map[rec["medicine_id"]]
        adc = float(adc_map.get((rec["hospital_id"], rec["medicine_id"]), 1.0))

        if days_to_exp < 0:
            risk = "EXPIRED"
        elif days_to_exp <= EXPIRY_CRITICAL_DAYS:
            risk = "CRITICAL"
        elif days_to_exp <= EXPIRY_WARNING_DAYS:
            risk = "WARNING"
        elif days_to_exp <= EXPIRY_WATCH_DAYS:
            risk = "WATCH"
        else:
            risk = "HEALTHY"

        consumable_before_exp = int(math.floor(max(0, days_to_exp) * adc))
        projected_wastage_units = max(0, int(rec["quantity"]) - consumable_before_exp) if days_to_exp >= 0 else int(rec["quantity"])
        batch_value = round(int(rec["quantity"]) * float(med["unit_cost_usd"]), 2)
        wastage_value = round(projected_wastage_units * float(med["unit_cost_usd"]), 2)

        rows.append(
            {
                "batch_id": rec["batch_id"],
                "hospital_id": rec["hospital_id"],
                "hospital_name": hosp_map.get(rec["hospital_id"], rec["hospital_id"]),
                "medicine_id": rec["medicine_id"],
                "medicine_name": med["name"],
                "category": med["category"],
                "unit": med["unit"],
                "quantity": int(rec["quantity"]),
                "unit_cost_usd": float(med["unit_cost_usd"]),
                "batch_value_usd": batch_value,
                "expiry_date": rec["expiry_date"],
                "days_to_expiry": days_to_exp,
                "expiry_risk": risk,
                "facility_adc": round(adc, 2),
                "projected_wastage_units": projected_wastage_units,
                "wastage_value_usd": wastage_value,
                "supplier": rec["supplier"],
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values(["days_to_expiry", "wastage_value_usd"], ascending=[True, False]).reset_index(drop=True)


def forecast_medicine_demand_series(
    consumption_df: pd.DataFrame,
    hospital_id: str,
    medicine_id: str,
    horizon_days: int = 21,
    demand_multiplier: float = 1.0,
) -> pd.DataFrame:
    """Return historical + ML-forecasted daily demand series with confidence bounds."""
    sub = consumption_df[
        (consumption_df["hospital_id"] == hospital_id)
        & (consumption_df["medicine_id"] == medicine_id)
    ].sort_values("date")

    if sub.empty:
        return pd.DataFrame()

    y = sub["quantity_consumed"].to_numpy(dtype=float) * demand_multiplier
    n = len(y)
    x = np.arange(n, dtype=float).reshape(-1, 1)

    model = Ridge(alpha=10.0)
    model.fit(x, y)
    fitted = model.predict(x)
    resid_std = float(np.std(y - fitted)) if n > 2 else 1.0

    last_date = date.fromisoformat(sub["date"].iloc[-1])
    future_x = np.arange(n, n + horizon_days, dtype=float).reshape(-1, 1)
    future_pred = np.maximum(0.1, model.predict(future_x))

    hist_df = pd.DataFrame(
        {
            "date": sub["date"].tolist(),
            "actual": y.round(2),
            "forecast": fitted.round(2),
            "upper_bound": np.maximum(0, fitted + 1.28 * resid_std).round(2),
            "lower_bound": np.maximum(0, fitted - 1.28 * resid_std).round(2),
            "segment": "Historical",
        }
    )

    future_dates = [(last_date + timedelta(days=i + 1)).isoformat() for i in range(horizon_days)]
    fut_df = pd.DataFrame(
        {
            "date": future_dates,
            "actual": [None] * horizon_days,
            "forecast": future_pred.round(2),
            "upper_bound": np.maximum(0, future_pred + 1.28 * resid_std).round(2),
            "lower_bound": np.maximum(0, future_pred - 1.28 * resid_std).round(2),
            "segment": "Forecast",
        }
    )

    return pd.concat([hist_df, fut_df], ignore_index=True)


def evaluate_demand_forecasting(
    consumption_df: pd.DataFrame,
    holdout_days: int = 14,
) -> Dict[str, object]:
    """Evaluate Ridge demand forecasting via time-based holdout (MAE, RMSE, MAPE)."""
    if consumption_df.empty:
        return {
            "summary": {
                "series_evaluated": 0,
                "holdout_days": holdout_days,
                "mean_mae": 0.0,
                "mean_rmse": 0.0,
                "mean_mape": 0.0,
            },
            "per_series": pd.DataFrame(),
        }

    cons = consumption_df.sort_values(["hospital_id", "medicine_id", "date"])
    rows = []
    for (h_id, m_id), grp in cons.groupby(["hospital_id", "medicine_id"]):
        y = grp["quantity_consumed"].to_numpy(dtype=float)
        if len(y) < holdout_days + 14:
            continue

        train_y = y[:-holdout_days]
        test_y = y[-holdout_days:]

        train_x = np.arange(len(train_y), dtype=float).reshape(-1, 1)
        test_x = np.arange(len(train_y), len(y), dtype=float).reshape(-1, 1)

        model = Ridge(alpha=10.0)
        model.fit(train_x, train_y)
        preds = np.maximum(0.1, model.predict(test_x))

        abs_err = np.abs(test_y - preds)
        mae = float(np.mean(abs_err))
        rmse = float(np.sqrt(np.mean((test_y - preds) ** 2)))

        nz_mask = test_y > 0
        if np.any(nz_mask):
            mape = float(np.mean(abs_err[nz_mask] / test_y[nz_mask]) * 100.0)
        else:
            mape = None

        rows.append(
            {
                "hospital_id": h_id,
                "medicine_id": m_id,
                "train_days": len(train_y),
                "holdout_days": holdout_days,
                "mae": round(mae, 2),
                "rmse": round(rmse, 2),
                "mape_pct": round(mape, 1) if mape is not None else None,
            }
        )

    per_df = pd.DataFrame(rows)
    if per_df.empty:
        summary = {
            "series_evaluated": 0,
            "holdout_days": holdout_days,
            "mean_mae": 0.0,
            "mean_rmse": 0.0,
            "mean_mape": 0.0,
        }
    else:
        valid_mape = per_df["mape_pct"].dropna()
        summary = {
            "series_evaluated": int(len(per_df)),
            "holdout_days": int(holdout_days),
            "mean_mae": round(float(per_df["mae"].mean()), 2),
            "mean_rmse": round(float(per_df["rmse"].mean()), 2),
            "mean_mape": round(float(valid_mape.mean()), 1) if not valid_mape.empty else 0.0,
        }
    return {"summary": summary, "per_series": per_df}
