import pytest

from random_generator import RandomStreams


def test_same_seed_and_stream_name_reproduce_same_sequence():
    first_run = RandomStreams(seed=42)
    second_run = RandomStreams(seed=42)

    first_values = [first_run.stream("travel").random() for _ in range(10)]
    second_values = [second_run.stream("travel").random() for _ in range(10)]

    assert first_values == second_values


def test_stream_sequence_does_not_depend_on_creation_order():
    baseline = RandomStreams(seed=42).stream("travel").random()

    reordered_streams = RandomStreams(seed=42)
    reordered_streams.stream("unrelated")
    actual = reordered_streams.stream("travel").random()

    assert actual == baseline


def test_stream_sequence_does_not_depend_on_other_stream_draws():
    baseline_rng = RandomStreams(seed=42)
    baseline_values = [baseline_rng.stream("travel").random() for _ in range(10)]

    mixed_rng = RandomStreams(seed=42)
    unrelated_rng = mixed_rng.stream("service")
    for _ in range(100):
        unrelated_rng.random()

    actual_values = [mixed_rng.stream("travel").random() for _ in range(10)]

    assert actual_values == baseline_values


def test_different_stream_names_have_distinct_sequences():
    rng = RandomStreams(seed=42)

    travel_values = [rng.stream("travel").random() for _ in range(5)]
    service_values = [rng.stream("service").random() for _ in range(5)]

    assert travel_values != service_values


@pytest.mark.parametrize("invalid_seed", [-1, 1.5, True, None])
def test_invalid_seed_is_rejected(invalid_seed):
    with pytest.raises(ValueError, match="seed"):
        RandomStreams(seed=invalid_seed)


@pytest.mark.parametrize("invalid_name", ["", "   ", None, 123])
def test_invalid_stream_name_is_rejected(invalid_name):
    rng = RandomStreams(seed=42)

    with pytest.raises(ValueError, match="stream name"):
        rng.stream(invalid_name)
