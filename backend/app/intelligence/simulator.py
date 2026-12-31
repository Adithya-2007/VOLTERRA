"""What-if simulation lab runner using real eligibility & optimization engines."""

from dataclasses import replace
import math
import random
from typing import Any, Dict, List

from app.intelligence.eligibility import BatterySnapshot, EligibilityConfig, RequestSnapshot
from app.intelligence.energy import compute_usable_capacity_kwh
from app.intelligence.optimizer import optimize_allocations


def run_what_if_simulation(
    base_requests: List[RequestSnapshot],
    base_batteries: List[BatterySnapshot],
    params: Dict[str, Any],
) -> Dict[str, Any]:
    rng = random.Random(int(params.get("random_seed", 42)))

    demand_mult = float(params.get("demand_multiplier", 1.25))
    unavailable_pct = float(params.get("unavailable_battery_pct", 15.0))
    soh_drop = float(params.get("soh_degradation_pct", 5.0))
    energy_mult = float(params.get("energy_requirement_multiplier", 1.1))
    strategy = str(params.get("strategy", "balanced"))
    min_soh_pct = float(params.get("min_soh_pct", 70.0))
    allow_cross_station = bool(params.get("allow_cross_station", True))

    base_config = EligibilityConfig(
        min_soh_pct=min_soh_pct,
        allow_cross_station=allow_cross_station,
    )

    # 1. Baseline run on unmodified current snapshot
    baseline_out = optimize_allocations(
        base_requests, base_batteries, base_config, strategy="balanced"
    )

    # 2. Construct perturbed scenario
    sim_batteries: List[BatterySnapshot] = []
    available_indices = [i for i, b in enumerate(base_batteries) if b.status == "available"]
    drop_count = int(math.floor(len(available_indices) * (unavailable_pct / 100.0)))
    unavailable_set = set(rng.sample(available_indices, k=min(drop_count, len(available_indices))))

    degraded_below_floor = 0
    for idx, b in enumerate(base_batteries):
        new_soh = max(0.0, b.soh_pct - soh_drop)
        new_status = "maintenance" if idx in unavailable_set else b.status
        new_usable = compute_usable_capacity_kwh(b.rated_capacity_kwh, b.soc_pct, new_soh)
        if b.soh_pct >= min_soh_pct and new_soh < min_soh_pct:
            degraded_below_floor += 1
        sim_batteries.append(
            replace(b, soh_pct=round(new_soh, 1), usable_capacity_kwh=new_usable, status=new_status)
        )

    sim_requests: List[RequestSnapshot] = []
    if base_requests:
        target_count = max(1, int(round(len(base_requests) * demand_mult)))
        for i in range(target_count):
            src = base_requests[i % len(base_requests)]
            is_clone = i >= len(base_requests)
            sim_requests.append(
                replace(
                    src,
                    id=f"{src.id}-sim-{i}" if is_clone else src.id,
                    request_code=f"{src.request_code}-S{i+1}" if is_clone else src.request_code,
                    required_energy_kwh=round(src.required_energy_kwh * energy_mult, 3),
                    distance_km=round(src.distance_km * energy_mult, 1),
                )
            )

    scenario_out = optimize_allocations(
        sim_requests, sim_batteries, base_config, strategy=strategy
    )

    # Aggregate top failure blockers in scenario unassigned requests
    blocker_counts: Dict[str, int] = {}
    for dec in scenario_out["cp_sat"].decisions:
        if dec.battery is None:
            for res in dec.eligibility_map.values():
                for g in res.failed_gates:
                    blocker_counts[g.label] = blocker_counts.get(g.label, 0) + 1
    top_blockers = [
        {"gate": k, "count": v}
        for k, v in sorted(blocker_counts.items(), key=lambda item: item[1], reverse=True)
    ]

    return {
        "baseline": {
            "cp_sat": baseline_out["cp_sat"].metrics,
            "greedy": baseline_out["greedy"].metrics,
            "delta": baseline_out["comparison_delta"],
        },
        "scenario": {
            "cp_sat": scenario_out["cp_sat"].metrics,
            "greedy": scenario_out["greedy"].metrics,
            "delta": scenario_out["comparison_delta"],
            "batteries_taken_offline": len(unavailable_set),
            "batteries_pushed_below_soh_floor": degraded_below_floor,
            "simulated_request_count": len(sim_requests),
            "available_battery_count": sum(1 for b in sim_batteries if b.status == "available"),
            "top_blockers": top_blockers,
        },
        "impact_summary": {
            "coverage_change_pct": round(
                scenario_out["cp_sat"].metrics["success_rate_pct"]
                - baseline_out["cp_sat"].metrics["success_rate_pct"],
                1,
            ),
            "unassigned_delta": (
                scenario_out["cp_sat"].metrics["unassigned_count"]
                - baseline_out["cp_sat"].metrics["unassigned_count"]
            ),
            "avg_soh_change_pct": round(
                scenario_out["cp_sat"].metrics["avg_soh_pct"]
                - baseline_out["cp_sat"].metrics["avg_soh_pct"],
                1,
            ),
            "cp_sat_advantage_over_greedy_assigned": (
                scenario_out["cp_sat"].metrics["assigned_count"]
                - scenario_out["greedy"].metrics["assigned_count"]
            ),
        },
    }
