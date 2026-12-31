"""End-to-end API, RBAC, transaction safety, and analytics tests."""

import pytest


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_login_me_refresh_and_invalid_password(client):
    import os
    bad = client.post("/api/v1/auth/login", json={"email": "admin@volterra.ai", "password": "wrong"})
    assert bad.status_code == 401

    login = client.post("/api/v1/auth/login", json={"email": os.environ["ADMIN_SEED_EMAIL"], "password": os.environ["ADMIN_SEED_PASSWORD"]})
    assert login.status_code == 200
    data = login.json()
    assert data["user"]["role"] == "admin"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "admin@volterra.ai"

    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]})
    assert ref.status_code == 200
    assert ref.json()["access_token"]


def test_unauthenticated_access_rejected(client):
    assert client.get("/api/v1/batteries").status_code == 401
    assert client.get("/api/v1/analytics/overview").status_code == 401


def test_register_blocks_admin_self_registration(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "full_name": "Bad Actor",
            "password": "StrongPassword!123",
            "role": "admin",
        },
    )
    assert res.status_code == 403


def test_rbac_driver_cannot_create_station_or_optimize(client, driver_headers):
    res_st = client.post(
        "/api/v1/stations",
        headers=driver_headers,
        json={
            "code": "STN-NEW",
            "name": "Unauthorized",
            "city": "Delhi",
            "address": "Test Road 123",
            "latitude": 28.6,
            "longitude": 77.2,
            "capacity_slots": 10,
        },
    )
    assert res_st.status_code == 403

    res_opt = client.post("/api/v1/allocations/optimize", headers=driver_headers, json={"persist": False})
    assert res_opt.status_code == 403


def test_battery_crud_telemetry_and_validation(client, admin_headers):
    stations = client.get("/api/v1/stations", headers=admin_headers).json()
    assert len(stations) >= 5
    st_id = stations[0]["id"]

    # Invalid SOC > 100 rejected by Pydantic
    bad = client.post(
        "/api/v1/batteries",
        headers=admin_headers,
        json={
            "battery_code": "BAT-BAD-1",
            "station_id": st_id,
            "battery_format": "LFP-48V",
            "rated_capacity_kwh": 2.4,
            "soc_pct": 120.0,
            "soh_pct": 90.0,
            "temperature_c": 26.0,
        },
    )
    assert bad.status_code == 422

    # Valid battery creation + telemetry append
    created = client.post(
        "/api/v1/batteries",
        headers=admin_headers,
        json={
            "battery_code": "BAT-TEST-999",
            "station_id": st_id,
            "battery_format": "LFP-48V",
            "rated_capacity_kwh": 2.4,
            "soc_pct": 85.0,
            "soh_pct": 96.0,
            "temperature_c": 27.0,
        },
    )
    assert created.status_code == 201
    bat_id = created.json()["id"]
    assert created.json()["usable_capacity_kwh"] == pytest.approx(2.4 * 0.85 * 0.96, rel=1e-3)

    t_res = client.post(
        f"/api/v1/batteries/{bat_id}/telemetry",
        headers=admin_headers,
        json={"soc_pct": 78.0, "soh_pct": 95.5, "temperature_c": 29.0, "voltage_v": 51.0},
    )
    assert t_res.status_code == 201

    hist = client.get(f"/api/v1/batteries/{bat_id}/health-history", headers=admin_headers)
    assert hist.status_code == 200
    assert len(hist.json()["points"]) == 2


def test_optimize_preview_commit_lifecycle_and_duplicate_protection(client, admin_headers):
    # Preview run does not mutate DB
    prev = client.post(
        "/api/v1/allocations/optimize",
        headers=admin_headers,
        json={"strategy": "balanced", "allow_cross_station": True, "persist": False},
    )
    assert prev.status_code == 200
    p_data = prev.json()
    assert p_data["persisted"] is False
    assert p_data["cp_sat_metrics"]["total_requests"] >= 10
    assert p_data["cp_sat_metrics"]["assigned_count"] > 0

    # Persist run commits atomically
    persisted = client.post(
        "/api/v1/allocations/optimize",
        headers=admin_headers,
        json={"strategy": "balanced", "allow_cross_station": True, "persist": True},
    )
    assert persisted.status_code == 200
    data = persisted.json()
    assert data["persisted"] is True
    assert data["batch_id"] is not None

    assigned_allocs = [a for a in data["allocations"] if a["status"] == "proposed" and a["battery_id"]]
    assert len(assigned_allocs) > 0
    # Verify no duplicate battery IDs in batch
    bat_ids = [a["battery_id"] for a in assigned_allocs]
    assert len(bat_ids) == len(set(bat_ids))

    # Inspect explanation endpoint
    first_id = assigned_allocs[0]["id"]
    expl = client.get(f"/api/v1/allocations/{first_id}/explanation", headers=admin_headers)
    assert expl.status_code == 200
    assert len(expl.json()["eligibility_checks"]) == 7

    # Lifecycle: proposed -> confirmed -> completed
    conf = client.post(f"/api/v1/allocations/{first_id}/confirm", headers=admin_headers)
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"

    # Invalid reverse transition: confirmed -> confirmed
    bad_trans = client.post(f"/api/v1/allocations/{first_id}/confirm", headers=admin_headers)
    assert bad_trans.status_code == 409

    comp = client.post(f"/api/v1/allocations/{first_id}/complete", headers=admin_headers)
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # Second optimize finds zero pending requests (duplicate protection)
    second = client.post(
        "/api/v1/allocations/optimize",
        headers=admin_headers,
        json={"strategy": "balanced", "persist": True},
    )
    assert second.status_code == 200
    assert second.json()["cp_sat_metrics"]["total_requests"] == 0


def test_simulation_create_and_run(client, operator_headers):
    created = client.post(
        "/api/v1/simulations",
        headers=operator_headers,
        json={
            "name": "QA Stress Test",
            "demand_multiplier": 1.5,
            "unavailable_battery_pct": 25.0,
            "soh_degradation_pct": 4.0,
            "energy_requirement_multiplier": 1.15,
            "strategy": "coverage_first",
            "min_soh_pct": 70.0,
            "allow_cross_station": True,
        },
    )
    assert created.status_code == 201
    sim_id = created.json()["id"]

    ran = client.post(f"/api/v1/simulations/{sim_id}/run", headers=operator_headers)
    assert ran.status_code == 200
    body = ran.json()
    assert body["status"] == "completed"
    assert "baseline" in body["results"]
    assert "scenario" in body["results"]


def test_analytics_endpoints_return_real_db_metrics(client, admin_headers):
    ov = client.get("/api/v1/analytics/overview", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.json()["total_batteries"] == 60
    assert ov.json()["total_stations"] == 5

    for path in [
        "/api/v1/analytics/battery-health",
        "/api/v1/analytics/utilization",
        "/api/v1/analytics/allocation-performance",
        "/api/v1/analytics/demand",
        "/api/v1/analytics/models",
        "/api/v1/analytics/audit-logs",
    ]:
        r = client.get(path, headers=admin_headers)
        assert r.status_code == 200, f"Failed {path}: {r.text}"
