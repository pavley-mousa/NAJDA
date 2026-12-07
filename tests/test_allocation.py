from types import SimpleNamespace

from allocation import allocate_hospital, is_capable


def _hospital(hid, services, wait=0, max_waiting=10, spaces_used=0, spaces=3, doctors=2, triage=1):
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

    def zero():
        return 0

    return SimpleNamespace(
        config=cfg,
        triage_queue_length=lambda: wait,
        treatment_queue_length=zero,
        occupied_treatment_spaces=lambda: spaces_used,
        busy_triage=zero,
        busy_doctors=zero,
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
