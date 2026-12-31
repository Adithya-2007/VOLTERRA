# VOLTERRA — HackSmart 2.0 Submission Description

## Selected Problem Statement
**Right Battery, Right Driver** *(HackSmart 2.0 — Battery Smart)*

## Project Title
**VOLTERRA — Intelligent Energy Allocation & Mobility Intelligence Platform**

## Tagline
*Every battery. The right driver. The right time.*

## Team
- **Team Name:** ShinChan
- **Team Size:** 2 developers

---

## Problem Description
Battery-swapping stations handle dozens of simultaneous EV riders with different vehicle battery architectures (`LFP-48V`, `LFP-60V`, `NMC-72V`), route distances, and energy reserves—while managing packs with varying State of Charge (SOC), State of Health (SOH), cycle wear, operating temperatures, BMS fault flags, and telemetry freshness.

Naive first-come, first-served or highest-SOC greedy dispatching causes three operational failures:
1. **Stranded long-range riders** when a high-SOC pack is unnecessarily assigned to a short trip.
2. **Accelerated degradation** from uneven cycle wear across packs.
3. **Safety risk & opaque decisions** when operators cannot audit why a battery was selected or rejected.

---

## Our Solution
VOLTERRA is a modular monolith platform combining **deterministic BMS safety enforcement**, **global combinatorial optimization (Google OR-Tools CP-SAT)**, **engine-derived explainability**, and **what-if stress simulation** inside an Awwwards-inspired dark industrial SaaS control center.

Every swap batch flows through a 5-stage pipeline:
1. **Journey Energy Estimation** — Deterministic physics formula (`Distance × Vehicle Consumption × (1 + Safety Reserve%)`) tagged transparently as `is_estimate: true`. A conditional Scikit-learn Ridge Regression calibrator activates *only* if `>= 40` real measured trip rows exist and outperform the baseline on 5-fold CV MAE.
2. **Hard Safety Eligibility Engine (7 Non-Negotiable Gates)** — Filters out incompatible formats, non-available/out-of-station packs, insufficient usable energy, SOH below floor (default `70%`), thermal violations (`<5°C` or `>45°C`), active BMS faults, and stale telemetry (`>30m`). The optimizer can **never** bypass safety gates.
3. **Transparent Multi-Objective Scoring** — Computes integer-scaled scores (`0–1000`) balancing energy fit, health preservation, utilization fairness, thermal margin, and station locality under selectable strategies (`balanced`, `coverage_first`, `health_first`, `energy_fit`).
4. **Global Optimizer (OR-Tools CP-SAT) vs. Greedy Baseline** — Solves exact bipartite assignment maximizing total matched requests first and fleet suitability second, with live side-by-side benchmarking against a FIFO greedy baseline.
5. **Explainable Allocation Engine** — Persists auditable rationale per allocation: 7/7 safety gate checks, energy buffer, score component breakdown, lifecycle impact, runner-up alternatives, and safety-filtered rejected candidates.

---

## Architecture & Technology Stack
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Radix/shadcn patterns, Recharts, TanStack Query, React Router v7, Framer Motion, Lucide Icons, Sonner
- **Backend:** Python 3.13, FastAPI (`/api/v1`), Pydantic v2, SQLAlchemy 2.0, Alembic, Argon2id + PyJWT RBAC
- **Database:** PostgreSQL 16 (production schema with UUID PKs, check constraints, composite indexes, and partial unique indexes preventing duplicate active allocations; SQLite supported locally for dev/tests)
- **Intelligence:** Google OR-Tools CP-SAT, NumPy, Pandas, Scikit-learn
- **Testing:** Pytest (backend & intelligence engine), Vitest + React Testing Library (frontend), Playwright visual audit
- **Deployment Targets:** Vercel (frontend), Render (FastAPI backend), Neon/Render Managed PostgreSQL 16, plus Docker Compose for self-hosting

---

## Key Innovations
- **Safety-First Decoupling:** Hard constraints are enforced before variables even enter CP-SAT, making unsafe assignments mathematically impossible.
- **Honest Live Benchmarking:** Every optimization run displays *actual measured* CP-SAT vs. Greedy results—never fabricated gains.
- **Audit-Grade Explainability:** Every recommendation and rejection is generated directly from live engine outputs and persisted to `allocation_explanations`.
- **Non-Destructive What-If Simulation Lab:** Operators stress-test demand spikes, station outages, and SOH degradation on cloned snapshots without touching live inventory.
- **DB-Level Concurrency Protection:** Transactional commits with PostgreSQL row locks (`SELECT ... FOR UPDATE`) and partial unique indexes eliminate double-allocation race conditions.

---

## Expected Impact & Future Scope
- **Operational Impact:** Higher request fulfillment rate under peak/scarce battery capacity, reduced wasted excess energy, balanced pack cycling, and full decision auditability.
- **Future Scope (not yet implemented):**
  - Authorized live Battery Smart station BMS/MQTT telemetry integration
  - Cross-station rebalancing route optimization
  - Retrained ML trip-energy calibrator once `>= 40` real measured swap logs are available
  - Real-time WebSocket dashboard push updates
