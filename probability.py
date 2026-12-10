"""
Probability helpers used by the NAJDA simulation.

The module provides random variate generation, PMF/PDF/CDF evaluation, and
theoretical and sample summary statistics. All distribution parameters are
model assumptions, not fitted real-hospital observations.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from config import DistributionSpec


_DISCRETE_KINDS = {
    "bernoulli",
    "binomial",
    "deterministic",
    "geometric",
    "poisson",
}
_CONTINUOUS_KINDS = {
    "exponential",
    "normal",
    "triangular",
    "uniform",
}


def _validate_numeric_value(value: float, name: str = "value") -> float:
    """Return a finite float and reject bools or non-numeric inputs."""
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, (int, float, np.integer, np.floating))
    ):
        raise ValueError(f"{name} must be a finite number.")

    numeric_value = float(value)
    if not math.isfinite(numeric_value):
        raise ValueError(f"{name} must be a finite number.")
    return numeric_value


def _normal_distribution(spec: DistributionSpec):
    """Build the normal or lower-truncated normal distribution for a spec."""
    parameters = spec.params
    mean = float(parameters["mean"])
    standard_deviation_value = float(parameters["sd"])

    if "min" not in parameters:
        return stats.norm(loc=mean, scale=standard_deviation_value)

    lower_bound = float(parameters["min"])
    standardized_lower_bound = (lower_bound - mean) / standard_deviation_value
    return stats.truncnorm(
        a=standardized_lower_bound,
        b=np.inf,
        loc=mean,
        scale=standard_deviation_value,
    )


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
    probabilities = np.array([pmf[label] for label in labels], dtype=float)
    return str(rng.choice(labels, p=probabilities))


def sample_distribution(rng: np.random.Generator, spec: DistributionSpec) -> float:
    """Generate one random variate from a documented input distribution."""
    kind = spec.kind.lower()
    parameters = spec.params

    if kind == "deterministic":
        return float(parameters["value"])
    if kind == "bernoulli":
        return float(rng.binomial(n=1, p=float(parameters["p"])))
    if kind == "binomial":
        return float(
            rng.binomial(n=int(parameters["n"]), p=float(parameters["p"]))
        )
    if kind == "poisson":
        return float(rng.poisson(lam=float(parameters["lam"])))
    if kind == "geometric":
        # NumPy's geometric distribution counts trials starting at one.
        return float(rng.geometric(p=float(parameters["p"])))
    if kind == "exponential":
        return float(rng.exponential(scale=float(parameters["mean"])))
    if kind == "uniform":
        return float(
            rng.uniform(
                low=float(parameters["low"]),
                high=float(parameters["high"]),
            )
        )
    if kind == "triangular":
        return float(
            rng.triangular(
                left=float(parameters["low"]),
                mode=float(parameters["mode"]),
                right=float(parameters["high"]),
            )
        )
    if kind == "normal":
        # An ordinary normal distribution has support over the whole real line.
        if "min" not in parameters:
            return float(
                rng.normal(
                    loc=float(parameters["mean"]),
                    scale=float(parameters["sd"]),
                )
            )

        # With min supplied, sample from the conditional lower-truncated normal.
        return float(_normal_distribution(spec).rvs(random_state=rng))

    raise ValueError(f"Unsupported distribution kind {spec.kind!r}.")


def pmf(spec: DistributionSpec, value: float) -> float:
    """Evaluate P(X=value) for a discrete distribution."""
    x = _validate_numeric_value(value)

    if spec.kind.lower() == "deterministic":
        return 1.0 if x == float(spec.params["value"]) else 0.0
    if spec.kind.lower() == "bernoulli":
        return float(stats.bernoulli.pmf(x, p=float(spec.params["p"])))
    if spec.kind.lower() == "binomial":
        return float(
            stats.binom.pmf(
                x,
                n=int(spec.params["n"]),
                p=float(spec.params["p"]),
            )
        )
    if spec.kind.lower() == "poisson":
        return float(stats.poisson.pmf(x, mu=float(spec.params["lam"])))
    if spec.kind.lower() == "geometric":
        return float(stats.geom.pmf(x, p=float(spec.params["p"])))

    raise ValueError(f"PMF is only defined here for discrete distributions, not {spec.kind!r}.")


def pdf(spec: DistributionSpec, value: float) -> float:
    """Evaluate the probability density function of a continuous distribution."""
    x = _validate_numeric_value(value)
    kind = spec.kind.lower()
    parameters = spec.params

    if kind == "uniform":
        return float(
            stats.uniform.pdf(
                x,
                loc=float(parameters["low"]),
                scale=float(parameters["high"]) - float(parameters["low"]),
            )
        )
    if kind == "exponential":
        return float(stats.expon.pdf(x, scale=float(parameters["mean"])))
    if kind == "triangular":
        low = float(parameters["low"])
        high = float(parameters["high"])
        mode = float(parameters["mode"])
        shape = (mode - low) / (high - low)
        return float(stats.triang.pdf(x, c=shape, loc=low, scale=high - low))
    if kind == "normal":
        return float(_normal_distribution(spec).pdf(x))

    raise ValueError(f"PDF is only defined here for continuous distributions, not {spec.kind!r}.")


def cdf(spec: DistributionSpec, value: float) -> float:
    """Evaluate the cumulative probability P(X<=value)."""
    x = _validate_numeric_value(value)
    kind = spec.kind.lower()
    parameters = spec.params

    if kind == "deterministic":
        return 0.0 if x < float(parameters["value"]) else 1.0
    if kind == "bernoulli":
        return float(stats.bernoulli.cdf(x, p=float(parameters["p"])))
    if kind == "binomial":
        return float(
            stats.binom.cdf(
                x,
                n=int(parameters["n"]),
                p=float(parameters["p"]),
            )
        )
    if kind == "poisson":
        return float(stats.poisson.cdf(x, mu=float(parameters["lam"])))
    if kind == "geometric":
        return float(stats.geom.cdf(x, p=float(parameters["p"])))
    if kind == "uniform":
        return float(
            stats.uniform.cdf(
                x,
                loc=float(parameters["low"]),
                scale=float(parameters["high"]) - float(parameters["low"]),
            )
        )
    if kind == "exponential":
        return float(stats.expon.cdf(x, scale=float(parameters["mean"])))
    if kind == "triangular":
        low = float(parameters["low"])
        high = float(parameters["high"])
        mode = float(parameters["mode"])
        shape = (mode - low) / (high - low)
        return float(stats.triang.cdf(x, c=shape, loc=low, scale=high - low))
    if kind == "normal":
        return float(_normal_distribution(spec).cdf(x))

    raise ValueError(f"Unsupported distribution kind {spec.kind!r}.")


def expected_value(samples: list[float]) -> float:
    """Calculate the arithmetic mean of an observed sample."""
    if not samples:
        raise ValueError("Cannot compute the mean of an empty list.")
    return float(np.mean(samples))


def variance(samples: list[float], ddof: int = 1) -> float:
    """Calculate sample variance (ddof=1) or population variance (ddof=0)."""
    if not isinstance(ddof, int) or isinstance(ddof, bool) or ddof < 0:
        raise ValueError("ddof must be a non-negative integer.")
    if len(samples) <= ddof:
        raise ValueError("Not enough observations for the requested variance ddof.")
    return float(np.var(samples, ddof=ddof))


def standard_deviation(samples: list[float], ddof: int = 1) -> float:
    """Calculate the standard deviation of an observed sample."""
    return math.sqrt(variance(samples, ddof=ddof))


def theoretical_mean(spec: DistributionSpec) -> float:
    """Return the exact expected value E[X] for a supported distribution."""
    kind = spec.kind.lower()
    parameters = spec.params

    if kind == "deterministic":
        return float(parameters["value"])
    if kind == "bernoulli":
        return float(parameters["p"])
    if kind == "binomial":
        return float(parameters["n"] * parameters["p"])
    if kind == "poisson":
        return float(parameters["lam"])
    if kind == "geometric":
        # Geometric counts trials up to and including the first success.
        return float(1.0 / parameters["p"])
    if kind == "exponential":
        return float(parameters["mean"])
    if kind == "uniform":
        return float((parameters["low"] + parameters["high"]) / 2.0)
    if kind == "triangular":
        return float(
            (parameters["low"] + parameters["mode"] + parameters["high"]) / 3.0
        )
    if kind == "normal":
        return float(_normal_distribution(spec).mean())

    raise ValueError(f"Unsupported distribution kind {spec.kind!r}.")


def theoretical_variance(spec: DistributionSpec) -> float:
    """Return the exact variance Var(X) for a supported distribution."""
    kind = spec.kind.lower()
    parameters = spec.params

    if kind == "deterministic":
        return 0.0
    if kind == "bernoulli":
        probability = float(parameters["p"])
        return probability * (1.0 - probability)
    if kind == "binomial":
        trials = int(parameters["n"])
        probability = float(parameters["p"])
        return float(trials * probability * (1.0 - probability))
    if kind == "poisson":
        return float(parameters["lam"])
    if kind == "geometric":
        probability = float(parameters["p"])
        return float((1.0 - probability) / probability**2)
    if kind == "exponential":
        return float(parameters["mean"] ** 2)
    if kind == "uniform":
        width = float(parameters["high"] - parameters["low"])
        return width**2 / 12.0
    if kind == "triangular":
        low = float(parameters["low"])
        mode = float(parameters["mode"])
        high = float(parameters["high"])
        return float(
            (low**2 + mode**2 + high**2 - low * mode - low * high - mode * high)
            / 18.0
        )
    if kind == "normal":
        return float(_normal_distribution(spec).var())

    raise ValueError(f"Unsupported distribution kind {spec.kind!r}.")


# Backwards-compatible helpers retained for existing callers.
def exponential_pdf(x: float, mean: float) -> float:
    """Evaluate the exponential PDF using its mean parameterization."""
    return pdf(DistributionSpec("exponential", {"mean": mean}), x)


def exponential_cdf(x: float, mean: float) -> float:
    """Evaluate the exponential CDF using its mean parameterization."""
    return cdf(DistributionSpec("exponential", {"mean": mean}), x)


def theoretical_exponential_mean(mean: float) -> float:
    """Return the theoretical mean of an exponential distribution."""
    return theoretical_mean(DistributionSpec("exponential", {"mean": mean}))


def theoretical_exponential_variance(mean: float) -> float:
    """Return the theoretical variance of an exponential distribution."""
    return theoretical_variance(DistributionSpec("exponential", {"mean": mean}))
