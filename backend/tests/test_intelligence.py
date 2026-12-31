"""Unit tests for VOLTERRA Intelligence Engine (energy, eligibility, scoring, CP-SAT, explainability, simulator)."""

from datetime import datetime, timedelta, timezone

import pytest

from app.intelligence.eligibility import (
    BatterySnapshot,
    EligibilityConfig,
    RequestSnapshot,
    evaluate_eligibility,
)
from app.intelligence.energy import (
    compute_usable_capacity_kwh,
    estimate_journey_energy,
    evaluate_energy_model_if_available,
)
from app.intelligence.explainer import build_explanation
from app.intelligence.optimizer import optimize_allocations
from app.intelligence.simulator import run_what_if_simulation


def _make_battery(**overrides) -> BatterySnapshot:
    now = datetime.now(timezone.utc)
    defaults = dict(
        id="b-1",
        battery_code="BAT-LFP-001",
        station_id="st-1",
        station_code="STN-1",
        battery_format="LFP-48V",
        chemistry="LFP",
        rated_capacity_kwh=2.4,
        soc_pct=90.0,
        soh_pct=95.0,
        usable_capacity_kwh=compute_usable_capacity_kwh(2.4, 90.0, 95.0),
        temperature_c=27.0,
        cycle_count=120,
        status="available",
        has_fault=False,
        fault_code=None,
        last_telemetry_at=now - timedelta(minutes=3),
    )
    defaults.update(overrides)
    if "usable_capacity_kwh" not in overrides:
        defaults["usable_capacity_kwh"] = compute_usable_capacity_kwh(
            defaults["rated_capacity_kwh"], defaults["soc_pct"], defaults["soh_pct"]
        )
    return BatterySnapshot(**defaults)


def _make_request(**overrides) -> RequestSnapshot:
    defaults = dict(
        id="r-1",
        request_code="REQ-001",
        driver_id="d-1",
        driver_name="Test Driver",
        driver_code="DRV-001",
        vehicle_model="Yulu Cargo",
        battery_format="LFP-48V",
        station_id="st-1",
        station_code="STN-1",
        distance_km=35.0,
        required_energy_kwh=1.344,
        priority=2,
    )
    defaults.update(overrides)
    return RequestSnapshot(**defaults)


def test_energy_estimation_and_reserve():
    est = estimate_journey_energy(distance_km=40.0, consumption_kwh_per_km=0.04, reserve_pct=20.0)
    assert est.base_energy_kwh == 1.6
    assert est.reserve_energy_kwh == 0.32
    assert est.required_energy_kwh == 1.92
    assert est.is_estimate is True
    assert est.estimation_source == "physics_formula"


def test_energy_estimation_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        estimate_journey_energy(distance_km=0, consumption_kwh_per_km=0.04)
    with pytest.raises(ValueError):
        estimate_journey_energy(distance_km=10, consumption_kwh_per_km=-0.1)
    with pytest.raises(ValueError):
        estimate_journey_energy(distance_km=10, consumption_kwh_per_km=0.04, reserve_pct=150)


def test_usable_capacity_accounts_for_soc_and_soh():
    assert compute_usable_capacity_kwh(3.0, 80.0, 90.0) == pytest.approx(2.16, rel=1e-4)
    assert compute_usable_capacity_kwh(3.0, 0.0, 100.0) == 0.0
    assert compute_usable_capacity_kwh(3.0, 100.0, 100.0) == 3.0


def test_ml_evaluator_stays_physics_with_small_sample():
    res = evaluate_energy_model_if_available([{"distance_km": 10, "consumption_kwh_per_km": 0.04, "measured_energy_kwh": 0.42}] * 10)
    assert res["activated"] is False
    assert res["model_type"] == "physics_formula"


def test_eligibility_passes_healthy_compatible_battery():
    res = evaluate_eligibility(_make_request(), _make_battery(), EligibilityConfig())
    assert res.eligible is True
    assert len(res.checks) == 7
    assert res.failed_gates == []


@pytest.mark.parametrize(
    "overrides,expected_gate",
    [
        ({"battery_format": "NMC-72V"}, "compatibility"),
        ({"status": "charging"}, "availability"),
        ({"station_id": "st-other", "station_code": "STN-2"}, "availability"),
        ({"soc_pct": 20.0}, "energy"),
        ({"soh_pct": 62.0}, "health"),
        ({"temperature_c": 51.0}, "temperature"),
        ({"temperature_c": 1.0}, "temperature"),
        ({"has_fault": True, "fault_code": "OVERVOLT"}, "fault"),
        ({"last_telemetry_at": datetime.now(timezone.utc) - timedelta(hours=2)}, "telemetry_freshness"),
    ],
)
def test_eligibility_blocks_every_hard_safety_constraint(overrides, expected_gate):
    res = evaluate_eligibility(_make_request(), _make_battery(**overrides), EligibilityConfig())
    assert res.eligible is False
    failed_names = {g.gate for g in res.failed_gates}
    assert expected_gate in failed_names


def test_cp_sat_beats_greedy_on_scarce_capacity_case():
    """Classic bipartite matching trap where greedy assigns the high-SOC pack to a short trip
    and strands the long trip; CP-SAT assigns BOTH requests globally."""
    r_short = _make_request(id="r-short", request_code="REQ-S", required_energy_kwh=1.2)
    r_long = _make_request(id="r-long", request_code="REQ-L", required_energy_kwh=1.9)

    b_high = _make_battery(id="b-high", battery_code="BAT-HIGH", rated_capacity_kwh=2.4, soc_pct=92.0, soh_pct=98.0)  # ~2.16 kWh
    b_mid = _make_battery(id="b-mid", battery_code="BAT-MID", rated_capacity_kwh=2.4, soc_pct=60.0, soh_pct=95.0)    # ~1.37 kWh

    out = optimize_allocations([r_short, r_long], [b_high, b_mid], EligibilityConfig())
    assert out["cp_sat"].metrics["assigned_count"] == 2
    assert out["greedy"].metrics["assigned_count"] == 1
    assert out["comparison_delta"]["assigned_diff"] == 1

    # Verify explanation generated from real engine results
    bat_map = {b.id: b for b in [b_high, b_mid]}
    expl = build_explanation(out["cp_sat"].decisions[0], bat_map)
    assert expl["energy_assessment"]["satisfied"] is True
    assert len(expl["eligibility_checks"]) == 7
    assert "score_breakdown" in expl


def test_optimizer_handles_no_available_batteries():
    r1 = _make_request(id="r1")
    b1 = _make_battery(id="b1", status="charging")
    out = optimize_allocations([r1], [b1], EligibilityConfig())
    assert out["cp_sat"].metrics["assigned_count"] == 0
    assert out["cp_sat"].metrics["unassigned_count"] == 1
    assert out["cp_sat"].decisions[0].unassigned_reason is not None


def test_optimizer_never_assigns_battery_twice():
    reqs = [_make_request(id=f"r-{i}", request_code=f"REQ-{i}", required_energy_kwh=1.0) for i in range(5)]
    bats = [_make_battery(id=f"b-{i}", battery_code=f"BAT-{i}") for i in range(2)]
    out = optimize_allocations(reqs, bats, EligibilityConfig())
    assigned_bats = [d.battery.id for d in out["cp_sat"].decisions if d.battery is not None]
    assert len(assigned_bats) == len(set(assigned_bats)) == 2
    assert out["cp_sat"].metrics["unassigned_count"] == 3


def test_what_if_simulation_runs_and_compares_baseline():
    reqs = [_make_request(id=f"r-{i}", request_code=f"REQ-{i}", required_energy_kwh=1.2) for i in range(4)]
    bats = [_make_battery(id=f"b-{i}", battery_code=f"BAT-{i}", soh_pct=92.0 - i * 4) for i in range(5)]
    sim = run_what_if_simulation(
        reqs,
        bats,
        {
            "demand_multiplier": 1.5,
            "unavailable_battery_pct": 20.0,
            "soh_degradation_pct": 5.0,
            "energy_requirement_multiplier": 1.1,
            "strategy": "balanced",
            "min_soh_pct": 70.0,
            "allow_cross_station": True,
            "random_seed": 42,
        },
    )
    assert sim["scenario"]["simulated_request_count"] == 6
    assert sim["baseline"]["cp_sat"]["assigned_count"] == 4
    assert sim["scenario"]["unassigned_count"] if "unassigned_count" in sim["scenario"] else sim["scenario"]["cp_sat"]["unassigned_count"] >= 1
