"""Security hardening & production seeding guardrail tests."""

import os
import tempfile

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.db import Base
from app.models.entities import Station, User
from app.services.seed import seed_database


def test_production_rejects_wildcard_cors():
    with pytest.raises(ValidationError, match="Wildcard '\\*' in CORS_ORIGINS"):
        Settings(
            APP_ENV="production",
            SECRET_KEY="x9K#m2P!q7L@w4R$v8T&y1Z*c5N^b0F_prod_secret",
            DATABASE_URL="postgresql+psycopg://u:p@db.example/volterra",
            CORS_ORIGINS="*",
        )


def test_production_requires_demo_password_when_demo_enabled():
    with pytest.raises(ValidationError, match="DEMO_JUDGE_PASSWORD"):
        Settings(
            APP_ENV="production",
            SECRET_KEY="x9K#m2P!q7L@w4R$v8T&y1Z*c5N^b0F_prod_secret",
            DATABASE_URL="postgresql+psycopg://u:p@db.example/volterra",
            CORS_ORIGINS="https://volterra.vercel.app",
            ENABLE_DEMO_ACCOUNTS=True,
            DEMO_JUDGE_PASSWORD=None,
        )


def test_production_skips_seeding_by_default(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    eng = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng)
    try:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("SEED_DEMO_DATA", "false")
        monkeypatch.setenv("ENABLE_DEMO_ACCOUNTS", "false")
        monkeypatch.delenv("ADMIN_SEED_EMAIL", raising=False)
        monkeypatch.delenv("ADMIN_SEED_PASSWORD", raising=False)
        with Session() as db:
            res = seed_database(db)
            assert res["seeded"] is False
            assert db.scalar(select(func.count(Station.id))) == 0
            assert db.scalar(select(func.count(User.id))) == 0
    finally:
        eng.dispose()
        if os.path.exists(path):
            os.remove(path)


def test_production_never_creates_hardcoded_admin_even_with_demo_seed(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    eng = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng)
    try:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("SEED_DEMO_DATA", "true")
        monkeypatch.setenv("ENABLE_DEMO_ACCOUNTS", "true")
        monkeypatch.setenv("DEMO_JUDGE_PASSWORD", "StrongDemoJudgePass!2026")
        monkeypatch.delenv("ADMIN_SEED_EMAIL", raising=False)
        monkeypatch.delenv("ADMIN_SEED_PASSWORD", raising=False)
        with Session() as db:
            res = seed_database(db)
            assert res["seeded"] is True
            assert res["admin_created"] is False
            admins = list(db.scalars(select(User).where(User.role == "admin")).all())
            assert len(admins) == 0
            judge = db.scalar(select(User).where(User.email == "judge@volterra.ai"))
            assert judge is not None and judge.role == "operator"
    finally:
        eng.dispose()
        if os.path.exists(path):
            os.remove(path)


def test_judge_operator_cannot_access_admin_audit_or_create_station(client, operator_headers):
    assert client.get("/api/v1/analytics/audit-logs", headers=operator_headers).status_code == 403
    assert client.post(
        "/api/v1/stations",
        headers=operator_headers,
        json={
            "code": "STN-NO",
            "name": "Blocked",
            "city": "Delhi",
            "address": "Test Road 123",
            "latitude": 28.6,
            "longitude": 77.2,
            "capacity_slots": 10,
        },
    ).status_code == 403
