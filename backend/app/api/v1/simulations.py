"""What-if simulation lab endpoints."""

from typing import List
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.db import get_db, utcnow
from app.core.deps import get_current_user, record_audit, require_roles
from app.core.errors import AppError
from app.intelligence.simulator import run_what_if_simulation
from app.models.entities import Battery, SimulationRun, SwapRequest, User
from app.schemas.dto import SimulationCreate, SimulationRunOut
from app.services.allocation_service import battery_to_snapshot, request_to_snapshot

router = APIRouter(prefix="/simulations", tags=["Simulations"])


@router.get("", response_model=List[SimulationRunOut])
def list_simulations(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    runs = list(db.scalars(select(SimulationRun).order_by(SimulationRun.created_at.desc())).all())
    return [SimulationRunOut.model_validate(r) for r in runs]


@router.post("", response_model=SimulationRunOut, status_code=status.HTTP_201_CREATED)
def create_simulation(
    payload: SimulationCreate,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    params = payload.model_dump(exclude={"name", "description"}, mode="json")
    run = SimulationRun(
        name=payload.name.strip(),
        description=payload.description,
        parameters=params,
        status="created",
        created_by_user_id=actor.id,
    )
    db.add(run)
    db.flush()
    record_audit(db, user=actor, action="SIMULATION_CREATED", entity_type="simulation_run", entity_id=str(run.id), request=request)
    db.commit()
    db.refresh(run)
    return SimulationRunOut.model_validate(run)


@router.post("/{simulation_id}/run", response_model=SimulationRunOut)
def execute_simulation(
    simulation_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(["admin", "operator"])),
):
    run = db.get(SimulationRun, simulation_id)
    if run is None:
        raise AppError(404, "SIMULATION_NOT_FOUND", "Simulation run not found.")

    station_id_raw = run.parameters.get("station_id")
    allow_cross = bool(run.parameters.get("allow_cross_station", True))
    st_uuid = uuid.UUID(station_id_raw) if station_id_raw else None

    req_q = (
        select(SwapRequest)
        .options(joinedload(SwapRequest.driver), joinedload(SwapRequest.vehicle), joinedload(SwapRequest.station))
        .where(SwapRequest.status.in_(["pending", "allocated", "confirmed"]))
    )
    if st_uuid:
        req_q = req_q.where(SwapRequest.station_id == st_uuid)
    requests = list(db.scalars(req_q).unique().all())
    # If all requests were already completed, fall back to most recent 12 requests so simulator remains testable
    if not requests:
        requests = list(
            db.scalars(
                select(SwapRequest)
                .options(joinedload(SwapRequest.driver), joinedload(SwapRequest.vehicle), joinedload(SwapRequest.station))
                .order_by(SwapRequest.requested_at.desc())
                .limit(12)
            ).unique().all()
        )

    bat_q = select(Battery).options(joinedload(Battery.station))
    if st_uuid and not allow_cross:
        bat_q = bat_q.where(Battery.station_id == st_uuid)
    batteries = list(db.scalars(bat_q).unique().all())

    req_snaps = [request_to_snapshot(r) for r in requests]
    bat_snaps = [battery_to_snapshot(b) for b in batteries]

    try:
        run.status = "running"
        db.flush()
        results = run_what_if_simulation(req_snaps, bat_snaps, run.parameters)
        run.results = results
        run.status = "completed"
        run.completed_at = utcnow()
        record_audit(db, user=actor, action="SIMULATION_EXECUTED", entity_type="simulation_run", entity_id=str(run.id), request=request)
        db.commit()
    except Exception as exc:
        db.rollback()
        run.status = "failed"
        run.results = {"error": str(exc)}
        db.commit()
        raise

    db.refresh(run)
    return SimulationRunOut.model_validate(run)


@router.get("/{simulation_id}", response_model=SimulationRunOut)
def get_simulation(
    simulation_id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    run = db.get(SimulationRun, simulation_id)
    if run is None:
        raise AppError(404, "SIMULATION_NOT_FOUND", "Simulation run not found.")
    return SimulationRunOut.model_validate(run)
