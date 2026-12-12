import pytest

from ambulance import AmbulanceUnit, euclidean, travel_minutes
from config import AmbulanceConfig, default_config


def test_ambulance_status_transitions():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))
    assert unit.status == "idle"
    unit.set_status("to_scene")
    unit.set_status("at_scene")
    unit.set_status("to_hospital")
    unit.set_status("returning")
    unit.set_status("idle")
    assert unit.status == "idle"


def test_invalid_status_rejected():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))
    try:
        unit.set_status("flying")
        raise AssertionError("should have failed")
    except ValueError:
        pass


def test_travel_time_positive_and_scales_with_distance():
    cfg = default_config()
    near = travel_minutes(0, 0, 1, 0, cfg, None)
    far = travel_minutes(0, 0, 10, 0, cfg, None)
    assert near > 0
    assert far > near
    assert abs(euclidean(0, 0, 3, 4) - 5) < 1e-9



def test_ambulance_rejects_skipping_trip_stages():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))

    with pytest.raises(ValueError, match="Invalid ambulance status transition"):
        unit.set_status("returning")

    assert unit.status == "idle"


def test_ambulance_patient_assignment_is_cleared_only_after_return():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))
    unit.assign_patient("P-001")

    with pytest.raises(ValueError, match="while returning"):
        unit.clear_patient_assignment()

    unit.set_status("to_scene")
    unit.set_status("at_scene")
    unit.set_status("returning")
    unit.clear_patient_assignment()

    assert unit.assigned_patient_id is None


def test_new_ambulance_has_no_active_trip():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))

    assert unit.current_trip_started_at is None
    assert unit.busy_time == 0.0
    assert unit.trips == 0


def test_ambulance_rejects_empty_patient_assignment():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))

    with pytest.raises(ValueError, match="patient_id"):
        unit.assign_patient("   ")
