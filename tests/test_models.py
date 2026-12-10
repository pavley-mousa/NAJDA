"""Unit tests for NAJDA data-model validation."""

import pytest

from models import EventRecord, Incident, Patient


def make_valid_patient(**overrides):
    """Build a valid patient and override only the field under test."""
    patient_data = {
        "patient_id": "P-001",
        "incident_id": "INC-SYN-001",
        "priority": "critical",
        "required_service": "trauma",
        "creation_time": 0.0,
    }
    patient_data.update(overrides)
    return Patient(**patient_data)


def test_valid_patient_creation():
    patient = make_valid_patient()

    assert patient.status == "created"
    assert patient.assigned_hospital is None
    assert patient.assigned_ambulance is None


@pytest.mark.parametrize("invalid_priority", ["red", "", None])
def test_invalid_priority_rejected(invalid_priority):
    with pytest.raises(ValueError, match="priority"):
        make_valid_patient(priority=invalid_priority)


@pytest.mark.parametrize("invalid_service", ["surgery", "", None])
def test_invalid_service_rejected(invalid_service):
    with pytest.raises(ValueError, match="required_service"):
        make_valid_patient(required_service=invalid_service)


@pytest.mark.parametrize("invalid_patient_id", ["", "   ", None])
def test_empty_or_missing_patient_id_rejected(invalid_patient_id):
    with pytest.raises(ValueError, match="patient_id"):
        make_valid_patient(patient_id=invalid_patient_id)


def test_empty_incident_id_rejected():
    with pytest.raises(ValueError, match="incident_id"):
        make_valid_patient(incident_id="")


@pytest.mark.parametrize("invalid_creation_time", [-1.0, float("nan"), float("inf")])
def test_invalid_creation_time_rejected(invalid_creation_time):
    with pytest.raises(ValueError, match="creation_time"):
        make_valid_patient(creation_time=invalid_creation_time)


def test_invalid_patient_status_rejected():
    with pytest.raises(ValueError, match="status"):
        make_valid_patient(status="waiting_forever")


def test_invalid_timestamp_value_rejected():
    with pytest.raises(ValueError, match="timestamps"):
        make_valid_patient(timestamps={"created": -1.0})


def test_invalid_timestamps_container_rejected():
    with pytest.raises(ValueError, match="timestamps"):
        make_valid_patient(timestamps=[])


def test_valid_incident_creation():
    incident = Incident(
        incident_id="INC-SYN-001",
        location_id="LOC-INCIDENT",
        report_time=0.0,
        patient_count=12,
        name="Synthetic incident",
        x=-2.5,
        y=4.0,
    )

    assert incident.patient_count == 12
    assert incident.x == -2.5


def test_incident_requires_positive_integer_patient_count():
    with pytest.raises(ValueError, match="patient_count"):
        Incident("INC", "LOC", 0.0, 0, "Test incident", 0.0, 0.0)


@pytest.mark.parametrize("invalid_report_time", [-1.0, float("nan"), float("inf")])
def test_incident_rejects_invalid_report_time(invalid_report_time):
    with pytest.raises(ValueError, match="report_time"):
        Incident("INC", "LOC", invalid_report_time, 1, "Test incident", 0.0, 0.0)


def test_valid_event_record_creation():
    event = EventRecord(
        time=3.5,
        kind="patient_created",
        message="P-001 was created",
        patient_id="P-001",
    )

    assert event.time == 3.5
    assert event.patient_id == "P-001"
    assert event.hospital_id is None


def test_event_record_rejects_negative_time():
    with pytest.raises(ValueError, match="time"):
        EventRecord(-1.0, "patient_created", "Patient created")


def test_event_record_requires_kind_and_message():
    with pytest.raises(ValueError, match="kind"):
        EventRecord(0.0, "", "Patient created")

    with pytest.raises(ValueError, match="message"):
        EventRecord(0.0, "patient_created", "")



def test_patient_arrival_time_cannot_precede_creation_time():
    """A patient cannot arrive at a hospital before entering the simulation."""
    with pytest.raises(ValueError, match="arrival_time cannot be earlier"):
        make_valid_patient(creation_time=5.0, arrival_time=4.9)


def test_patient_arrival_time_can_equal_creation_time():
    """Equal creation and arrival times are valid for zero-delay test cases."""
    patient = make_valid_patient(creation_time=5.0, arrival_time=5.0)

    assert patient.arrival_time == patient.creation_time


def test_patient_process_timestamp_cannot_precede_creation_time():
    """No recorded patient process event can occur before patient creation."""
    with pytest.raises(ValueError, match=r"timestamps\['triage_start'\].*creation_time"):
        make_valid_patient(
            creation_time=5.0,
            timestamps={"created": 5.0, "triage_start": 4.9},
        )


def test_patient_process_timestamp_can_equal_creation_time():
    """The first recorded event may occur at the exact creation timestamp."""
    patient = make_valid_patient(
        creation_time=5.0,
        timestamps={"created": 5.0, "waiting_ambulance": 5.0},
    )

    assert patient.timestamps["created"] == 5.0
