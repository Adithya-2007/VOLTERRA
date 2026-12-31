# VOLTERRA — Judge Guide

Welcome to **VOLTERRA** (*HackSmart 2.0 — Battery Smart | Right Battery, Right Driver*).

## Demo Access (Synthetic Data Only)
| Role | Email | Password | Capabilities |
|---|---|---|---|
| **Judge Demo (Operator)** | `judge@volterra.ai` | `VolterraJudge!2026` | View all dashboards, run optimizer preview/commit, manage allocation lifecycle, log telemetry, create requests, run simulations |
| **Driver Demo** | `driver@volterra.ai` | `VolterraDrv!2026` | Scoped read/write to own driver profile & journey requests only |

> Admin credentials are intentionally **not** exposed in the public demo interface. No real Battery Smart systems or customer records are connected.

## Recommended 2-Minute Judge Workflow
1. **Overview (`/`)** — Inspect live database KPIs, SOH distribution, and station status.
2. **Smart Allocation (`/allocation`)** — Click **Dry-Run Preview** to run Google OR-Tools CP-SAT + Greedy Baseline across the 12 pending requests without mutating the database.
3. **Explainability Drawer** — Click **Explain** on any row to verify all 7 safety gates, score breakdown, alternatives, and rejected packs.
4. **Battery Intelligence (`/batteries`)** — Filter by `Faulty` or click any pack to inspect SOC/SOH rings and telemetry trend charts.
5. **Simulation Lab (`/simulations`)** — Adjust demand/outage/degradation sliders and click **Create & Run Simulation**.
6. **Allocation History (`/history`)** — Inspect past completed swaps and audit-ready explanations.

## Known Limitations (Honest Disclosure)
- Uses **synthetic Delhi NCR telemetry** (no authorized live Battery Smart API/BMS feed).
- Energy estimation currently runs in **deterministic physics mode** (`Distance × Consumption × (1 + Reserve%)`) because fewer than 40 real measured trip records exist; the Scikit-learn Ridge calibrator activates only after beating physics baseline on 5-fold CV MAE.
- In local Windows development without Docker/PostgreSQL, SQLite is used; **PostgreSQL 16** is mandatory in production (`APP_ENV=production` rejects SQLite at startup).
