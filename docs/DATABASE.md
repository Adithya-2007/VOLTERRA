# VOLTERRA Database Schema

All 12 tables use **UUID primary keys**, **UTC timezone-aware timestamps**, **foreign key integrity**, **check constraints on numeric ranges**, and **composite indexes**.

| Table | Purpose | Key Constraints / Indexes |
|---|---|---|
| `users` | Auth accounts & RBAC (`admin`, `operator`, `driver`) | Unique `email`, `ck_users_role`, FK `station_id` |
| `stations` | Battery swapping hub locations & slot capacity | Unique `code`, lat/lng range checks, `capacity_slots > 0` |
| `drivers` | Driver profiles & swap counts | Unique `driver_code`, optional unique FK `user_id` |
| `vehicles` | Driver EVs & battery pack compatibility | Unique `registration_no`, `consumption_kwh_per_km > 0`, indexed `battery_format` |
| `batteries` | Live battery asset state & health metrics | Unique `battery_code`, SOC/SOH `0..100`, temp `-30..100`, composite `(station_id, status)` & `(battery_format, status)` |
| `battery_telemetry` | Append-only historical BMS telemetry | Composite `(battery_id, recorded_at)`, range checks |
| `swap_requests` | Driver journey requests & energy estimates | Unique `request_code`, `distance_km > 0`, `reserve_pct 0..100`, `priority 1..4` |
| `allocations` | Assignment records & lifecycle state | **Partial unique indexes** `uq_active_allocation_battery` and `uq_active_allocation_request` for `status IN ('proposed', 'confirmed')` |
| `allocation_explanations` | Engine-derived decision rationale JSON | Unique 1:1 FK `allocation_id` |
| `simulation_runs` | What-if lab parameters & computed outcomes | `status` check constraint, indexed `created_at` |
| `model_versions` | Honest registry of active estimators/solvers | JSON evaluation metrics & notes |
| `audit_logs` | Immutable security & operational event log | Indexed `action`, `entity_type`, `user_id`, `created_at` |

## Migrations

Initial Alembic revision: `backend/alembic/versions/54e81836bfec_initial_volterra_schema.py`

```bash
alembic upgrade head      # apply migrations
alembic downgrade base    # rollback (dev only)
```

## Portability Note
`DATABASE_URL` defaults to SQLite (`sqlite:///./volterra.db`) for zero-friction local runs without a Postgres daemon, and switches directly to `postgresql+psycopg://...` in Docker Compose / production with native PostgreSQL `UUID`, `JSON`, and partial unique indexes intact.
