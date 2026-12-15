import type { HospitalConfig, HospitalStats, RunKpis } from "../types/api";

export type PresentationStatus = "Full" | "Busy" | "Normal";

/**
 * Display-only presentation status (approved rules, in order):
 * 1. Full  — hospital in the engine's `hospitals_at_capacity`
 *            (treatment queue nonempty AND no treatment space available).
 * 2. Busy  — doctor utilization >= 0.85, OR physical total queue
 *            (triage_queue + treatment_queue at the horizon) >= 75% of the
 *            configured `max_waiting`, only when that limit is configured.
 * 3. Normal — otherwise.
 *
 * NOTE: `max_waiting` is the engine's *projected pre-treatment* capacity cap
 * (in-transit + physically waiting + in triage). The physical queue compared
 * here is a different measurement and is never labelled as the projection.
 */
export function presentationStatus(
  hospitalId: string,
  stats: HospitalStats,
  config: HospitalConfig | undefined,
  kpis: RunKpis,
): PresentationStatus {
  if (kpis.hospitals_at_capacity.includes(hospitalId)) return "Full";
  if (stats.utilization.doctors >= 0.85) return "Busy";
  const maxWaiting = config?.max_waiting ?? null;
  if (maxWaiting !== null) {
    const physicalQueue = stats.triage_queue + stats.treatment_queue;
    if (physicalQueue >= 0.75 * maxWaiting) return "Busy";
  }
  return "Normal";
}

/** Shortage Recorded if any item's stockout_units > 0, else In Stock. */
export function inventoryStatus(stats: HospitalStats): "Shortage Recorded" | "In Stock" {
  return stats.inventory.some((item) => item.stockout_units > 0)
    ? "Shortage Recorded"
    : "In Stock";
}

export function configFor(configs: HospitalConfig[], id: string): HospitalConfig | undefined {
  return configs.find((h) => h.hospital_id === id);
}

/** Synthetic Euclidean distance (km grid) from the incident to a hospital. */
export function distanceFromIncident(configs: HospitalConfig[], id: string, incidentX: number, incidentY: number): number | null {
  const h = configFor(configs, id);
  if (!h) return null;
  return Math.hypot(h.x - incidentX, h.y - incidentY);
}
