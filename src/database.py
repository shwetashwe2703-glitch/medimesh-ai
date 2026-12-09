"""SQLite persistence layer for MEDIMESH AI."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import DB_PATH


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Return a SQLite connection with foreign keys enabled."""
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    """Create all required tables if they do not exist."""
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS hospitals (
                hospital_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                region TEXT NOT NULL,
                facility_type TEXT NOT NULL,
                bed_capacity INTEGER NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                cold_chain_capable INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS medicines (
                medicine_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                generic_name TEXT NOT NULL,
                category TEXT NOT NULL,
                unit TEXT NOT NULL,
                unit_cost_usd REAL NOT NULL,
                lead_time_days INTEGER NOT NULL,
                cold_chain_required INTEGER NOT NULL DEFAULT 0,
                criticality_score INTEGER NOT NULL DEFAULT 5
            );

            CREATE TABLE IF NOT EXISTS inventory_batches (
                batch_id TEXT PRIMARY KEY,
                hospital_id TEXT NOT NULL,
                medicine_id TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity >= 0),
                expiry_date TEXT NOT NULL,
                received_date TEXT NOT NULL,
                supplier TEXT NOT NULL,
                FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
                FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id)
            );

            CREATE TABLE IF NOT EXISTS consumption_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hospital_id TEXT NOT NULL,
                medicine_id TEXT NOT NULL,
                date TEXT NOT NULL,
                quantity_consumed INTEGER NOT NULL CHECK (quantity_consumed >= 0),
                FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id),
                FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id)
            );

            CREATE TABLE IF NOT EXISTS transfer_logs (
                transfer_id TEXT PRIMARY KEY,
                from_hospital_id TEXT NOT NULL,
                to_hospital_id TEXT NOT NULL,
                medicine_id TEXT NOT NULL,
                batch_id TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                distance_km REAL NOT NULL,
                transit_hours REAL NOT NULL,
                estimated_cost_usd REAL NOT NULL,
                status TEXT NOT NULL,
                rationale TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS procurement_orders (
                order_id TEXT PRIMARY KEY,
                hospital_id TEXT NOT NULL,
                medicine_id TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                unit_cost_usd REAL NOT NULL,
                total_cost_usd REAL NOT NULL,
                lead_time_days INTEGER NOT NULL,
                expected_delivery_date TEXT NOT NULL,
                urgency TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_batches_hosp_med
                ON inventory_batches(hospital_id, medicine_id);
            CREATE INDEX IF NOT EXISTS idx_consumption_hosp_med_date
                ON consumption_history(hospital_id, medicine_id, date);

            CREATE TABLE IF NOT EXISTS db_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            INSERT OR IGNORE INTO db_metadata (key, value) VALUES ('revision', '1');
            """
        )
        conn.commit()
    finally:
        conn.close()


def _bump_revision(conn: sqlite3.Connection) -> None:
    """Increment the global SQLite revision counter within an active transaction."""
    conn.execute(
        """
        INSERT INTO db_metadata (key, value) VALUES ('revision', '1')
        ON CONFLICT(key) DO UPDATE SET value = CAST(CAST(value AS INTEGER) + 1 AS TEXT)
        """
    )


def get_db_revision(db_path: Optional[Path] = None) -> str:
    """Return a cross-session database revision key for cache invalidation."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT value FROM db_metadata WHERE key = 'revision'"
        ).fetchone()
        rev = row["value"] if row else "1"
        return f"{rev}:{date.today().isoformat()}"
    finally:
        conn.close()


def is_db_populated(db_path: Optional[Path] = None) -> bool:
    """Check whether hospitals and medicines already have data."""
    conn = get_connection(db_path)
    try:
        cur = conn.execute("SELECT COUNT(*) FROM hospitals")
        h_count = cur.fetchone()[0]
        cur = conn.execute("SELECT COUNT(*) FROM medicines")
        m_count = cur.fetchone()[0]
        return h_count > 0 and m_count > 0
    except sqlite3.Error:
        return False
    finally:
        conn.close()


def clear_all_tables(db_path: Optional[Path] = None) -> None:
    """Clear all rows from all tables for clean re-seeding."""
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            DELETE FROM procurement_orders;
            DELETE FROM transfer_logs;
            DELETE FROM consumption_history;
            DELETE FROM inventory_batches;
            DELETE FROM medicines;
            DELETE FROM hospitals;
            """
        )
        conn.commit()
    finally:
        conn.close()


def fetch_table_df(table_name: str, db_path: Optional[Path] = None) -> pd.DataFrame:
    """Load an entire SQLite table into a Pandas DataFrame."""
    allowed = {
        "hospitals",
        "medicines",
        "inventory_batches",
        "consumption_history",
        "transfer_logs",
        "procurement_orders",
    }
    if table_name not in allowed:
        raise ValueError(f"Invalid table name: {table_name}")
    conn = get_connection(db_path)
    try:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    finally:
        conn.close()


def add_inventory_batch(
    hospital_id: str,
    medicine_id: str,
    quantity: int,
    expiry_date: str,
    supplier: str = "Direct Restock",
    batch_id: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> str:
    """Insert a new inventory batch into SQLite."""
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")
    # Validate ISO date
    date.fromisoformat(expiry_date)

    bid = batch_id or f"BCH-{uuid.uuid4().hex[:8].upper()}"
    today_str = date.today().isoformat()
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO inventory_batches
                (batch_id, hospital_id, medicine_id, quantity, expiry_date, received_date, supplier)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (bid, hospital_id, medicine_id, int(quantity), expiry_date, today_str, supplier),
        )
        _bump_revision(conn)
        conn.commit()
        return bid
    finally:
        conn.close()


def record_consumption(
    hospital_id: str,
    medicine_id: str,
    quantity: int,
    consumption_date: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> int:
    """Record consumption and deduct stock using FEFO (First-Expired, First-Out)."""
    if quantity <= 0:
        raise ValueError("Consumption quantity must be positive.")

    c_date = consumption_date or date.today().isoformat()
    date.fromisoformat(c_date)
    today_str = date.today().isoformat()

    conn = get_connection(db_path)
    try:
        batches = conn.execute(
            """
            SELECT batch_id, quantity FROM inventory_batches
            WHERE hospital_id = ? AND medicine_id = ? AND quantity > 0 AND expiry_date >= ?
            ORDER BY expiry_date ASC
            """,
            (hospital_id, medicine_id, today_str),
        ).fetchall()

        total_avail = sum(r["quantity"] for r in batches)
        if total_avail < quantity:
            raise ValueError(
                f"Insufficient stock ({total_avail} units available) to record {quantity} consumed."
            )

        remaining = quantity
        for row in batches:
            if remaining <= 0:
                break
            deduct = min(remaining, row["quantity"])
            conn.execute(
                "UPDATE inventory_batches SET quantity = quantity - ? WHERE batch_id = ?",
                (deduct, row["batch_id"]),
            )
            remaining -= deduct

        conn.execute(
            """
            INSERT INTO consumption_history (hospital_id, medicine_id, date, quantity_consumed)
            VALUES (?, ?, ?, ?)
            """,
            (hospital_id, medicine_id, c_date, int(quantity)),
        )
        _bump_revision(conn)
        conn.commit()
        return quantity
    finally:
        conn.close()


def execute_redistribution_transfer(
    from_hospital_id: str,
    to_hospital_id: str,
    medicine_id: str,
    batch_id: str,
    quantity: int,
    distance_km: float,
    transit_hours: float,
    estimated_cost_usd: float,
    rationale: str,
    db_path: Optional[Path] = None,
) -> str:
    """Atomically transfer stock from a source batch to destination hospital and log it."""
    if quantity <= 0:
        raise ValueError("Transfer quantity must be positive.")
    if from_hospital_id == to_hospital_id:
        raise ValueError("Source and destination hospitals must be different.")

    conn = get_connection(db_path)
    try:
        src = conn.execute(
            """
            SELECT quantity, expiry_date, supplier FROM inventory_batches
            WHERE batch_id = ? AND hospital_id = ? AND medicine_id = ?
            """,
            (batch_id, from_hospital_id, medicine_id),
        ).fetchone()
        if src is None:
            raise ValueError(f"Source batch {batch_id} not found at {from_hospital_id}.")
        if src["expiry_date"] < date.today().isoformat():
            raise ValueError(f"Source batch {batch_id} is expired ({src['expiry_date']}) and cannot be transferred.")
        if src["quantity"] < quantity:
            raise ValueError(
                f"Source batch {batch_id} only has {src['quantity']} units; cannot transfer {quantity}."
            )

        # Deduct from source batch
        conn.execute(
            "UPDATE inventory_batches SET quantity = quantity - ? WHERE batch_id = ?",
            (int(quantity), batch_id),
        )

        # Create receiving batch at destination preserving original expiry date
        new_batch_id = f"TRF-{uuid.uuid4().hex[:7].upper()}"
        today_str = date.today().isoformat()
        conn.execute(
            """
            INSERT INTO inventory_batches
                (batch_id, hospital_id, medicine_id, quantity, expiry_date, received_date, supplier)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_batch_id,
                to_hospital_id,
                medicine_id,
                int(quantity),
                src["expiry_date"],
                today_str,
                f"Transfer from {from_hospital_id} ({batch_id})",
            ),
        )

        transfer_id = f"TXN-{uuid.uuid4().hex[:8].upper()}"
        conn.execute(
            """
            INSERT INTO transfer_logs
                (transfer_id, from_hospital_id, to_hospital_id, medicine_id, batch_id,
                 quantity, distance_km, transit_hours, estimated_cost_usd, status, rationale, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                transfer_id,
                from_hospital_id,
                to_hospital_id,
                medicine_id,
                batch_id,
                int(quantity),
                round(float(distance_km), 1),
                round(float(transit_hours), 1),
                round(float(estimated_cost_usd), 2),
                "EXECUTED",
                rationale,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        _bump_revision(conn)
        conn.commit()
        return transfer_id
    finally:
        conn.close()


def create_procurement_order(
    hospital_id: str,
    medicine_id: str,
    quantity: int,
    unit_cost_usd: float,
    lead_time_days: int,
    urgency: str,
    db_path: Optional[Path] = None,
) -> str:
    """Create a procurement purchase order in SQLite."""
    if quantity <= 0:
        raise ValueError("Order quantity must be positive.")

    order_id = f"PO-{uuid.uuid4().hex[:8].upper()}"
    expected_date = (date.today() + timedelta(days=int(lead_time_days))).isoformat()
    total_cost = round(float(quantity) * float(unit_cost_usd), 2)

    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO procurement_orders
                (order_id, hospital_id, medicine_id, quantity, unit_cost_usd,
                 total_cost_usd, lead_time_days, expected_delivery_date, urgency, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                hospital_id,
                medicine_id,
                int(quantity),
                float(unit_cost_usd),
                total_cost,
                int(lead_time_days),
                expected_date,
                urgency,
                "ORDERED",
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        _bump_revision(conn)
        conn.commit()
        return order_id
    finally:
        conn.close()


def receive_procurement_order(
    order_id: str,
    expiry_date: Optional[str] = None,
    supplier: str = "Approved Vendor Fulfillment",
    db_path: Optional[Path] = None,
) -> str:
    """Atomically mark an ORDERED purchase order as RECEIVED and create an inventory batch."""
    today = date.today()
    exp_str = expiry_date or (today + timedelta(days=365)).isoformat()
    exp_dt = date.fromisoformat(exp_str)
    if exp_dt <= today:
        raise ValueError("Received batch expiry date must be in the future.")

    conn = get_connection(db_path)
    try:
        po = conn.execute(
            """
            SELECT order_id, hospital_id, medicine_id, quantity, status
            FROM procurement_orders
            WHERE order_id = ?
            """,
            (order_id,),
        ).fetchone()
        if po is None:
            raise ValueError(f"Purchase order {order_id} not found.")
        if po["status"] == "RECEIVED":
            raise ValueError(f"Purchase order {order_id} has already been received.")

        batch_id = f"POB-{uuid.uuid4().hex[:7].upper()}"
        conn.execute(
            """
            INSERT INTO inventory_batches
                (batch_id, hospital_id, medicine_id, quantity, expiry_date, received_date, supplier)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                po["hospital_id"],
                po["medicine_id"],
                int(po["quantity"]),
                exp_str,
                today.isoformat(),
                f"{supplier} ({order_id})",
            ),
        )
        conn.execute(
            "UPDATE procurement_orders SET status = 'RECEIVED' WHERE order_id = ?",
            (order_id,),
        )
        _bump_revision(conn)
        conn.commit()
        return batch_id
    finally:
        conn.close()
