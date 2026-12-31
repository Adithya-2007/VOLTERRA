# VOLTERRA — 10-Slide Presentation Outline (Canva-Ready)

> **Design Style:** Deep midnight navy (`#080C12`) slides, crisp dark slate cards (`#101620`), electric cyan (`#22D3EE`) + teal (`#14B8A6`) accents, `Inter` + monospaced `JetBrains Mono` numerals.  
> **Note:** Use ONLY the real screenshots from `docs/screenshots/` and the measured numbers recorded in `FINAL_REPORT.md`.

---

### Slide 1 — Title Slide
- **Title:** VOLTERRA
- **Subtitle:** Intelligent Energy Allocation & Mobility Intelligence Platform
- **Tagline:** *Every battery. The right driver. The right time.*
- **Footer:** HackSmart 2.0 — Battery Smart · Problem Statement: *Right Battery, Right Driver* · Team ShinChan (2 developers)

### Slide 2 — Problem Statement: Right Battery, Right Driver
- Swapping hubs serve heterogeneous fleets (`LFP-48V`, `LFP-60V`, `NMC-72V`) with different trip distances & energy reserves.
- Battery packs differ continuously in SOC, SOH, temperature, cycle count, fault status, and telemetry age.
- Goal: Allocate the optimal safe battery to every driver request across the hub simultaneously.

### Slide 3 — Limitations of Naive / Greedy Allocation
- **Stranded High-Demand Riders:** Assigning a 98%-SOC pack to a short 25 km trip starves a 50 km cargo driver.
- **Hidden Safety Risks:** Ignoring stale telemetry, elevated core temp, or BMS faults risks roadside failures.
- **Opaque Decisions:** Operators cannot explain why a driver received a specific pack or why another was skipped.
- **Uneven Pack Wear:** Over-cycling a small subset accelerates fleet degradation.

### Slide 4 — Proposed Solution: VOLTERRA
- 5-stage operational intelligence pipeline:
  1. Physics Journey Energy Estimator (+ safety reserve; conditional ML calibrator)
  2. 7 Hard BMS Safety Gates (non-negotiable pre-filter)
  3. Multi-Objective Transparent Scorer (`0–1000`)
  4. Google OR-Tools CP-SAT Global Optimizer
  5. Engine-Derived Explainability & What-If Simulation Lab

### Slide 5 — System Architecture
- Clean modular monolith diagram:
  - **Frontend:** React 19 + TS + Vite + Tailwind v4 + Recharts + TanStack Query (Vercel target)
  - **Backend:** FastAPI (`/api/v1`) + Pydantic v2 + SQLAlchemy 2.0 + Alembic + Argon2id/JWT RBAC (Render target)
  - **Database:** PostgreSQL 16 (12 tables, UUID PKs, partial unique indexes, row locking)
  - **Intelligence:** Google OR-Tools CP-SAT + NumPy + Pandas + Scikit-learn

### Slide 6 — Intelligent Allocation Engine
- **7 Hard Safety Gates:** Compatibility · Availability/Station · Minimum Usable Energy · SOH Floor (`>=70%`) · Thermal Envelope (`5–45°C`) · Zero Active Faults · Fresh Telemetry (`<=30m`).
- **CP-SAT Formulation:** Binary variables `x[r,b]` created *only* for eligible pairs. At most 1 battery per request, at most 1 request per battery.
- **4 Dispatch Strategies:** `balanced`, `coverage_first`, `health_first`, `energy_fit`.

### Slide 7 — Key Innovations
- Safety-by-construction (optimizer cannot bypass BMS gates)
- Live honest benchmarking against FIFO Greedy baseline
- Full audit drawer showing gate checks, score components, alternatives & rejected packs
- Non-destructive What-If Simulation Lab
- DB-enforced duplicate allocation prevention (`FOR UPDATE` + partial unique indexes)

### Slide 8 — Actual Application Screenshots
- Embed genuine screenshots from `docs/screenshots/`:
  - `01-login-desktop.png`
  - `02-overview-desktop.png`
  - `03-smart-allocation-desktop.png` *(hero screenshot)*
  - `04-explainability-drawer-desktop.png`
  - `05-battery-intelligence-desktop.png`
  - `06-simulation-lab-desktop.png`

### Slide 9 — Measured Testing & Optimization Results
- **Live Seeded Benchmark** *(5 hubs, 60 packs, 12 pending requests, `balanced`, cross-station enabled)*:
  - **OR-Tools CP-SAT (`OPTIMAL`, 33.8 ms):** `12 / 12` assigned (`100.0%`), avg score **`844.0`**, excess **`5.988 kWh`**
  - **Greedy Baseline (`HEURISTIC`, 0.2 ms):** `11 / 12` assigned (`91.7%`), avg score **`788.8`**, excess **`7.934 kWh`**
  - **Measured Delta:** `+1` request matched (`+8.3%`), `+55.2` score, `1.946 kWh` excess saved, `−1.0%` avg SOH
- **Automated Verification:** Report final verified Pytest, Vitest, PostgreSQL DDL, and Playwright counts from `FINAL_REPORT.md`.

### Slide 10 — Impact & Future Scope
- **Operational Impact:** Fewer stranded riders, lower wasted charge, balanced cycle wear, auditable safety compliance.
- **Honest Roadmap:** Authorized live Battery Smart BMS telemetry feed · Cross-station rebalancing router · ML trip-energy calibrator once `>= 40` real trips are collected · WebSocket live alerts.
