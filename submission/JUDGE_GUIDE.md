# VOLTERRA — Judge Guide

Welcome to **VOLTERRA** (*HackSmart 2.0 — Battery Smart | Right Battery, Right Driver*).

## Demo Access (Synthetic Data Only)
Passwords are **not** stored in the public GitHub repository for security. During live evaluation, use the demo password shared directly with judges (or configured privately via `DEMO_JUDGE_PASSWORD` on your local/hosted instance):

| Role | Email | Capabilities |
|---|---|---|
| **Judge Demo (Operator, restricted)** | `judge@volterra.ai` | View all dashboards, run optimizer preview/commit, manage allocation lifecycle, log telemetry, create requests, run simulations. **Blocked (`403`)** from admin audit logs & station creation. |
| **Driver Demo** | `driver@volterra.ai` | Scoped read/write to own driver profile & journey requests only. |

> No Admin credentials exist in source control or the public UI. No real Battery Smart systems or customer records are connected.

## Recommended 2-Minute Judge Workflow
1. **Overview (`/`)** — Inspect live database KPIs, SOH distribution, and station status.
2. **Smart Allocation (`/allocation`)** — Click **Dry-Run Preview** to run Google OR-Tools CP-SAT + Greedy Baseline across the 12 pending requests without mutating the database.
3. **Hard Safety Gate Filtering Matrix** — Inspect how each request is filtered down from the fleet pool to only safe, compatible, fresh-telemetry eligible packs *before* solving.
4. **Explainability Drawer** — Click **Explain** on any row to verify all 7 safety gates, score breakdown, alternatives, and rejected packs.
5. **Battery Intelligence (`/batteries`)** — Filter by `Faulty` or click any pack to inspect SOC/SOH rings and telemetry trend charts.
6. **Simulation Lab (`/simulations`)** — Adjust demand/outage/degradation sliders and click **Create & Run Simulation**.
7. **Allocation History (`/history`)** — Inspect past completed swaps and audit-ready explanations.

## Known Limitations (Honest Disclosure)
- Uses **synthetic Delhi NCR telemetry** (no authorized live Battery Smart API/BMS feed).
- Energy estimation currently runs in **deterministic physics mode** (`Distance × Consumption × (1 + Reserve%)`) because fewer than 40 real measured trip records exist; the Scikit-learn Ridge calibrator activates only after beating physics baseline on 5-fold CV MAE.
- Local development uses SQLite when Docker/PostgreSQL is absent; **PostgreSQL 16** is strictly enforced in production (`APP_ENV=production` rejects SQLite, wildcard CORS, and weak/default secrets).
