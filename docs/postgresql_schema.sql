BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 54e81836bfec

CREATE TABLE model_versions (
    id UUID NOT NULL, 
    name VARCHAR(120) NOT NULL, 
    version VARCHAR(40) NOT NULL, 
    model_type VARCHAR(64) NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    metrics JSON NOT NULL, 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id)
);

CREATE TABLE stations (
    id UUID NOT NULL, 
    code VARCHAR(32) NOT NULL, 
    name VARCHAR(160) NOT NULL, 
    city VARCHAR(100) NOT NULL, 
    address VARCHAR(255) NOT NULL, 
    latitude FLOAT NOT NULL, 
    longitude FLOAT NOT NULL, 
    capacity_slots INTEGER NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_stations_status CHECK (status IN ('operational', 'degraded', 'offline', 'maintenance')), 
    CONSTRAINT ck_stations_capacity_pos CHECK (capacity_slots > 0), 
    CONSTRAINT ck_stations_lat CHECK (latitude >= -90 AND latitude <= 90), 
    CONSTRAINT ck_stations_lng CHECK (longitude >= -180 AND longitude <= 180)
);

CREATE INDEX ix_stations_city ON stations (city);

CREATE UNIQUE INDEX ix_stations_code ON stations (code);

CREATE INDEX ix_stations_status ON stations (status);

CREATE TABLE batteries (
    id UUID NOT NULL, 
    battery_code VARCHAR(32) NOT NULL, 
    station_id UUID NOT NULL, 
    battery_format VARCHAR(32) NOT NULL, 
    chemistry VARCHAR(32) NOT NULL, 
    rated_capacity_kwh FLOAT NOT NULL, 
    soc_pct FLOAT NOT NULL, 
    soh_pct FLOAT NOT NULL, 
    usable_capacity_kwh FLOAT NOT NULL, 
    temperature_c FLOAT NOT NULL, 
    cycle_count INTEGER NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    has_fault BOOLEAN NOT NULL, 
    fault_code VARCHAR(64), 
    slot_number INTEGER, 
    last_telemetry_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    last_allocated_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_batteries_status CHECK (status IN ('available', 'reserved', 'in_use', 'charging', 'maintenance', 'faulty', 'retired')), 
    CONSTRAINT ck_batteries_cycles CHECK (cycle_count >= 0), 
    CONSTRAINT ck_batteries_rated_cap CHECK (rated_capacity_kwh > 0 AND rated_capacity_kwh <= 100), 
    CONSTRAINT ck_batteries_soc CHECK (soc_pct >= 0 AND soc_pct <= 100), 
    CONSTRAINT ck_batteries_soh CHECK (soh_pct >= 0 AND soh_pct <= 100), 
    CONSTRAINT ck_batteries_temp CHECK (temperature_c >= -30 AND temperature_c <= 100), 
    CONSTRAINT ck_batteries_usable_cap CHECK (usable_capacity_kwh >= 0), 
    FOREIGN KEY(station_id) REFERENCES stations (id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_batteries_battery_code ON batteries (battery_code);

CREATE INDEX ix_batteries_battery_format ON batteries (battery_format);

CREATE INDEX ix_batteries_format_status ON batteries (battery_format, status);

CREATE INDEX ix_batteries_last_telemetry_at ON batteries (last_telemetry_at);

CREATE INDEX ix_batteries_station_id ON batteries (station_id);

CREATE INDEX ix_batteries_station_status ON batteries (station_id, status);

CREATE INDEX ix_batteries_status ON batteries (status);

CREATE TABLE users (
    id UUID NOT NULL, 
    email VARCHAR(255) NOT NULL, 
    full_name VARCHAR(160) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    role VARCHAR(32) NOT NULL, 
    station_id UUID, 
    is_active BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_users_role CHECK (role IN ('admin', 'operator', 'driver')), 
    FOREIGN KEY(station_id) REFERENCES stations (id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_role ON users (role);

CREATE TABLE audit_logs (
    id UUID NOT NULL, 
    user_id UUID, 
    action VARCHAR(80) NOT NULL, 
    entity_type VARCHAR(64) NOT NULL, 
    entity_id VARCHAR(64), 
    payload JSON NOT NULL, 
    ip_address VARCHAR(64), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE INDEX ix_audit_logs_entity_type ON audit_logs (entity_type);

CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);

CREATE TABLE battery_telemetry (
    id UUID NOT NULL, 
    battery_id UUID NOT NULL, 
    recorded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    soc_pct FLOAT NOT NULL, 
    soh_pct FLOAT NOT NULL, 
    temperature_c FLOAT NOT NULL, 
    voltage_v FLOAT NOT NULL, 
    current_a FLOAT NOT NULL, 
    cycle_count INTEGER NOT NULL, 
    has_fault BOOLEAN NOT NULL, 
    source VARCHAR(32) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_telemetry_soc CHECK (soc_pct >= 0 AND soc_pct <= 100), 
    CONSTRAINT ck_telemetry_soh CHECK (soh_pct >= 0 AND soh_pct <= 100), 
    CONSTRAINT ck_telemetry_temp CHECK (temperature_c >= -30 AND temperature_c <= 100), 
    FOREIGN KEY(battery_id) REFERENCES batteries (id) ON DELETE CASCADE
);

CREATE INDEX ix_battery_telemetry_battery_id ON battery_telemetry (battery_id);

CREATE INDEX ix_battery_telemetry_recorded_at ON battery_telemetry (recorded_at);

CREATE INDEX ix_telemetry_battery_recorded ON battery_telemetry (battery_id, recorded_at);

CREATE TABLE drivers (
    id UUID NOT NULL, 
    user_id UUID, 
    driver_code VARCHAR(32) NOT NULL, 
    full_name VARCHAR(160) NOT NULL, 
    phone VARCHAR(32) NOT NULL, 
    home_station_id UUID, 
    status VARCHAR(32) NOT NULL, 
    avg_daily_km FLOAT NOT NULL, 
    total_swaps INTEGER NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_drivers_status CHECK (status IN ('active', 'inactive', 'suspended')), 
    CONSTRAINT ck_drivers_daily_km CHECK (avg_daily_km >= 0), 
    CONSTRAINT ck_drivers_swaps CHECK (total_swaps >= 0), 
    FOREIGN KEY(home_station_id) REFERENCES stations (id) ON DELETE SET NULL, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL, 
    UNIQUE (user_id)
);

CREATE UNIQUE INDEX ix_drivers_driver_code ON drivers (driver_code);

CREATE INDEX ix_drivers_status ON drivers (status);

CREATE TABLE simulation_runs (
    id UUID NOT NULL, 
    name VARCHAR(160) NOT NULL, 
    description TEXT, 
    parameters JSON NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    results JSON, 
    created_by_user_id UUID, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    completed_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_sim_status CHECK (status IN ('created', 'running', 'completed', 'failed')), 
    FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_simulation_runs_created_at ON simulation_runs (created_at);

CREATE INDEX ix_simulation_runs_status ON simulation_runs (status);

CREATE TABLE vehicles (
    id UUID NOT NULL, 
    driver_id UUID NOT NULL, 
    registration_no VARCHAR(32) NOT NULL, 
    model_name VARCHAR(120) NOT NULL, 
    vehicle_type VARCHAR(32) NOT NULL, 
    battery_format VARCHAR(32) NOT NULL, 
    consumption_kwh_per_km FLOAT NOT NULL, 
    nominal_range_km FLOAT NOT NULL, 
    is_primary BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_vehicles_consumption CHECK (consumption_kwh_per_km > 0 AND consumption_kwh_per_km < 5), 
    CONSTRAINT ck_vehicles_range CHECK (nominal_range_km > 0), 
    FOREIGN KEY(driver_id) REFERENCES drivers (id) ON DELETE CASCADE
);

CREATE INDEX ix_vehicles_battery_format ON vehicles (battery_format);

CREATE INDEX ix_vehicles_driver_id ON vehicles (driver_id);

CREATE UNIQUE INDEX ix_vehicles_registration_no ON vehicles (registration_no);

CREATE TABLE swap_requests (
    id UUID NOT NULL, 
    request_code VARCHAR(32) NOT NULL, 
    driver_id UUID NOT NULL, 
    vehicle_id UUID NOT NULL, 
    station_id UUID NOT NULL, 
    distance_km FLOAT NOT NULL, 
    reserve_pct FLOAT NOT NULL, 
    base_energy_kwh FLOAT NOT NULL, 
    required_energy_kwh FLOAT NOT NULL, 
    estimation_source VARCHAR(32) NOT NULL, 
    is_estimate BOOLEAN NOT NULL, 
    priority INTEGER NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    notes TEXT, 
    requested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_requests_status CHECK (status IN ('pending', 'allocated', 'confirmed', 'completed', 'cancelled', 'unassigned')), 
    CONSTRAINT ck_requests_base_energy CHECK (base_energy_kwh > 0), 
    CONSTRAINT ck_requests_distance CHECK (distance_km > 0 AND distance_km <= 500), 
    CONSTRAINT ck_requests_priority CHECK (priority >= 1 AND priority <= 4), 
    CONSTRAINT ck_requests_req_energy CHECK (required_energy_kwh > 0), 
    CONSTRAINT ck_requests_reserve CHECK (reserve_pct >= 0 AND reserve_pct <= 100), 
    FOREIGN KEY(driver_id) REFERENCES drivers (id) ON DELETE CASCADE, 
    FOREIGN KEY(station_id) REFERENCES stations (id) ON DELETE RESTRICT, 
    FOREIGN KEY(vehicle_id) REFERENCES vehicles (id) ON DELETE RESTRICT
);

CREATE INDEX ix_swap_requests_driver_id ON swap_requests (driver_id);

CREATE UNIQUE INDEX ix_swap_requests_request_code ON swap_requests (request_code);

CREATE INDEX ix_swap_requests_requested_at ON swap_requests (requested_at);

CREATE INDEX ix_swap_requests_station_id ON swap_requests (station_id);

CREATE INDEX ix_swap_requests_status ON swap_requests (status);

CREATE TABLE allocations (
    id UUID NOT NULL, 
    allocation_code VARCHAR(32) NOT NULL, 
    batch_id UUID, 
    request_id UUID NOT NULL, 
    battery_id UUID, 
    station_id UUID NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    strategy VARCHAR(32) NOT NULL, 
    algorithm VARCHAR(32) NOT NULL, 
    score FLOAT, 
    required_energy_kwh FLOAT NOT NULL, 
    allocated_usable_kwh FLOAT, 
    energy_surplus_kwh FLOAT, 
    unassigned_reason TEXT, 
    created_by_user_id UUID, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    confirmed_at TIMESTAMP WITH TIME ZONE, 
    completed_at TIMESTAMP WITH TIME ZONE, 
    cancelled_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_allocations_status CHECK (status IN ('proposed', 'confirmed', 'completed', 'cancelled', 'unassigned')), 
    FOREIGN KEY(battery_id) REFERENCES batteries (id) ON DELETE SET NULL, 
    FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(request_id) REFERENCES swap_requests (id) ON DELETE CASCADE, 
    FOREIGN KEY(station_id) REFERENCES stations (id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX ix_allocations_allocation_code ON allocations (allocation_code);

CREATE INDEX ix_allocations_batch_id ON allocations (batch_id);

CREATE INDEX ix_allocations_battery_id ON allocations (battery_id);

CREATE INDEX ix_allocations_created_at ON allocations (created_at);

CREATE INDEX ix_allocations_request_id ON allocations (request_id);

CREATE INDEX ix_allocations_station_id ON allocations (station_id);

CREATE INDEX ix_allocations_status ON allocations (status);

CREATE UNIQUE INDEX uq_active_allocation_battery ON allocations (battery_id) WHERE battery_id IS NOT NULL AND status IN ('proposed', 'confirmed');

CREATE UNIQUE INDEX uq_active_allocation_request ON allocations (request_id) WHERE status IN ('proposed', 'confirmed');

CREATE TABLE allocation_explanations (
    id UUID NOT NULL, 
    allocation_id UUID NOT NULL, 
    summary TEXT NOT NULL, 
    eligibility_checks JSON NOT NULL, 
    score_breakdown JSON NOT NULL, 
    energy_assessment JSON NOT NULL, 
    health_impact TEXT NOT NULL, 
    alternatives_considered JSON NOT NULL, 
    rejected_candidates JSON NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(allocation_id) REFERENCES allocations (id) ON DELETE CASCADE, 
    UNIQUE (allocation_id)
);

INSERT INTO alembic_version (version_num) VALUES ('54e81836bfec') RETURNING alembic_version.version_num;

COMMIT;

