"""Transaction-safe allocation orchestration bridging ORM and Intelligence Engine."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import AppError
from app.intelligence.eligibility import BatterySnapshot, EligibilityConfig, RequestSnapshot
from app.intelligence.explainer import build_explanation
from app.intelligence.optimizer import optimize_allocations
from app.models.entities import (
    Allocation,
    AllocationExplanation,
    Battery,
    Driver,
    Station,
    SwapRequest,
    User,
)


def _gen_code(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6].upper()}"


def battery_to_snapshot(bat: Battery) -> BatterySnapshot:
    return BatterySnapshot(
        id=str(bat.id),
        battery_code=bat.battery_code,
        station_id=str(bat.station_id),
        station_code=bat.station.code if bat.station else "UNK",
        battery_format=bat.battery_format,
        chemistry=bat.chemistry,
        rated_capacity_kwh=float(bat.rated_capacity_kwh),
        soc_pct=float(bat.soc_pct),
        soh_pct=float(bat.soh_pct),
        usable_capacity_kwh=float(bat.usable_capacity_kwh),
        temperature_c=float(bat.temperature_c),
        cycle_count=int(bat.cycle_count),
        status=bat.status,
        has_fault=bool(bat.has_fault),
        fault_code=bat.fault_code,
        last_telemetry_at=bat.last_telemetry_at,
    )


def request_to_snapshot(req: SwapRequest) -> RequestSnapshot:
    return RequestSnapshot(
        id=str(req.id),
        request_code=req.request_code,
        driver_id=str(req.driver_id),
        driver_name=req.driver.full_name if req.driver else "Unknown",
        driver_code=req.driver.driver_code if req.driver else "DRV",
        vehicle_model=req.vehicle.model_name if req.vehicle else "Unknown",
        battery_format=req.vehicle.battery_format if req.vehicle else "LFP-48V",
        station_id=str(req.station_id),
        station_code=req.station.code if req.station else "UNK",
        distance_km=float(req.distance_km),
        required_energy_kwh=float(req.required_energy_kwh),
        priority=int(req.priority),
    )


def serialize_allocation(alloc: Allocation) -> Dict[str, Any]:
    expl = None
    if alloc.explanation is not None:
        expl = {
            "summary": alloc.explanation.summary,
            "eligibility_checks": alloc.explanation.eligibility_checks,
            "score_breakdown": alloc.explanation.score_breakdown,
            "energy_assessment": alloc.explanation.energy_assessment,
            "health_impact": alloc.explanation.health_impact,
            "alternatives_considered": alloc.explanation.alternatives_considered,
            "rejected_candidates": alloc.explanation.rejected_candidates,
        }
    req = alloc.request
    bat = alloc.battery
    return {
        "id": alloc.id,
        "allocation_code": alloc.allocation_code,
        "batch_id": alloc.batch_id,
        "request_id": alloc.request_id,
        "request_code": req.request_code if req else None,
        "driver_name": req.driver.full_name if req and req.driver else None,
        "driver_code": req.driver.driver_code if req and req.driver else None,
        "vehicle_model": req.vehicle.model_name if req and req.vehicle else None,
        "battery_format": req.vehicle.battery_format if req and req.vehicle else None,
        "distance_km": float(req.distance_km) if req else None,
        "battery_id": alloc.battery_id,
        "battery_code": bat.battery_code if bat else None,
        "battery_soc_pct": float(bat.soc_pct) if bat else None,
        "battery_soh_pct": float(bat.soh_pct) if bat else None,
        "battery_temp_c": float(bat.temperature_c) if bat else None,
        "station_id": alloc.station_id,
        "station_name": alloc.station.name if alloc.station else None,
        "station_code": alloc.station.code if alloc.station else None,
        "status": alloc.status,
        "strategy": alloc.strategy,
        "algorithm": alloc.algorithm,
        "score": float(alloc.score) if alloc.score is not None else None,
        "required_energy_kwh": float(alloc.required_energy_kwh),
        "allocated_usable_kwh": float(alloc.allocated_usable_kwh) if alloc.allocated_usable_kwh is not None else None,
        "energy_surplus_kwh": float(alloc.energy_surplus_kwh) if alloc.energy_surplus_kwh is not None else None,
        "unassigned_reason": alloc.unassigned_reason,
        "created_at": alloc.created_at,
        "confirmed_at": alloc.confirmed_at,
        "completed_at": alloc.completed_at,
        "cancelled_at": alloc.cancelled_at,
        "explanation": expl,
    }


def run_global_optimization(
    db: Session,
    *,
    request_ids: Optional[List[uuid.UUID]],
    station_id: Optional[uuid.UUID],
    strategy: str,
    min_soh_pct: float,
    min_temp_c: float,
    max_temp_c: float,
    max_telemetry_age_seconds: int,
    allow_cross_station: bool,
    persist: bool,
    actor: User,
) -> Dict[str, Any]:
    settings = get_settings()

    req_q = (
        select(SwapRequest)
        .options(
            joinedload(SwapRequest.driver),
            joinedload(SwapRequest.vehicle),
            joinedload(SwapRequest.station),
        )
        .where(SwapRequest.status == "pending")
        .order_by(SwapRequest.priority.desc(), SwapRequest.requested_at.asc())
    )
    if request_ids:
        req_q = req_q.where(SwapRequest.id.in_(request_ids))
    if station_id:
        req_q = req_q.where(SwapRequest.station_id == station_id)

    requests = list(db.scalars(req_q).unique().all())

    bat_q = select(Battery).options(joinedload(Battery.station)).order_by(Battery.battery_code.asc())
    if station_id and not allow_cross_station:
        bat_q = bat_q.where(Battery.station_id == station_id)
    if persist and db.bind is not None and db.bind.dialect.name == "postgresql":
        # Serialize concurrent dispatch transactions cleanly on PostgreSQL
        bat_q = bat_q.with_for_update(of=Battery)
    batteries = list(db.scalars(bat_q).unique().all())

    req_snaps = [request_to_snapshot(r) for r in requests]
    bat_snaps = [battery_to_snapshot(b) for b in batteries]
    bat_snap_map = {b.id: b for b in bat_snaps}
    bat_orm_map = {str(b.id): b for b in batteries}
    req_orm_map = {str(r.id): r for r in requests}

    config = EligibilityConfig(
        min_soh_pct=min_soh_pct,
        min_temp_c=min_temp_c,
        max_temp_c=max_temp_c,
        max_telemetry_age_seconds=max_telemetry_age_seconds,
        allow_cross_station=allow_cross_station,
    )

    opt = optimize_allocations(
        req_snaps,
        bat_snaps,
        config,
        strategy=strategy,
        time_limit_seconds=settings.OPTIMIZER_TIME_LIMIT_SECONDS,
        now=utcnow(),
    )

    cp_result = opt["cp_sat"]
    greedy_result = opt["greedy"]
    batch_id = uuid.uuid4() if persist else None
    serialized_allocations: List[Dict[str, Any]] = []

    if persist and requests:
        try:
            for dec in cp_result.decisions:
                req_orm = req_orm_map[dec.request.id]
                expl_dict = build_explanation(dec, bat_snap_map)

                if dec.battery is not None and dec.score is not None:
                    bat_orm = bat_orm_map[dec.battery.id]
                    # Re-check inside transaction to avoid race condition
                    if bat_orm.status != "available":
                        raise AppError(
                            409,
                            "BATTERY_ALREADY_RESERVED",
                            f"Battery {bat_orm.battery_code} is no longer available.",
                        )
                    surplus = round(dec.battery.usable_capacity_kwh - dec.request.required_energy_kwh, 4)
                    alloc = Allocation(
                        allocation_code=_gen_code("ALC"),
                        batch_id=batch_id,
                        request_id=req_orm.id,
                        battery_id=bat_orm.id,
                        station_id=bat_orm.station_id,
                        status="proposed",
                        strategy=strategy,
                        algorithm="cp_sat",
                        score=float(dec.score.total_score),
                        required_energy_kwh=float(dec.request.required_energy_kwh),
                        allocated_usable_kwh=float(dec.battery.usable_capacity_kwh),
                        energy_surplus_kwh=surplus,
                        created_by_user_id=actor.id,
                    )
                    bat_orm.status = "reserved"
                    req_orm.status = "allocated"
                else:
                    alloc = Allocation(
                        allocation_code=_gen_code("ALC"),
                        batch_id=batch_id,
                        request_id=req_orm.id,
                        battery_id=None,
                        station_id=req_orm.station_id,
                        status="unassigned",
                        strategy=strategy,
                        algorithm="cp_sat",
                        score=None,
                        required_energy_kwh=float(dec.request.required_energy_kwh),
                        unassigned_reason=dec.unassigned_reason,
                        created_by_user_id=actor.id,
                    )
                    req_orm.status = "unassigned"

                db.add(alloc)
                db.flush()

                db.add(
                    AllocationExplanation(
                        allocation_id=alloc.id,
                        summary=expl_dict["summary"],
                        eligibility_checks=expl_dict["eligibility_checks"],
                        score_breakdown=expl_dict["score_breakdown"],
                        energy_assessment=expl_dict["energy_assessment"],
                        health_impact=expl_dict["health_impact"],
                        alternatives_considered=expl_dict["alternatives_considered"],
                        rejected_candidates=expl_dict["rejected_candidates"],
                    )
                )
                db.flush()
                db.refresh(alloc)
                serialized_allocations.append(serialize_allocation(alloc))

            db.commit()
        except IntegrityError:
            db.rollback()
            raise AppError(
                409,
                "CONCURRENT_ALLOCATION_CONFLICT",
                "Another transaction reserved one of the selected batteries or requests. Refresh and retry.",
            )
        except Exception:
            db.rollback()
            raise
    else:
        # Preview (dry-run) mode — return serialized unsaved results with real explanations
        now = utcnow()
        for dec in cp_result.decisions:
            req_orm = req_orm_map[dec.request.id]
            expl_dict = build_explanation(dec, bat_snap_map)
            bat_orm = bat_orm_map.get(dec.battery.id) if dec.battery else None
            serialized_allocations.append(
                {
                    "id": uuid.uuid4(),
                    "allocation_code": "PREVIEW",
                    "batch_id": None,
                    "request_id": req_orm.id,
                    "request_code": req_orm.request_code,
                    "driver_name": dec.request.driver_name,
                    "driver_code": dec.request.driver_code,
                    "vehicle_model": dec.request.vehicle_model,
                    "battery_format": dec.request.battery_format,
                    "distance_km": dec.request.distance_km,
                    "battery_id": bat_orm.id if bat_orm else None,
                    "battery_code": bat_orm.battery_code if bat_orm else None,
                    "battery_soc_pct": float(bat_orm.soc_pct) if bat_orm else None,
                    "battery_soh_pct": float(bat_orm.soh_pct) if bat_orm else None,
                    "battery_temp_c": float(bat_orm.temperature_c) if bat_orm else None,
                    "station_id": bat_orm.station_id if bat_orm else req_orm.station_id,
                    "station_name": bat_orm.station.name if bat_orm and bat_orm.station else (req_orm.station.name if req_orm.station else None),
                    "station_code": bat_orm.station.code if bat_orm and bat_orm.station else dec.request.station_code,
                    "status": "proposed" if bat_orm else "unassigned",
                    "strategy": strategy,
                    "algorithm": "cp_sat",
                    "score": float(dec.score.total_score) if dec.score else None,
                    "required_energy_kwh": dec.request.required_energy_kwh,
                    "allocated_usable_kwh": float(bat_orm.usable_capacity_kwh) if bat_orm else None,
                    "energy_surplus_kwh": round(bat_orm.usable_capacity_kwh - dec.request.required_energy_kwh, 3) if bat_orm else None,
                    "unassigned_reason": dec.unassigned_reason,
                    "created_at": now,
                    "confirmed_at": None,
                    "completed_at": None,
                    "cancelled_at": None,
                    "explanation": expl_dict,
                }
            )

    # Build compact candidate preview for Smart Allocation matrix
    preview_rows: List[Dict[str, Any]] = []
    for req in req_snaps:
        elig_map = opt["eligibility_matrix"][req.id]
        eligible_count = sum(1 for e in elig_map.values() if e.eligible)
        top_cands = [
            {
                "battery_code": bat_snap_map[b_id].battery_code,
                "score": opt["scores"][(req.id, b_id)].total_score,
                "soc_pct": bat_snap_map[b_id].soc_pct,
                "soh_pct": bat_snap_map[b_id].soh_pct,
                "usable_kwh": bat_snap_map[b_id].usable_capacity_kwh,
            }
            for b_id in elig_map
            if (req.id, b_id) in opt["scores"]
        ]
        top_cands.sort(key=lambda c: c["score"], reverse=True)
        preview_rows.append(
            {
                "request_id": req.id,
                "request_code": req.request_code,
                "driver_name": req.driver_name,
                "battery_format": req.battery_format,
                "required_energy_kwh": req.required_energy_kwh,
                "eligible_count": eligible_count,
                "total_evaluated": len(elig_map),
                "top_candidates": top_cands[:3],
            }
        )

    return {
        "batch_id": batch_id,
        "persisted": persist,
        "strategy": strategy,
        "cp_sat_metrics": cp_result.metrics,
        "greedy_metrics": greedy_result.metrics,
        "comparison_delta": opt["comparison_delta"],
        "allocations": serialized_allocations,
        "candidate_matrix_preview": preview_rows,
    }


def transition_allocation_status(
    db: Session,
    allocation_id: uuid.UUID,
    target_status: str,
) -> Allocation:
    alloc = db.scalars(
        select(Allocation)
        .options(
            joinedload(Allocation.request).joinedload(SwapRequest.driver),
            joinedload(Allocation.request).joinedload(SwapRequest.vehicle),
            joinedload(Allocation.battery),
            joinedload(Allocation.station),
            joinedload(Allocation.explanation),
        )
        .where(Allocation.id == allocation_id)
    ).unique().one_or_none()

    if alloc is None:
        raise AppError(404, "ALLOCATION_NOT_FOUND", "Allocation not found.")

    allowed_transitions = {
        "proposed": {"confirmed", "cancelled"},
        "confirmed": {"completed", "cancelled"},
        "completed": set(),
        "cancelled": set(),
        "unassigned": set(),
    }
    if target_status not in allowed_transitions.get(alloc.status, set()):
        raise AppError(
            409,
            "INVALID_TRANSITION",
            f"Cannot transition allocation from '{alloc.status}' to '{target_status}'.",
        )

    now = utcnow()
    alloc.status = target_status
    if target_status == "confirmed":
        alloc.confirmed_at = now
        if alloc.battery:
            alloc.battery.status = "reserved"
            alloc.battery.last_allocated_at = now
        alloc.request.status = "confirmed"
    elif target_status == "completed":
        alloc.completed_at = now
        if alloc.battery:
            alloc.battery.status = "in_use"
            alloc.battery.cycle_count += 1
            alloc.battery.last_allocated_at = now
        alloc.request.status = "completed"
        if alloc.request.driver:
            alloc.request.driver.total_swaps += 1
    elif target_status == "cancelled":
        alloc.cancelled_at = now
        if alloc.battery and alloc.battery.status == "reserved":
            alloc.battery.status = "available"
        alloc.request.status = "pending"

    db.commit()
    db.refresh(alloc)
    return alloc
