# VOLTERRA Deployment & Security Guide

## Environment Variables

Copy `.env.example` to `.env` and configure:
- `SECRET_KEY` — Generate a 64-char cryptographically random value (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- `DATABASE_URL` — `postgresql+psycopg://<user>:<pass>@<host>:5432/volterra`
- `CORS_ORIGINS` — Strict comma-separated allowlist of frontend origins.
- `APP_ENV` — `production` (enables auth rate limiting).
- `VITE_API_BASE_URL` — Public backend API base URL including `/api/v1`.

## Security Checklist
- Passwords hashed with **Argon2id** (`argon2-cffi`).
- Short-lived JWT access tokens + refresh rotation (`PyJWT`).
- Self-registration explicitly blocks `admin` role escalation.
- Strict RBAC guards (`require_roles`) on mutating & sensitive endpoints.
- Parameterized SQLAlchemy 2.0 ORM queries (SQL injection protected).
- Input bounds enforced via Pydantic v2 AND DB-level `CheckConstraint`s.
- Transactional commits with partial unique indexes blocking duplicate active allocations.
- Sliding-window auth rate limiting.
- Full audit trail in `audit_logs`.
- Zero real secrets committed to Git.

## Docker Compose Deployment

```bash
POSTGRES_PASSWORD=change-me-strong-password docker compose up -d --build
```

Services started:
1. `volterra-postgres` (PostgreSQL 16 Alpine with healthcheck & named volume)
2. `volterra-backend` (Runs `alembic upgrade head`, idempotent seed, then Uvicorn on `:8000`)
3. `volterra-frontend` (Production Vite build served via Nginx SPA routing on `:5173`)
