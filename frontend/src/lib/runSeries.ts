import type { PatientResult, Priority, SimulationRunResult } from "../types/api";

export interface SeriesPoint {
  x: number;
  y: number;
}

/**
 * Cumulative average waiting time (triage wait + treatment wait, minutes) of
 * patients completed by each simulated-time bucket. Derived only from the
 * run's own per-patient timestamps — no points are invented: each bucket
 * averages every patient completed up to that simulated time.
 */
export function cumulativeWaitingSeries(run: SimulationRunResult, buckets = 12): SeriesPoint[] {
  const completed = run.patients
    .filter((p) => p.timestamps.completed !== undefined)
    .map((p) => {
      const t = p.timestamps;
      const triageWait = (t.triage_start ?? t.triage_wait_start ?? 0) - (t.triage_wait_start ?? 0);
      const treatmentWait = (t.treatment_start ?? t.treatment_wait_start ?? 0) - (t.treatment_wait_start ?? 0);
      return { at: t.completed as number, wait: Math.max(0, triageWait) + Math.max(0, treatmentWait) };
    })
    .sort((a, b) => a.at - b.at);
  if (completed.length === 0) return [];

  const horizon = run.horizon_minutes;
  const points: SeriesPoint[] = [];
  let sum = 0;
  let count = 0;
  let idx = 0;
  for (let b = 1; b <= buckets; b++) {
    const x = (horizon * b) / buckets;
    while (idx < completed.length && completed[idx].at <= x) {
      sum += completed[idx].wait;
      count += 1;
      idx += 1;
    }
    if (count > 0) points.push({ x, y: sum / count });
  }
  return points;
}

/**
 * Patients physically waiting at the horizon — in the triage queue
 * (arrived, triage not started) or the treatment queue (triage done,
 * treatment not started) — counted by triage priority. Matches the
 * end-of-run queue snapshots in the hospital stats.
 */
export function waitingByPriority(run: SimulationRunResult): Record<Priority, number> {
  const h = run.horizon_minutes;
  const counts: Record<Priority, number> = { critical: 0, high: 0, normal: 0 };
  for (const p of run.patients) {
    const t = p.timestamps;
    const inTriageQueue =
      t.triage_wait_start !== undefined && t.triage_wait_start <= h && (t.triage_start ?? Infinity) > h;
    const inTreatmentQueue =
      t.treatment_wait_start !== undefined && t.treatment_wait_start <= h && (t.treatment_start ?? Infinity) > h;
    if ((inTriageQueue || inTreatmentQueue) && p.priority in counts) {
      counts[p.priority as Priority] += 1;
    }
  }
  return counts;
}

const PRIORITY_RANK: Record<string, number> = { critical: 0, high: 1, normal: 2 };
const IN_TRANSIT_STATUSES = new Set(["in_transit", "ambulance_assigned", "picked_up"]);

/** Patients currently travelling to (or assigned a trip toward) a hospital. */
export function assignedCases(run: SimulationRunResult, hospitalId: string): PatientResult[] {
  return run.patients
    .filter((p) => p.assigned_hospital === hospitalId && IN_TRANSIT_STATUSES.has(p.status))
    .sort((a, b) => (PRIORITY_RANK[a.priority] ?? 9) - (PRIORITY_RANK[b.priority] ?? 9));
}

/** Treatment-queue length over simulated time for one hospital (engine snapshots). */
export function hospitalQueueSeries(run: SimulationRunResult, hospitalId: string): SeriesPoint[] {
  const pts = run.kpis.queue_lengths.treatment[hospitalId] ?? [];
  return pts.map((p) => ({ x: p.time, y: p.length }));
}
