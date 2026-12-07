"""
Input modeling for synthetic NAJDA experiments.

What: documents chosen distributions and summarises generated inputs.
Why: Chapter 6 requires a clear gap between assumed parameters and outputs.
Course: Chapter 6 (input modeling). Do not claim these fits come from real EDs.

Example:
    summary = summarise_generated_variates(times, assumed_mean=3.0)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats

from config import SimulationConfig
from probability import expected_value, standard_deviation, variance


@dataclass
class InputSummary:
    name: str
    n: int
    sample_mean: float
    sample_variance: float
    sample_sd: float
    assumed_mean: float | None
    note: str


def config_input_notes(config: SimulationConfig) -> list[str]:
    return [
        "All NAJDA inputs are synthetic modeller assumptions.",
        "They are not fitted to real hospital, ambulance, or patient data.",
        f"Patient count = {config.patient_count} (finite calling population from one incident).",
        f"Priority PMF = {config.priority_pmf}.",
        f"Required-service PMF = {config.service_pmf}.",
        f"Interarrival distribution = {config.arrival_distribution.kind} {config.arrival_distribution.params}.",
        f"Triage time = {config.triage_time.kind} {config.triage_time.params}.",
        f"Treatment time = {config.treatment_time.kind} {config.treatment_time.params}.",
        f"Horizon = {config.horizon_minutes} simulated minutes.",
        f"Seed = {config.seed}.",
    ]


def summarise_generated_variates(
    name: str,
    samples: list[float],
    assumed_mean: float | None = None,
) -> InputSummary:
    return InputSummary(
        name=name,
        n=len(samples),
        sample_mean=expected_value(samples) if samples else 0.0,
        sample_variance=variance(samples) if samples else 0.0,
        sample_sd=standard_deviation(samples) if samples else 0.0,
        assumed_mean=assumed_mean,
        note="Summary of synthetic generated values, not real operational data.",
    )


def exponential_gof_pvalue(samples: list[float], assumed_mean: float) -> float:
    """
    Kolmogorov-Smirnov p-value versus the assumed Exp(mean) distribution.

    This demonstrates a goodness-of-fit *method* on synthetic numbers.
    It does not validate the model against a real emergency department.
    """
    if len(samples) < 5:
        return float("nan")
    result = stats.kstest(np.array(samples), "expon", args=(0, assumed_mean))
    return float(result.pvalue)
