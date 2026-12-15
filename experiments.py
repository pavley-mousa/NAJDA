"""
Replicated experiments and strategy comparison.

What: repeat independent runs with comparable seeds and summarise KPIs.
Why: one run is a random sample; Chapter 7 needs replications.
Course: Chapter 7 (output analysis) and Chapter 3 (simple M/M/c check).
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import simpy

from config import STRATEGIES, SimulationConfig, default_config
from metrics import MetricSummary, run_kpis, summarise_samples
from simulation import run_simulation


@dataclass
class ExperimentTable:
    strategy: str
    replications: int
    mean_response: MetricSummary
    mean_system: MetricSummary
    mean_completed: MetricSummary
    mean_unallocated: MetricSummary
    mean_stockouts: MetricSummary


def _validate_replications(replications: int) -> None:
    if isinstance(replications, bool) or not isinstance(replications, int) or replications < 1:
        raise ValueError("replications must be a positive integer.")


def run_replications(
    base: SimulationConfig,
    replications: int = 8,
) -> list:
    _validate_replications(replications)
    results = []
    for i in range(replications):
        # Preserve the complete base configuration (hospitals, ambulances,
        # inventory, distributions, incident and movement settings) via a
        # deep copy; only the seed advances per replication. Deep copying
        # also isolates nested mutable state between replications and
        # leaves the caller's base configuration untouched.
        cfg = copy.deepcopy(base)
        cfg.seed = base.seed + i
        results.append(run_simulation(cfg))
    return results


def compare_strategies(
    patient_count: int = 30,
    fleet_size: int = 6,
    horizon: float = 120.0,
    replications: int = 6,
    seed: int = 100,
    base_config: SimulationConfig | None = None,
) -> list[ExperimentTable]:
    """Compare allocation strategies under identical conditions.

    Without ``base_config`` the scalar parameters build a default
    configuration per replication (seed+i). With ``base_config``, its
    complete configuration is deep-copied per replication and only the
    strategy (and seed = base.seed + i) changes; the scalar parameters
    are then ignored.
    """
    _validate_replications(replications)
    if base_config is not None and not isinstance(base_config, SimulationConfig):
        raise ValueError("base_config must be a SimulationConfig.")
    tables = []
    for strategy in STRATEGIES:
        kpis = []
        for i in range(replications):
            if base_config is not None:
                cfg = copy.deepcopy(base_config)
                cfg.allocation_strategy = strategy
                cfg.seed = base_config.seed + i
            else:
                cfg = default_config(
                    seed=seed + i,
                    patient_count=patient_count,
                    fleet_size=fleet_size,
                    horizon_minutes=horizon,
                    allocation_strategy=strategy,
                )
            result = run_simulation(cfg)
            kpis.append(run_kpis(result))
        tables.append(
            ExperimentTable(
                strategy=strategy,
                replications=replications,
                mean_response=summarise_samples("response", [k["mean_response_time"] for k in kpis]),
                mean_system=summarise_samples("system", [k["mean_system_time"] for k in kpis]),
                mean_completed=summarise_samples("completed", [float(k["completed"]) for k in kpis]),
                mean_unallocated=summarise_samples("unallocated", [float(k["unallocated"]) for k in kpis]),
                mean_stockouts=summarise_samples("stockouts", [float(k["total_stockout_units"]) for k in kpis]),
            )
        )
    return tables


def mmc_verification(lam: float = 4.0, mu: float = 5.0, c: int = 1, horizon: float = 200.0, seed: int = 7, warmup_time: float = 0.0, arrival_times=None, service_times=None) -> dict:
    """
    Controlled M/M/c validation harness (not the full NAJDA model).

    Poisson arrivals (rate ``lam``), exponential service (rate ``mu``), ``c``
    parallel servers, FCFS, no abandonment/blocking. Estimates over the
    observation window [warmup_time, horizon] use exact interval/area
    accounting clipped to that window: waiting and system times are
    collected only for customers arriving at/after warmup whose service
    starts (waits) / completes (system times) are observed, so warm-up
    and horizon censoring are explicit rather than hidden. Requires the
    stability condition ``lam < c*mu``.

    Optional ``arrival_times``/``service_times`` replace the exponential
    draws with deterministic absolute arrival times / per-customer service
    durations (validation harness seam; defaults keep the stochastic
    behaviour). Cohort counts are reported explicitly:
    ``n_arrivals_window`` (arrivals in [warmup, horizon)),
    ``n_wait_completed``/``n_wait_censored`` (service started or not by the
    exclusive horizon) and ``n_system_completed``/``n_system_censored``
    (service completed or not), with censored observations never entering
    the completed means.
    """
    for _name, _value in (("lam", lam), ("mu", mu), ("horizon", horizon), ("warmup_time", warmup_time)):
        if isinstance(_value, bool) or not isinstance(_value, (int, float)) or not math.isfinite(_value):
            raise ValueError(f"{_name} must be a finite number.")
    if isinstance(c, bool) or not isinstance(c, int) or c < 1:
        raise ValueError("c must be a positive integer.")
    if lam <= 0 or mu <= 0:
        raise ValueError("lam and mu must be positive for an M/M/c system.")
    if warmup_time < 0 or horizon <= warmup_time:
        raise ValueError("horizon must be greater than warmup_time >= 0.")
    if lam >= c * mu:
        raise ValueError("mmc_verification requires lam < c*mu for stability.")
    arrival_list = None
    if arrival_times is not None:
        arrival_list = [float(t) for t in arrival_times]
        if any((not math.isfinite(t)) or t < 0 for t in arrival_list) or any(
            b < a for a, b in zip(arrival_list, arrival_list[1:])
        ):
            raise ValueError("arrival_times must be finite, non-negative and non-decreasing.")
    service_iter = None
    if service_times is not None:
        service_list = [float(t) for t in service_times]
        if any((not math.isfinite(t)) or t < 0 for t in service_list):
            raise ValueError("service_times must be finite and non-negative.")
        if arrival_list is not None and len(service_list) < len(arrival_list):
            raise ValueError("service_times must cover every arrival_time.")
        service_iter = iter(service_list)
    env = simpy.Environment()
    rng = __import__("numpy").random.default_rng(seed)
    server = simpy.Resource(env, capacity=c)
    waits: list[float] = []
    system_times: list[float] = []
    intervals: list[list] = []  # [service_start, service_end|None]
    arrivals_window = 0
    in_system = 0
    in_queue = 0
    last_t = 0.0
    area_n = 0.0
    area_q = 0.0

    def _accumulate(now: float) -> None:
        nonlocal last_t, area_n, area_q
        lo = max(last_t, warmup_time)
        hi = min(now, horizon)
        if hi > lo:
            area_n += in_system * (hi - lo)
            area_q += in_queue * (hi - lo)
        last_t = now

    def customer():
        nonlocal arrivals_window, in_system, in_queue
        arrive = env.now
        _accumulate(arrive)
        in_system += 1
        in_queue += 1
        if arrive >= warmup_time:
            arrivals_window += 1
        with server.request() as req:
            yield req
            _accumulate(env.now)
            in_queue -= 1
            if arrive >= warmup_time:
                waits.append(env.now - arrive)
            interval = [env.now, None]
            intervals.append(interval)
            if service_iter is not None:
                try:
                    _duration = next(service_iter)
                except StopIteration:
                    _duration = float(rng.exponential(1.0 / mu))
            else:
                _duration = float(rng.exponential(1.0 / mu))
            yield env.timeout(_duration)
            _accumulate(env.now)
            interval[1] = env.now
            in_system -= 1
            if arrive >= warmup_time:
                system_times.append(env.now - arrive)

    def arrivals():
        if arrival_list is not None:
            for target in arrival_list:
                if target > env.now:
                    yield env.timeout(target - env.now)
                env.process(customer())
            return
        env.process(customer())
        while True:
            yield env.timeout(float(rng.exponential(1.0 / lam)))
            env.process(customer())

    env.process(arrivals())
    env.run(until=horizon)
    _accumulate(horizon)

    window = horizon - warmup_time
    busy_time = sum(
        max(0.0, min(end if end is not None else horizon, horizon) - max(start, warmup_time))
        for start, end in intervals
    )
    utilisation = busy_time / (c * window)
    theoretical_rho = lam / (c * mu)
    return {
        "lambda": lam,
        "mu": mu,
        "c": c,
        "mean_wait_in_queue": float(sum(waits) / len(waits)) if waits else 0.0,
        "mean_system_time": float(sum(system_times) / len(system_times)) if system_times else 0.0,
        "mean_queue_length": area_q / window,
        "mean_number_in_system": area_n / window,
        "arrival_rate_observed": arrivals_window / window,
        "utilisation": utilisation,
        "theoretical_rho": theoretical_rho,
        "rho_abs_error": abs(utilisation - theoretical_rho),
        "n_customers": len(waits),
        "n_arrivals_window": arrivals_window,
        "n_wait_completed": len(waits),
        "n_wait_censored": arrivals_window - len(waits),
        "n_system_completed": len(system_times),
        "n_system_censored": arrivals_window - len(system_times),
        "warmup_time": warmup_time,
    }
