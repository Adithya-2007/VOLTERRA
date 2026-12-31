"""Hard safety constraint eligibility engine.

No optimization algorithm is permitted to bypass these 7 safety gates.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List


@dataclass(frozen=True)
class EligibilityConfig:
    min_soh_pct: float = 70.0
    min_temp_c: float = 5.0
    max_temp_c: float = 45.0
    max_telemetry_age_seconds: int = 1800
    allow_cross_station: bool = False


@dataclass(frozen=True)
class BatterySnapshot:
    id: str
    battery_code: str
    station_id: str
    station_code: str
    battery_format: str
    chemistry: str
    rated_capacity_kwh: float
    soc_pct: float
    soh_pct: float
    usable_capacity_kwh: float
    temperature_c: float
    cycle_count: int
    status: str
    has_fault: bool
    fault_code: str | None
    last_telemetry_at: datetime


@dataclass(frozen=True)
class RequestSnapshot:
    id: str
    request_code: str
    driver_id: str
    driver_name: str
    driver_code: str
    vehicle_model: str
    battery_format: str
    station_id: str
    station_code: str
    distance_km: float
    required_energy_kwh: float
    priority: int = 2


@dataclass(frozen=True)
class GateCheck:
    gate: str
    label: str
    passed: bool
    actual: str
    threshold: str
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gate": self.gate,
            "label": self.label,
            "passed": self.passed,
            "actual": self.actual,
            "threshold": self.threshold,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class EligibilityResult:
    request_id: str
    battery_id: str
    battery_code: str
    eligible: bool
    checks: List[GateCheck] = field(default_factory=list)

    @property
    def failed_gates(self) -> List[GateCheck]:
        return [c for c in self.checks if not c.passed]

    @property
    def failure_summary(self) -> str:
        if self.eligible:
            return "All safety gates passed."
        return "; ".join(f"{c.label}: {c.reason}" for c in self.failed_gates)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def evaluate_eligibility(
    req: RequestSnapshot,
    bat: BatterySnapshot,
    config: EligibilityConfig,
    now: datetime | None = None,
) -> EligibilityResult:
    now_utc = _as_utc(now or datetime.now(timezone.utc))
    telem_utc = _as_utc(bat.last_telemetry_at)
    age_seconds = max(0, int((now_utc - telem_utc).total_seconds()))

    checks: List[GateCheck] = []

    # 1. Vehicle / pack compatibility
    compat_ok = bat.battery_format == req.battery_format
    checks.append(
        GateCheck(
            gate="compatibility",
            label="Vehicle Compatibility",
            passed=compat_ok,
            actual=bat.battery_format,
            threshold=req.battery_format,
            reason=(
                f"Matches required {req.battery_format} pack architecture."
                if compat_ok
                else f"Incompatible format ({bat.battery_format} != {req.battery_format})."
            ),
        )
    )

    # 2. Availability status (plus optional same-station policy)
    status_ok = bat.status == "available"
    station_ok = config.allow_cross_station or (bat.station_id == req.station_id)
    avail_ok = status_ok and station_ok
    if not status_ok:
        avail_reason = f"Battery status is '{bat.status}', not 'available'."
    elif not station_ok:
        avail_reason = f"Located at {bat.station_code}; cross-station transfer disabled."
    else:
        loc_note = "at requested station" if bat.station_id == req.station_id else f"via cross-station ({bat.station_code})"
        avail_reason = f"Available {loc_note}."
    checks.append(
        GateCheck(
            gate="availability",
            label="Availability & Station",
            passed=avail_ok,
            actual=f"{bat.status} @ {bat.station_code}",
            threshold=f"available @ {'any' if config.allow_cross_station else req.station_code}",
            reason=avail_reason,
        )
    )

    # 3. Minimum usable energy requirement
    energy_ok = bat.usable_capacity_kwh >= req.required_energy_kwh
    checks.append(
        GateCheck(
            gate="energy",
            label="Minimum Usable Energy",
            passed=energy_ok,
            actual=f"{bat.usable_capacity_kwh:.2f} kWh",
            threshold=f">= {req.required_energy_kwh:.2f} kWh",
            reason=(
                f"Surplus of +{bat.usable_capacity_kwh - req.required_energy_kwh:.2f} kWh above safety-buffered trip energy."
                if energy_ok
                else f"Short by {req.required_energy_kwh - bat.usable_capacity_kwh:.2f} kWh."
            ),
        )
    )

    # 4. Battery health (SOH)
    soh_ok = bat.soh_pct >= config.min_soh_pct
    checks.append(
        GateCheck(
            gate="health",
            label="State of Health (SOH)",
            passed=soh_ok,
            actual=f"{bat.soh_pct:.1f}%",
            threshold=f">= {config.min_soh_pct:.1f}%",
            reason=(
                f"Pack health ({bat.soh_pct:.1f}%) exceeds safety floor."
                if soh_ok
                else f"SOH ({bat.soh_pct:.1f}%) below minimum threshold ({config.min_soh_pct:.1f}%)."
            ),
        )
    )

    # 5. Temperature envelope
    temp_ok = config.min_temp_c <= bat.temperature_c <= config.max_temp_c
    checks.append(
        GateCheck(
            gate="temperature",
            label="Thermal Envelope",
            passed=temp_ok,
            actual=f"{bat.temperature_c:.1f} °C",
            threshold=f"{config.min_temp_c:.0f}–{config.max_temp_c:.0f} °C",
            reason=(
                f"Core temperature ({bat.temperature_c:.1f} °C) within safe operating band."
                if temp_ok
                else f"Temperature ({bat.temperature_c:.1f} °C) outside {config.min_temp_c:.0f}–{config.max_temp_c:.0f} °C envelope."
            ),
        )
    )

    # 6. Fault status
    fault_ok = not bat.has_fault
    checks.append(
        GateCheck(
            gate="fault",
            label="Fault Diagnostics",
            passed=fault_ok,
            actual=f"Fault: {bat.fault_code}" if bat.has_fault else "No active faults",
            threshold="Zero active faults",
            reason=(
                "BMS reports zero active faults."
                if fault_ok
                else f"Active BMS fault detected ({bat.fault_code or 'UNSPECIFIED'})."
            ),
        )
    )

    # 7. Telemetry freshness
    fresh_ok = age_seconds <= config.max_telemetry_age_seconds
    age_min = age_seconds / 60.0
    max_min = config.max_telemetry_age_seconds / 60.0
    checks.append(
        GateCheck(
            gate="telemetry_freshness",
            label="Telemetry Freshness",
            passed=fresh_ok,
            actual=f"{age_min:.1f} min ago",
            threshold=f"<= {max_min:.0f} min",
            reason=(
                f"Fresh telemetry received {age_min:.1f} min ago."
                if fresh_ok
                else f"Stale telemetry ({age_min:.1f} min old > {max_min:.0f} min limit)."
            ),
        )
    )

    return EligibilityResult(
        request_id=req.id,
        battery_id=bat.id,
        battery_code=bat.battery_code,
        eligible=all(c.passed for c in checks),
        checks=checks,
    )
