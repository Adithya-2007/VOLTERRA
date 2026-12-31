"""Station management endpoints."""

from typing import List
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import get_current_user, record_audit, require_roles
from app.core.errors import AppError
from app.models.entities import Battery, Station, SwapRequest, User
from app.schemas.dto import StationCreate, StationSummaryOut

router = APIRouter(prefix="/stations", tags=["Stations"])


def _build_station_summary(db: Session, st: Station) -> StationSummaryOut:
    stats = db.execute(
        select(
            func.count(Battery.id),
            func.sum(case((Battery.status == "available", 1), else_=0)),
            func.sum(case((Battery.status == "charging", 1), else_=0)),
            func.sum(case((Battery.status.in_(["faulty", "maintenance"]), 1), else_=0)),
            func.avg(Battery.soc_pct),
            func.avg(Battery.soh_pct),
        ).where(Battery.station_id == st.id)
    ).one()
    pending = db.scalar(
        select(func.count(SwapRequest.id)).where(
            SwapRequest.station_id == st.id, SwapRequest.status == "pending"
        )
    ) or 0

    return StationSummaryOut(
        id=st.id,
        code=st.code,
        name=st.name,
        city=st.city,
        address=st.address,
        latitude=st.latitude,
        longitude=st.longitude,
        capacity_slots=st.capacity_slots,
        status=st.status,
        total_batteries=int(stats[0] or 0),
        available_batteries=int(stats[1] or 0),
        charging_batteries=int(stats[2] or 0),
        faulty_batteries=int(stats[3] or 0),
        avg_soc_pct=round(float(stats[4] or 0.0), 1),
        avg_soh_pct=round(float(stats[5] or 0.0), 1),
        pending_requests=int(pending),
        created_at=st.created_at,
    )


@router.get("", response_model=List[StationSummaryOut])
def list_stations(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    stations = list(db.scalars(select(Station).order_by(Station.code.asc())).all())
    return [_build_station_summary(db, s) for s in stations]


@router.post("", response_model=StationSummaryOut, status_code=status.HTTP_201_CREATED)
def create_station(
    payload: StationCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin"])),
):
    exists = db.scalar(select(Station).where(Station.code == payload.code.upper().strip()))
    if exists:
        raise AppError(409, "STATION_CODE_EXISTS", f"Station code '{payload.code}' already exists.")
    st = Station(
        code=payload.code.upper().strip(),
        name=payload.name.strip(),
        city=payload.city.strip(),
        address=payload.address.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        capacity_slots=payload.capacity_slots,
        status=payload.status,
    )
    db.add(st)
    db.flush()
    record_audit(db, user=actor, action="STATION_CREATED", entity_type="station", entity_id=str(st.id), payload={"code": st.code}, request=request)
    db.commit()
    db.refresh(st)
    return _build_station_summary(db, st)


@router.get("/{station_id}", response_model=StationSummaryOut)
def get_station(
    station_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    st = db.get(Station, station_id)
    if st is None:
        raise AppError(404, "STATION_NOT_FOUND", "Station not found.")
    return _build_station_summary(db, st)


@router.get("/{station_id}/inventory")
def get_station_inventory(
    station_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    st = db.get(Station, station_id)
    if st is None:
        raise AppError(404, "STATION_NOT_FOUND", "Station not found.")
    batteries = list(
        db.scalars(
            select(Battery).where(Battery.station_id == station_id).order_by(Battery.slot_number.asc(), Battery.battery_code.asc())
        ).all()
    )
    now = utcnow()
    items = []
    for b in batteries:
        last_t = b.last_telemetry_at
        if last_t.tzinfo is None:
            from datetime import timezone
            last_t = last_t.replace(tzinfo=timezone.utc)
        age = max(0, int((now - last_t).total_seconds()))
        items.append(
            {
                "id": b.id,
                "battery_code": b.battery_code,
                "slot_number": b.slot_number,
                "battery_format": b.battery_format,
                "chemistry": b.chemistry,
                "rated_capacity_kwh": b.rated_capacity_kwh,
                "soc_pct": b.soc_pct,
                "soh_pct": b.soh_pct,
                "usable_capacity_kwh": b.usable_capacity_kwh,
                "temperature_c": b.temperature_c,
                "cycle_count": b.cycle_count,
                "status": b.status,
                "has_fault": b.has_fault,
                "fault_code": b.fault_code,
                "last_telemetry_at": b.last_telemetry_at,
                "telemetry_age_seconds": age,
                "telemetry_fresh": age <= 1800,
            }
        )
    return {"station": _build_station_summary(db, st), "batteries": items}


@router.get("/{station_id}/overview")
def get_station_overview(
    station_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    st = db.get(Station, station_id)
    if st is None:
        raise AppError(404, "STATION_NOT_FOUND", "Station not found.")
    summary = _build_station_summary(db, st)
    by_format = db.execute(
        select(
            Battery.battery_format,
            func.count(Battery.id),
            func.sum(case((Battery.status == "available", 1), else_=0)),
            func.avg(Battery.soh_pct),
        )
        .where(Battery.station_id == station_id)
        .group_by(Battery.battery_format)
    ).all()
    by_status = db.execute(
        select(Battery.status, func.count(Battery.id))
        .where(Battery.station_id == station_id)
        .group_by(Battery.status)
    ).all()
    return {
        "station": summary,
        "format_breakdown": [
            {
                "format": row[0],
                "total": int(row[1]),
                "available": int(row[2] or 0),
                "avg_soh_pct": round(float(row[3] or 0.0), 1),
            }
            for row in by_format
        ],
        "status_breakdown": [{"status": row[0], "count": int(row[1])} for row in by_status],
    }
