"""Transparent multi-objective scoring for eligible (request, battery) pairs.

Scores are normalized to 0..1000 integers so Google OR-Tools CP-SAT solves
exact integer linear objectives without floating-point instability.
"""

from dataclasses import dataclass
from typing import Dict

from app.intelligence.eligibility import BatterySnapshot, RequestSnapshot

STRATEGY_WEIGHTS: Dict[str, Dict[str, float]] = {
    "balanced": {
        "energy_fit": 0.32,
        "health": 0.24,
        "utilization": 0.16,
        "thermal": 0.13,
        "station": 0.15,
    },
    "coverage_first": {
        "energy_fit": 0.42,
        "health": 0.15,
        "utilization": 0.15,
        "thermal": 0.13,
        "station": 0.15,
    },
    "health_first": {
        "energy_fit": 0.18,
        "health": 0.44,
        "utilization": 0.20,
        "thermal": 0.10,
        "station": 0.08,
    },
    "energy_fit": {
        "energy_fit": 0.52,
        "health": 0.14,
        "utilization": 0.12,
        "thermal": 0.10,
        "station": 0.12,
    },
}


@dataclass(frozen=True)
class ScoreBreakdown:
    total_score: int  # 0..1000
    energy_fit: float  # 0..100
    health: float  # 0..100
    utilization: float  # 0..100
    thermal: float  # 0..100
    station: float  # 0..100
    excess_kwh: float
    weights: Dict[str, float]
    strategy: str

    def to_dict(self) -> Dict:
        return {
            "total_score": self.total_score,
            "strategy": self.strategy,
            "components": {
                "energy_fit": round(self.energy_fit, 1),
                "health": round(self.health, 1),
                "utilization": round(self.utilization, 1),
                "thermal": round(self.thermal, 1),
                "station": round(self.station, 1),
            },
            "weights": self.weights,
            "excess_kwh": round(self.excess_kwh, 3),
        }


def score_candidate(
    req: RequestSnapshot,
    bat: BatterySnapshot,
    strategy: str = "balanced",
    max_fleet_cycles: int = 1200,
) -> ScoreBreakdown:
    weights = STRATEGY_WEIGHTS.get(strategy, STRATEGY_WEIGHTS["balanced"])
    excess_kwh = max(0.0, bat.usable_capacity_kwh - req.required_energy_kwh)

    # Energy fit: sweet spot is +0.2 to +0.8 kWh above requirement.
    # Avoid assigning wildly oversized 100%-SOC packs to tiny trips (preserves long-range capacity).
    if excess_kwh <= 0.5:
        energy_fit = 96.0 + (excess_kwh / 0.5) * 4.0  # 96..100
    elif excess_kwh <= 1.2:
        energy_fit = 100.0 - ((excess_kwh - 0.5) / 0.7) * 18.0  # 100..82
    else:
        energy_fit = max(35.0, 82.0 - (excess_kwh - 1.2) * 16.0)

    # Health score: maps SOH 70..100 -> 40..100
    health_score = max(0.0, min(100.0, (bat.soh_pct - 60.0) * 2.5))

    # Utilization fairness: fewer cycles relative to fleet max gets higher score
    denom = max(100, max_fleet_cycles)
    cycle_ratio = min(1.0, bat.cycle_count / denom)
    utilization_score = max(20.0, (1.0 - cycle_ratio) * 100.0)

    # Thermal margin: ideal operating center 22..30°C
    if 22.0 <= bat.temperature_c <= 30.0:
        thermal_score = 100.0
    elif bat.temperature_c < 22.0:
        thermal_score = max(30.0, 100.0 - (22.0 - bat.temperature_c) * 4.0)
    else:
        thermal_score = max(25.0, 100.0 - (bat.temperature_c - 30.0) * 5.0)

    # Station locality: 100 if co-located, 55 if cross-station transfer
    station_score = 100.0 if bat.station_id == req.station_id else 55.0

    # Slight priority boost (0..25 pts) ensures urgent requests get tie-breaker preference
    priority_bonus = (req.priority - 1) * 8.0

    weighted = (
        energy_fit * weights["energy_fit"]
        + health_score * weights["health"]
        + utilization_score * weights["utilization"]
        + thermal_score * weights["thermal"]
        + station_score * weights["station"]
    )
    total = int(round(max(0.0, min(1000.0, weighted * 9.75 + priority_bonus))))

    return ScoreBreakdown(
        total_score=total,
        energy_fit=energy_fit,
        health=health_score,
        utilization=utilization_score,
        thermal=thermal_score,
        station=station_score,
        excess_kwh=excess_kwh,
        weights=weights,
        strategy=strategy,
    )
