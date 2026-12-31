"""PostgreSQL 16 compatibility, URL normalization, and production guardrail tests."""

import os
import pytest
from pydantic import ValidationError

from app.core.config import Settings, normalize_database_url


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("postgres://user:pass@host:5432/volterra", "postgresql+psycopg://user:pass@host:5432/volterra"),
        ("postgresql://user:pass@neon.tech/db?sslmode=require", "postgresql+psycopg://user:pass@neon.tech/db?sslmode=require"),
        ("postgresql+psycopg://u:p@localhost/v", "postgresql+psycopg://u:p@localhost/v"),
        ("sqlite:///./volterra.db", "sqlite:///./volterra.db"),
    ],
)
def test_normalize_database_url(raw, expected):
    assert normalize_database_url(raw) == expected


def test_production_rejects_sqlite():
    with pytest.raises(ValidationError, match="SQLite is disallowed"):
        Settings(
            APP_ENV="production",
            SECRET_KEY="a-real-random-production-secret-key-at-least-32-chars",
            DATABASE_URL="sqlite:///./volterra.db",
        )


def test_production_rejects_dev_secret():
    with pytest.raises(ValidationError, match="SECRET_KEY must be a unique secret"):
        Settings(
            APP_ENV="production",
            SECRET_KEY="volterra-dev-only-secret-change-in-production-32chars",
            DATABASE_URL="postgresql+psycopg://u:p@db.example/volterra",
        )


def test_production_accepts_postgres_and_strong_secret():
    s = Settings(
        APP_ENV="production",
        SECRET_KEY="x9K#m2P!q7L@w4R$v8T&y1Z*c5N^b0F_prod_secret",
        DATABASE_URL="postgres://u:p@db.example:5432/volterra",
    )
    assert s.is_postgres is True
    assert s.normalized_database_url.startswith("postgresql+psycopg://")


def test_seed_is_idempotent_and_creates_judge_demo(db_session):
    from sqlalchemy import select
    from app.models.entities import User
    from app.services.seed import seed_database

    res = seed_database(db_session)
    assert res["seeded"] is False
    judge = db_session.scalar(select(User).where(User.email == "judge@volterra.ai"))
    assert judge is not None
    assert judge.role == "operator"
