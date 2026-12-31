"""SQLAlchemy 2.0 ORM models for all 12 VOLTERRA tables.

Designed PostgreSQL-first with native UUID/JSON portability so Alembic migrations
and tests run seamlessly on PostgreSQL 16 and local SQLite.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # admin | operator | driver
    station_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("stations.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    driver_profile: Mapped[Optional["Driver"]] = relationship(back_populates="user", uselist=False)
    assigned_station: Mapped[Optional["Station"]] = relationship(foreign_keys=[station_id])

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'operator', 'driver')", name="ck_users_role"),
    )


class Station(Base):
    __tablename__ = "stations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    capacity_slots: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="operational", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    batteries: Mapped[List["Battery"]] = relationship(back_populates="station")

    __table_args__ = (
        CheckConstraint("capacity_slots > 0", name="ck_stations_capacity_pos"),
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_stations_lat"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_stations_lng"),
        CheckConstraint("status IN ('operational', 'degraded', 'offline', 'maintenance')", name="ck_stations_status"),
    )


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    driver_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    home_station_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("stations.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active", index=True)
    avg_daily_km: Mapped[float] = mapped_column(Float, nullable=False, default=65.0)
    total_swaps: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped[Optional["User"]] = relationship(back_populates="driver_profile")
    home_station: Mapped[Optional["Station"]] = relationship(foreign_keys=[home_station_id])
    vehicles: Mapped[List["Vehicle"]] = relationship(back_populates="driver", cascade="all, delete-orphan")
    swap_requests: Mapped[List["SwapRequest"]] = relationship(back_populates="driver")

    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive', 'suspended')", name="ck_drivers_status"),
        CheckConstraint("avg_daily_km >= 0", name="ck_drivers_daily_km"),
        CheckConstraint("total_swaps >= 0", name="ck_drivers_swaps"),
    )


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    driver_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    registration_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(32), nullable=False)  # 2w_cargo | 2w_scooter | 3w_auto | 3w_cargo
    battery_format: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # LFP-48V | LFP-60V | NMC-72V
    consumption_kwh_per_km: Mapped[float] = mapped_column(Float, nullable=False)
    nominal_range_km: Mapped[float] = mapped_column(Float, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    driver: Mapped["Driver"] = relationship(back_populates="vehicles")

    __table_args__ = (
        CheckConstraint("consumption_kwh_per_km > 0 AND consumption_kwh_per_km < 5", name="ck_vehicles_consumption"),
        CheckConstraint("nominal_range_km > 0", name="ck_vehicles_range"),
    )


class Battery(Base):
    __tablename__ = "batteries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    battery_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    station_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("stations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    battery_format: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # LFP-48V | LFP-60V | NMC-72V
    chemistry: Mapped[str] = mapped_column(String(32), nullable=False, default="LFP")
    rated_capacity_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    soc_pct: Mapped[float] = mapped_column(Float, nullable=False)
    soh_pct: Mapped[float] = mapped_column(Float, nullable=False)
    usable_capacity_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="available", index=True)
    has_fault: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fault_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    slot_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_telemetry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    last_allocated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    station: Mapped["Station"] = relationship(back_populates="batteries")
    telemetry_logs: Mapped[List["BatteryTelemetry"]] = relationship(
        back_populates="battery", cascade="all, delete-orphan"
    )
    allocations: Mapped[List["Allocation"]] = relationship(back_populates="battery")

    __table_args__ = (
        CheckConstraint("rated_capacity_kwh > 0 AND rated_capacity_kwh <= 100", name="ck_batteries_rated_cap"),
        CheckConstraint("soc_pct >= 0 AND soc_pct <= 100", name="ck_batteries_soc"),
        CheckConstraint("soh_pct >= 0 AND soh_pct <= 100", name="ck_batteries_soh"),
        CheckConstraint("usable_capacity_kwh >= 0", name="ck_batteries_usable_cap"),
        CheckConstraint("temperature_c >= -30 AND temperature_c <= 100", name="ck_batteries_temp"),
        CheckConstraint("cycle_count >= 0", name="ck_batteries_cycles"),
        CheckConstraint(
            "status IN ('available', 'reserved', 'in_use', 'charging', 'maintenance', 'faulty', 'retired')",
            name="ck_batteries_status",
        ),
        Index("ix_batteries_station_status", "station_id", "status"),
        Index("ix_batteries_format_status", "battery_format", "status"),
    )


class BatteryTelemetry(Base):
    """Append-only historical telemetry snapshots."""

    __tablename__ = "battery_telemetry"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    battery_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("batteries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    soc_pct: Mapped[float] = mapped_column(Float, nullable=False)
    soh_pct: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    voltage_v: Mapped[float] = mapped_column(Float, nullable=False, default=51.2)
    current_a: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cycle_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_fault: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="synthetic_bms")

    battery: Mapped["Battery"] = relationship(back_populates="telemetry_logs")

    __table_args__ = (
        CheckConstraint("soc_pct >= 0 AND soc_pct <= 100", name="ck_telemetry_soc"),
        CheckConstraint("soh_pct >= 0 AND soh_pct <= 100", name="ck_telemetry_soh"),
        CheckConstraint("temperature_c >= -30 AND temperature_c <= 100", name="ck_telemetry_temp"),
        Index("ix_telemetry_battery_recorded", "battery_id", "recorded_at"),
    )


class SwapRequest(Base):
    __tablename__ = "swap_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    driver_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("vehicles.id", ondelete="RESTRICT"), nullable=False
    )
    station_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("stations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    reserve_pct: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    base_energy_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    required_energy_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    estimation_source: Mapped[str] = mapped_column(String(32), nullable=False, default="physics_formula")
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=2)  # 1=low, 2=normal, 3=high, 4=urgent
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    driver: Mapped["Driver"] = relationship(back_populates="swap_requests")
    vehicle: Mapped["Vehicle"] = relationship()
    station: Mapped["Station"] = relationship()
    allocations: Mapped[List["Allocation"]] = relationship(back_populates="request")

    __table_args__ = (
        CheckConstraint("distance_km > 0 AND distance_km <= 500", name="ck_requests_distance"),
        CheckConstraint("reserve_pct >= 0 AND reserve_pct <= 100", name="ck_requests_reserve"),
        CheckConstraint("base_energy_kwh > 0", name="ck_requests_base_energy"),
        CheckConstraint("required_energy_kwh > 0", name="ck_requests_req_energy"),
        CheckConstraint("priority >= 1 AND priority <= 4", name="ck_requests_priority"),
        CheckConstraint(
            "status IN ('pending', 'allocated', 'confirmed', 'completed', 'cancelled', 'unassigned')",
            name="ck_requests_status",
        ),
    )


class Allocation(Base):
    __tablename__ = "allocations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    allocation_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("swap_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    battery_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("batteries.id", ondelete="SET NULL"), nullable=True, index=True
    )
    station_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("stations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="proposed", index=True)
    strategy: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    algorithm: Mapped[str] = mapped_column(String(32), nullable=False, default="cp_sat")
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    required_energy_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    allocated_usable_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    energy_surplus_kwh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unassigned_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped["SwapRequest"] = relationship(back_populates="allocations")
    battery: Mapped[Optional["Battery"]] = relationship(back_populates="allocations")
    station: Mapped["Station"] = relationship()
    explanation: Mapped[Optional["AllocationExplanation"]] = relationship(
        back_populates="allocation", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('proposed', 'confirmed', 'completed', 'cancelled', 'unassigned')",
            name="ck_allocations_status",
        ),
        # DB-level protection against duplicate active allocations on both PostgreSQL and SQLite
        Index(
            "uq_active_allocation_battery",
            "battery_id",
            unique=True,
            postgresql_where=text("battery_id IS NOT NULL AND status IN ('proposed', 'confirmed')"),
            sqlite_where=text("battery_id IS NOT NULL AND status IN ('proposed', 'confirmed')"),
        ),
        Index(
            "uq_active_allocation_request",
            "request_id",
            unique=True,
            postgresql_where=text("status IN ('proposed', 'confirmed')"),
            sqlite_where=text("status IN ('proposed', 'confirmed')"),
        ),
    )


class AllocationExplanation(Base):
    __tablename__ = "allocation_explanations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    allocation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("allocations.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_checks: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    score_breakdown: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    energy_assessment: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    health_impact: Mapped[str] = mapped_column(Text, nullable=False)
    alternatives_considered: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    rejected_candidates: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    allocation: Mapped["Allocation"] = relationship(back_populates="explanation")


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parameters: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created", index=True)
    results: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("status IN ('created', 'running', 'completed', 'failed')", name="ck_sim_status"),
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)  # physics_formula | ridge_regression | cp_sat
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
