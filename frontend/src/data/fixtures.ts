import type { SimulationRunResult } from "../types/api";
import fixtureJson from "./fixture_run.json";

/**
 * Deterministic DEMO fixture captured from an actual engine/API run:
 *   default_config(seed=42, patient_count=36, fleet_size=6, horizon_minutes=120)
 *   serialized with api.services.serialization.serialize_result + metrics.run_kpis
 * It is preview data only — visibly badged DEMO in the UI and never presented
 * as a live or newly-executed result. Task 12C replaces it with real HTTP data.
 */
export const DEMO_FIXTURE = fixtureJson as unknown as SimulationRunResult;

export const FIXTURE_DESCRIPTION =
  "Demo fixture from a real engine run (seed 42, 36 patients, 6 ambulances, 120 min horizon). Preview only — not a live simulation.";
