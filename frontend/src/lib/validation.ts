import type { AllocationStrategy } from "../types/api";

/**
 * Local scenario-form state (Task 12B). Bounds mirror the actual backend
 * schema (api/schemas.py) and engine config validation (config.py):
 *  seed >= 0 integer, patient_count >= 1 integer,
 *  fleet_size >= 1 integer (engine default_ambulances),
 *  horizon_minutes > 0.
 * `fleet_size` is a frontend scenario field: the API request has no
 * `fleet_size` field (it takes an explicit `ambulances` list); translating
 * fleet_size into that list is Task 12C's job.
 */
export interface ScenarioFormState {
  seed: number | null;
  patientCount: number | null;
  fleetSize: number | null;
  horizonMinutes: number | null;
  strategy: AllocationStrategy;
}

export const DEFAULT_FORM: ScenarioFormState = {
  seed: 42,
  patientCount: 36,
  fleetSize: 6,
  horizonMinutes: 120,
  strategy: "nearest_eligible",
};

export type FormErrors = Partial<Record<"seed" | "patientCount" | "fleetSize" | "horizonMinutes", string>>;

function intAtLeast(value: number | null, label: string, min: number): string | undefined {
  if (value === null || Number.isNaN(value)) return `${label} is required.`;
  if (!Number.isInteger(value)) return `${label} must be a whole number.`;
  if (value < min) return `${label} must be at least ${min}.`;
  return undefined;
}

export function validateScenario(form: ScenarioFormState): FormErrors {
  const errors: FormErrors = {};
  const seed = intAtLeast(form.seed, "Random seed", 0);
  if (seed) errors.seed = seed;
  const patients = intAtLeast(form.patientCount, "Patient count", 1);
  if (patients) errors.patientCount = patients;
  const fleet = intAtLeast(form.fleetSize, "Ambulance fleet size", 1);
  if (fleet) errors.fleetSize = fleet;
  if (form.horizonMinutes === null || Number.isNaN(form.horizonMinutes)) {
    errors.horizonMinutes = "Simulation horizon is required.";
  } else if (form.horizonMinutes <= 0) {
    errors.horizonMinutes = "Simulation horizon must be greater than 0 minutes.";
  }
  return errors;
}

export function parseNumberInput(raw: string): number | null {
  if (raw.trim() === "") return null;
  const value = Number(raw);
  return Number.isNaN(value) ? null : value;
}
