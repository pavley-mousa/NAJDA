"""
Probability helpers used as simulation inputs.

What: sample discrete and continuous variates, and compute mean/variance.
Why: patient mix, travel noise, and service times are random experiments.
Course: Chapter 2 (PMF, PDF, expectation, variance) and Chapter 5 (variates).

Assumptions: parameters are chosen by the modeller. They are not fitted to
real hospital records.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from config import DistributionSpec


def validate_pmf(pmf: dict[str, float]) -> None:
    """Validate a categorical probability mass function."""
    if not isinstance(pmf, dict) or not pmf:
        raise ValueError("PMF must be a non-empty dictionary.")

    probability_values: list[float] = []

    for label, probability in pmf.items():
        # Category names must be usable labels for the simulation.
        if not isinstance(label, str) or not label.strip():
            raise ValueError("PMF category labels must be non-empty strings.")

        # Reject booleans, non-numeric values, NaN, and infinities explicitly.
        if (
            isinstance(probability, (bool, np.bool_))
            or not isinstance(probability, (int, float, np.integer, np.floating))
        ):
            raise ValueError(f"PMF probability for {label!r} must be numeric.")

        numeric_probability = float(probability)
        if not math.isfinite(numeric_probability):
            raise ValueError(f"PMF probability for {label!r} must be finite.")
        if not 0.0 <= numeric_probability <= 1.0:
            raise ValueError(
                f"PMF probability for {label!r} must be between 0 and 1."
            )

        probability_values.append(numeric_probability)

    total_probability = sum(probability_values)
    if not math.isclose(total_probability, 1.0, rel_tol=0.0, abs_tol=1e-8):
        raise ValueError(f"PMF must sum to 1, got {total_probability}.")


def sample_categorical(rng: np.random.Generator, pmf: dict[str, float]) -> str:
    """Draw one category from a discrete PMF."""
    validate_pmf(pmf)
    labels = list(pmf.keys())
    probs = np.array([pmf[k] for k in labels], dtype=float)
    return str(rng.choice(labels, p=probs))


def sample_distribution(rng: np.random.Generator, spec: DistributionSpec) -> float:
    """Generate one random variate from a documented input distribution."""
    kind = spec.kind.lower()
    p = spec.params
    if kind == "deterministic":
        return float(p["value"])
    if kind == "bernoulli":
        return float(rng.binomial(n=1, p=float(p["p"])))
    if kind == "binomial":
        return float(rng.binomial(n=int(p["n"]), p=float(p["p"])))
    if kind == "poisson":
        return float(rng.poisson(lam=float(p["lam"])))
    if kind == "geometric":
        # NumPy's geometric distribution counts trials starting at one.
        return float(rng.geometric(p=float(p["p"])))
    if kind == "exponential":
        mean = float(p["mean"])
        if mean <= 0:
            raise ValueError("exponential mean must be positive.")
        # NumPy scale = mean = 1/lambda.
        return float(rng.exponential(mean))
    if kind == "uniform":
        return float(rng.uniform(float(p["low"]), float(p["high"])))
    if kind == "triangular":
        return float(rng.triangular(float(p["low"]), float(p["mode"]), float(p["high"])))
    if kind == "normal":
        value = float(rng.normal(float(p["mean"]), float(p["sd"])))
        return max(value, float(p.get("min", 0.0)))
    raise ValueError(f"Unsupported distribution kind {spec.kind!r}.")


def expected_value(samples: list[float]) -> float:
    if not samples:
        raise ValueError("Cannot compute the mean of an empty list.")
    return float(np.mean(samples))


def variance(samples: list[float], ddof: int = 1) -> float:
    if len(samples) < 2:
        return 0.0
    return float(np.var(samples, ddof=ddof))


def standard_deviation(samples: list[float], ddof: int = 1) -> float:
    return math.sqrt(variance(samples, ddof=ddof))


def exponential_pdf(x: float, mean: float) -> float:
    if mean <= 0:
        raise ValueError("mean must be positive.")
    rate = 1.0 / mean
    return float(stats.expon.pdf(x, scale=mean)) if x >= 0 else 0.0


def exponential_cdf(x: float, mean: float) -> float:
    if mean <= 0:
        raise ValueError("mean must be positive.")
    return float(stats.expon.cdf(x, scale=mean))


def theoretical_exponential_mean(mean: float) -> float:
    return float(mean)


def theoretical_exponential_variance(mean: float) -> float:
    return float(mean**2)
