"""Battery intelligence, CRUD, telemetry, and health history endpoints."""

from datetime import timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.db import get_db, utcnow
from app.core.deps import get_current_user, record_audit, require_roles
from app.core.errors import AppError
from app.intelligence.energy import compute_usable_capacity_kwh
from app.models.entities import Battery, BatteryTelemetry, Station, User
from app.schemas.dto import BatteryCreate, BatteryOut, BatteryUpdate, TelemetryCreate, TelemetryOut

router = APIRouter(prefix="/batteries", tags=["Batteries"])


def _serialize_battery(bat: Battery) -> BatteryOut:
    settings = get_settings()
    now = utcnow()
    last_t = bat.last_telemetry_at
    if last_t.tzinfo is None:
        last_t = last_t.replace(tzinfo=timezone.utc)
    age = max(0, int((now - last_t).total_seconds()))
    return BatteryOut(
        id=bat.id,
        battery_code=bat.battery_code,
        station_id=bat.station_id,
        station_name=bat.station.name if bat.station else None,
        station_code=bat.station.code if bat.station else None,
        battery_format=bat.battery_format,
        chemistry=bat.chemistry,
        rated_capacity_kwh=bat.rated_capacity_kwh,
        soc_pct=bat.soc_pct,
        soh_pct=bat.soh_pct,
        usable_capacity_kwh=bat.usable_capacity_kwh,
        temperature_c=bat.temperature_c,
        cycle_count=bat.cycle_count,
        status=bat.status,
        has_fault=bat.has_fault,
        fault_code=bat.fault_code,
        slot_number=bat.slot_number,
        last_telemetry_at=bat.last_telemetry_at,
        telemetry_age_seconds=age,
        telemetry_fresh=age <= settings.MAX_TELEMETRY_AGE_SECONDS,
        last_allocated_at=bat.last_allocated_at,
    )


@router.get("", response_model=List[BatteryOut])
def list_batteries(
    station_id: Optional[uuid.UUID] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    battery_format: Optional[str] = None,
    search: Optional[str] = None,
    has_fault: Optional[bool] = None,
    sort_by: str = Query(default="battery_code"),
    sort_dir: str = Query(default="asc"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = select(Battery).options(joinedload(Battery.station))
    if station_id:
        q = q.where(Battery.station_id == station_id)
    if status_filter:
        q = q.where(Battery.status == status_filter)
    if battery_format:
        q = q.where(Battery.battery_format == battery_format)
    if has_fault is not None:
        q = q.where(Battery.has_fault == has_fault)
    if search:
        term = f"%{search.strip()}%"
        q = q.where(or_(Battery.battery_code.ilike(term), Battery.chemistry.ilike(term), Battery.battery_format.ilike(term)))

    sort_map = {
        "battery_code": Battery.battery_code,
        "soc_pct": Battery.soc_pct,
        "soh_pct": Battery.soh_pct,
        "usable_capacity_kwh": Battery.usable_capacity_kwh,
        "temperature_c": Battery.temperature_c,
        "cycle_count": Battery.cycle_count,
        "status": Battery.status,
    }
    col = sort_map.get(sort_by, Battery.battery_code)
    q = q.order_by(col.desc() if sort_dir.lower() == "desc" else col.asc())

    rows = list(db.scalars(q).unique().all())
    return [_serialize_battery(b) for b in rows]


@router.post("", response_model=BatteryOut, status_code=status.HTTP_201_CREATED)
def create_battery(
    payload: BatteryCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    station = db.get(Station, payload.station_id)
    if station is None:
        raise AppError(404, "STATION_NOT_FOUND", "Target station does not exist.")
    code = payload.battery_code.upper().strip()
    if db.scalar(select(Battery).where(Battery.battery_code == code)):
        raise AppError(409, "BATTERY_CODE_EXISTS", f"Battery '{code}' already exists.")

    now = utcnow()
    usable = compute_usable_capacity_kwh(payload.rated_capacity_kwh, payload.soc_pct, payload.soh_pct)
    bat = Battery(
        battery_code=code,
        station_id=payload.station_id,
        battery_format=payload.battery_format,
        chemistry=payload.chemistry.strip(),
        rated_capacity_kwh=payload.rated_capacity_kwh,
        soc_pct=payload.soc_pct,
        soh_pct=payload.soh_pct,
        usable_capacity_kwh=usable,
        temperature_c=payload.temperature_c,
        cycle_count=payload.cycle_count,
        status=payload.status,
        has_fault=payload.has_fault,
        fault_code=payload.fault_code,
        slot_number=payload.slot_number,
        last_telemetry_at=now,
    )
    db.add(bat)
    db.flush()
    db.add(
        BatteryTelemetry(
            battery_id=bat.id,
            recorded_at=now,
            soc_pct=bat.soc_pct,
            soh_pct=bat.soh_pct,
            temperature_c=bat.temperature_c,
            cycle_count=bat.cycle_count,
            has_fault=bat.has_fault,
            source="initial_registration",
        )
    )
    record_audit(db, user=actor, action="BATTERY_CREATED", entity_type="battery", entity_id=str(bat.id), payload={"code": bat.battery_code}, request=request)
    db.commit()
    bat = db.scalars(select(Battery).options(joinedload(Battery.station)).where(Battery.id == bat.id)).unique().one()
    return _serialize_battery(bat)


@router.get("/{battery_id}", response_model=BatteryOut)
def get_battery(
    battery_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    bat = db.scalars(
        select(Battery).options(joinedload(Battery.station)).where(Battery.id == battery_id)
    ).unique().one_or_none()
    if bat is None:
        raise AppError(404, "BATTERY_NOT_FOUND", "Battery not found.")
    return _serialize_battery(bat)


@router.patch("/{battery_id}", response_model=BatteryOut)
def update_battery(
    battery_id: uuid.UUID,
    payload: BatteryUpdate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    bat = db.scalars(
        select(Battery).options(joinedload(Battery.station)).where(Battery.id == battery_id)
    ).unique().one_or_none()
    if bat is None:
        raise AppError(404, "BATTERY_NOT_FOUND", "Battery not found.")

    data = payload.model_dump(exclude_unset=True)
    if "station_id" in data and db.get(Station, data["station_id"]) is None:
        raise AppError(404, "STATION_NOT_FOUND", "Target station does not exist.")

    for k, v in data.items():
        setattr(bat, k, v)
    bat.usable_capacity_kwh = compute_usable_capacity_kwh(bat.rated_capacity_kwh, bat.soc_pct, bat.soh_pct)
    record_audit(db, user=actor, action="BATTERY_UPDATED", entity_type="battery", entity_id=str(bat.id), payload={"fields": list(data.keys())}, request=request)
    db.commit()
    bat = db.scalars(select(Battery).options(joinedload(Battery.station)).where(Battery.id == battery_id)).unique().one()
    return _serialize_battery(bat)


@router.post("/{battery_id}/telemetry", response_model=TelemetryOut, status_code=status.HTTP_201_CREATED)
def ingest_telemetry(
    battery_id: uuid.UUID,
    payload: TelemetryCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    bat = db.get(Battery, battery_id)
    if bat is None:
        raise AppError(404, "BATTERY_NOT_FOUND", "Battery not found.")

    now = utcnow()
    cycles = payload.cycle_count if payload.cycle_count is not None else bat.cycle_count
    log = BatteryTelemetry(
        battery_id=bat.id,
        recorded_at=now,
        soc_pct=payload.soc_pct,
        soh_pct=payload.soh_pct,
        temperature_c=payload.temperature_c,
        voltage_v=payload.voltage_v,
        current_a=payload.current_a,
        cycle_count=cycles,
        has_fault=payload.has_fault,
        source=payload.source,
    )
    db.add(log)

    bat.soc_pct = payload.soc_pct
    bat.soh_pct = payload.soh_pct
    bat.temperature_c = payload.temperature_c
    bat.cycle_count = cycles
    bat.has_fault = payload.has_fault
    bat.usable_capacity_kwh = compute_usable_capacity_kwh(bat.rated_capacity_kwh, bat.soc_pct, bat.soh_pct)
    bat.last_telemetry_at = now
    if payload.has_fault and bat.status == "available":
        bat.status = "faulty"

    record_audit(db, user=actor, action="TELEMETRY_RECORDED", entity_type="battery", entity_id=str(bat.id), payload={"soc_pct": payload.soc_pct, "soh_pct": payload.soh_pct}, request=request)
    db.commit()
    db.refresh(log)
    return TelemetryOut.model_validate(log)


@router.get("/{battery_id}/telemetry", response_model=List[TelemetryOut])
def get_telemetry(
    battery_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    if db.get(Battery, battery_id) is None:
        raise AppError(404, "BATTERY_NOT_FOUND", "Battery not found.")
    logs = list(
        db.scalars(
            select(BatteryTelemetry)
            .where(BatteryTelemetry.battery_id == battery_id)
            .order_by(BatteryTelemetry.recorded_at.asc())
            .limit(limit)
        ).all()
    )
    return [TelemetryOut.model_validate(l) for l in logs]


@router.get("/{battery_id}/health-history")
def get_health_history(
    battery_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    bat = db.scalars(
        select(Battery).options(joinedload(Battery.station)).where(Battery.id == battery_id)
    ).unique().one_or_none()
    if bat is None:
        raise AppError(404, "BATTERY_NOT_FOUND", "Battery not found.")

    logs = list(
        db.scalars(
            select(BatteryTelemetry)
            .where(BatteryTelemetry.battery_id == battery_id)
            .order_by(BatteryTelemetry.recorded_at.asc())
        ).all()
    )
    return {
        "battery": _serialize_battery(bat),
        "points": [
            {
                "recorded_at": l.recorded_at,
                "soc_pct": l.soc_pct,
                "soh_pct": l.soh_pct,
                "temperature_c": l.temperature_c,
                "voltage_v": l.voltage_v,
                "current_a": l.current_a,
                "cycle_count": l.cycle_count,
                "has_fault": l.has_fault,
                "source": l.source,
            }
            for l in logs
        ],
    }
