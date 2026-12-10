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



def test_patient_accepts_complete_ordered_hospital_journey():
    """A complete patient history follows the process order."""
    patient = make_valid_patient(
        timestamps={
            "completed": 7.0,
            "treatment_end": 7.0,
            "treatment_start": 6.0,
            "treatment_wait_start": 5.0,
            "triage_end": 5.0,
            "triage_start": 4.0,
            "triage_wait_start": 3.0,
            "hospital_arrival": 3.0,
            "picked_up": 2.0,
            "ambulance_at_scene": 1.0,
            "waiting_ambulance": 0.0,
            "created": 0.0,
        }
    )

    assert patient.timestamps["completed"] == 7.0


@pytest.mark.parametrize(
    ("timestamps", "expected_event"),
    [
        (
            {"created": 0.0, "waiting_ambulance": 1.0, "picked_up": 3.0, "hospital_arrival": 2.0},
            "hospital_arrival",
        ),
        (
            {"triage_start": 4.0, "triage_end": 3.0},
            "triage_end",
        ),
        (
            {"triage_end": 4.0, "treatment_start": 5.0, "treatment_end": 7.0, "completed": 6.0},
            "completed",
        ),
    ],
)
def test_patient_rejects_out_of_order_events(timestamps, expected_event):
    """Known event stages are validated regardless of dictionary insertion order."""
    with pytest.raises(ValueError, match=f"timestamps\\[{expected_event!r}\\].*cannot be earlier"):
        make_valid_patient(timestamps=timestamps)


def test_patient_accepts_equal_timestamps_for_adjacent_events():
    """Simultaneous events are valid in a discrete-event simulation."""
    patient = make_valid_patient(
        timestamps={
            "created": 1.0,
            "waiting_ambulance": 1.0,
            "ambulance_at_scene": 2.0,
            "picked_up": 2.0,
            "hospital_arrival": 2.0,
            "triage_wait_start": 2.0,
            "triage_start": 2.0,
            "triage_end": 3.0,
            "treatment_wait_start": 3.0,
            "treatment_start": 3.0,
            "treatment_end": 4.0,
            "completed": 4.0,
        }
    )

    assert patient.timestamps["picked_up"] == patient.timestamps["hospital_arrival"]


def test_patient_accepts_unallocated_path_without_hospital_events():
    """An unallocated patient follows an alternative terminal process path."""
    patient = make_valid_patient(
        status="unallocated",
        timestamps={
            "created": 0.0,
            "waiting_ambulance": 1.0,
            "ambulance_at_scene": 2.0,
            "picked_up": 3.0,
            "unallocated": 3.0,
        },
    )

    assert patient.timestamps["unallocated"] == 3.0


def test_patient_rejects_unallocated_path_with_hospital_events():
    """An unallocated patient cannot also have arrived at a hospital."""
    with pytest.raises(ValueError, match="unallocated patient cannot have"):
        make_valid_patient(
            timestamps={
                "picked_up": 2.0,
                "unallocated": 3.0,
                "hospital_arrival": 4.0,
            }
        )


def test_record_timestamp_rejects_out_of_order_runtime_event():
    """Runtime timestamp writes use the same chronology validation as construction."""
    patient = make_valid_patient(
        timestamps={
            "created": 0.0,
            "waiting_ambulance": 1.0,
            "ambulance_at_scene": 2.0,
            "picked_up": 3.0,
        }
    )

    with pytest.raises(ValueError, match="cannot be earlier than"):
        patient.record_timestamp("hospital_arrival", 2.5)

    assert "hospital_arrival" not in patient.timestamps


def test_record_timestamp_allows_idempotent_duplicate():
    """The same event may be re-recorded at the exact same simulation time."""
    patient = make_valid_patient(timestamps={"created": 0.0})
    patient.record_timestamp("hospital_arrival", 3.0)
    patient.record_timestamp("hospital_arrival", 3.0)

    assert patient.timestamps["hospital_arrival"] == 3.0


def test_record_timestamp_rejects_changing_existing_event_time():
    """A recorded event cannot silently move to a different simulation time."""
    patient = make_valid_patient(timestamps={"created": 0.0, "waiting_ambulance": 1.0})

    with pytest.raises(ValueError, match="already been recorded"):
        patient.record_timestamp("waiting_ambulance", 2.0)


def test_patient_accepts_partial_history_at_simulation_horizon():
    """A patient may still be waiting or travelling when the run horizon is reached."""
    patient = make_valid_patient(timestamps={"created": 0.0, "waiting_ambulance": 1.0})

    assert "hospital_arrival" not in patient.timestamps
