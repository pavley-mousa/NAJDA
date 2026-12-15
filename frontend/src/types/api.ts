/**
 * TypeScript mirrors of the actual Task 12A FastAPI contracts.
 * Sources inspected (do not guess shapes):
 *  - api/schemas.py            (request models)
 *  - api/services/serialization.py (serialize_result / to_jsonable)
 *  - api/routes/config.py      (GET /simulations/defaults)
 *  - metrics.run_kpis          (the `kpis` object)
 *  - models.EventRecord / Incident / Patient, config.*Config
 * Task 12B makes NO HTTP calls; these types prepare Task 12C integration.
 */

export type Priority = "critical" | "high" | "normal";
export type Service = "trauma" | "general" | "burns" | "pediatric";
export type AllocationStrategy = "nearest_eligible" | "least_loaded" | "nearest_capable";

/* ---------- Requests (api/schemas.py) ---------- */

export interface DistributionSpecRequest {
  kind: string;
  params: Record<string, number>;
}

export interface HospitalRequest {
  hospital_id: string;
  name: string;
  location_id: string;
  x: number;
  y: number;
  supported_services: string[];
  triage_staff: number;
  doctors: number;
  treatment_spaces: number;
  max_waiting: number | null;
}

export interface AmbulanceRequest {
  ambulance_id: string;
  base_hospital_id: string;
  x: number;
  y: number;
}

export interface InventoryItemRequest {
  item_id: string;
  name: string;
  starting_on_hand: number;
  target_level: number;
  review_period: number;
  lead_time: number;
  consumption_by_service: Record<string, number>;
}

/** All fields optional; omitted fields keep engine defaults. */
export interface SimulationConfigRequest {
  seed?: number | null;
  horizon_minutes?: number | null;
  allocation_strategy?: string | null;
  patient_count?: number | null;
  ambulance_speed_km_per_min?: number | null;
  pickup_minutes?: number | null;
  incident_id?: string | null;
  incident_name?: string | null;
  incident_x?: number | null;
  incident_y?: number | null;
  incident_report_time?: number | null;
  arrival_distribution?: DistributionSpecRequest | null;
  priority_pmf?: Record<string, number> | null;
  service_pmf?: Record<string, number> | null;
  triage_time?: DistributionSpecRequest | null;
  treatment_time?: DistributionSpecRequest | null;
  travel_noise?: DistributionSpecRequest | null;
  hospitals?: HospitalRequest[] | null;
  ambulances?: AmbulanceRequest[] | null;
  inventory_items?: InventoryItemRequest[] | null;
}

/* ---------- Serialized config (to_jsonable of SimulationConfig) ---------- */

export interface DistributionSpec {
  kind: string;
  params: Record<string, number>;
}

export interface HospitalConfig {
  hospital_id: string;
  name: string;
  location_id: string;
  x: number;
  y: number;
  supported_services: string[];
  triage_staff: number;
  doctors: number;
  treatment_spaces: number;
  max_waiting: number | null;
}

export interface AmbulanceConfig {
  ambulance_id: string;
  base_hospital_id: string;
  x: number;
  y: number;
}

export interface InventoryItemConfig {
  item_id: string;
  name: string;
  starting_on_hand: number;
  target_level: number;
  review_period: number;
  lead_time: number;
  consumption_by_service: Record<string, number>;
}

export interface SimulationConfig {
  seed: number;
  horizon_minutes: number;
  allocation_strategy: string;
  patient_count: number;
  ambulance_speed_km_per_min: number;
  pickup_minutes: number;
  incident_id: string;
  incident_name: string;
  incident_x: number;
  incident_y: number;
  incident_report_time: number;
  arrival_distribution: DistributionSpec;
  priority_pmf: Record<string, number>;
  service_pmf: Record<string, number>;
  triage_time: DistributionSpec;
  treatment_time: DistributionSpec;
  travel_noise: DistributionSpec;
  hospitals: HospitalConfig[];
  ambulances: AmbulanceConfig[];
  inventory_items: InventoryItemConfig[];
}

/* ---------- Results (serialize_result) ---------- */

export interface Incident {
  incident_id: string;
  location_id: string;
  report_time: number;
  patient_count: number;
  name: string;
  x: number;
  y: number;
}

export interface MetricSummary {
  name: string;
  n: number;
  mean: number;
  variance: number;
  sd: number;
  p25: number;
  p50: number;
  p75: number;
  ci95_low: number | null;
  ci95_high: number | null;
}

export interface QueuePoint {
  time: number;
  length: number;
}

export interface CensoredCounts {
  ambulance_wait: number;
  triage_wait: number;
  treatment_wait: number;
  response_time: number;
  system_time: number;
}

export interface QueueLengths {
  ambulance: QueuePoint[];
  triage: Record<string, QueuePoint[]>;
  treatment: Record<string, QueuePoint[]>;
}

/** metrics.run_kpis — returned verbatim as `kpis`. */
export interface RunKpis {
  generated: number;
  entered: number;
  not_yet_released: number;
  completed: number;
  unallocated: number;
  still_in_system: number;
  censored: CensoredCounts;
  queue_lengths: QueueLengths;
  in_transit: number;
  patients_to_scene: number;
  patients_at_scene: number;
  patients_picked_up: number;
  patients_picked_up_total: number;
  patients_to_hospital: number;
  ambulances_returning: number;
  ambulances_active: number;
  available_ambulances: number;
  hospitals_at_capacity: string[];
  hospitals_blocked_by_doctors: string[];
  hospitals_blocked_by_spaces: string[];
  hospitals_with_treatment_backlog: string[];
  priority_counts: Record<Priority, number>;
  total_stockout_units: number;
  mean_ambulance_wait: number;
  mean_triage_wait: number;
  mean_treatment_wait: number;
  mean_response_time: number;
  mean_system_time: number;
  mean_ambulance_util: number;
  waits: Record<string, MetricSummary>;
}

export interface PatientResult {
  patient_id: string;
  priority: string;
  status: string;
  required_service: string;
  assigned_ambulance: string | null;
  assigned_hospital: string | null;
  timestamps: Record<string, number>;
}

export interface AmbulanceStats {
  ambulance_id: string;
  status: string;
  x: number;
  y: number;
  base_hospital_id: string;
  trips: number;
  busy_time: number;
  utilization: number;
}

export interface HospitalUtilization {
  triage: number;
  doctors: number;
  spaces: number;
}

export interface InventorySnapshot {
  item_id: string;
  on_hand: number;
  on_order: number;
  target_level: number;
  stockout_units: number;
  orders_placed: number;
  zero_on_hand_duration: number;
}

/** simulation.SimulationResult.hospital_stats[hid] */
export interface HospitalStats {
  name: string;
  supported_services: string[];
  completed: number;
  triage_queue: number;
  treatment_queue: number;
  busy_doctors: number;
  available_doctors: number;
  available_spaces: number;
  utilization: HospitalUtilization;
  inventory: InventorySnapshot[];
  x: number;
  y: number;
  doctors: number;
  treatment_spaces: number;
  triage_staff: number;
}

/** models.EventRecord (inventory fields null on non-inventory events). */
export interface EventRecord {
  time: number;
  kind: string;
  message: string;
  patient_id: string | null;
  hospital_id: string | null;
  ambulance_id: string | null;
  item_id: string | null;
  order_id: number | null;
  quantity: number | null;
  requested_quantity: number | null;
  fulfilled_quantity: number | null;
  shortage_quantity: number | null;
}

/** POST /api/v1/simulations/run response (serialize_result). */
export interface SimulationRunResult {
  seed: number;
  strategy: string;
  horizon_minutes: number;
  config: SimulationConfig;
  incident: Incident;
  kpis: RunKpis;
  patients: PatientResult[];
  ambulances: AmbulanceStats[];
  hospitals: Record<string, HospitalStats>;
  event_log: EventRecord[];
}

/* ---------- GET /api/v1/simulations/defaults (routes/config.py) ---------- */

/* ---------- Live paced execution (SSE) ---------- */

export type LiveRunStatus = "running" | "paused" | "completed" | "failed" | "cancelled";

export interface LiveSessionStart {
  session_id: string;
  status: LiveRunStatus;
  speed: number;
  horizon_minutes: number;
}

/** One streamed snapshot: `run` mirrors the instant-run payload shape for
 *  the state the engine has actually reached so far. */
export interface LiveSnapshot {
  session_id: string;
  status: LiveRunStatus;
  error: string | null;
  sim_time: number;
  progress_pct: number;
  speed: number;
  horizon_minutes: number;
  next_from: number;
  new_events: EventRecord[];
  run: SimulationRunResult;
}

export interface LiveCompletedPayload {
  session_id: string;
  result: SimulationRunResult;
}

export interface SimulationDefaults {
  config: SimulationConfig;
  allocation_strategies: string[];
  dispatch_policy: { mode: string; description: string };
  priorities: string[];
  services: string[];
  distribution_kinds: string[];
  validation: Record<string, string>;
}
