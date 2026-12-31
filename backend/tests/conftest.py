"""Shared pytest fixtures for VOLTERRA backend tests."""

import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Configure explicit test-only env vars (never hardcoded production credentials)
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-only-ephemeral-secret-key-for-pytest-suite-12345"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["ENABLE_DEMO_ACCOUNTS"] = "true"
os.environ["ADMIN_SEED_EMAIL"] = "admin@volterra.ai"
os.environ["ADMIN_SEED_PASSWORD"] = "TestAdminPass!99"
os.environ["DEMO_JUDGE_EMAIL"] = "judge@volterra.ai"
os.environ["DEMO_JUDGE_PASSWORD"] = "TestJudgePass!99"
os.environ["DEMO_DRIVER_EMAIL"] = "driver@volterra.ai"
os.environ["DEMO_DRIVER_PASSWORD"] = "TestDriverPass!99"

from app.core.db import Base, get_db  # noqa: E402
from app.core.rate_limit import reset_rate_limits  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import seed_database  # noqa: E402


@pytest.fixture()
def db_session():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    url = f"sqlite:///{path}"
    eng = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _fk(dbapi_connection, _rec):
        c = dbapi_connection.cursor()
        c.execute("PRAGMA foreign_keys=ON")
        c.close()

    Base.metadata.create_all(bind=eng)
    TestingSession = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    session = TestingSession()
    try:
        seed_database(session)
        yield session
    finally:
        session.close()
        eng.dispose()
        if os.path.exists(path):
            os.remove(path)


@pytest.fixture()
def client(db_session):
    reset_rate_limits()

    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def login_token(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.fixture()
def admin_headers(client):
    token = login_token(client, os.environ["ADMIN_SEED_EMAIL"], os.environ["ADMIN_SEED_PASSWORD"])
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def operator_headers(client):
    token = login_token(client, os.environ["DEMO_JUDGE_EMAIL"], os.environ["DEMO_JUDGE_PASSWORD"])
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def driver_headers(client):
    token = login_token(client, os.environ["DEMO_DRIVER_EMAIL"], os.environ["DEMO_DRIVER_PASSWORD"])
    return {"Authorization": f"Bearer {token}"}
