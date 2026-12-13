"""
Performance measures and output analysis helpers.

What: waiting times, utilisation, confidence intervals, percentiles.
Why: Chapter 7 requires statistical summaries of replications, not one noisy run.
Course: Chapter 7 (output analysis) and Little's Law checks on simple cases.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

from models import Patient
from simulation import SimulationResult


@dataclass
class MetricSummary:
    name: str
    n: int
    mean: float
    variance: float
    sd: float
    p25: float
    p50: float
    p75: float
    ci95_low: float | None
    ci95_high: float | None


def _times(patients: list[Patient], start_key: str, end_key: str) -> list[float]:
    values = []
    for p in patients:
        if start_key in p.timestamps and end_key in p.timestamps:
            values.append(p.timestamps[end_key] - p.timestamps[start_key])
    return values


def waiting_times(result: SimulationResult) -> dict[str, list[float]]:
    patients = result.patients
    amb_wait = []
    for p in patients:
        start = p.timestamps.get("waiting_ambulance")
        assigned = p.timestamps.get("ambulance_assigned")
        if start is not None and assigned is not None:
            amb_wait.append(assigned - start)
    triage_wait = []
    for p in patients:
        a = p.timestamps.get("triage_wait_start")
        b = p.timestamps.get("triage_start")
        if a is not None and b is not None:
            triage_wait.append(b - a)
    treat_wait = []
    for p in patients:
        a = p.timestamps.get("treatment_wait_start")
        b = p.timestamps.get("treatment_start")
        if a is not None and b is not None:
            treat_wait.append(b - a)
    # Bug Fix F2: response time is incident report -> hospital arrival
    # (SYSTEM_MODEL §14.2), not patient creation -> arrival. Patients are
    # created/released gradually after the report, so creation_time would
    # understate it by each patient's report-to-creation offset. The
    # creation-time fallback only serves duck-typed test doubles that
    # provide neither an incident nor a config.
    incident = getattr(result, "incident", None)
    config = getattr(result, "config", None)
    report_time = (
        incident.report_time
        if incident is not None
        else getattr(config, "incident_report_time", None)
    )
    response = []
    for p in patients:
        if p.arrival_time is not None:
            start = report_time if report_time is not None else p.creation_time
            response.append(p.arrival_time - start)
    system = _times(patients, "created", "treatment_end")
    return {
        "ambulance_wait": amb_wait,
        "triage_wait": triage_wait,
        "treatment_wait": treat_wait,
        "response_time": response,
        "system_time": system,
    }


def summarise_samples(
    name: str, samples: list[float], *, inferential_ci: bool = True
) -> MetricSummary:
    """Summarise a sample descriptively, optionally with a t confidence interval.

    Percentiles use explicit linear interpolation (``method="linear"``).
    Variance is the sample variance (``ddof=1``); for n<2 it is reported as
    0.0 and for n=0 all descriptive statistics are the sentinel 0.0 with
    ``n`` distinguishing the empty case. The 95% Student-t interval is
    computed only when ``inferential_ci`` is true and n>=2, and is valid
    only for independent observations (e.g. independent replication means
    in experiments.py). Within-run patient observations are correlated
    (shared queues/resources/priorities), so ``run_kpis`` passes
    ``inferential_ci=False`` and presents descriptive statistics only;
    replication-level inference remains Task 11's responsibility.
    """
    if not samples:
        return MetricSummary(name, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, None, None)
    arr = np.array(samples, dtype=float)
    n = len(arr)
    mean = float(arr.mean())
    var = float(arr.var(ddof=1)) if n > 1 else 0.0
    sd = math.sqrt(var)
    p25, p50, p75 = (
        float(x) for x in np.percentile(arr, [25, 50, 75], method="linear")
    )
    ci_low = ci_high = None
    if inferential_ci and n >= 2:
        se = sd / math.sqrt(n)
        tcrit = float(stats.t.ppf(0.975, n - 1))
        ci_low = mean - tcrit * se
        ci_high = mean + tcrit * se
    return MetricSummary(name, n, mean, var, sd, p25, p50, p75, ci_low, ci_high)


def _queue_series(patients, entry_key, exit_key, horizon, hospital_id=None):
    """Reconstruct one queue-length time series from patient timestamps.

    Membership is the half-open interval ``[entry, exit)``: +1 at entry,
    -1 at exit (exit absent, at, or beyond the horizon means queued
    through H). All deltas at one timestamp are grouped into a single
    post-transition point; the series begins at t=0 and always ends with a
    point at the horizon carrying the final length. Only timestamps
    strictly before H are processed (exclusive horizon, as in SimPy's
    ``run(until=H)``): an entry at exactly H creates no occupancy and an
    exit at exactly H does not remove it. Patients whose entry is at or
    after the horizon (not yet released) never contribute.
    """
    deltas: dict[float, int] = {}
    for p in patients:
        if hospital_id is not None and p.assigned_hospital != hospital_id:
            continue
        entry = p.timestamps.get(entry_key)
        if entry is None or entry >= horizon:
            continue
        deltas[float(entry)] = deltas.get(float(entry), 0) + 1
        exit_time = p.timestamps.get(exit_key)
        if exit_time is not None and exit_time < horizon:
            deltas[float(exit_time)] = deltas.get(float(exit_time), 0) - 1

    points = []
    length = 0
    for t in sorted(deltas):
        length += deltas[t]
        points.append({"time": float(t), "length": length})
    if not points or points[0]["time"] != 0.0:
        points.insert(0, {"time": 0.0, "length": 0})
    if points[-1]["time"] < horizon:
        points.append({"time": float(horizon), "length": length})
    return points


def run_kpis(result: SimulationResult) -> dict:
    waits = waiting_times(result)
    completed = sum(1 for p in result.patients if p.status == "completed")
    unallocated = sum(1 for p in result.patients if p.status == "unallocated")
    # Bug Fix F1: a patient has entered the simulation only once released,
    # which _release_patients stamps as the waiting_ambulance timestamp.
    # Generated-but-unreleased patients (no such timestamp) are not in system.
    generated = len(result.patients)
    entered = sum(1 for p in result.patients if "waiting_ambulance" in p.timestamps)
    not_yet_released = generated - entered
    in_system = entered - completed - unallocated
    stockouts = 0
    for stats_h in result.hospital_stats.values():
        for item in stats_h["inventory"]:
            stockouts += item["stockout_units"]
    idle_amb = sum(1 for a in result.ambulance_stats if a["status"] == "idle")
    in_transit = sum(1 for p in result.patients if p.status in {"in_transit", "ambulance_assigned", "picked_up"})
    at_capacity = [
        hid
        for hid, h in result.hospital_stats.items()
        if h["available_spaces"] <= 0 and h["treatment_queue"] > 0
    ]
    priority_counts = {"critical": 0, "high": 0, "normal": 0}
    for p in result.patients:
        priority_counts[p.priority] += 1

    # Bug Fix F3: censored (incomplete-at-horizon) observations per stage.
    # A stage wait is censored when its start timestamp exists but its end
    # timestamp does not. Counts across stages may overlap (one patient can
    # be censored in ambulance wait and pending in response time); censored
    # durations are never mixed into the completed-wait samples above.
    censored = {
        "ambulance_wait": sum(
            1
            for p in result.patients
            if "waiting_ambulance" in p.timestamps
            and "ambulance_assigned" not in p.timestamps
        ),
        "triage_wait": sum(
            1
            for p in result.patients
            if "triage_wait_start" in p.timestamps
            and "triage_start" not in p.timestamps
        ),
        "treatment_wait": sum(
            1
            for p in result.patients
            if "treatment_wait_start" in p.timestamps
            and "treatment_start" not in p.timestamps
        ),
        "response_time": sum(
            1
            for p in result.patients
            if "waiting_ambulance" in p.timestamps
            and p.arrival_time is None
            and p.status not in ("completed", "unallocated")
        ),
    }

    # Bug Fix F5: queue lengths over time, reconstructed from the actual
    # entry/exit timestamps (SimulationResult.horizon is the exclusive
    # run(until=H) bound; duck-typed doubles without one fall back to the
    # latest patient timestamp).
    horizon = getattr(result, "horizon", None)
    if horizon is None:
        horizon = max(
            (t for p in result.patients for t in p.timestamps.values()),
            default=0.0,
        )
    hospital_ids = list(result.hospital_stats)
    queue_lengths = {
        "ambulance": _queue_series(
            result.patients, "waiting_ambulance", "ambulance_assigned", horizon
        ),
        "triage": {
            hid: _queue_series(
                result.patients, "triage_wait_start", "triage_start", horizon, hid
            )
            for hid in hospital_ids
        },
        "treatment": {
            hid: _queue_series(
                result.patients,
                "treatment_wait_start",
                "treatment_start",
                horizon,
                hid,
            )
            for hid in hospital_ids
        },
    }

    return {
        "generated": generated,
        "entered": entered,
        "not_yet_released": not_yet_released,
        "completed": completed,
        "unallocated": unallocated,
        "still_in_system": in_system,
        "censored": censored,
        "queue_lengths": queue_lengths,
        "in_transit": in_transit,
        "available_ambulances": idle_amb,
        "hospitals_at_capacity": at_capacity,
        "priority_counts": priority_counts,
        "total_stockout_units": stockouts,
        "mean_ambulance_wait": _mean(waits["ambulance_wait"]),
        "mean_triage_wait": _mean(waits["triage_wait"]),
        "mean_treatment_wait": _mean(waits["treatment_wait"]),
        "mean_response_time": _mean(waits["response_time"]),
        "mean_system_time": _mean(waits["system_time"]),
        "mean_ambulance_util": _mean([a["utilization"] for a in result.ambulance_stats]),
        # Within-run patient observations are correlated, so these summaries
        # are descriptive only: ci95 fields are always None here. Independent
        # replication inference is handled separately in experiments.py.
        "waits": {
            k: summarise_samples(k, v, inferential_ci=False).__dict__
            for k, v in waits.items()
        },
    }


def _mean(values: list[float]) -> float:
    return float(np.mean(values)) if values else 0.0


def littles_law_check(mean_arrival_rate: float, mean_system_time: float, mean_number: float) -> dict:
    """
    L ≈ λW for a simplified check. Returns relative error.
    This is a verification aid, not a proof that the ED is an M/M/c system.
    """
    predicted_L = mean_arrival_rate * mean_system_time
    error = abs(predicted_L - mean_number) / max(mean_number, 1e-9)
    return {
        "lambda": mean_arrival_rate,
        "W": mean_system_time,
        "L_observed": mean_number,
        "L_predicted": predicted_L,
        "relative_error": error,
    }
