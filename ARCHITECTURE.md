# VOLTERRA — System Architecture

## Overview

VOLTERRA is structured as a **modular monolith** separating concerns cleanly across a React/TypeScript operational frontend, a FastAPI REST backend (`/api/v1`), a SQLAlchemy 2.0 + Alembic relational data layer (PostgreSQL-first with portable UUID/JSON types for local SQLite development), and a dedicated **Intelligence Engine** powered by Google OR-Tools CP-SAT, NumPy, Pandas, and Scikit-learn (when historical data supports proper validation).

```text
┌───────────────────────────────────────────────────────────────────┐
│                   Frontend (React 19 + TS + Vite)                 │
│  Tailwind CSS · Radix/shadcn UI · Recharts · TanStack Query · RR7 │
│  Overview · Smart Allocation · Batteries · Drivers · Stations     │
│  Analytics · Simulation Lab · History · Auth                      │
└───────────────────────────────┬───────────────────────────────────┘
                                │ REST JSON (/api/v1) + JWT Bearer
┌───────────────────────────────▼───────────────────────────────────┐
│                   Backend (FastAPI Modular Monolith)              │
│  api/v1/   auth, stations, batteries, drivers, requests,          │
│            allocations, simulations, analytics                    │
│  core/     config, security (Argon2 + JWT), deps (RBAC), audit,   │
│            rate_limit, errors, db (transactions)                  │
│  services/ auth, station, battery, driver, request, allocation,   │
│            simulation, analytics, seed                            │
│  intelligence/                                                    │
│            energy.py       — Trip energy + safety reserve + ML    │
│            eligibility.py  — Hard safety constraint filter        │
│            scoring.py      — Multi-objective transparent scorer   │
│            optimizer.py    — OR-Tools CP-SAT + Greedy baseline    │
│            explainer.py    — Engine-derived explanations          │
│            simulator.py    — What-if scenario runner              │
└───────────────────────────────┬───────────────────────────────────┘
                                │ SQLAlchemy 2.0 ORM + Alembic
┌───────────────────────────────▼───────────────────────────────────┐
│             PostgreSQL 16 (prod / Docker Compose)                 │
│       (Portable SQLite supported locally when Postgres absent)    │
│  users · stations · drivers · vehicles · batteries                │
│  battery_telemetry · swap_requests · allocations                  │
│  allocation_explanations · simulation_runs · model_versions       │
│  audit_logs                                                       │
└───────────────────────────────────────────────────────────────────┘
```

## Core Intelligence Pipeline

1. **Journey Energy Estimation (`intelligence/energy.py`)**
   - Deterministic physics baseline: `Trip Energy (kWh) = Distance (km) × Vehicle Consumption (kWh/km)`.
   - Configurable safety reserve multiplier (`reserve_pct`, default `20%`), plus optional ambient/terrain/traffic adjustment factor.
   - Clearly tags every result with `estimation_source: "physics_formula"` vs `"ml_adjusted"` and flags `is_estimate: true`.
   - Includes a Scikit-learn Ridge Regression pipeline (`train_energy_model`) that can only activate if enough real historical/logged trip rows exist and cross-validation MAE beats the physics baseline; otherwise it honestly stays in physics-formula mode and logs model evaluation metadata in `model_versions`.

2. **Hard Safety Eligibility Engine (`intelligence/eligibility.py`)**
   - Strictly enforces 7 non-negotiable gates **before** optimization:
     1. Vehicle battery-chemistry/pack compatibility
     2. Availability status (`available` only; rejects `in_use`, `charging`, `maintenance`, `faulty`, `retired`)
     3. Usable energy sufficiency (`rated_capacity_kwh * (soc_pct/100) * (soh_pct/100) >= required_energy_kwh`)
     4. Minimum State of Health (`soh_pct >= min_soh_pct`, default `70%`)
     5. Thermal safety envelope (`min_temp_c <= temperature_c <= max_temp_c`, default `5°C..45°C`)
     6. Fault flag (`not has_fault`)
     7. Telemetry freshness (`age_seconds <= max_telemetry_age_seconds`, default `1800s / 30m`)
   - Outputs structured pass/fail check records for **every** `(request, battery)` pair so the optimizer can never bypass constraints and the UI can explain every rejection accurately.

3. **Transparent Utility Scoring (`intelligence/scoring.py`)**
   - Produces deterministic integer-scaled scores (0–1000) for CP-SAT from configurable weights:
     - **Energy Fit**: favors batteries that comfortably satisfy the trip with low excess waste (preserving high-SOC packs for long-distance requests).
     - **Health Preservation**: matches higher-SOH packs appropriately while balancing lifecycle wear across the fleet.
     - **Utilization Fairness**: rewards less-recently cycled batteries to avoid overworking a small subset.
     - **Thermal Margin**: favors batteries well within nominal operating temperature (`20°C–32°C`).
     - **Station Preference**: bonus when battery is already at the requested station (or penalizes cross-station transfer distance if enabled).

4. **Global Optimizer (`intelligence/optimizer.py`)**
   - **Primary:** Google OR-Tools `cp_model.CpModel` (CP-SAT integer linear assignment).
     - Binary decision variable `x[r, b] ∈ {0, 1}` only created for **eligible** pairs.
     - Hard constraints:
       - `∑_b x[r, b] <= 1` (each request gets at most one battery; unassigned allowed)
       - `∑_r x[r, b] <= 1` (each battery assigned at most once)
     - Objective: maximize `∑_{r,b} (ASSIGN_BONUS + score[r, b]) * x[r, b]`, prioritizing global assignment count first and multi-objective quality second (or configurable strategy: `balanced`, `health_first`, `coverage_first`, `energy_fit`).
   - **Baseline:** Greedy request-by-request allocator sorting requests by energy requirement descending and picking the highest-scoring remaining eligible battery.
   - **Honest Comparison:** Returns actual solver status (`OPTIMAL` / `FEASIBLE`), runtime in ms, total assigned, unassigned, average SOC/SOH, total excess wasted kWh, and exact deltas (`cp_sat - greedy`). Never fabricates gains.

5. **Explainability Engine (`intelligence/explainer.py`)**
   - Converts real eligibility gate outcomes, component scores, and runner-up candidates into structured JSON explanations stored in `allocation_explanations`:
     - Why the chosen battery passed all 7 safety gates
     - Component-by-component score breakdown
     - Energy requirement vs usable energy buffer
     - SOH lifecycle impact note
     - Top alternative eligible batteries considered
     - Top rejected batteries and the exact constraint(s) that disqualified them

## Concurrency & Duplicate Allocation Protection

- All allocation commits (`optimize` with `persist=true`, `confirm`) execute inside a single database transaction.
- Database-level protection prevents two active allocations (`reserved` / `confirmed`) from claiming the same battery or the same request simultaneously (partial unique indexes on PostgreSQL; mirrored unique active constraint + explicit transactional re-check under lock on SQLite/ORM).
- Status transitions are strictly validated: `proposed → confirmed → completed` or `proposed/confirmed → cancelled`.
