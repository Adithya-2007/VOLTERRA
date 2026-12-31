# VOLTERRA — Ready-to-Submit HackSmart 2.0 Form Answers

> **Form URL:** https://spaces.geekroom.co.in/dashboard/hacksmart-2/forms/9c2f7a51-6b3e-4d08-a7c4-5e1b8f2d6a90  
> Every claim below matches **verified, tested functionality** in commit `6d144c8`. No invented URLs, team contacts, or Battery Smart integration claims.

| Form Field | Exact Value to Enter |
|---|---|
| **Problem Statement** | `Right Battery, Right Driver` |
| **Project Title** | `VOLTERRA — Intelligent Energy Allocation & Mobility Intelligence Platform` |
| **Tagline** *(if separate field)* | `Every battery. The right driver. The right time.` |
| **Team Name** | `ShinChan` |
| **Team Size** | `2` |
| **Public GitHub Repository URL** | `https://github.com/Adithya-2007/VOLTERRA` |
| **Live Demo URL** *(optional)* | *Leave blank until Vercel + Render + Neon are deployed and verified* |
| **Working Prototype URL** *(optional)* | *Leave blank (or `https://github.com/Adithya-2007/VOLTERRA` only if the form accepts a repo reference as prototype)* |
| **PPT / Presentation URL** *(optional)* | *Leave blank — Canva deck to be prepared separately* |
| **Team Member Details** | *Use verified Spaces account details — do not fabricate names, emails, or phone numbers* |

---

## Short Summary (for character-limited description fields)

> VOLTERRA is an intelligent EV battery allocation platform for Battery Smart's "Right Battery, Right Driver" challenge. It replaces naive greedy battery swapping with 7 non-negotiable BMS safety gates, Google OR-Tools CP-SAT global allocation across simultaneous driver requests, engine-derived explainability for every assignment and rejection, and a non-destructive What-If Simulation Lab—built with React 19, TypeScript, FastAPI, PostgreSQL 16, and Argon2id/JWT RBAC.

---

## Full Project Description (verified implementation)

VOLTERRA is a modular monolith platform designed to solve **Right Battery, Right Driver** for urban EV battery-swapping networks.

**The Problem:** Naive first-come or highest-SOC greedy dispatch strands long-range drivers, accelerates uneven pack wear, risks safety issues when stale/faulty/overheated packs are ignored, and gives operators no audit trail explaining why a battery was assigned or rejected.

**Our 5-Stage Solution:**
1. **Journey Energy Estimation:** Computes `Distance × Vehicle Consumption × (1 + Safety Reserve%)` and explicitly tags results as `is_estimate: true`. Includes a conditional Scikit-learn Ridge Regression evaluator that activates only when `>= 40` real measured trip records outperform the physics baseline on 5-fold CV MAE.
2. **7 Hard BMS Safety Gates (Non-Negotiable Pre-Filter):** Blocks incompatible pack formats (`LFP-48V`/`LFP-60V`/`NMC-72V`), unavailable/out-of-station batteries, insufficient usable energy, SOH below floor (default `70%`), thermal violations (`<5°C` or `>45°C`), active BMS faults, and stale telemetry (`>30 min`). Variables for ineligible pairs are never added to the solver.
3. **Transparent Multi-Objective Scoring (`0–1000`):** Balances energy fit, health preservation, cycle utilization fairness, thermal margin, and station locality under 4 selectable strategies (`balanced`, `coverage_first`, `health_first`, `energy_fit`).
4. **Global Optimizer (Google OR-Tools CP-SAT):** Maximizes total fulfilled requests globally before optimizing quality score, and reports live, unfabricated benchmark deltas against a FIFO greedy baseline.
5. **Explainability & What-If Simulation Lab:** Every allocation persists its full rationale (7/7 gate checks, energy margin, score breakdown, lifecycle impact, alternatives considered, and rejected packs) inside an interactive slide-over drawer. Operators stress-test demand spikes, outages, and SOH degradation non-destructively on cloned fleet snapshots.

**Technology Stack:** React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, TanStack Query, Framer Motion · Python 3.13, FastAPI (`/api/v1`), Pydantic v2, SQLAlchemy 2.0, Alembic · PostgreSQL 16 (production schema with UUID PKs, check constraints, `FOR UPDATE` row locks, and partial unique indexes preventing duplicate active allocations; SQLite for local dev/tests) · Google OR-Tools CP-SAT, NumPy, Pandas, Scikit-learn · Argon2id + PyJWT RBAC · Pytest (40 passed) & Vitest (5 passed).

**Measured Benchmark (Synthetic Delhi NCR Demo Dataset — 5 hubs, 60 packs, 12 pending requests, `balanced`, cross-station enabled):**
- **OR-Tools CP-SAT (`OPTIMAL`, 31.09 ms):** `12/12` assigned (`100%`), avg score **`844`**, excess **`5.988 kWh`**
- **Greedy Baseline (`HEURISTIC`, 0.28 ms):** `11/12` assigned (`91.7%`), avg score **`789`**, excess **`7.934 kWh`**
- **Measured Delta:** `+1` request matched (`+8.3%`), `+55.2` avg score, **`1.95 kWh`** excess saved

**Transparency Note:** All station, battery, driver, and telemetry data is synthetic. No live Battery Smart API/BMS integration is claimed.
