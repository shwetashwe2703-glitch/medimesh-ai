"""Global configuration, constants, and design tokens for MEDIMESH AI."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "medimesh.db"

# Design Palette — Futuristic Healthcare Command Centre
COLORS = {
    "bg_primary": "#07111F",
    "bg_secondary": "#0D1B2A",
    "bg_card": "#122338",
    "bg_card_hover": "#172D47",
    "border": "#1E3A5F",
    "teal": "#00E5C3",
    "teal_dim": "rgba(0, 229, 195, 0.15)",
    "cyan": "#38BDF8",
    "blue": "#3B82F6",
    "purple": "#A855F7",
    "amber": "#F59E0B",
    "coral": "#FB7185",
    "red": "#EF4444",
    "green": "#10B981",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
}

# Risk & Supply Thresholds
SAFETY_STOCK_DAYS = 7          # Minimum buffer days of stock
CRITICAL_STOCK_DAYS = 5        # Critical shortage threshold
WARNING_STOCK_DAYS = 10        # Warning / Watch threshold
SURPLUS_STOCK_DAYS = 30        # Above this (plus safety), facility can donate surplus
TARGET_STOCK_DAYS = 25         # Target days of stock for procurement planning

EXPIRY_CRITICAL_DAYS = 30      # Expiring within 30 days
EXPIRY_WARNING_DAYS = 60       # Expiring within 60 days
EXPIRY_WATCH_DAYS = 90         # Expiring within 90 days
MIN_SHELF_LIFE_ON_ARRIVAL = 7  # Minimum remaining shelf life after transit for safe transfer

# Transport parameters
AVG_SPEED_KMH = 55.0           # Average medical logistics vehicle speed
BASE_HANDLING_HOURS = 2.0      # Dispatch & receiving handling overhead
COST_PER_KM_USD = 1.85         # Logistics cost per km
BASE_DISPATCH_FEE_USD = 35.0   # Fixed cold-chain / dispatch fee per transfer
