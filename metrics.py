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
    response = []
    for p in patients:
        if p.arrival_time is not None:
            response.append(p.arrival_time - p.creation_time)
    system = _times(patients, "created", "treatment_end")
    return {
        "ambulance_wait": amb_wait,
        "triage_wait": triage_wait,
        "treatment_wait": treat_wait,
        "response_time": response,
        "system_time": system,
    }


def summarise_samples(name: str, samples: list[float]) -> MetricSummary:
    if not samples:
        return MetricSummary(name, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, None, None)
    arr = np.array(samples, dtype=float)
    n = len(arr)
    mean = float(arr.mean())
    var = float(arr.var(ddof=1)) if n > 1 else 0.0
    sd = math.sqrt(var)
    p25, p50, p75 = (float(x) for x in np.percentile(arr, [25, 50, 75]))
    ci_low = ci_high = None
    if n >= 2:
        se = sd / math.sqrt(n)
        tcrit = float(stats.t.ppf(0.975, n - 1))
        ci_low = mean - tcrit * se
        ci_high = mean + tcrit * se
    return MetricSummary(name, n, mean, var, sd, p25, p50, p75, ci_low, ci_high)


def run_kpis(result: SimulationResult) -> dict:
    waits = waiting_times(result)
    completed = sum(1 for p in result.patients if p.status == "completed")
    unallocated = sum(1 for p in result.patients if p.status == "unallocated")
    in_system = len(result.patients) - completed - unallocated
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

    return {
        "generated": len(result.patients),
        "completed": completed,
        "unallocated": unallocated,
        "still_in_system": in_system,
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
        "waits": {k: summarise_samples(k, v).__dict__ for k, v in waits.items()},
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
