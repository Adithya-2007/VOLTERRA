# VOLTERRA — Intelligent Energy Allocation & Mobility Intelligence Platform

> **Every battery. The right driver. The right time.**  
> Built for **HackSmart 2.0 — Battery Smart** | Problem Statement: *Right Battery, Right Driver*  
> Team: **ShinChan**

VOLTERRA is a precision operational dispatch & energy intelligence platform for urban EV battery-swapping networks. It combines **7 hard BMS safety gates**, **Google OR-Tools CP-SAT global allocation**, **engine-derived explainability**, **what-if stress simulation**, and an **Awwwards-inspired dark industrial SaaS interface**.

---

## Core Architecture

- **Frontend:** React 19 · TypeScript · Vite · Tailwind CSS v4 · Radix/shadcn UI patterns · Recharts · TanStack Query · React Router v7 · Framer Motion · Lucide Icons · Sonner
- **Backend:** Python 3.13 · FastAPI (REST `/api/v1`) · Pydantic v2 · SQLAlchemy 2.0 · Alembic · Argon2id + PyJWT RBAC
- **Database:** PostgreSQL 16 (production / Docker Compose) with portable UUID/JSON types supporting local SQLite when Postgres is absent
- **Intelligence Engine:** Google OR-Tools CP-SAT · NumPy · Pandas · Scikit-learn (evaluated conditionally with 5-fold CV)
- **Testing:** Pytest · Vitest · React Testing Library

See [ARCHITECTURE.md](./ARCHITECTURE.md) and [DESIGN_REFERENCE.md](./DESIGN_REFERENCE.md) for deep design and engineering details.

---

## Quick Start (Local Development)

### 1. Backend API

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
python -m app.services.seed
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/docs`

### 2. Frontend Console

```bash
cd frontend
npm install
npm run dev
```

Open: `http://localhost:5173`

### 3. Docker Compose (PostgreSQL 16 + Backend + Frontend)

```bash
cp .env.example .env
docker compose up --build
```

---

## Demo & Local Seed Accounts (No Hardcoded Production Passwords)

All data is **synthetic** (5 Delhi NCR swap hubs, 60 batteries with deliberate edge cases, 16 drivers, 12 pending swap requests, historical completed allocations & telemetry). No live Battery Smart API integration is claimed.

Passwords are **never hardcoded in source control or public docs**. Configure them via `.env` (see `.env.example`):

| Role | Email Env / Default | Password Env Variable | Permissions |
|---|---|---|---|
| **Admin** *(optional, never seeded by default)* | `ADMIN_SEED_EMAIL` | `ADMIN_SEED_PASSWORD` (`>=12` chars) | Full access: stations, batteries, optimize, simulations, audit logs |
| **Judge Demo (Operator)** *(restricted)* | `DEMO_JUDGE_EMAIL` (`judge@volterra.ai`) | `DEMO_JUDGE_PASSWORD` *(requires `ENABLE_DEMO_ACCOUNTS=true`)* | Batteries, telemetry, optimize, confirm/complete/cancel, simulations — **no** admin/audit/station creation |
| **Driver Demo** | `DEMO_DRIVER_EMAIL` (`driver@volterra.ai`) | `DEMO_DRIVER_PASSWORD` *(requires `ENABLE_DEMO_ACCOUNTS=true`)* | Own profile, own vehicles, own journey requests & allocation history |

Run seeding explicitly when desired:
```bash
SEED_DEMO_DATA=true ENABLE_DEMO_ACCOUNTS=true python -m app.services.seed
```

---

## Automated Tests

```bash
# Backend (Pytest: Intelligence Engine + API + RBAC + Concurrency + Analytics)
cd backend
.venv\Scripts\pytest -v

# Frontend (Vitest + React Testing Library)
cd frontend
npm test
```

---

## Documentation Index

- [DESIGN_REFERENCE.md](./DESIGN_REFERENCE.md) — Awwwards research, visual direction, typography, color system, motion & accessibility
- [ARCHITECTURE.md](./ARCHITECTURE.md) — Modular monolith design, intelligence pipeline, concurrency guarantees
- [docs/API.md](./docs/API.md) — Complete `/api/v1` REST endpoint reference
- [docs/DATABASE.md](./docs/DATABASE.md) — 12-table relational schema, constraints, indexes, migrations
- [docs/DEPLOYMENT.md](./docs/DEPLOYMENT.md) — Environment variables, Docker Compose, security checklist
