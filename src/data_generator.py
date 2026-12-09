"""Realistic seeded healthcare dataset generator for MEDIMESH AI."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import numpy as np

from src.database import _bump_revision, clear_all_tables, get_connection, init_db, is_db_populated

HOSPITALS = [
    ("HOSP-01", "Metro Apex Trauma Center", "Central Metro", "Metro Core", "Level 1 Trauma Hub", 650, 37.7749, -122.4194, 1),
    ("HOSP-02", "Bayview Regional Medical", "East Harbor", "East Bay", "Regional Medical Center", 480, 37.8044, -122.2712, 1),
    ("HOSP-03", "Northgate General Hospital", "North Corridor", "North", "Urban General Hospital", 340, 37.9735, -122.5311, 1),
    ("HOSP-04", "St. Jude Specialty & Pediatric", "Westside", "Peninsula", "Pediatric & Specialty", 260, 37.6879, -122.4702, 1),
    ("HOSP-05", "Valley Crest District Hospital", "South Valley", "South", "Rural District Hospital", 140, 37.5485, -121.9886, 1),
    ("HOSP-06", "Highland Community Clinic", "Highland Ridge", "East Ridge", "Community Hospital", 110, 37.8716, -122.1500, 0),
]

MEDICINES = [
    ("MED-01", "Ceftriaxone 1g IV", "Ceftriaxone", "Antibiotic", "vials", 14.50, 5, 0, 9),
    ("MED-02", "Insulin Glargine 100U/mL", "Insulin Glargine", "Endocrine", "pens", 38.00, 7, 1, 9),
    ("MED-03", "Epinephrine 1mg/mL", "Epinephrine", "Emergency / ICU", "ampoules", 9.20, 4, 0, 10),
    ("MED-04", "Norepinephrine 4mg/4mL", "Norepinephrine", "Emergency / ICU", "vials", 22.00, 6, 0, 10),
    ("MED-05", "Heparin Sodium 5000U", "Heparin", "Cardiac", "vials", 11.40, 5, 0, 9),
    ("MED-06", "Meropenem 1g IV", "Meropenem", "Antibiotic", "vials", 42.50, 8, 0, 9),
    ("MED-07", "Alteplase (tPA) 50mg", "Alteplase", "Thrombolytic", "vials", 890.00, 10, 1, 10),
    ("MED-08", "Ondansetron 4mg/2mL", "Ondansetron", "Supportive Care", "ampoules", 4.80, 4, 0, 6),
    ("MED-09", "Propofol 10mg/mL", "Propofol", "Anesthesia / ICU", "vials", 18.60, 6, 0, 9),
    ("MED-10", "Vancomycin 1g IV", "Vancomycin", "Antibiotic", "vials", 24.00, 7, 0, 8),
    ("MED-11", "Amiodarone 150mg/3mL", "Amiodarone", "Cardiac", "ampoules", 16.50, 5, 0, 9),
    ("MED-12", "Immunoglobulin (IVIG) 5g", "IVIG", "Biologics", "vials", 460.00, 12, 1, 8),
]

SUPPLIERS = [
    "MedCore Pharma Distributors",
    "BioShield Cold-Chain Logistics",
    "Apex Generics Supply",
    "Vanguard Hospital Pharma",
]


def seed_database(force_reset: bool = False, db_path: Optional[Path] = None) -> None:
    """Populate SQLite with realistic 6-hospital, 12-medicine healthcare network data."""
    init_db(db_path)
    if is_db_populated(db_path) and not force_reset:
        return

    if force_reset:
        clear_all_tables(db_path)

    rng = np.random.default_rng(42)
    today = date.today()
    conn = get_connection(db_path)

    try:
        conn.executemany(
            """
            INSERT INTO hospitals
                (hospital_id, name, city, region, facility_type, bed_capacity, latitude, longitude, cold_chain_capable)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            HOSPITALS,
        )

        conn.executemany(
            """
            INSERT INTO medicines
                (medicine_id, name, generic_name, category, unit, unit_cost_usd, lead_time_days, cold_chain_required, criticality_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            MEDICINES,
        )

        # Base daily consumption per medicine scaled by hospital bed capacity
        base_demand_per_100_beds = {
            "MED-01": 12.0,
            "MED-02": 9.0,
            "MED-03": 7.5,
            "MED-04": 5.0,
            "MED-05": 11.0,
            "MED-06": 4.5,
            "MED-07": 0.8,
            "MED-08": 14.0,
            "MED-09": 8.0,
            "MED-10": 6.0,
            "MED-11": 4.2,
            "MED-12": 1.1,
        }

        # Curated scenario overrides: (hospital_id, medicine_id) -> (target_days_of_stock, near_expiry_ratio, trend_slope)
        scenario_profiles = {
            # Critical shortages at high-volume hubs
            ("HOSP-01", "MED-03"): (2.5, 0.0, 0.045),   # Metro Apex critically low on Epinephrine, rising demand
            ("HOSP-01", "MED-06"): (3.2, 0.0, 0.035),   # Metro Apex critically low on Meropenem
            ("HOSP-02", "MED-02"): (3.0, 0.0, 0.030),   # Bayview low on Insulin Glargine
            ("HOSP-02", "MED-04"): (4.0, 0.0, 0.025),   # Bayview low on Norepinephrine
            ("HOSP-03", "MED-07"): (2.0, 0.0, 0.020),   # Northgate critically low on Alteplase (tPA)
            ("HOSP-05", "MED-01"): (3.5, 0.0, 0.040),   # Valley Crest low on Ceftriaxone
            ("HOSP-04", "MED-12"): (4.2, 0.0, 0.025),   # St. Jude low on IVIG
            ("HOSP-06", "MED-05"): (4.5, 0.0, 0.020),   # Highland low on Heparin

            # Surplus + near-expiry at other facilities (ideal redistribution candidates!)
            ("HOSP-03", "MED-03"): (48.0, 0.45, -0.010), # Northgate has surplus Epinephrine + near-expiry batch
            ("HOSP-04", "MED-06"): (44.0, 0.40, -0.005), # St. Jude has surplus Meropenem + near-expiry batch
            ("HOSP-01", "MED-02"): (42.0, 0.35, 0.000),  # Metro Apex has surplus Insulin Glargine
            ("HOSP-05", "MED-04"): (50.0, 0.30, -0.010), # Valley Crest has surplus Norepinephrine
            ("HOSP-02", "MED-07"): (38.0, 0.50, 0.000),  # Bayview has surplus Alteplase expiring soon ($890/vial!)
            ("HOSP-02", "MED-01"): (45.0, 0.35, 0.000),  # Bayview has surplus Ceftriaxone
            ("HOSP-01", "MED-12"): (36.0, 0.40, 0.000),  # Metro Apex has surplus IVIG expiring soon ($460/vial!)
            ("HOSP-03", "MED-05"): (46.0, 0.35, 0.000),  # Northgate has surplus Heparin

            # Additional warning-level & expiry-watch items
            ("HOSP-04", "MED-09"): (8.0, 0.15, 0.030),
            ("HOSP-05", "MED-10"): (7.5, 0.20, 0.020),
            ("HOSP-02", "MED-11"): (8.5, 0.10, 0.015),
            ("HOSP-06", "MED-08"): (55.0, 0.50, -0.015),
        }

        consumption_rows = []
        batch_rows = []
        batch_counter = 1001

        for h_id, _, _, _, _, beds, _, _, cold_capable in HOSPITALS:
            scale = beds / 100.0
            for m_id, _, _, _, _, _, _, cold_req, _ in MEDICINES:
                # Non-cold-chain community clinic does not stock cold-chain biologics/tPA
                if cold_req == 1 and cold_capable == 0:
                    continue

                base_adc = max(1.0, base_demand_per_100_beds[m_id] * scale * rng.uniform(0.85, 1.15))
                profile = scenario_profiles.get((h_id, m_id))
                if profile:
                    target_dos, near_exp_ratio, trend_slope = profile
                else:
                    target_dos = float(rng.uniform(14.0, 32.0))
                    near_exp_ratio = float(rng.choice([0.0, 0.0, 0.15, 0.25]))
                    trend_slope = float(rng.uniform(-0.008, 0.018))

                # Generate 60 days of consumption history
                recent_vals = []
                for days_ago in range(59, -1, -1):
                    d = today - timedelta(days=days_ago)
                    day_idx = 59 - days_ago
                    weekday_factor = 0.85 if d.weekday() >= 5 else 1.05
                    trend_factor = max(0.5, 1.0 + trend_slope * (day_idx - 30) / 10.0)
                    expected = base_adc * weekday_factor * trend_factor
                    qty = max(0, int(rng.poisson(lam=max(0.4, expected))))
                    consumption_rows.append((h_id, m_id, d.isoformat(), qty))
                    if days_ago < 30:
                        recent_vals.append(qty)

                actual_adc = max(0.5, float(np.mean(recent_vals)))
                total_stock = max(2, int(round(actual_adc * target_dos)))

                # Split total_stock into 2-3 realistic batches
                if near_exp_ratio > 0 and total_stock >= 6:
                    near_qty = max(2, int(round(total_stock * near_exp_ratio)))
                    fresh_qty = total_stock - near_qty
                    exp_days_near = int(rng.integers(14, 29))
                    exp_days_fresh = int(rng.integers(110, 260))

                    batch_rows.append((
                        f"BCH-{batch_counter}",
                        h_id,
                        m_id,
                        near_qty,
                        (today + timedelta(days=exp_days_near)).isoformat(),
                        (today - timedelta(days=int(rng.integers(90, 180)))).isoformat(),
                        SUPPLIERS[batch_counter % len(SUPPLIERS)],
                    ))
                    batch_counter += 1

                    if fresh_qty > 0:
                        batch_rows.append((
                            f"BCH-{batch_counter}",
                            h_id,
                            m_id,
                            fresh_qty,
                            (today + timedelta(days=exp_days_fresh)).isoformat(),
                            (today - timedelta(days=int(rng.integers(5, 35)))).isoformat(),
                            SUPPLIERS[batch_counter % len(SUPPLIERS)],
                        ))
                        batch_counter += 1
                else:
                    # 2 healthy/watch batches
                    q1 = max(1, int(round(total_stock * 0.4)))
                    q2 = total_stock - q1
                    exp1 = int(rng.integers(45, 95))
                    exp2 = int(rng.integers(140, 320))
                    batch_rows.append((
                        f"BCH-{batch_counter}",
                        h_id,
                        m_id,
                        q1,
                        (today + timedelta(days=exp1)).isoformat(),
                        (today - timedelta(days=int(rng.integers(30, 80)))).isoformat(),
                        SUPPLIERS[batch_counter % len(SUPPLIERS)],
                    ))
                    batch_counter += 1
                    if q2 > 0:
                        batch_rows.append((
                            f"BCH-{batch_counter}",
                            h_id,
                            m_id,
                            q2,
                            (today + timedelta(days=exp2)).isoformat(),
                            (today - timedelta(days=int(rng.integers(3, 25)))).isoformat(),
                            SUPPLIERS[batch_counter % len(SUPPLIERS)],
                        ))
                        batch_counter += 1

        conn.executemany(
            """
            INSERT INTO consumption_history (hospital_id, medicine_id, date, quantity_consumed)
            VALUES (?, ?, ?, ?)
            """,
            consumption_rows,
        )
        conn.executemany(
            """
            INSERT INTO inventory_batches
                (batch_id, hospital_id, medicine_id, quantity, expiry_date, received_date, supplier)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            batch_rows,
        )
        _bump_revision(conn)
        conn.commit()
    finally:
        conn.close()
