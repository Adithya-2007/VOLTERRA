"""Global allocation optimization & lifecycle endpoints."""

from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.db import get_db
from app.core.deps import get_current_user, record_audit, require_roles
from app.core.errors import AppError
from app.models.entities import Allocation, SwapRequest, User
from app.schemas.dto import AllocationExplanationOut, AllocationOut, OptimizeRequest, OptimizeResponse
from app.services.allocation_service import (
    run_global_optimization,
    serialize_allocation,
    transition_allocation_status,
)

router = APIRouter(prefix="/allocations", tags=["Allocations"])


@router.post("/optimize", response_model=OptimizeResponse)
def optimize(
    payload: OptimizeRequest,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    result = run_global_optimization(
        db,
        request_ids=payload.request_ids,
        station_id=payload.station_id,
        strategy=payload.strategy,
        min_soh_pct=payload.min_soh_pct,
        min_temp_c=payload.min_temp_c,
        max_temp_c=payload.max_temp_c,
        max_telemetry_age_seconds=payload.max_telemetry_age_seconds,
        allow_cross_station=payload.allow_cross_station,
        persist=payload.persist,
        actor=actor,
    )
    if payload.persist:
        record_audit(
            db,
            user=actor,
            action="ALLOCATION_OPTIMIZED",
            entity_type="allocation_batch",
            entity_id=str(result["batch_id"]),
            payload={
                "strategy": payload.strategy,
                "assigned": result["cp_sat_metrics"]["assigned_count"],
                "unassigned": result["cp_sat_metrics"]["unassigned_count"],
            },
            request=request,
        )
        db.commit()
    return OptimizeResponse(**result)


@router.get("", response_model=List[AllocationOut])
def list_allocations(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    station_id: Optional[uuid.UUID] = None,
    batch_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = (
        select(Allocation)
        .options(
            joinedload(Allocation.request).joinedload(SwapRequest.driver),
            joinedload(Allocation.request).joinedload(SwapRequest.vehicle),
            joinedload(Allocation.battery),
            joinedload(Allocation.station),
            joinedload(Allocation.explanation),
        )
        .order_by(Allocation.created_at.desc())
        .limit(limit)
    )
    if status_filter:
        q = q.where(Allocation.status == status_filter)
    if station_id:
        q = q.where(Allocation.station_id == station_id)
    if batch_id:
        q = q.where(Allocation.batch_id == batch_id)

    rows = list(db.scalars(q).unique().all())
    if current_user.role == "driver":
        rows = [r for r in rows if r.request and r.request.driver and r.request.driver.user_id == current_user.id]
    if search:
        s = search.lower().strip()
        rows = [
            r for r in rows
            if s in r.allocation_code.lower()
            or (r.battery and s in r.battery.battery_code.lower())
            or (r.request and r.request.driver and s in r.request.driver.full_name.lower())
            or (r.request and s in r.request.request_code.lower())
        ]
    return [AllocationOut(**serialize_allocation(a)) for a in rows]


@router.get("/{allocation_id}", response_model=AllocationOut)
def get_allocation(
    allocation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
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
    return AllocationOut(**serialize_allocation(alloc))


@router.get("/{allocation_id}/explanation", response_model=AllocationExplanationOut)
def get_allocation_explanation(
    allocation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    alloc = db.scalars(
        select(Allocation).options(joinedload(Allocation.explanation)).where(Allocation.id == allocation_id)
    ).unique().one_or_none()
    if alloc is None or alloc.explanation is None:
        raise AppError(404, "EXPLANATION_NOT_FOUND", "Allocation explanation not found.")
    return AllocationExplanationOut.model_validate(alloc.explanation)


@router.post("/{allocation_id}/confirm", response_model=AllocationOut)
def confirm_allocation(
    allocation_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    alloc = transition_allocation_status(db, allocation_id, "confirmed")
    record_audit(db, user=actor, action="ALLOCATION_CONFIRMED", entity_type="allocation", entity_id=str(alloc.id), request=request)
    db.commit()
    return AllocationOut(**serialize_allocation(alloc))


@router.post("/{allocation_id}/complete", response_model=AllocationOut)
def complete_allocation(
    allocation_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    alloc = transition_allocation_status(db, allocation_id, "completed")
    record_audit(db, user=actor, action="ALLOCATION_COMPLETED", entity_type="allocation", entity_id=str(alloc.id), request=request)
    db.commit()
    return AllocationOut(**serialize_allocation(alloc))


@router.post("/{allocation_id}/cancel", response_model=AllocationOut)
def cancel_allocation(
    allocation_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    alloc = transition_allocation_status(db, allocation_id, "cancelled")
    record_audit(db, user=actor, action="ALLOCATION_CANCELLED", entity_type="allocation", entity_id=str(alloc.id), request=request)
    db.commit()
    return AllocationOut(**serialize_allocation(alloc))
