from config import DistributionSpec
from probability import (
    expected_value,
    sample_categorical,
    sample_distribution,
    standard_deviation,
    validate_pmf,
    variance,
)
from random_generator import RandomStreams
import pytest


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


def test_sample_mean_near_exponential_mean():
    rng = RandomStreams(99).stream("arrivals")
    spec = DistributionSpec("exponential", {"mean": 4.0})
    samples = [sample_distribution(rng, spec) for _ in range(4000)]
    assert abs(expected_value(samples) - 4.0) < 0.4
    assert variance(samples) > 0
    assert standard_deviation(samples) > 0
