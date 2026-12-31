"""Pydantic v2 request and response schemas for VOLTERRA API v1."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

RoleType = Literal["admin", "operator", "driver"]
BatteryStatusType = Literal["available", "reserved", "in_use", "charging", "maintenance", "faulty", "retired"]
BatteryFormatType = Literal["LFP-48V", "LFP-60V", "NMC-72V"]
StrategyType = Literal["balanced", "coverage_first", "health_first", "energy_fit"]


# ---- Auth ----
class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    role: RoleType = "driver"
    phone: Optional[str] = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    station_id: Optional[uuid.UUID] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# ---- Stations ----
class StationCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    city: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=4, max_length=255)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    capacity_slots: int = Field(gt=0, le=200)
    status: Literal["operational", "degraded", "offline", "maintenance"] = "operational"


class StationSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    city: str
    address: str
    latitude: float
    longitude: float
    capacity_slots: int
    status: str
    total_batteries: int = 0
    available_batteries: int = 0
    charging_batteries: int = 0
    faulty_batteries: int = 0
    avg_soc_pct: float = 0.0
    avg_soh_pct: float = 0.0
    pending_requests: int = 0
    created_at: datetime


# ---- Vehicles & Drivers ----
class VehicleCreate(BaseModel):
    registration_no: str = Field(min_length=3, max_length=32)
    model_name: str = Field(min_length=2, max_length=120)
    vehicle_type: Literal["2w_cargo", "2w_scooter", "3w_auto", "3w_cargo"]
    battery_format: BatteryFormatType
    consumption_kwh_per_km: float = Field(gt=0, lt=5)
    nominal_range_km: float = Field(gt=0, le=500)
    is_primary: bool = True


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    driver_id: uuid.UUID
    registration_no: str
    model_name: str
    vehicle_type: str
    battery_format: str
    consumption_kwh_per_km: float
    nominal_range_km: float
    is_primary: bool


class DriverCreate(BaseModel):
    driver_code: Optional[str] = Field(default=None, max_length=32)
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=6, max_length=32)
    home_station_id: Optional[uuid.UUID] = None
    avg_daily_km: float = Field(default=65.0, ge=0, le=400)
    vehicle: Optional[VehicleCreate] = None


class DriverOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    driver_code: str
    full_name: str
    phone: str
    home_station_id: Optional[uuid.UUID] = None
    home_station_name: Optional[str] = None
    status: str
    avg_daily_km: float
    total_swaps: int
    vehicles: List[VehicleOut] = []
    created_at: datetime


# ---- Batteries & Telemetry ----
class BatteryCreate(BaseModel):
    battery_code: str = Field(min_length=2, max_length=32)
    station_id: uuid.UUID
    battery_format: BatteryFormatType
    chemistry: str = Field(default="LFP", min_length=2, max_length=32)
    rated_capacity_kwh: float = Field(gt=0, le=100)
    soc_pct: float = Field(ge=0, le=100)
    soh_pct: float = Field(ge=0, le=100)
    temperature_c: float = Field(ge=-30, le=100)
    cycle_count: int = Field(default=0, ge=0)
    status: BatteryStatusType = "available"
    has_fault: bool = False
    fault_code: Optional[str] = None
    slot_number: Optional[int] = Field(default=None, ge=1)


class BatteryUpdate(BaseModel):
    station_id: Optional[uuid.UUID] = None
    soc_pct: Optional[float] = Field(default=None, ge=0, le=100)
    soh_pct: Optional[float] = Field(default=None, ge=0, le=100)
    temperature_c: Optional[float] = Field(default=None, ge=-30, le=100)
    cycle_count: Optional[int] = Field(default=None, ge=0)
    status: Optional[BatteryStatusType] = None
    has_fault: Optional[bool] = None
    fault_code: Optional[str] = None
    slot_number: Optional[int] = Field(default=None, ge=1)


class TelemetryCreate(BaseModel):
    soc_pct: float = Field(ge=0, le=100)
    soh_pct: float = Field(ge=0, le=100)
    temperature_c: float = Field(ge=-30, le=100)
    voltage_v: float = Field(default=51.2, gt=0, le=1000)
    current_a: float = Field(default=0.0, ge=-500, le=500)
    cycle_count: Optional[int] = Field(default=None, ge=0)
    has_fault: bool = False
    source: str = Field(default="manual_bms", max_length=32)


class TelemetryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    battery_id: uuid.UUID
    recorded_at: datetime
    soc_pct: float
    soh_pct: float
    temperature_c: float
    voltage_v: float
    current_a: float
    cycle_count: int
    has_fault: bool
    source: str


class BatteryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    battery_code: str
    station_id: uuid.UUID
    station_name: Optional[str] = None
    station_code: Optional[str] = None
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
    fault_code: Optional[str] = None
    slot_number: Optional[int] = None
    last_telemetry_at: datetime
    telemetry_age_seconds: int = 0
    telemetry_fresh: bool = True
    last_allocated_at: Optional[datetime] = None


# ---- Swap Requests ----
class SwapRequestCreate(BaseModel):
    driver_id: uuid.UUID
    vehicle_id: uuid.UUID
    station_id: uuid.UUID
    distance_km: float = Field(gt=0, le=500)
    reserve_pct: Optional[float] = Field(default=None, ge=0, le=100)
    priority: int = Field(default=2, ge=1, le=4)
    notes: Optional[str] = Field(default=None, max_length=500)


class SwapRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    request_code: str
    driver_id: uuid.UUID
    driver_name: Optional[str] = None
    driver_code: Optional[str] = None
    vehicle_id: uuid.UUID
    vehicle_model: Optional[str] = None
    vehicle_registration: Optional[str] = None
    battery_format: Optional[str] = None
    station_id: uuid.UUID
    station_name: Optional[str] = None
    station_code: Optional[str] = None
    distance_km: float
    reserve_pct: float
    base_energy_kwh: float
    required_energy_kwh: float
    estimation_source: str
    is_estimate: bool
    priority: int
    status: str
    notes: Optional[str] = None
    requested_at: datetime


# ---- Optimization & Allocations ----
class OptimizeRequest(BaseModel):
    request_ids: Optional[List[uuid.UUID]] = None
    station_id: Optional[uuid.UUID] = None
    strategy: StrategyType = "balanced"
    min_soh_pct: float = Field(default=70.0, ge=0, le=100)
    min_temp_c: float = Field(default=5.0, ge=-20, le=40)
    max_temp_c: float = Field(default=45.0, ge=20, le=80)
    max_telemetry_age_seconds: int = Field(default=1800, ge=60, le=86400)
    allow_cross_station: bool = False
    persist: bool = True


class AllocationExplanationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    summary: str
    eligibility_checks: List[Dict[str, Any]]
    score_breakdown: Dict[str, Any]
    energy_assessment: Dict[str, Any]
    health_impact: str
    alternatives_considered: List[Dict[str, Any]]
    rejected_candidates: List[Dict[str, Any]]


class AllocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    allocation_code: str
    batch_id: Optional[uuid.UUID] = None
    request_id: uuid.UUID
    request_code: Optional[str] = None
    driver_name: Optional[str] = None
    driver_code: Optional[str] = None
    vehicle_model: Optional[str] = None
    battery_format: Optional[str] = None
    distance_km: Optional[float] = None
    battery_id: Optional[uuid.UUID] = None
    battery_code: Optional[str] = None
    battery_soc_pct: Optional[float] = None
    battery_soh_pct: Optional[float] = None
    battery_temp_c: Optional[float] = None
    station_id: uuid.UUID
    station_name: Optional[str] = None
    station_code: Optional[str] = None
    status: str
    strategy: str
    algorithm: str
    score: Optional[float] = None
    required_energy_kwh: float
    allocated_usable_kwh: Optional[float] = None
    energy_surplus_kwh: Optional[float] = None
    unassigned_reason: Optional[str] = None
    created_at: datetime
    confirmed_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    explanation: Optional[AllocationExplanationOut] = None


class AlgorithmMetricsOut(BaseModel):
    algorithm: str
    solver_status: str
    runtime_ms: float
    total_requests: int
    assigned_count: int
    unassigned_count: int
    success_rate_pct: float
    total_score: float
    avg_score: float
    avg_soc_pct: float
    avg_soh_pct: float
    total_excess_kwh: float
    avg_excess_kwh: float


class OptimizeResponse(BaseModel):
    batch_id: Optional[uuid.UUID] = None
    persisted: bool
    strategy: str
    cp_sat_metrics: AlgorithmMetricsOut
    greedy_metrics: AlgorithmMetricsOut
    comparison_delta: Dict[str, float]
    allocations: List[AllocationOut]
    candidate_matrix_preview: List[Dict[str, Any]] = []


# ---- Simulations ----
class SimulationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=500)
    station_id: Optional[uuid.UUID] = None
    demand_multiplier: float = Field(default=1.25, ge=0.2, le=5.0)
    unavailable_battery_pct: float = Field(default=15.0, ge=0.0, le=90.0)
    soh_degradation_pct: float = Field(default=5.0, ge=0.0, le=40.0)
    energy_requirement_multiplier: float = Field(default=1.1, ge=0.5, le=2.5)
    strategy: StrategyType = "balanced"
    min_soh_pct: float = Field(default=70.0, ge=0, le=100)
    allow_cross_station: bool = True
    random_seed: int = Field(default=42, ge=1, le=99999)


class SimulationRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    parameters: Dict[str, Any]
    status: str
    results: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


# ---- Pagination Wrapper ----
class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    page_size: int
