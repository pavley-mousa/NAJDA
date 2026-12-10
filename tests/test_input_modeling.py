import numpy as np
import pytest

from config import DistributionSpec, default_config
from input_modeling import (
    config_input_notes,
    continuous_distribution_gof_pvalue,
    describe_input_assumptions,
    exponential_gof_pvalue,
    summarise_generated_variates,
)
from random_generator import RandomStreams


def test_input_assumptions_document_reason_and_parameter_source():
    assumptions = describe_input_assumptions(default_config())

    assert len(assumptions) == 6
    for assumption in assumptions:
        assert assumption.name
        assert assumption.distribution
        assert assumption.parameters
        assert assumption.rationale
        assert assumption.parameter_source.startswith("config.py:")
        assert "Synthetic modeller assumption" in assumption.data_origin

    names = {assumption.name for assumption in assumptions}
    assert "Patient interarrival time" in names
    assert "Patient priority mix" in names
    assert "Required hospital service mix" in names
    assert "Triage service time" in names
    assert "Emergency treatment time" in names
    assert "Ambulance travel-time multiplier" in names


def test_config_input_notes_keep_assumptions_separate_from_real_data():
    notes = config_input_notes(default_config())
    joined_notes = "\n".join(notes)

    assert "synthetic modeller assumptions" in joined_notes.lower()
    assert "not fitted to real" in joined_notes.lower()
    assert "Reason:" in joined_notes
    assert "Parameter source:" in joined_notes


def test_input_assumptions_reflect_custom_configuration_values():
    config = default_config()
    config.arrival_distribution = DistributionSpec(
        "uniform", {"low": 2.0, "high": 5.0}
    )

    arrival_assumption = next(
        item
        for item in describe_input_assumptions(config)
        if item.name == "Patient interarrival time"
    )

    assert arrival_assumption.distribution == "uniform"
    assert arrival_assumption.parameters == {"low": 2.0, "high": 5.0}


def test_empty_input_sample_does_not_invent_zero_statistics():
    summary = summarise_generated_variates(
        name="empty input",
        samples=[],
        assumed_mean=3.0,
    )

    assert summary.n == 0
    assert summary.sample_mean is None
    assert summary.sample_variance is None
    assert summary.sample_sd is None
    assert summary.assumed_mean == 3.0
    assert "not measured real-world data" in summary.note


def test_single_observation_has_mean_but_no_sample_variance_or_sd():
    summary = summarise_generated_variates("one observation", [7.5])

    assert summary.n == 1
    assert summary.sample_mean == pytest.approx(7.5)
    assert summary.sample_variance is None
    assert summary.sample_sd is None


def test_multi_observation_summary_calculates_sample_statistics():
    summary = summarise_generated_variates(
        name="triage time",
        samples=[1.0, 2.0, 3.0],
        assumed_mean=2.5,
    )

    assert summary.n == 3
    assert summary.sample_mean == pytest.approx(2.0)
    assert summary.sample_variance == pytest.approx(1.0)
    assert summary.sample_sd == pytest.approx(1.0)
    assert summary.assumed_mean == pytest.approx(2.5)


@pytest.mark.parametrize("invalid_name", ["", "   ", None, 123])
def test_input_summary_rejects_invalid_names(invalid_name):
    with pytest.raises(ValueError, match="name"):
        summarise_generated_variates(invalid_name, [1.0, 2.0])


@pytest.mark.parametrize(
    "invalid_samples",
    [
        [float("nan"), 1.0],
        [float("inf"), 1.0],
        [-float("inf"), 1.0],
        [True, 1.0],
        ["2.0", 1.0],
        [[1.0, 2.0]],
    ],
)
def test_input_summary_rejects_invalid_sample_values(invalid_samples):
    with pytest.raises(ValueError):
        summarise_generated_variates("invalid", invalid_samples)


@pytest.mark.parametrize(
    "invalid_assumed_mean",
    [float("nan"), float("inf"), -float("inf"), True, "2.0"],
)
def test_input_summary_rejects_invalid_assumed_mean(invalid_assumed_mean):
    with pytest.raises(ValueError, match="assumed_mean"):
        summarise_generated_variates(
            "triage time",
            [1.0, 2.0],
            assumed_mean=invalid_assumed_mean,
        )


def test_exponential_gof_returns_none_for_fewer_than_five_observations():
    assert exponential_gof_pvalue([1.0, 2.0, 3.0, 4.0], 2.0) is None


def test_exponential_gof_returns_valid_pvalue_for_synthetic_sample():
    rng = RandomStreams(seed=9001).stream("exponential_gof")
    samples = rng.exponential(scale=2.0, size=1000)

    p_value = exponential_gof_pvalue(samples, assumed_mean=2.0)

    assert p_value is not None
    assert 0.0 <= p_value <= 1.0


def test_general_continuous_gof_supports_uniform_distribution():
    rng = RandomStreams(seed=9002).stream("uniform_gof")
    spec = DistributionSpec("uniform", {"low": 2.0, "high": 5.0})
    samples = [float(value) for value in rng.uniform(2.0, 5.0, size=1000)]

    p_value = continuous_distribution_gof_pvalue(samples, spec)

    assert p_value is not None
    assert 0.0 <= p_value <= 1.0


def test_continuous_gof_returns_none_for_small_samples():
    spec = DistributionSpec("normal", {"mean": 0.0, "sd": 1.0})

    assert continuous_distribution_gof_pvalue([0.1, -0.2, 0.3, 0.4], spec) is None


def test_continuous_gof_rejects_discrete_distributions():
    spec = DistributionSpec("poisson", {"lam": 2.0})

    with pytest.raises(ValueError, match="continuous distribution"):
        continuous_distribution_gof_pvalue([0, 1, 2, 3, 4], spec)


@pytest.mark.parametrize(
    "invalid_samples",
    [
        [float("nan"), 1.0, 2.0, 3.0, 4.0],
        [float("inf"), 1.0, 2.0, 3.0, 4.0],
        [True, 1.0, 2.0, 3.0, 4.0],
        ["1.0", 1.0, 2.0, 3.0, 4.0],
    ],
)
def test_gof_rejects_invalid_sample_values(invalid_samples):
    with pytest.raises(ValueError):
        exponential_gof_pvalue(invalid_samples, assumed_mean=2.0)


@pytest.mark.parametrize(
    "invalid_mean",
    [0.0, -1.0, float("nan"), float("inf"), True],
)
def test_exponential_gof_rejects_invalid_assumed_mean(invalid_mean):
    with pytest.raises(ValueError):
        exponential_gof_pvalue([1.0, 2.0, 3.0, 4.0, 5.0], invalid_mean)
