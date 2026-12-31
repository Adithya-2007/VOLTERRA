"""Engine-derived explainability generator for every allocation decision."""

from typing import Any, Dict, List

from app.intelligence.eligibility import BatterySnapshot
from app.intelligence.optimizer import AssignmentDecision


def build_explanation(
    decision: AssignmentDecision,
    batteries_by_id: Dict[str, BatterySnapshot],
    max_alternatives: int = 4,
    max_rejected: int = 8,
) -> Dict[str, Any]:
    req = decision.request
    rejected: List[Dict[str, Any]] = []
    for bat_id, elig in decision.eligibility_map.items():
        if not elig.eligible:
            bat = batteries_by_id.get(bat_id)
            rejected.append(
                {
                    "battery_id": bat_id,
                    "battery_code": elig.battery_code,
                    "station_code": bat.station_code if bat else None,
                    "soc_pct": round(bat.soc_pct, 1) if bat else None,
                    "soh_pct": round(bat.soh_pct, 1) if bat else None,
                    "failed_gates": [g.to_dict() for g in elig.failed_gates],
                    "reason": elig.failure_summary,
                }
            )
    # Prioritize showing compatible-but-rejected packs first (most informative to operators)
    rejected.sort(
        key=lambda r: (
            any(g["gate"] == "compatibility" for g in r["failed_gates"]),
            len(r["failed_gates"]),
        )
    )

    alternatives = [
        {
            "battery_id": alt_bat.id,
            "battery_code": alt_bat.battery_code,
            "station_code": alt_bat.station_code,
            "soc_pct": round(alt_bat.soc_pct, 1),
            "soh_pct": round(alt_bat.soh_pct, 1),
            "usable_kwh": round(alt_bat.usable_capacity_kwh, 2),
            "excess_kwh": round(alt_score.excess_kwh, 2),
            "temperature_c": round(alt_bat.temperature_c, 1),
            "score": alt_score.total_score,
            "score_components": alt_score.to_dict()["components"],
        }
        for alt_bat, alt_score in decision.eligible_alternatives[:max_alternatives]
    ]

    if decision.battery is None or decision.score is None:
        return {
            "summary": decision.unassigned_reason or f"No battery could be allocated for {req.request_code}.",
            "eligibility_checks": [],
            "score_breakdown": {},
            "energy_assessment": {
                "required_energy_kwh": round(req.required_energy_kwh, 3),
                "allocated_usable_kwh": None,
                "energy_surplus_kwh": None,
                "satisfied": False,
            },
            "health_impact": "No pack assigned; zero cycle wear incurred.",
            "alternatives_considered": alternatives,
            "rejected_candidates": rejected[:max_rejected],
        }

    bat = decision.battery
    sc = decision.score
    elig_checks = [c.to_dict() for c in decision.eligibility_map[bat.id].checks]
    surplus = round(bat.usable_capacity_kwh - req.required_energy_kwh, 3)

    if bat.soh_pct >= 92:
        health_impact = (
            f"High-integrity pack ({bat.soh_pct:.1f}% SOH, {bat.cycle_count} cycles) selected; "
            f"keeps voltage stability high for the {req.distance_km:.1f} km trip."
        )
    elif bat.soh_pct >= 80:
        health_impact = (
            f"Healthy mid-life pack ({bat.soh_pct:.1f}% SOH, {bat.cycle_count} cycles) matched — "
            f"preserves top-health packs for heavier duty cycles while keeping full safety margin."
        )
    else:
        health_impact = (
            f"Eligible lower-SOH pack ({bat.soh_pct:.1f}% SOH, {bat.cycle_count} cycles) utilized on a "
            f"fitting trip ({req.required_energy_kwh:.2f} kWh), extending fleet lifecycle efficiency."
        )

    alt_note = ""
    if alternatives:
        top_alt = alternatives[0]
        if sc.total_score >= top_alt["score"]:
            alt_note = f" Ranked ahead of {top_alt['battery_code']} (score {top_alt['score']})."
        else:
            alt_note = (
                f" Selected globally over {top_alt['battery_code']} (score {top_alt['score']}) "
                f"to maximize total fleet assignments across competing requests."
            )

    summary = (
        f"Assigned {bat.battery_code} ({bat.soc_pct:.0f}% SOC, {bat.soh_pct:.0f}% SOH, "
        f"{bat.usable_capacity_kwh:.2f} kWh usable) to {req.driver_name} for {req.distance_km:.1f} km "
        f"(requires {req.required_energy_kwh:.2f} kWh incl. reserve; +{surplus:.2f} kWh margin). "
        f"Score: {sc.total_score}/1000 under '{sc.strategy}' strategy.{alt_note}"
    )

    return {
        "summary": summary,
        "eligibility_checks": elig_checks,
        "score_breakdown": sc.to_dict(),
        "energy_assessment": {
            "distance_km": round(req.distance_km, 2),
            "required_energy_kwh": round(req.required_energy_kwh, 3),
            "allocated_usable_kwh": round(bat.usable_capacity_kwh, 3),
            "energy_surplus_kwh": surplus,
            "satisfied": surplus >= 0,
            "rated_capacity_kwh": round(bat.rated_capacity_kwh, 2),
            "soc_pct": round(bat.soc_pct, 1),
            "soh_pct": round(bat.soh_pct, 1),
        },
        "health_impact": health_impact,
        "alternatives_considered": alternatives,
        "rejected_candidates": rejected[:max_rejected],
    }
