"""
Replicated experiments and strategy comparison.

What: repeat independent runs with comparable seeds and summarise KPIs.
Why: one run is a random sample; Chapter 7 needs replications.
Course: Chapter 7 (output analysis) and Chapter 3 (simple M/M/c check).
"""

from __future__ import annotations

import copy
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


def run_replications(
    base: SimulationConfig,
    replications: int = 8,
) -> list:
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
) -> list[ExperimentTable]:
    tables = []
    for strategy in STRATEGIES:
        kpis = []
        for i in range(replications):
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


def mmc_verification(lam: float = 4.0, mu: float = 5.0, c: int = 1, horizon: float = 200.0, seed: int = 7) -> dict:
    """
    Tiny M/M/c model used only for verification: Poisson arrivals, exponential service.
    Theoretical M/M/1 utilisation is λ/μ when c = 1 and λ < μ.
    """
    env = simpy.Environment()
    rng = __import__("numpy").random.default_rng(seed)
    server = simpy.Resource(env, capacity=c)
    waits: list[float] = []
    busy_time = {"value": 0.0}

    def customer():
        arrive = env.now
        with server.request() as req:
            yield req
            waits.append(env.now - arrive)
            yield env.timeout(float(rng.exponential(1.0 / mu)))

    def monitor():
        step = 0.05
        while True:
            busy_time["value"] += step * server.count
            yield env.timeout(step)

    def arrivals():
        env.process(customer())
        while True:
            yield env.timeout(float(rng.exponential(1.0 / lam)))
            env.process(customer())

    env.process(monitor())
    env.process(arrivals())
    env.run(until=horizon)
    utilisation = busy_time["value"] / (c * horizon)
    theoretical_rho = lam / (c * mu)
    return {
        "lambda": lam,
        "mu": mu,
        "c": c,
        "mean_wait_in_queue": float(sum(waits) / len(waits)) if waits else 0.0,
        "utilisation": utilisation,
        "theoretical_rho": theoretical_rho,
        "rho_abs_error": abs(utilisation - theoretical_rho),
        "n_customers": len(waits),
    }
