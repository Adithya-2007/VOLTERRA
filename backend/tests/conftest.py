"""Shared pytest fixtures for VOLTERRA backend tests."""

import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-for-volterra-pytest-suite-12345"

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
    token = login_token(client, "admin@volterra.ai", "VolterraAdmin!2026")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def operator_headers(client):
    token = login_token(client, "operator@volterra.ai", "VolterraOp!2026")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def driver_headers(client):
    token = login_token(client, "driver@volterra.ai", "VolterraDrv!2026")
    return {"Authorization": f"Bearer {token}"}
