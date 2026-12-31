# VOLTERRA — 3–5 Minute Hackathon Demo Script

> **Goal:** Walk judges smoothly through the problem, global optimization, hard safety gates, explainability, and what-if simulation using real working features.

## 0:00 – 0:30 · Hook & Problem (`/login`)
- Open the **Login** screen. Point out the industrial dark-mode telemetry aesthetic and tagline: *Every battery. The right driver. The right time.*
- Mention: *"All data in this demo is realistic synthetic Delhi NCR data — 5 hubs, 60 packs, 16 drivers, 12 pending requests — with deliberate degraded, over-temp, faulty, and stale-telemetry edge cases."*
- Click **Enter Command Centre** using the pre-filled **Judge Demo (Operator)** account.

## 0:30 – 1:05 · Command Centre (`/` — Overview)
- Show the live DB-derived KPIs: **60 total batteries**, **available count**, **12 pending requests**, **avg SOC & SOH progress rings**.
- Briefly highlight **Allocation Trends**, **Battery Health Overview**, and **Station Performance** table.
- Click **Open Smart Allocation →**.

## 1:05 – 2:30 · Main Showcase: Global Optimization (`/allocation`)
- Show the **12 Pending Swap Requests** queue (different vehicle formats `LFP-48V`, `LFP-60V`, `NMC-72V`, distances, and safety-buffered energy estimates).
- Ensure **Allow cross-station transfer** is checked and Strategy is **Balanced (Fit + Health)**.
- Click **Dry-Run Preview** (non-destructive, does not mutate the DB).
- Point out **3 proof points** on screen:
  1. **Measured Benchmark Delta Card:** Compare **OR-Tools CP-SAT (`OPTIMAL`)** vs **Greedy Baseline (`HEURISTIC`)** — actual matched requests, avg score, and excess kWh saved!
  2. **Hard Safety Gate Filtering Matrix:** Show how each request is filtered down from 60 packs to only compatible, safe, fresh-telemetry eligible packs *before* solving.
  3. **Click "Explain" on any row** → opens the **Explainability Slide-Over Drawer**.

## 2:30 – 3:15 · Explainability & Safety Proofs (Slide-Over Drawer)
- Walk through the drawer:
  - **Decision Summary** & **Energy Requirement Check** (Required vs Allocated vs Safety Margin)
  - **Multi-Objective Score Breakdown** (Energy Fit, Health, Utilization, Thermal, Station)
  - **7/7 Hard Safety Gates** (Compatibility, Availability, Energy, SOH, Thermal, Fault, Telemetry Freshness)
  - **Alternatives Considered** & **Rejected Candidates** showing the *exact* reason unsafe/stale/faulty packs were excluded.

## 3:15 – 3:55 · Battery Intelligence (`/batteries`)
- Open **Battery Intelligence**. Filter or click a pack with a fault icon or stale telemetry badge to prove the system tracks real pack integrity.
- Click a healthy pack to show the SVG **SOC/SOH progress rings** and **telemetry history curve**.

## 3:55 – 4:40 · What-If Simulation Lab (`/simulations`)
- Open **Simulation Lab**. Adjust sliders (e.g., **1.5× Demand**, **25% Unavailable Batteries**, **−5% SOH Degradation**).
- Click **Create & Run Simulation**.
- Point to the live **Baseline vs Scenario** bar chart comparing **CP-SAT vs Greedy** and the **Coverage Shift / Unassigned Δ / CP-SAT Advantage** cards.

## 4:40 – 5:00 · Wrap-Up (`/analytics`)
- Flash **Analytics & Insights** → show the **Active Intelligence Models (Honest Registry)** noting why Scikit-learn Ridge Regression stays inactive until real measured trip rows (`>= 40`) outperform physics baseline.
- Conclude with architecture readiness: PostgreSQL 16 migrations, row-level locks, partial unique indexes, Argon2id + JWT RBAC, and automated Pytest + Vitest suites.
