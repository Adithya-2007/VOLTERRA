"""Swap request endpoints with journey energy estimation."""

from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.db import get_db
from app.core.deps import get_current_user, record_audit
from app.core.errors import AppError
from app.intelligence.energy import estimate_journey_energy
from app.models.entities import Driver, Station, SwapRequest, User, Vehicle
from app.schemas.dto import SwapRequestCreate, SwapRequestOut

router = APIRouter(prefix="/requests", tags=["Swap Requests"])


def _serialize_request(r: SwapRequest) -> SwapRequestOut:
    return SwapRequestOut(
        id=r.id,
        request_code=r.request_code,
        driver_id=r.driver_id,
        driver_name=r.driver.full_name if r.driver else None,
        driver_code=r.driver.driver_code if r.driver else None,
        vehicle_id=r.vehicle_id,
        vehicle_model=r.vehicle.model_name if r.vehicle else None,
        vehicle_registration=r.vehicle.registration_no if r.vehicle else None,
        battery_format=r.vehicle.battery_format if r.vehicle else None,
        station_id=r.station_id,
        station_name=r.station.name if r.station else None,
        station_code=r.station.code if r.station else None,
        distance_km=r.distance_km,
        reserve_pct=r.reserve_pct,
        base_energy_kwh=r.base_energy_kwh,
        required_energy_kwh=r.required_energy_kwh,
        estimation_source=r.estimation_source,
        is_estimate=r.is_estimate,
        priority=r.priority,
        status=r.status,
        notes=r.notes,
        requested_at=r.requested_at,
    )


@router.get("", response_model=List[SwapRequestOut])
def list_requests(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    station_id: Optional[uuid.UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(SwapRequest).options(
        joinedload(SwapRequest.driver),
        joinedload(SwapRequest.vehicle),
        joinedload(SwapRequest.station),
    )
    if current_user.role == "driver":
        driver = db.scalar(select(Driver).where(Driver.user_id == current_user.id))
        if driver is None:
            return []
        q = q.where(SwapRequest.driver_id == driver.id)
    if status_filter:
        q = q.where(SwapRequest.status == status_filter)
    if station_id:
        q = q.where(SwapRequest.station_id == station_id)
    q = q.order_by(SwapRequest.priority.desc(), SwapRequest.requested_at.desc())
    rows = list(db.scalars(q).unique().all())
    return [_serialize_request(r) for r in rows]


@router.post("", response_model=SwapRequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: SwapRequestCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    settings = get_settings()
    driver = db.get(Driver, payload.driver_id)
    if driver is None:
        raise AppError(404, "DRIVER_NOT_FOUND", "Driver not found.")
    if actor.role == "driver" and driver.user_id != actor.id:
        raise AppError(403, "FORBIDDEN", "Drivers can only submit requests for themselves.")

    vehicle = db.get(Vehicle, payload.vehicle_id)
    if vehicle is None or vehicle.driver_id != driver.id:
        raise AppError(400, "VEHICLE_MISMATCH", "Vehicle does not exist or does not belong to the specified driver.")

    station = db.get(Station, payload.station_id)
    if station is None:
        raise AppError(404, "STATION_NOT_FOUND", "Station not found.")

    reserve = payload.reserve_pct if payload.reserve_pct is not None else settings.DEFAULT_RESERVE_PCT
    est = estimate_journey_energy(
        distance_km=payload.distance_km,
        consumption_kwh_per_km=vehicle.consumption_kwh_per_km,
        reserve_pct=reserve,
    )

    req = SwapRequest(
        request_code=f"REQ-{uuid.uuid4().hex[:5].upper()}",
        driver_id=driver.id,
        vehicle_id=vehicle.id,
        station_id=station.id,
        distance_km=est.distance_km,
        reserve_pct=est.reserve_pct,
        base_energy_kwh=est.base_energy_kwh,
        required_energy_kwh=est.required_energy_kwh,
        estimation_source=est.estimation_source,
        is_estimate=est.is_estimate,
        priority=payload.priority,
        status="pending",
        notes=payload.notes,
    )
    db.add(req)
    db.flush()
    record_audit(
        db,
        user=actor,
        action="SWAP_REQUEST_CREATED",
        entity_type="swap_request",
        entity_id=str(req.id),
        payload={"distance_km": req.distance_km, "required_energy_kwh": req.required_energy_kwh},
        request=request,
    )
    db.commit()
    req = db.scalars(
        select(SwapRequest)
        .options(
            joinedload(SwapRequest.driver),
            joinedload(SwapRequest.vehicle),
            joinedload(SwapRequest.station),
        )
        .where(SwapRequest.id == req.id)
    ).unique().one()
    return _serialize_request(req)


@router.get("/{request_id}", response_model=SwapRequestOut)
def get_request(
    request_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = db.scalars(
        select(SwapRequest)
        .options(
            joinedload(SwapRequest.driver),
            joinedload(SwapRequest.vehicle),
            joinedload(SwapRequest.station),
        )
        .where(SwapRequest.id == request_id)
    ).unique().one_or_none()
    if req is None:
        raise AppError(404, "REQUEST_NOT_FOUND", "Swap request not found.")
    if current_user.role == "driver" and req.driver.user_id != current_user.id:
        raise AppError(403, "FORBIDDEN", "Not authorized to inspect another driver's request.")
    return _serialize_request(req)
