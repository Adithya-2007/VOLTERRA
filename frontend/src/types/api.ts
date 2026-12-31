export type UserRole = "admin" | "operator" | "driver";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  station_id?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface StationSummary {
  id: string;
  code: string;
  name: string;
  city: string;
  address: string;
  latitude: number;
  longitude: number;
  capacity_slots: number;
  status: string;
  total_batteries: number;
  available_batteries: number;
  charging_batteries: number;
  faulty_batteries: number;
  avg_soc_pct: number;
  avg_soh_pct: number;
  pending_requests: number;
  created_at: string;
}

export interface Vehicle {
  id: string;
  driver_id: string;
  registration_no: string;
  model_name: string;
  vehicle_type: string;
  battery_format: string;
  consumption_kwh_per_km: number;
  nominal_range_km: number;
  is_primary: boolean;
}

export interface Driver {
  id: string;
  user_id?: string | null;
  driver_code: string;
  full_name: string;
  phone: string;
  home_station_id?: string | null;
  home_station_name?: string | null;
  status: string;
  avg_daily_km: number;
  total_swaps: number;
  vehicles: Vehicle[];
  created_at: string;
}

export interface Battery {
  id: string;
  battery_code: string;
  station_id: string;
  station_name?: string | null;
  station_code?: string | null;
  battery_format: string;
  chemistry: string;
  rated_capacity_kwh: number;
  soc_pct: number;
  soh_pct: number;
  usable_capacity_kwh: number;
  temperature_c: number;
  cycle_count: number;
  status: string;
  has_fault: boolean;
  fault_code?: string | null;
  slot_number?: number | null;
  last_telemetry_at: string;
  telemetry_age_seconds: number;
  telemetry_fresh: boolean;
  last_allocated_at?: string | null;
}

export interface TelemetryPoint {
  recorded_at: string;
  soc_pct: number;
  soh_pct: number;
  temperature_c: number;
  voltage_v: number;
  current_a: number;
  cycle_count: number;
  has_fault: boolean;
  source: string;
}

export interface SwapRequest {
  id: string;
  request_code: string;
  driver_id: string;
  driver_name?: string | null;
  driver_code?: string | null;
  vehicle_id: string;
  vehicle_model?: string | null;
  vehicle_registration?: string | null;
  battery_format?: string | null;
  station_id: string;
  station_name?: string | null;
  station_code?: string | null;
  distance_km: number;
  reserve_pct: number;
  base_energy_kwh: number;
  required_energy_kwh: number;
  estimation_source: string;
  is_estimate: boolean;
  priority: number;
  status: string;
  notes?: string | null;
  requested_at: string;
}

export interface GateCheck {
  gate: string;
  label: string;
  passed: boolean;
  actual: string;
  threshold: string;
  reason: string;
}

export interface AllocationExplanation {
  summary: string;
  eligibility_checks: GateCheck[];
  score_breakdown: {
    total_score?: number;
    strategy?: string;
    components?: Record<string, number>;
    weights?: Record<string, number>;
    excess_kwh?: number;
  };
  energy_assessment: {
    distance_km?: number;
    required_energy_kwh?: number;
    allocated_usable_kwh?: number | null;
    energy_surplus_kwh?: number | null;
    satisfied?: boolean;
    rated_capacity_kwh?: number;
    soc_pct?: number;
    soh_pct?: number;
  };
  health_impact: string;
  alternatives_considered: Array<{
    battery_id: string;
    battery_code: string;
    station_code: string;
    soc_pct: number;
    soh_pct: number;
    usable_kwh: number;
    excess_kwh: number;
    temperature_c: number;
    score: number;
    score_components?: Record<string, number>;
  }>;
  rejected_candidates: Array<{
    battery_id: string;
    battery_code: string;
    station_code?: string | null;
    soc_pct?: number | null;
    soh_pct?: number | null;
    failed_gates: GateCheck[];
    reason: string;
  }>;
}

export interface Allocation {
  id: string;
  allocation_code: string;
  batch_id?: string | null;
  request_id: string;
  request_code?: string | null;
  driver_name?: string | null;
  driver_code?: string | null;
  vehicle_model?: string | null;
  battery_format?: string | null;
  distance_km?: number | null;
  battery_id?: string | null;
  battery_code?: string | null;
  battery_soc_pct?: number | null;
  battery_soh_pct?: number | null;
  battery_temp_c?: number | null;
  station_id: string;
  station_name?: string | null;
  station_code?: string | null;
  status: string;
  strategy: string;
  algorithm: string;
  score?: number | null;
  required_energy_kwh: number;
  allocated_usable_kwh?: number | null;
  energy_surplus_kwh?: number | null;
  unassigned_reason?: string | null;
  created_at: string;
  confirmed_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  explanation?: AllocationExplanation | null;
}

export interface AlgorithmMetrics {
  algorithm: string;
  solver_status: string;
  runtime_ms: number;
  total_requests: number;
  assigned_count: number;
  unassigned_count: number;
  success_rate_pct: number;
  total_score: number;
  avg_score: number;
  avg_soc_pct: number;
  avg_soh_pct: number;
  total_excess_kwh: number;
  avg_excess_kwh: number;
}

export interface OptimizeResponse {
  batch_id?: string | null;
  persisted: boolean;
  strategy: string;
  cp_sat_metrics: AlgorithmMetrics;
  greedy_metrics: AlgorithmMetrics;
  comparison_delta: {
    assigned_diff: number;
    success_rate_diff_pct: number;
    avg_score_diff: number;
    avg_soh_diff_pct: number;
    excess_kwh_saved: number;
  };
  allocations: Allocation[];
  candidate_matrix_preview: Array<{
    request_id: string;
    request_code: string;
    driver_name: string;
    battery_format: string;
    required_energy_kwh: number;
    eligible_count: number;
    total_evaluated: number;
    top_candidates: Array<{
      battery_code: string;
      score: number;
      soc_pct: number;
      soh_pct: number;
      usable_kwh: number;
    }>;
  }>;
}

export interface SimulationRun {
  id: string;
  name: string;
  description?: string | null;
  parameters: Record<string, unknown>;
  status: string;
  results?: {
    baseline: { cp_sat: AlgorithmMetrics; greedy: AlgorithmMetrics; delta: Record<string, number> };
    scenario: {
      cp_sat: AlgorithmMetrics;
      greedy: AlgorithmMetrics;
      delta: Record<string, number>;
      batteries_taken_offline: number;
      batteries_pushed_below_soh_floor: number;
      simulated_request_count: number;
      available_battery_count: number;
      top_blockers: Array<{ gate: string; count: number }>;
    };
    impact_summary: {
      coverage_change_pct: number;
      unassigned_delta: number;
      avg_soh_change_pct: number;
      cp_sat_advantage_over_greedy_assigned: number;
    };
  } | null;
  created_at: string;
  completed_at?: string | null;
}

export interface AnalyticsOverview {
  total_batteries: number;
  available_batteries: number;
  charging_batteries: number;
  reserved_batteries: number;
  in_use_batteries: number;
  faulty_batteries: number;
  avg_soc_pct: number;
  avg_soh_pct: number;
  avg_temp_c: number;
  active_allocations: number;
  completed_allocations: number;
  unassigned_requests: number;
  pending_requests: number;
  total_stations: number;
  allocation_success_rate_pct: number;
  data_source: string;
  recent_activity: Array<{
    id: string;
    action: string;
    entity_type: string;
    entity_id?: string | null;
    payload: Record<string, unknown>;
    created_at: string;
  }>;
}
