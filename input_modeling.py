"""
Input modeling for synthetic NAJDA experiments.

This module keeps modeller assumptions separate from generated sample summaries.
It demonstrates goodness-of-fit diagnostics on synthetic samples without
claiming that any parameter was estimated from real emergency-service data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

import numpy as np
from scipy import stats

from config import DistributionSpec, SimulationConfig
from probability import cdf


@dataclass(frozen=True)
class InputAssumption:
    """Document one synthetic input assumption and where its parameters live."""

    name: str
    distribution: str
    parameters: dict[str, Any]
    rationale: str
    parameter_source: str
    data_origin: str = "Synthetic modeller assumption; not fitted to measured operational data."


@dataclass
class InputSummary:
    """Descriptive statistics for one generated input sample."""

    name: str
    n: int
    sample_mean: float | None
    sample_variance: float | None
    sample_sd: float | None
    assumed_mean: float | None
    note: str


def _validated_samples(samples: Iterable[float]) -> np.ndarray:
    """Convert a one-dimensional iterable to finite floats without coercing strings."""
    if samples is None or isinstance(samples, (str, bytes)):
        raise ValueError("samples must be a one-dimensional iterable of finite numbers.")

    try:
        raw_values = list(samples)
    except TypeError as error:
        raise ValueError(
            "samples must be a one-dimensional iterable of finite numbers."
        ) from error

    numeric_values: list[float] = []
    for index, value in enumerate(raw_values):
        if (
            isinstance(value, (bool, np.bool_))
            or not isinstance(value, (int, float, np.integer, np.floating))
        ):
            raise ValueError(f"samples[{index}] must be numeric.")
        numeric_value = float(value)
        if not np.isfinite(numeric_value):
            raise ValueError(f"samples[{index}] must be finite.")
        numeric_values.append(numeric_value)

    return np.asarray(numeric_values, dtype=float)


def describe_input_assumptions(config: SimulationConfig) -> list[InputAssumption]:
    """
    Explain the model's stochastic inputs, rationale, and configuration source.

    All listed values come from the supplied SimulationConfig. They are
    transparent synthetic assumptions, not observations or fitted estimates.
    """
    if not isinstance(config, SimulationConfig):
        raise ValueError("config must be a SimulationConfig.")

    return [
        InputAssumption(
            name="Patient interarrival time",
            distribution=config.arrival_distribution.kind,
            parameters=dict(config.arrival_distribution.params),
            rationale=(
                "Releases a finite incident population progressively after the "
                "incident report. The selected distribution is a replaceable "
                "baseline assumption, not a claim about real call arrivals."
            ),
            parameter_source="config.py: SimulationConfig.arrival_distribution",
        ),
        InputAssumption(
            name="Patient priority mix",
            distribution="Categorical PMF",
            parameters=dict(config.priority_pmf),
            rationale=(
                "Creates a controllable synthetic mix for testing priority-based "
                "dispatch and queue ordering. These labels are operational inputs, "
                "not clinical triage assessments."
            ),
            parameter_source="config.py: SimulationConfig.priority_pmf",
        ),
        InputAssumption(
            name="Required hospital service mix",
            distribution="Categorical PMF",
            parameters=dict(config.service_pmf),
            rationale=(
                "Creates a synthetic mix of required hospital service categories "
                "so allocation eligibility and hospital capabilities can be tested."
            ),
            parameter_source="config.py: SimulationConfig.service_pmf",
        ),
        InputAssumption(
            name="Triage service time",
            distribution=config.triage_time.kind,
            parameters=dict(config.triage_time.params),
            rationale=(
                "Provides a simple stochastic baseline for the initial assessment "
                "stage. It can be replaced when authorized measured observations "
                "become available."
            ),
            parameter_source="config.py: SimulationConfig.triage_time",
        ),
        InputAssumption(
            name="Emergency treatment time",
            distribution=config.treatment_time.kind,
            parameters=dict(config.treatment_time.params),
            rationale=(
                "Uses a bounded lower, most-likely, and upper duration assumption "
                "to represent uncertainty when no measured service-time sample "
                "is available."
            ),
            parameter_source="config.py: SimulationConfig.treatment_time",
        ),
        InputAssumption(
            name="Ambulance travel-time multiplier",
            distribution=config.travel_noise.kind,
            parameters=dict(config.travel_noise.params),
            rationale=(
                "Applies bounded stochastic variation to the deterministic "
                "distance-and-speed travel estimate; it does not use live traffic "
                "or a real road network."
            ),
            parameter_source="config.py: SimulationConfig.travel_noise",
        ),
    ]


def config_input_notes(config: SimulationConfig) -> list[str]:
    """Return readable documentation for all configured synthetic inputs."""
    notes = [
        "All NAJDA input values are synthetic modeller assumptions.",
        "These parameters are not fitted to real hospital, ambulance, or patient data.",
        "The parameter source for each input is the corresponding SimulationConfig field in config.py.",
    ]

    for assumption in describe_input_assumptions(config):
        notes.append(
            f"{assumption.name}: {assumption.distribution} "
            f"{assumption.parameters}."
        )
        notes.append(f"Reason: {assumption.rationale}")
        notes.append(f"Parameter source: {assumption.parameter_source}.")
        notes.append(f"Data origin: {assumption.data_origin}")

    return notes


def summarise_generated_variates(
    name: str,
    samples: Iterable[float],
    assumed_mean: float | None = None,
) -> InputSummary:
    """
    Summarise a generated sample without inventing statistics for small samples.

    With no observations, all sample statistics are None. With exactly one
    observation, the mean is defined but sample variance and sample SD are not.
    """
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name must be non-empty text.")

    if assumed_mean is not None:
        if (
            isinstance(assumed_mean, (bool, np.bool_))
            or not isinstance(assumed_mean, (int, float, np.integer, np.floating))
            or not np.isfinite(float(assumed_mean))
        ):
            raise ValueError("assumed_mean must be a finite number or None.")
        assumed_mean = float(assumed_mean)

    values = _validated_samples(samples)
    sample_count = int(values.size)

    if sample_count == 0:
        sample_mean = None
        sample_variance = None
        sample_sd = None
    else:
        sample_mean = float(np.mean(values))
        if sample_count < 2:
            sample_variance = None
            sample_sd = None
        else:
            sample_variance = float(np.var(values, ddof=1))
            sample_sd = float(np.sqrt(sample_variance))

    return InputSummary(
        name=name.strip(),
        n=sample_count,
        sample_mean=sample_mean,
        sample_variance=sample_variance,
        sample_sd=sample_sd,
        assumed_mean=assumed_mean,
        note=(
            "Descriptive summary of synthetic generated inputs; these are "
            "not measured real-world data or operational observations."
        ),
    )


def continuous_distribution_gof_pvalue(
    samples: Iterable[float],
    spec: DistributionSpec,
) -> float | None:
    """
    Demonstrate a one-sample Kolmogorov-Smirnov diagnostic for a fixed continuous
    distribution assumption.

    Returns None for fewer than five observations. Parameters are taken from
    the supplied model specification, not estimated from the same sample.
    This is a synthetic-method demonstration, not real-world validation.
    """
    if not isinstance(spec, DistributionSpec):
        raise ValueError("spec must be a DistributionSpec.")

    if spec.kind.lower() in {
        "bernoulli",
        "binomial",
        "deterministic",
        "geometric",
        "poisson",
    }:
        raise ValueError(
            "Kolmogorov-Smirnov goodness-of-fit in this module requires a continuous distribution."
        )

    values = _validated_samples(samples)
    if values.size < 5:
        return None

    # SciPy supplies sorted sample arrays to a callable CDF; adapt the scalar
    # probability.cdf helper while preserving the shape expected by SciPy.
    def vectorized_cdf(query_values):
        query_array = np.asarray(query_values, dtype=float)
        flat_probabilities = [
            cdf(spec, float(value)) for value in query_array.reshape(-1)
        ]
        return np.asarray(flat_probabilities, dtype=float).reshape(query_array.shape)

    result = stats.kstest(values, vectorized_cdf)
    return float(result.pvalue)


def exponential_gof_pvalue(
    samples: Iterable[float],
    assumed_mean: float,
) -> float | None:
    """
    Run a KS diagnostic against Exp(assumed_mean), using the fixed configured mean.

    Fewer than five observations returns None. The parameter is not estimated
    from the sample, and the diagnostic is not evidence of fit to real hospitals.
    """
    spec = DistributionSpec("exponential", {"mean": assumed_mean})
    return continuous_distribution_gof_pvalue(samples, spec)
