# ⚡ MEDIMESH AI — Healthcare Medicine Supply Intelligence Platform

**MEDIMESH AI** is a futuristic healthcare command centre that connects multi-hospital networks to prevent critical medicine shortages, eliminate expiry wastage, and orchestrate safe, transparent inter-hospital stock redistribution.

 Live Demo: https://medimesh-ai-af2psxmpsngvjk iagrb35h.streamlit.app

## Core Modules

1. **Network Overview Dashboard** — Real-time KPI telemetry, interactive hospital mesh topology with recommended transfer corridors, status breakdown, and a Network Days-of-Stock heatmap.
2. **Hospital Inventory Management** — Filterable facility stock ledger, FEFO (First-Expired, First-Out) consumption recording, batch receiving, and live SQLite persistence.
3. **Predictive Stockout Intelligence** — Scikit-learn `Ridge` demand trend forecasting, 21-day consumption projections with confidence bands, and lead-time stockout breach detection.
4. **Medicine Expiry Intelligence** — Batch-level expiry risk tiers (`≤30d`, `31–60d`, `61–90d`), projected wastage units, and dollar value at risk.
5. **Smart Redistribution Optimizer** — Matches shortage facilities with safe surplus or near-expiry donor batches while enforcing safety stock buffers, cold-chain compatibility, and transit-time shelf-life constraints, with **1-click transfer execution**.
6. **Intelligent Procurement Planner** — Reorder-point and lead-time-aware purchase order sizing net of inbound transfers and open POs, with transparent formulas and **1-click PO issuance**.
7. **What-If Simulation Laboratory** — Stress-test the hospital mesh against demand surges (`-30%` to `+150%`), supplier lead-time delays (`0–14 days`), category shocks, and donor facility outages.
8. **AI Decision Centre** — Prioritized, explainable action feed with exact calculation breakdowns and an interactive natural-language query console.

---

## Architecture

```text
medimesh-ai/
├── app.py                      # Streamlit entry point & module router
├── requirements.txt            # Python dependencies
├── .streamlit/config.toml      # Dark navy & electric teal theme
├── src/
│   ├── config.py               # Thresholds, logistics constants & palette
│   ├── database.py             # SQLite persistence & atomic FEFO/transfer transactions
│   ├── data_generator.py       # Seeded 6-hospital, 12-medicine, 60-day dataset
│   ├── analytics.py            # ADC, ML Ridge forecasting, stockout & expiry analytics
│   ├── optimizer.py            # Redistribution & procurement optimization engines
│   ├── simulator.py            # What-If stress testing engine
│   ├── ai_advisor.py           # Explainable AI decision feed & NL query parser
│   └── ui/
│       ├── styles.py           # Custom command-centre CSS
│       ├── components.py       # Glassmorphic KPI cards, decision cards, Plotly theme
│       └── pages/              # 8 modular Streamlit pages
└── tests/
    └── test_core.py            # Automated unit & integration tests
```

---

## Quick Start

```bash
# 1. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch MEDIMESH AI
streamlit run app.py
```

Run automated tests:

```bash
pytest -v
```
