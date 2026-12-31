# VOLTERRA API Reference (`/api/v1`)

All protected routes require `Authorization: Bearer <access_token>`.  
Errors return consistent structured JSON:

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable explanation",
    "details": null
  }
}
```

## Health
- `GET /health` — Service status check (unauthenticated).

## Authentication (`/api/v1/auth`)
- `POST /register` — Create driver or operator account (`admin` self-registration blocked with `403`).
- `POST /login` — Authenticate email + password, returns JWT access + refresh tokens.
- `GET /me` — Current authenticated user profile.
- `POST /refresh` — Exchange valid refresh token for fresh token pair.

## Stations (`/api/v1/stations`)
- `GET /` — List all swap stations with live battery counts, avg SOC/SOH, and pending requests.
- `POST /` — Create station (`admin` only).
- `GET /{station_id}` — Station summary.
- `GET /{station_id}/inventory` — All batteries docked at the station with telemetry freshness.
- `GET /{station_id}/overview` — Format & status breakdowns.

## Batteries (`/api/v1/batteries`)
- `GET /` — Filter/search/sort batteries (`station_id`, `status`, `battery_format`, `has_fault`, `search`, `sort_by`, `sort_dir`).
- `POST /` — Register battery (`admin`/`operator`), auto-calculates `usable_capacity_kwh`.
- `GET /{battery_id}` — Battery profile details.
- `PATCH /{battery_id}` — Update battery attributes/status (`admin`/`operator`).
- `POST /{battery_id}/telemetry` — Append immutable telemetry snapshot & update live pack state (`admin`/`operator`).
- `GET /{battery_id}/telemetry` — Retrieve telemetry records.
- `GET /{battery_id}/health-history` — Battery profile + chronological telemetry series.

## Drivers (`/api/v1/drivers`)
- `GET /` — List drivers (`driver` role scoped to own record).
- `POST /` — Create driver + optional primary vehicle (`admin`/`operator`).
- `GET /{driver_id}` — Driver profile.
- `GET /{driver_id}/history` — Driver's allocation & swap history.

## Swap Requests (`/api/v1/requests`)
- `GET /` — List swap requests (`status`, `station_id`).
- `POST /` — Create journey request; automatically computes `base_energy_kwh` and `required_energy_kwh` with configurable `reserve_pct` and tags `is_estimate: true`.
- `GET /{request_id}` — Request details.

## Allocations & Optimizer (`/api/v1/allocations`)
- `POST /optimize` — Run **Google OR-Tools CP-SAT** + **Greedy baseline** (`admin`/`operator`). Set `persist: false` for dry-run preview or `persist: true` to atomically reserve batteries and write explanations.
- `GET /` — Search/filter allocation history (`status`, `station_id`, `batch_id`, `search`, `limit`).
- `GET /{allocation_id}` — Full allocation record with explanation.
- `GET /{allocation_id}/explanation` — Structured explainability record (7 gate checks, score breakdown, energy margin, alternatives, rejected packs).
- `POST /{allocation_id}/confirm` — Transition `proposed → confirmed` (`admin`/`operator`).
- `POST /{allocation_id}/complete` — Transition `confirmed → completed`, increment battery cycles & driver swaps (`admin`/`operator`).
- `POST /{allocation_id}/cancel` — Transition `proposed/confirmed → cancelled`, release reserved battery & restore request to `pending` (`admin`/`operator`).

## Simulations (`/api/v1/simulations`)
- `GET /` — List saved simulation runs.
- `POST /` — Create simulation configuration (`admin`/`operator`).
- `POST /{simulation_id}/run` — Execute simulation on cloned snapshot comparing baseline vs scenario and CP-SAT vs Greedy (`admin`/`operator`).
- `GET /{simulation_id}` — Retrieve run details and results.

## Analytics (`/api/v1/analytics`)
- `GET /overview` — Fleet KPIs & recent audit activity (strictly DB-derived).
- `GET /battery-health` — SOH distribution, thermal bands, format health summary.
- `GET /utilization` — Station slot utilization and average cycles.
- `GET /allocation-performance` — Daily allocation trend and strategy average scores.
- `GET /demand` — Request volume and avg energy demand by station.
- `GET /models` — Registered intelligence model versions.
- `GET /audit-logs` — Recent security/operational audit logs (`admin` only).
