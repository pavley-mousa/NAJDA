from math import exp, pi, sqrt

import pytest

from config import DistributionSpec
from probability import (
    cdf,
    expected_value,
    pdf,
    pmf,
    sample_categorical,
    sample_distribution,
    standard_deviation,
    theoretical_mean,
    theoretical_variance,
    validate_pmf,
    variance,
)
from random_generator import RandomStreams


def test_pmf_must_sum_to_one():
    with pytest.raises(ValueError):
        validate_pmf({"a": 0.2, "b": 0.2})


@pytest.mark.parametrize(
    "invalid_pmf",
    [
        {},
        {"a": -0.1, "b": 1.1},
        {"a": float("nan"), "b": 0.0},
        {"a": float("inf"), "b": 0.0},
        {"a": True},
        {"": 1.0},
        {1: 1.0},
        {"a": "1.0"},
    ],
)
def test_invalid_pmf_is_rejected(invalid_pmf):
    with pytest.raises(ValueError):
        validate_pmf(invalid_pmf)


def test_seed_reproducibility():
    a = RandomStreams(42)
    b = RandomStreams(42)
    spec = DistributionSpec("exponential", {"mean": 3.0})
    first = [sample_distribution(a.stream("service"), spec) for _ in range(5)]
    second = [sample_distribution(b.stream("service"), spec) for _ in range(5)]
    assert first == second


def test_separate_streams_differ():
    rng = RandomStreams(1)
    u1 = rng.uniform("travel")
    u2 = rng.uniform("service")
    assert u1 != u2


def test_categorical_only_returns_labels():
    rng = RandomStreams(0).stream("patient_attributes")
    pmf = {"critical": 0.2, "high": 0.3, "normal": 0.5}
    samples = [sample_categorical(rng, pmf) for _ in range(200)]
    assert set(samples) <= set(pmf)


@pytest.mark.parametrize(
    "spec",
    [
        DistributionSpec("bernoulli", {"p": 0.0}),
        DistributionSpec("bernoulli", {"p": 1.0}),
        DistributionSpec("binomial", {"n": 0, "p": 0.5}),
        DistributionSpec("binomial", {"n": 8, "p": 1.0}),
        DistributionSpec("poisson", {"lam": 0.0}),
        DistributionSpec("geometric", {"p": 1.0}),
    ],
)
def test_discrete_distribution_boundary_parameters_are_valid(spec):
    # Boundary values are mathematically valid for these distributions.
    assert isinstance(spec, DistributionSpec)


@pytest.mark.parametrize(
    "kind,params",
    [
        ("bernoulli", {}),
        ("bernoulli", {"p": -0.1}),
        ("bernoulli", {"p": 1.1}),
        ("binomial", {"p": 0.5}),
        ("binomial", {"n": -1, "p": 0.5}),
        ("binomial", {"n": 2.5, "p": 0.5}),
        ("binomial", {"n": 5, "p": -0.1}),
        ("binomial", {"n": 5, "p": 1.1}),
        ("poisson", {}),
        ("poisson", {"lam": -0.1}),
        ("geometric", {}),
        ("geometric", {"p": 0.0}),
        ("geometric", {"p": -0.1}),
        ("geometric", {"p": 1.1}),
    ],
)
def test_invalid_discrete_distribution_parameters_are_rejected(kind, params):
    with pytest.raises(ValueError):
        DistributionSpec(kind, params)


@pytest.mark.parametrize(
    "kind,params,allowed_values",
    [
        ("bernoulli", {"p": 0.35}, {0.0, 1.0}),
        ("binomial", {"n": 7, "p": 0.4}, set(range(8))),
    ],
)
def test_binary_distributions_generate_values_in_their_support(kind, params, allowed_values):
    rng = RandomStreams(seed=2026).stream(kind)
    spec = DistributionSpec(kind, params)

    samples = [sample_distribution(rng, spec) for _ in range(1000)]

    assert set(samples) <= allowed_values


@pytest.mark.parametrize(
    "kind,params,minimum",
    [
        ("poisson", {"lam": 3.5}, 0.0),
        ("geometric", {"p": 0.25}, 1.0),
    ],
)
def test_count_distributions_generate_non_negative_integer_values(kind, params, minimum):
    rng = RandomStreams(seed=2027).stream(kind)
    spec = DistributionSpec(kind, params)

    samples = [sample_distribution(rng, spec) for _ in range(1000)]

    assert all(value >= minimum and value.is_integer() for value in samples)


@pytest.mark.parametrize(
    "kind,params,theoretical_mean,tolerance",
    [
        ("bernoulli", {"p": 0.3}, 0.3, 0.025),
        ("binomial", {"n": 8, "p": 0.3}, 2.4, 0.06),
        ("poisson", {"lam": 4.0}, 4.0, 0.10),
        ("geometric", {"p": 0.25}, 4.0, 0.20),
    ],
)
def test_discrete_sample_mean_matches_theoretical_mean(
    kind, params, theoretical_mean, tolerance
):
    rng = RandomStreams(seed=2028).stream(kind)
    spec = DistributionSpec(kind, params)

    samples = [sample_distribution(rng, spec) for _ in range(10_000)]

    assert abs(expected_value(samples) - theoretical_mean) < tolerance


@pytest.mark.parametrize(
    "spec,expected_mean,expected_variance",
    [
        (DistributionSpec("deterministic", {"value": 4.0}), 4.0, 0.0),
        (DistributionSpec("bernoulli", {"p": 0.3}), 0.3, 0.21),
        (DistributionSpec("binomial", {"n": 8, "p": 0.25}), 2.0, 1.5),
        (DistributionSpec("poisson", {"lam": 4.0}), 4.0, 4.0),
        (DistributionSpec("geometric", {"p": 0.25}), 4.0, 12.0),
        (DistributionSpec("uniform", {"low": 2.0, "high": 8.0}), 5.0, 3.0),
        (DistributionSpec("exponential", {"mean": 3.0}), 3.0, 9.0),
        (DistributionSpec("triangular", {"low": 0.0, "mode": 3.0, "high": 6.0}), 3.0, 1.5),
        (DistributionSpec("normal", {"mean": 5.0, "sd": 2.0}), 5.0, 4.0),
    ],
)
def test_theoretical_mean_and_variance(spec, expected_mean, expected_variance):
    assert theoretical_mean(spec) == pytest.approx(expected_mean)
    assert theoretical_variance(spec) == pytest.approx(expected_variance)


def test_discrete_pmf_and_cdf_values():
    assert pmf(DistributionSpec("bernoulli", {"p": 0.3}), 1) == pytest.approx(0.3)
    assert cdf(DistributionSpec("bernoulli", {"p": 0.3}), 0) == pytest.approx(0.7)

    assert pmf(DistributionSpec("binomial", {"n": 4, "p": 0.5}), 2) == pytest.approx(0.375)

    assert pmf(DistributionSpec("poisson", {"lam": 2.0}), 3) == pytest.approx(
        (2.0**3) * exp(-2.0) / 6.0
    )
    assert cdf(DistributionSpec("poisson", {"lam": 2.0}), 0) == pytest.approx(exp(-2.0))

    assert pmf(DistributionSpec("geometric", {"p": 0.25}), 2) == pytest.approx(0.1875)
    assert cdf(DistributionSpec("geometric", {"p": 0.25}), 2) == pytest.approx(0.4375)

    deterministic = DistributionSpec("deterministic", {"value": 3.0})
    assert pmf(deterministic, 3) == 1.0
    assert cdf(deterministic, 2.99) == 0.0
    assert cdf(deterministic, 3.0) == 1.0


def test_continuous_pdf_and_cdf_values():
    uniform = DistributionSpec("uniform", {"low": 0.0, "high": 2.0})
    assert pdf(uniform, 1.0) == pytest.approx(0.5)
    assert cdf(uniform, 1.0) == pytest.approx(0.5)

    exponential = DistributionSpec("exponential", {"mean": 2.0})
    assert pdf(exponential, 2.0) == pytest.approx(exp(-1.0) / 2.0)
    assert cdf(exponential, 2.0) == pytest.approx(1.0 - exp(-1.0))

    triangular = DistributionSpec("triangular", {"low": 0.0, "mode": 1.0, "high": 2.0})
    assert pdf(triangular, 1.0) == pytest.approx(1.0)
    assert cdf(triangular, 1.0) == pytest.approx(0.5)

    normal = DistributionSpec("normal", {"mean": 0.0, "sd": 1.0})
    assert pdf(normal, 0.0) == pytest.approx(1.0 / sqrt(2.0 * pi))
    assert cdf(normal, 0.0) == pytest.approx(0.5)


@pytest.mark.parametrize(
    "kind,params,seed,mean_tolerance,variance_tolerance",
    [
        ("uniform", {"low": 2.0, "high": 8.0}, 510, 0.06, 0.12),
        ("exponential", {"mean": 3.0}, 511, 0.10, 0.55),
        ("triangular", {"low": 0.0, "mode": 3.0, "high": 6.0}, 512, 0.05, 0.10),
        ("normal", {"mean": 1.0, "sd": 2.0}, 513, 0.06, 0.12),
    ],
)
def test_continuous_samples_match_theoretical_mean_and_variance(
    kind, params, seed, mean_tolerance, variance_tolerance
):
    rng = RandomStreams(seed=seed).stream(f"continuous_{kind}")
    spec = DistributionSpec(kind, params)

    samples = [sample_distribution(rng, spec) for _ in range(12_000)]

    assert expected_value(samples) == pytest.approx(
        theoretical_mean(spec), abs=mean_tolerance
    )
    assert variance(samples, ddof=0) == pytest.approx(
        theoretical_variance(spec), abs=variance_tolerance
    )


def test_standard_normal_sampling_can_generate_negative_values():
    rng = RandomStreams(seed=314).stream("standard_normal")
    spec = DistributionSpec("normal", {"mean": 0.0, "sd": 1.0})

    samples = [sample_distribution(rng, spec) for _ in range(1000)]

    assert any(value < 0.0 for value in samples)
    assert any(value > 0.0 for value in samples)


def test_lower_truncated_normal_respects_bound_and_uses_adjusted_moments():
    rng = RandomStreams(seed=2718).stream("truncated_normal")
    spec = DistributionSpec("normal", {"mean": 0.0, "sd": 1.0, "min": 0.0})

    samples = [sample_distribution(rng, spec) for _ in range(20_000)]

    assert min(samples) >= 0.0
    assert expected_value(samples) == pytest.approx(theoretical_mean(spec), abs=0.03)
    assert variance(samples, ddof=0) == pytest.approx(
        theoretical_variance(spec), abs=0.03
    )
    assert theoretical_mean(spec) == pytest.approx(sqrt(2.0 / pi), abs=1e-6)


@pytest.mark.parametrize(
    "spec",
    [
        DistributionSpec("bernoulli", {"p": 0.5}),
        DistributionSpec("binomial", {"n": 4, "p": 0.5}),
        DistributionSpec("poisson", {"lam": 2.0}),
        DistributionSpec("geometric", {"p": 0.25}),
        DistributionSpec("deterministic", {"value": 2.0}),
    ],
)
def test_pdf_rejects_discrete_distributions(spec):
    with pytest.raises(ValueError, match="PDF"):
        pdf(spec, 1.0)


@pytest.mark.parametrize(
    "spec",
    [
        DistributionSpec("uniform", {"low": 0.0, "high": 1.0}),
        DistributionSpec("exponential", {"mean": 2.0}),
        DistributionSpec("triangular", {"low": 0.0, "mode": 0.5, "high": 1.0}),
        DistributionSpec("normal", {"mean": 0.0, "sd": 1.0}),
    ],
)
def test_pmf_rejects_continuous_distributions(spec):
    with pytest.raises(ValueError, match="PMF"):
        pmf(spec, 0.5)


@pytest.mark.parametrize("invalid_value", [float("nan"), float("inf"), -float("inf"), True, "1"])
def test_probability_functions_reject_invalid_evaluation_values(invalid_value):
    spec = DistributionSpec("normal", {"mean": 0.0, "sd": 1.0})
    with pytest.raises(ValueError, match="finite number"):
        pdf(spec, invalid_value)
    with pytest.raises(ValueError, match="finite number"):
        cdf(spec, invalid_value)


@pytest.mark.parametrize(
    "kind,params,seed,variance_tolerance",
    [
        ("bernoulli", {"p": 0.3}, 610, 0.015),
        ("binomial", {"n": 8, "p": 0.3}, 611, 0.08),
        ("poisson", {"lam": 4.0}, 612, 0.18),
        ("geometric", {"p": 0.25}, 613, 0.90),
    ],
)
def test_discrete_sample_variance_matches_theoretical_variance(
    kind, params, seed, variance_tolerance
):
    rng = RandomStreams(seed=seed).stream(f"discrete_variance_{kind}")
    spec = DistributionSpec(kind, params)

    samples = [sample_distribution(rng, spec) for _ in range(30_000)]

    assert variance(samples, ddof=0) == pytest.approx(
        theoretical_variance(spec), abs=variance_tolerance
    )


def test_sample_variance_uses_requested_degrees_of_freedom():
    observations = [1.0, 2.0, 3.0]

    assert variance(observations, ddof=0) == pytest.approx(2.0 / 3.0)
    assert variance(observations, ddof=1) == pytest.approx(1.0)
    assert standard_deviation(observations, ddof=1) == pytest.approx(1.0)


@pytest.mark.parametrize("observations,ddof", [([], 0), ([3.0], 1)])
def test_sample_variance_rejects_insufficient_observations(observations, ddof):
    with pytest.raises(ValueError, match="Not enough observations"):
        variance(observations, ddof=ddof)


def test_truncated_normal_pdf_and_cdf_match_lower_truncation():
    spec = DistributionSpec("normal", {"mean": 0.0, "sd": 1.0, "min": 0.0})

    assert pdf(spec, 0.0) == pytest.approx(sqrt(2.0 / pi))
    assert cdf(spec, 0.0) == pytest.approx(0.0)


def test_sample_mean_near_exponential_mean():
    rng = RandomStreams(99).stream("arrivals")
    spec = DistributionSpec("exponential", {"mean": 4.0})
    samples = [sample_distribution(rng, spec) for _ in range(4000)]
    assert abs(expected_value(samples) - 4.0) < 0.4
    assert variance(samples) > 0
    assert standard_deviation(samples) > 0
