"""Analytics endpoints derived strictly from real database records."""

from collections import defaultdict
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.deps import get_current_user, require_roles
from app.models.entities import (
    Allocation,
    AuditLog,
    Battery,
    ModelVersion,
    Station,
    SwapRequest,
    User,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    bat_stats = db.execute(
        select(
            func.count(Battery.id),
            func.sum(case((Battery.status == "available", 1), else_=0)),
            func.sum(case((Battery.status == "charging", 1), else_=0)),
            func.sum(case((Battery.status == "reserved", 1), else_=0)),
            func.sum(case((Battery.status == "in_use", 1), else_=0)),
            func.sum(case((Battery.has_fault.is_(True), 1), else_=0)),
            func.avg(Battery.soc_pct),
            func.avg(Battery.soh_pct),
            func.avg(Battery.temperature_c),
        )
    ).one()

    total_batteries = int(bat_stats[0] or 0)
    active_allocations = int(
        db.scalar(select(func.count(Allocation.id)).where(Allocation.status.in_(["proposed", "confirmed"]))) or 0
    )
    completed_allocations = int(
        db.scalar(select(func.count(Allocation.id)).where(Allocation.status == "completed")) or 0
    )
    unassigned_allocations = int(
        db.scalar(select(func.count(Allocation.id)).where(Allocation.status == "unassigned")) or 0
    )
    pending_requests = int(
        db.scalar(select(func.count(SwapRequest.id)).where(SwapRequest.status == "pending")) or 0
    )
    total_stations = int(db.scalar(select(func.count(Station.id))) or 0)

    denom = active_allocations + completed_allocations + unassigned_allocations
    success_rate = ((active_allocations + completed_allocations) / denom * 100.0) if denom > 0 else 0.0

    # Recent activity from audit log
    recent_logs = list(
        db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(10)).all()
    )

    return {
        "total_batteries": total_batteries,
        "available_batteries": int(bat_stats[1] or 0),
        "charging_batteries": int(bat_stats[2] or 0),
        "reserved_batteries": int(bat_stats[3] or 0),
        "in_use_batteries": int(bat_stats[4] or 0),
        "faulty_batteries": int(bat_stats[5] or 0),
        "avg_soc_pct": round(float(bat_stats[6] or 0.0), 1),
        "avg_soh_pct": round(float(bat_stats[7] or 0.0), 1),
        "avg_temp_c": round(float(bat_stats[8] or 0.0), 1),
        "active_allocations": active_allocations,
        "completed_allocations": completed_allocations,
        "unassigned_requests": unassigned_allocations,
        "pending_requests": pending_requests,
        "total_stations": total_stations,
        "allocation_success_rate_pct": round(success_rate, 1),
        "data_source": "synthetic_demo_db",
        "recent_activity": [
            {
                "id": str(l.id),
                "action": l.action,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "payload": l.payload,
                "created_at": l.created_at,
            }
            for l in recent_logs
        ],
    }


@router.get("/battery-health")
def analytics_battery_health(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    batteries = list(db.scalars(select(Battery)).all())
    buckets = {
        "90-100% (Optimal)": 0,
        "80-89% (Healthy)": 0,
        "70-79% (Aging)": 0,
        "<70% (Below Floor)": 0,
    }
    temp_bands = {
        "<20 °C (Cool)": 0,
        "20-32 °C (Nominal)": 0,
        "32-45 °C (Warm)": 0,
        ">45 °C (Thermal Risk)": 0,
    }
    by_format = defaultdict(lambda: {"count": 0, "soh_sum": 0.0, "soc_sum": 0.0, "cycles_sum": 0})
    for b in batteries:
        if b.soh_pct >= 90:
            buckets["90-100% (Optimal)"] += 1
        elif b.soh_pct >= 80:
            buckets["80-89% (Healthy)"] += 1
        elif b.soh_pct >= 70:
            buckets["70-79% (Aging)"] += 1
        else:
            buckets["<70% (Below Floor)"] += 1

        if b.temperature_c < 20:
            temp_bands["<20 °C (Cool)"] += 1
        elif b.temperature_c <= 32:
            temp_bands["20-32 °C (Nominal)"] += 1
        elif b.temperature_c <= 45:
            temp_bands["32-45 °C (Warm)"] += 1
        else:
            temp_bands[">45 °C (Thermal Risk)"] += 1

        entry = by_format[b.battery_format]
        entry["count"] += 1
        entry["soh_sum"] += b.soh_pct
        entry["soc_sum"] += b.soc_pct
        entry["cycles_sum"] += b.cycle_count

    return {
        "soh_distribution": [{"band": k, "count": v} for k, v in buckets.items()],
        "temperature_distribution": [{"band": k, "count": v} for k, v in temp_bands.items()],
        "format_health": [
            {
                "format": fmt,
                "count": d["count"],
                "avg_soh_pct": round(d["soh_sum"] / d["count"], 1),
                "avg_soc_pct": round(d["soc_sum"] / d["count"], 1),
                "avg_cycles": round(d["cycles_sum"] / d["count"], 0),
            }
            for fmt, d in sorted(by_format.items())
        ],
    }


@router.get("/utilization")
def analytics_utilization(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = db.execute(
        select(
            Station.code,
            Station.name,
            Station.capacity_slots,
            func.count(Battery.id),
            func.sum(case((Battery.status == "available", 1), else_=0)),
            func.sum(case((Battery.status == "charging", 1), else_=0)),
            func.sum(case((Battery.status.in_(["reserved", "in_use"]), 1), else_=0)),
            func.avg(Battery.cycle_count),
            func.avg(Battery.soc_pct),
            func.avg(Battery.soh_pct),
        )
        .outerjoin(Battery, Battery.station_id == Station.id)
        .group_by(Station.id)
        .order_by(Station.code.asc())
    ).all()

    return {
        "stations": [
            {
                "code": r[0],
                "name": r[1],
                "capacity_slots": int(r[2]),
                "total_batteries": int(r[3] or 0),
                "available": int(r[4] or 0),
                "charging": int(r[5] or 0),
                "active": int(r[6] or 0),
                "slot_utilization_pct": round((int(r[3] or 0) / int(r[2])) * 100.0, 1) if r[2] else 0.0,
                "avg_cycles": round(float(r[7] or 0.0), 0),
                "avg_soc_pct": round(float(r[8] or 0.0), 1),
                "avg_soh_pct": round(float(r[9] or 0.0), 1),
            }
            for r in rows
        ]
    }


@router.get("/allocation-performance")
def analytics_allocation_performance(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    allocs = list(db.scalars(select(Allocation).order_by(Allocation.created_at.asc())).all())
    by_day = defaultdict(lambda: {"assigned": 0, "unassigned": 0, "cancelled": 0, "score_sum": 0.0, "score_n": 0, "surplus_sum": 0.0})

    for a in allocs:
        dt = a.created_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        day_key = dt.strftime("%Y-%m-%d")
        bucket = by_day[day_key]
        if a.status == "unassigned":
            bucket["unassigned"] += 1
        elif a.status == "cancelled":
            bucket["cancelled"] += 1
        else:
            bucket["assigned"] += 1
            if a.score is not None:
                bucket["score_sum"] += a.score
                bucket["score_n"] += 1
            if a.energy_surplus_kwh is not None:
                bucket["surplus_sum"] += a.energy_surplus_kwh

    trend = [
        {
            "date": day,
            "assigned": d["assigned"],
            "unassigned": d["unassigned"],
            "cancelled": d["cancelled"],
            "avg_score": round(d["score_sum"] / d["score_n"], 1) if d["score_n"] else 0.0,
            "avg_surplus_kwh": round(d["surplus_sum"] / d["assigned"], 2) if d["assigned"] else 0.0,
        }
        for day, d in sorted(by_day.items())
    ]

    by_strategy = defaultdict(lambda: {"count": 0, "score_sum": 0.0})
    for a in allocs:
        if a.score is not None:
            by_strategy[a.strategy]["count"] += 1
            by_strategy[a.strategy]["score_sum"] += a.score

    return {
        "total_allocations": len(allocs),
        "daily_trend": trend,
        "strategy_breakdown": [
            {
                "strategy": st,
                "count": d["count"],
                "avg_score": round(d["score_sum"] / d["count"], 1) if d["count"] else 0.0,
            }
            for st, d in sorted(by_strategy.items())
        ],
    }


@router.get("/demand")
def analytics_demand(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = db.execute(
        select(
            Station.code,
            Station.name,
            func.count(SwapRequest.id),
            func.sum(case((SwapRequest.status == "pending", 1), else_=0)),
            func.avg(SwapRequest.required_energy_kwh),
            func.avg(SwapRequest.distance_km),
        )
        .outerjoin(SwapRequest, SwapRequest.station_id == Station.id)
        .group_by(Station.id)
        .order_by(Station.code.asc())
    ).all()

    return {
        "by_station": [
            {
                "code": r[0],
                "name": r[1],
                "total_requests": int(r[2] or 0),
                "pending_requests": int(r[3] or 0),
                "avg_required_kwh": round(float(r[4] or 0.0), 2),
                "avg_distance_km": round(float(r[5] or 0.0), 1),
            }
            for r in rows
        ]
    }


@router.get("/models")
def analytics_models(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    models = list(db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc())).all())
    return [
        {
            "id": str(m.id),
            "name": m.name,
            "version": m.version,
            "model_type": m.model_type,
            "status": m.status,
            "metrics": m.metrics,
            "notes": m.notes,
            "created_at": m.created_at,
        }
        for m in models
    ]


@router.get("/audit-logs")
def analytics_audit_logs(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles(["admin"])),
):
    logs = list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(50)).all())
    return [
        {
            "id": str(l.id),
            "user_id": str(l.user_id) if l.user_id else None,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "payload": l.payload,
            "ip_address": l.ip_address,
            "created_at": l.created_at,
        }
        for l in logs
    ]
