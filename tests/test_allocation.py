from types import SimpleNamespace

import pytest

from allocation import allocate_hospital, current_load, is_capable

ALL_STRATEGIES = ("nearest_eligible", "least_loaded", "nearest_capable")


def _hospital(
    hid,
    services,
    wait=0,
    treatment_wait=0,
    max_waiting=10,
    spaces_used=0,
    spaces=3,
    doctors=2,
    triage=1,
    busy_triage_n=0,
    busy_doctors_n=0,
):
    cfg = SimpleNamespace(
        hospital_id=hid,
        supported_services=services,
        max_waiting=max_waiting,
        treatment_spaces=spaces,
        doctors=doctors,
        triage_staff=triage,
        x=0.0,
        y=0.0,
    )

    return SimpleNamespace(
        config=cfg,
        triage_queue_length=lambda: wait,
        treatment_queue_length=lambda: treatment_wait,
        occupied_treatment_spaces=lambda: spaces_used,
        busy_triage=lambda: busy_triage_n,
        busy_doctors=lambda: busy_doctors_n,
    )


def _patient(service="trauma"):
    return SimpleNamespace(required_service=service)


def test_capable_check():
    h = _hospital("H1", ("general",))
    assert is_capable(h, "general")
    assert not is_capable(h, "burns")


def test_nearest_eligible_picks_shorter_travel():
    h1 = _hospital("H1", ("trauma", "general"))
    h2 = _hospital("H2", ("trauma", "general"))
    hospitals = {"H1": h1, "H2": h2}

    def travel(h):
        return 10.0 if h.config.hospital_id == "H1" else 3.0

    decision = allocate_hospital("nearest_eligible", _patient("trauma"), hospitals, travel)
    assert decision.hospital_id == "H2"


def test_no_eligible_hospital():
    h1 = _hospital("H1", ("general",))
    decision = allocate_hospital(
        "nearest_eligible",
        _patient("burns"),
        {"H1": h1},
        lambda h: 1.0,
    )
    assert decision.hospital_id is None
    assert decision.reason == "no_eligible_hospital"


def test_least_loaded_prefers_empty_hospital():
    busy = _hospital("H1", ("trauma",), wait=8)
    quiet = _hospital("H2", ("trauma",), wait=0)
    decision = allocate_hospital(
        "least_loaded",
        _patient("trauma"),
        {"H1": busy, "H2": quiet},
        lambda h: 5.0,
    )
    assert decision.hospital_id == "H2"


def test_nearest_capable_skips_full_treatment():
    full = _hospital("H1", ("trauma",), spaces_used=3, spaces=3, doctors=1)
    open_h = _hospital("H2", ("trauma",), spaces_used=0, spaces=3, doctors=1)
    # Make the full hospital closer.
    def travel(h):
        return 1.0 if h.config.hospital_id == "H1" else 9.0

    decision = allocate_hospital(
        "nearest_capable",
        _patient("trauma"),
        {"H1": full, "H2": open_h},
        travel,
    )
    assert decision.hospital_id == "H2"


# --- Task 08.4a: unified common eligibility ---------------------------------
# Common filter (all strategies): capable AND waiting_count < max_waiting
# (or max_waiting is None), where waiting_count = triage queue + treatment
# queue. In-service patients (busy triage/doctors, occupied spaces) are not
# waiting. nearest_capable additionally requires a free doctor AND space.


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_all_strategies_exclude_unsupported_service(strategy):
    hospital = _hospital("H1", ("general",))
    decision = allocate_hospital(
        strategy, _patient("trauma"), {"H1": hospital}, lambda h: 1.0
    )
    assert decision.hospital_id is None


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_all_strategies_exclude_queue_exactly_at_limit(strategy):
    # waiting = 5 + 5 = 10 == max_waiting; resources are completely free.
    hospital = _hospital("H1", ("trauma",), wait=5, treatment_wait=5, max_waiting=10)
    decision = allocate_hospital(
        strategy, _patient("trauma"), {"H1": hospital}, lambda h: 1.0
    )
    assert decision.hospital_id is None


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_all_strategies_exclude_queue_above_limit(strategy):
    hospital = _hospital("H1", ("trauma",), wait=6, treatment_wait=5, max_waiting=10)
    decision = allocate_hospital(
        strategy, _patient("trauma"), {"H1": hospital}, lambda h: 1.0
    )
    assert decision.hospital_id is None


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_max_waiting_zero_excludes_even_idle_hospital(strategy):
    hospital = _hospital("H1", ("trauma",), max_waiting=0)
    decision = allocate_hospital(
        strategy, _patient("trauma"), {"H1": hospital}, lambda h: 1.0
    )
    assert decision.hospital_id is None


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_max_waiting_none_means_unlimited_queue(strategy):
    hospital = _hospital(
        "H1", ("trauma",), wait=100, treatment_wait=50, max_waiting=None
    )
    decision = allocate_hospital(
        strategy, _patient("trauma"), {"H1": hospital}, lambda h: 1.0
    )
    assert decision.hospital_id == "H1"


def test_queue_below_limit_passes_and_all_resources_busy_still_queue_accepted():
    # waiting 2+1=3 < 10, but every doctor and space is busy: the common
    # filter passes (in-service patients are not waiting), queue-accepting
    # strategies select it, nearest_capable does not (no immediate pair).
    hospital = _hospital(
        "H1", ("trauma",), wait=2, treatment_wait=1, max_waiting=10,
        busy_doctors_n=2, spaces_used=3,
    )
    hospitals = {"H1": hospital}
    travel = lambda h: 1.0  # noqa: E731

    assert allocate_hospital("nearest_eligible", _patient(), hospitals, travel).hospital_id == "H1"
    assert allocate_hospital("least_loaded", _patient(), hospitals, travel).hospital_id == "H1"
    assert allocate_hospital("nearest_capable", _patient(), hospitals, travel).hospital_id is None


def test_doctors_busy_spaces_free_queue_strategies_select_capable_excludes():
    hospital = _hospital("H1", ("trauma",), busy_doctors_n=2, spaces_used=0)
    hospitals = {"H1": hospital}
    travel = lambda h: 1.0  # noqa: E731

    assert allocate_hospital("nearest_eligible", _patient(), hospitals, travel).hospital_id == "H1"
    assert allocate_hospital("least_loaded", _patient(), hospitals, travel).hospital_id == "H1"
    assert allocate_hospital("nearest_capable", _patient(), hospitals, travel).hospital_id is None


def test_spaces_occupied_doctors_free_queue_strategies_select_capable_excludes():
    hospital = _hospital("H1", ("trauma",), busy_doctors_n=0, spaces_used=3)
    hospitals = {"H1": hospital}
    travel = lambda h: 1.0  # noqa: E731

    assert allocate_hospital("nearest_eligible", _patient(), hospitals, travel).hospital_id == "H1"
    assert allocate_hospital("least_loaded", _patient(), hospitals, travel).hospital_id == "H1"
    assert allocate_hospital("nearest_capable", _patient(), hospitals, travel).hospital_id is None


def test_nearest_capable_never_selects_queue_full_hospital_with_free_resources():
    queue_full = _hospital(
        "NEAR", ("trauma",), wait=10, treatment_wait=0, max_waiting=10,
        busy_doctors_n=0, spaces_used=0,
    )
    eligible_far = _hospital("FAR", ("trauma",), busy_doctors_n=0, spaces_used=0)
    hospitals = {"NEAR": queue_full, "FAR": eligible_far}
    travel = lambda h: 1.0 if h.config.hospital_id == "NEAR" else 9.0  # noqa: E731

    decision = allocate_hospital("nearest_capable", _patient(), hospitals, travel)
    assert decision.hospital_id == "FAR"


def test_nearest_capable_chooses_nearest_with_both_resources_available():
    no_doctor = _hospital("H1", ("trauma",), busy_doctors_n=2, spaces_used=0)
    no_space = _hospital("H2", ("trauma",), busy_doctors_n=0, spaces_used=3)
    both_free = _hospital("H3", ("trauma",), busy_doctors_n=0, spaces_used=0)
    both_free_far = _hospital("H4", ("trauma",), busy_doctors_n=0, spaces_used=0)
    hospitals = {"H1": no_doctor, "H2": no_space, "H3": both_free, "H4": both_free_far}
    travels = {"H1": 1.0, "H2": 3.0, "H3": 5.0, "H4": 9.0}
    travel = lambda h: travels[h.config.hospital_id]  # noqa: E731

    decision = allocate_hospital("nearest_capable", _patient(), hospitals, travel)
    assert decision.hospital_id == "H3"
    # Contrast: queue-accepting nearest_eligible takes the closest eligible.
    assert allocate_hospital("nearest_eligible", _patient(), hospitals, travel).hospital_id == "H1"


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_no_strategy_selects_unsupported_or_queue_full_hospital(strategy):
    unsupported = _hospital("H1", ("general",))
    queue_full = _hospital("H2", ("trauma",), wait=10, max_waiting=10)
    valid_far = _hospital("H3", ("trauma",))
    hospitals = {"H1": unsupported, "H2": queue_full, "H3": valid_far}
    travels = {"H1": 1.0, "H2": 2.0, "H3": 9.0}
    travel = lambda h: travels[h.config.hospital_id]  # noqa: E731

    decision = allocate_hospital(strategy, _patient(), hospitals, travel)
    assert decision.hospital_id == "H3"


# --- Task 08.4c: bottleneck resource pressure (Candidate A) ------------------
# current_load = max((BT+QT)/T, (BD+QH)/D, (BS+QH)/S). Isolated queue cases
# are synthetic stub states, not claims about reachable production snapshots.


@pytest.mark.parametrize(
    ("label", "capacities", "counts", "expected"),
    [
        ("empty", (2, 3, 4), (0, 0, 0, 0, 0), 0.0),
        ("one_in_triage", (2, 3, 4), (1, 0, 0, 0, 0), 0.5),
        ("one_waiting_triage", (2, 3, 4), (0, 1, 0, 0, 0), 0.5),
        ("one_waiting_treatment", (2, 3, 4), (0, 0, 0, 0, 1), 1 / 3),
        ("one_in_treatment", (2, 3, 4), (0, 0, 1, 1, 0), 1 / 3),
        ("two_treating_spaces_saturated", (2, 3, 2), (0, 0, 2, 2, 0), 1.0),
        ("one_treating_one_space", (2, 3, 1), (0, 0, 1, 1, 0), 1.0),
        ("one_treating_one_doctor", (2, 1, 3), (0, 0, 1, 1, 0), 1.0),
        ("mixed_state", (2, 3, 4), (1, 1, 1, 1, 2), 1.0),
        ("queue_overload", (2, 3, 4), (0, 0, 3, 3, 4), 7 / 3),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_current_load_bottleneck_pressure_cases(label, capacities, counts, expected):
    triage_cap, doctors_cap, spaces_cap = capacities
    bt, qt, bd, bs, qh = counts
    hospital = _hospital(
        "H1", ("trauma",),
        triage=triage_cap, doctors=doctors_cap, spaces=spaces_cap,
        busy_triage_n=bt, wait=qt, busy_doctors_n=bd, spaces_used=bs,
        treatment_wait=qh,
    )

    triage_pressure = (bt + qt) / triage_cap
    doctor_pressure = (bd + qh) / doctors_cap
    space_pressure = (bs + qh) / spaces_cap
    assert expected == pytest.approx(max(triage_pressure, doctor_pressure, space_pressure))
    assert current_load(hospital) == pytest.approx(expected)


def test_doctor_pressure_uses_busy_doctors_accessor():
    # Only doctors are busy; reusing the space accessor would give 0.
    hospital = _hospital(
        "H1", ("trauma",), triage=2, doctors=3, spaces=4,
        busy_doctors_n=3, spaces_used=0,
    )
    assert current_load(hospital) == pytest.approx(1.0)


def test_space_pressure_uses_occupied_spaces_accessor():
    # Only spaces are occupied; reusing the doctor accessor would give 0.
    hospital = _hospital(
        "H1", ("trauma",), triage=2, doctors=3, spaces=4,
        busy_doctors_n=0, spaces_used=2,
    )
    assert current_load(hospital) == pytest.approx(0.5)


def test_doctor_and_space_pressures_are_independent():
    # BD=1/3 vs BS=3/4: the space component (3/4) must win the maximum.
    hospital = _hospital(
        "H1", ("trauma",), triage=2, doctors=3, spaces=4,
        busy_doctors_n=1, spaces_used=3,
    )
    assert current_load(hospital) == pytest.approx(0.75)


def test_least_loaded_avoids_bottleneck_despite_longer_travel():
    # X: one treating patient saturates its only space -> load 1.0, near.
    # Y: two treating patients over D=4/S=4 -> load 0.5, far.
    # Bottleneck pressure (Candidate A) must pick Y over nearer X; the
    # legacy summed formula (X=1/3 < Y=0.4) picks X.
    hospital_x = _hospital(
        "X", ("trauma",), triage=2, doctors=3, spaces=1,
        busy_doctors_n=1, spaces_used=1,
    )
    hospital_y = _hospital(
        "Y", ("trauma",), triage=2, doctors=4, spaces=4,
        busy_doctors_n=2, spaces_used=2,
    )
    hospitals = {"X": hospital_x, "Y": hospital_y}
    travel = lambda h: 1.0 if h.config.hospital_id == "X" else 9.0  # noqa: E731

    assert current_load(hospital_x) == pytest.approx(1.0)
    assert current_load(hospital_y) == pytest.approx(0.5)
    decision = allocate_hospital("least_loaded", _patient(), hospitals, travel)
    assert decision.hospital_id == "Y"


def test_least_loaded_equal_load_uses_travel_time_tiebreak():
    near = _hospital("NEAR", ("trauma",), triage=2, doctors=3, spaces=4)
    far = _hospital("FAR", ("trauma",), triage=2, doctors=3, spaces=4)
    hospitals = {"NEAR": near, "FAR": far}
    travel = lambda h: 1.0 if h.config.hospital_id == "NEAR" else 9.0  # noqa: E731

    assert current_load(near) == current_load(far) == 0.0
    decision = allocate_hospital("least_loaded", _patient(), hospitals, travel)
    assert decision.hospital_id == "NEAR"
