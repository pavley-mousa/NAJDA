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


def test_sample_mean_near_exponential_mean():
    rng = RandomStreams(99).stream("arrivals")
    spec = DistributionSpec("exponential", {"mean": 4.0})
    samples = [sample_distribution(rng, spec) for _ in range(4000)]
    assert abs(expected_value(samples) - 4.0) < 0.4
    assert variance(samples) > 0
    assert standard_deviation(samples) > 0
