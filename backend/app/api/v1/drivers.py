"""Driver and vehicle management endpoints."""

from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.db import get_db
from app.core.deps import get_current_user, record_audit, require_roles
from app.core.errors import AppError
from app.models.entities import Allocation, Driver, Station, SwapRequest, User, Vehicle
from app.schemas.dto import DriverCreate, DriverOut, VehicleOut
from app.services.allocation_service import serialize_allocation

router = APIRouter(prefix="/drivers", tags=["Drivers"])


def _serialize_driver(d: Driver) -> DriverOut:
    return DriverOut(
        id=d.id,
        user_id=d.user_id,
        driver_code=d.driver_code,
        full_name=d.full_name,
        phone=d.phone,
        home_station_id=d.home_station_id,
        home_station_name=d.home_station.name if d.home_station else None,
        status=d.status,
        avg_daily_km=d.avg_daily_km,
        total_swaps=d.total_swaps,
        vehicles=[VehicleOut.model_validate(v) for v in d.vehicles],
        created_at=d.created_at,
    )


@router.get("", response_model=List[DriverOut])
def list_drivers(
    search: Optional[str] = None,
    station_id: Optional[uuid.UUID] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = select(Driver).options(joinedload(Driver.vehicles), joinedload(Driver.home_station))
    if current_user.role == "driver":
        q = q.where(Driver.user_id == current_user.id)
    if station_id:
        q = q.where(Driver.home_station_id == station_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.where(or_(Driver.full_name.ilike(term), Driver.driver_code.ilike(term), Driver.phone.ilike(term)))
    q = q.order_by(Driver.driver_code.asc())
    rows = list(db.scalars(q).unique().all())
    return [_serialize_driver(d) for d in rows]


@router.post("", response_model=DriverOut, status_code=status.HTTP_201_CREATED)
def create_driver(
    payload: DriverCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    if payload.home_station_id and db.get(Station, payload.home_station_id) is None:
        raise AppError(404, "STATION_NOT_FOUND", "Home station not found.")

    code = (payload.driver_code or f"DRV-{uuid.uuid4().hex[:5].upper()}").upper().strip()
    if db.scalar(select(Driver).where(Driver.driver_code == code)):
        raise AppError(409, "DRIVER_CODE_EXISTS", f"Driver code '{code}' already exists.")

    d = Driver(
        driver_code=code,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        home_station_id=payload.home_station_id,
        avg_daily_km=payload.avg_daily_km,
        status="active",
    )
    db.add(d)
    db.flush()

    if payload.vehicle is not None:
        reg = payload.vehicle.registration_no.upper().strip()
        if db.scalar(select(Vehicle).where(Vehicle.registration_no == reg)):
            raise AppError(409, "VEHICLE_EXISTS", f"Vehicle '{reg}' already registered.")
        v = Vehicle(
            driver_id=d.id,
            registration_no=reg,
            model_name=payload.vehicle.model_name.strip(),
            vehicle_type=payload.vehicle.vehicle_type,
            battery_format=payload.vehicle.battery_format,
            consumption_kwh_per_km=payload.vehicle.consumption_kwh_per_km,
            nominal_range_km=payload.vehicle.nominal_range_km,
            is_primary=payload.vehicle.is_primary,
        )
        db.add(v)

    record_audit(db, user=actor, action="DRIVER_CREATED", entity_type="driver", entity_id=str(d.id), payload={"code": d.driver_code}, request=request)
    db.commit()
    d = db.scalars(
        select(Driver).options(joinedload(Driver.vehicles), joinedload(Driver.home_station)).where(Driver.id == d.id)
    ).unique().one()
    return _serialize_driver(d)


@router.get("/{driver_id}", response_model=DriverOut)
def get_driver(
    driver_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    d = db.scalars(
        select(Driver).options(joinedload(Driver.vehicles), joinedload(Driver.home_station)).where(Driver.id == driver_id)
    ).unique().one_or_none()
    if d is None:
        raise AppError(404, "DRIVER_NOT_FOUND", "Driver not found.")
    if current_user.role == "driver" and d.user_id != current_user.id:
        raise AppError(403, "FORBIDDEN", "Drivers can only view their own profile.")
    return _serialize_driver(d)


@router.get("/{driver_id}/history")
def get_driver_history(
    driver_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    d = db.get(Driver, driver_id)
    if d is None:
        raise AppError(404, "DRIVER_NOT_FOUND", "Driver not found.")
    if current_user.role == "driver" and d.user_id != current_user.id:
        raise AppError(403, "FORBIDDEN", "Drivers can only view their own history.")

    requests = list(
        db.scalars(
            select(SwapRequest)
            .where(SwapRequest.driver_id == driver_id)
            .order_by(SwapRequest.requested_at.desc())
        ).all()
    )
    req_ids = [r.id for r in requests]
    allocations = []
    if req_ids:
        allocs = list(
            db.scalars(
                select(Allocation)
                .options(
                    joinedload(Allocation.request).joinedload(SwapRequest.driver),
                    joinedload(Allocation.request).joinedload(SwapRequest.vehicle),
                    joinedload(Allocation.battery),
                    joinedload(Allocation.station),
                    joinedload(Allocation.explanation),
                )
                .where(Allocation.request_id.in_(req_ids))
                .order_by(Allocation.created_at.desc())
            ).unique().all()
        )
        allocations = [serialize_allocation(a) for a in allocs]

    return {
        "driver_id": driver_id,
        "driver_code": d.driver_code,
        "driver_name": d.full_name,
        "total_requests": len(requests),
        "allocations": allocations,
    }
