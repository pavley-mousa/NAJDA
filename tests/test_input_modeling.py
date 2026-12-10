import numpy as np
import pytest

from config import DistributionSpec, default_config
from input_modeling import (
    config_input_notes,
    categorical_gof_pvalue,
    continuous_distribution_gof_pvalue,
    describe_fixed_inputs,
    describe_input_assumptions,
    exponential_gof_pvalue,
    summarise_generated_variates,
)
from probability import sample_distribution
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




def test_fixed_inputs_document_count_horizon_seed_and_resource_choices():
    fixed_inputs = describe_fixed_inputs(default_config())

    assert len(fixed_inputs) == 8
    by_name = {item.name: item for item in fixed_inputs}

    assert by_name["Finite patient population"].parameters["patient_count"] == 36
    assert by_name["Simulation observation horizon"].parameters["horizon_minutes"] == 120.0
    assert by_name["Experiment random seed"].parameters["seed"] == 42
    assert by_name["Ambulance fleet and movement baseline"].parameters["fleet_size"] == 6
    assert by_name["Hospital allocation policy"].parameters["allocation_strategy"] == "nearest_eligible"
    assert len(
        by_name["Hospital network and service capacities"].parameters["hospitals"]
    ) == 3
    assert len(
        by_name["Medical inventory policy"].parameters["items"]
    ) == 2

    for assumption in fixed_inputs:
        assert assumption.rationale
        assert assumption.parameter_source.startswith("config.py:")
        assert "Synthetic modeller assumption" in assumption.data_origin


def test_config_input_notes_include_stochastic_and_fixed_inputs():
    notes = config_input_notes(default_config())
    joined = "\n".join(notes).lower()

    assert "patient interarrival time" in joined
    assert "patient priority mix" in joined
    assert "finite patient population" in joined
    assert "simulation observation horizon" in joined
    assert "experiment random seed" in joined
    assert "hospital allocation policy" in joined
    assert "hospital network and service capacities" in joined
    assert "medical inventory policy" in joined


def test_categorical_chi_square_gof_accepts_priority_pmf():
    expected_pmf = {
        "critical": 0.20,
        "high": 0.35,
        "normal": 0.45,
    }
    samples = (
        ["critical"] * 200
        + ["high"] * 350
        + ["normal"] * 450
    )

    p_value = categorical_gof_pvalue(samples, expected_pmf)

    assert p_value == pytest.approx(1.0)


def test_categorical_chi_square_gof_accepts_service_pmf():
    expected_pmf = {
        "trauma": 0.40,
        "general": 0.35,
        "burns": 0.15,
        "pediatric": 0.10,
    }
    samples = (
        ["trauma"] * 400
        + ["general"] * 350
        + ["burns"] * 150
        + ["pediatric"] * 100
    )

    p_value = categorical_gof_pvalue(samples, expected_pmf)

    assert p_value == pytest.approx(1.0)


def test_categorical_chi_square_gof_uses_random_sample_and_returns_valid_pvalue():
    rng = RandomStreams(seed=9010).stream("priority_chi_square")
    labels = np.asarray(["critical", "high", "normal"])
    probabilities = [0.20, 0.35, 0.45]
    samples = rng.choice(labels, size=1200, p=probabilities).tolist()

    p_value = categorical_gof_pvalue(
        samples,
        {"critical": 0.20, "high": 0.35, "normal": 0.45},
    )

    assert p_value is not None
    assert 0.0 <= p_value <= 1.0


def test_categorical_chi_square_returns_none_for_small_samples():
    assert categorical_gof_pvalue(
        ["critical", "high", "normal", "normal"],
        {"critical": 0.20, "high": 0.35, "normal": 0.45},
    ) is None


def test_categorical_chi_square_rejects_small_expected_frequencies():
    samples = ["common"] * 92 + ["rare_a"] * 4 + ["rare_b"] * 4

    with pytest.raises(ValueError, match="expected frequencies"):
        categorical_gof_pvalue(
            samples,
            {"common": 0.92, "rare_a": 0.04, "rare_b": 0.04},
        )


def test_categorical_chi_square_rejects_unknown_observed_categories():
    samples = ["critical"] * 50 + ["high"] * 50 + ["unknown"]

    with pytest.raises(ValueError, match="absent from the expected PMF"):
        categorical_gof_pvalue(
            samples,
            {"critical": 0.5, "high": 0.5},
        )


def test_categorical_chi_square_rejects_observed_zero_probability_category():
    samples = ["critical"] * 50 + ["high"] * 49 + ["normal"]

    with pytest.raises(ValueError, match="zero probability"):
        categorical_gof_pvalue(
            samples,
            {"critical": 0.5, "high": 0.5, "normal": 0.0},
        )


@pytest.mark.parametrize(
    "invalid_threshold",
    [0.0, -1.0, float("nan"), float("inf"), True, "5"],
)
def test_categorical_chi_square_rejects_invalid_expected_frequency_threshold(
    invalid_threshold,
):
    with pytest.raises(ValueError, match="minimum_expected_frequency"):
        categorical_gof_pvalue(
            ["a"] * 50 + ["b"] * 50,
            {"a": 0.5, "b": 0.5},
            minimum_expected_frequency=invalid_threshold,
        )


@pytest.mark.parametrize(
    "invalid_samples",
    [
        ["a"] * 9 + [""],
        ["a"] * 9 + [1],
        ["a"] * 9 + [True],
    ],
)
def test_categorical_chi_square_rejects_invalid_labels(invalid_samples):
    with pytest.raises(ValueError, match="non-empty string label"):
        categorical_gof_pvalue(
            invalid_samples,
            {"a": 0.5, "b": 0.5},
        )


@pytest.mark.parametrize(
    "kind,params,stream_name",
    [
        ("uniform", {"low": 1.0, "high": 3.0}, "ks_uniform"),
        ("exponential", {"mean": 2.0}, "ks_exponential"),
        ("triangular", {"low": 0.0, "mode": 2.0, "high": 5.0}, "ks_triangular"),
        ("normal", {"mean": 0.0, "sd": 1.0}, "ks_normal"),
        ("normal", {"mean": 0.0, "sd": 1.0, "min": 0.0}, "ks_truncated_normal"),
    ],
)
def test_ks_goodness_of_fit_covers_each_continuous_distribution(
    kind, params, stream_name
):
    rng = RandomStreams(seed=9011).stream(stream_name)
    spec = DistributionSpec(kind, params)
    samples = [
        sample_distribution(rng, spec)
        for _ in range(1000)
    ]

    p_value = continuous_distribution_gof_pvalue(samples, spec)

    assert p_value is not None
    assert 0.0 <= p_value <= 1.0


def test_categorical_chi_square_rejects_invalid_expected_pmf():
    with pytest.raises(ValueError):
        categorical_gof_pvalue(
            ["a"] * 50 + ["b"] * 50,
            {"a": 0.2, "b": 0.2},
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
