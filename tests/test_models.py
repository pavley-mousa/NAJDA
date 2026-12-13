"""Unit tests for NAJDA data-model validation."""

import pytest

from models import (
    AMBULANCE_STATUS_TRANSITIONS,
    PATIENT_STATUS_TRANSITIONS,
    VALID_AMBULANCE_STATUS,
    VALID_PATIENT_STATUS,
    EventRecord,
    Incident,
    Patient,
)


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


def test_event_record_inventory_fields_default_to_none():
    # Existing positional/keyword construction stays compatible.
    event = EventRecord(1.0, "dispatch", "AMB-01 dispatched to P-001", "P-001", "H1", "AMB-01")

    assert event.patient_id == "P-001"
    assert event.item_id is None
    assert event.order_id is None
    assert event.quantity is None
    assert event.requested_quantity is None
    assert event.fulfilled_quantity is None
    assert event.shortage_quantity is None


def test_event_record_accepts_valid_inventory_fields():
    event = EventRecord(
        time=5.0,
        kind="inventory_order",
        message="H1 ordered 5 of SUP-DRESSING",
        hospital_id="H1",
        item_id="SUP-DRESSING",
        order_id=1,
        quantity=5,
    )

    assert event.item_id == "SUP-DRESSING"
    assert event.order_id == 1
    assert event.quantity == 5


@pytest.mark.parametrize(
    "field,value",
    [
        ("quantity", -1),
        ("quantity", 1.5),
        ("quantity", True),
        ("requested_quantity", -1),
        ("fulfilled_quantity", "3"),
        ("shortage_quantity", 2.5),
        ("order_id", 0),
        ("order_id", -1),
        ("order_id", True),
        ("order_id", 1.5),
    ],
)
def test_event_record_rejects_invalid_inventory_quantities(field, value):
    with pytest.raises(ValueError, match=field):
        EventRecord(
            0.0, "inventory_consumed", "test event", **{field: value}
        )


def test_event_record_rejects_empty_item_id():
    with pytest.raises(ValueError, match="item_id"):
        EventRecord(0.0, "inventory_order", "test event", item_id="  ")


@pytest.mark.parametrize("kind", ["inventory_order", "inventory_received"])
@pytest.mark.parametrize(
    "missing", ["hospital_id", "item_id", "order_id", "quantity"]
)
def test_inventory_order_and_received_events_require_all_fields(kind, missing):
    fields = {
        "hospital_id": "H1",
        "item_id": "SUP-DRESSING",
        "order_id": 1,
        "quantity": 5,
    }
    del fields[missing]
    with pytest.raises(ValueError, match=missing):
        EventRecord(5.0, kind, "test event", **fields)


@pytest.mark.parametrize("kind", ["inventory_order", "inventory_received"])
def test_inventory_order_and_received_require_positive_quantity(kind):
    with pytest.raises(ValueError, match="quantity"):
        EventRecord(
            5.0, kind, "test event",
            hospital_id="H1", item_id="SUP-DRESSING", order_id=1, quantity=0,
        )


@pytest.mark.parametrize(
    "missing",
    [
        "hospital_id",
        "item_id",
        "requested_quantity",
        "fulfilled_quantity",
        "shortage_quantity",
    ],
)
def test_inventory_consumed_event_requires_all_fields(missing):
    fields = {
        "hospital_id": "H1",
        "item_id": "SUP-DRESSING",
        "requested_quantity": 3,
        "fulfilled_quantity": 2,
        "shortage_quantity": 1,
    }
    del fields[missing]
    with pytest.raises(ValueError, match=missing):
        EventRecord(1.0, "inventory_consumed", "test event", **fields)


def test_inventory_consumed_rejects_zero_requested_quantity():
    with pytest.raises(ValueError, match="requested_quantity"):
        EventRecord(
            1.0, "inventory_consumed", "test event",
            hospital_id="H1", item_id="SUP-DRESSING",
            requested_quantity=0, fulfilled_quantity=0, shortage_quantity=0,
        )


def test_inventory_consumed_rejects_fulfilled_above_requested():
    with pytest.raises(ValueError, match="fulfilled_quantity"):
        EventRecord(
            1.0, "inventory_consumed", "test event",
            hospital_id="H1", item_id="SUP-DRESSING",
            requested_quantity=2, fulfilled_quantity=3, shortage_quantity=0,
        )


def test_inventory_consumed_rejects_requested_not_equal_fulfilled_plus_shortage():
    with pytest.raises(ValueError, match="requested_quantity"):
        EventRecord(
            1.0, "inventory_consumed", "test event",
            hospital_id="H1", item_id="SUP-DRESSING",
            requested_quantity=3, fulfilled_quantity=1, shortage_quantity=1,
        )


def test_inventory_consumed_patient_id_remains_optional():
    event = EventRecord(
        1.0, "inventory_consumed", "test event",
        hospital_id="H1", item_id="SUP-DRESSING",
        requested_quantity=3, fulfilled_quantity=2, shortage_quantity=1,
    )
    assert event.patient_id is None


@pytest.mark.parametrize("kind", ["inventory_order", "inventory_received"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("patient_id", "P-001"),
        ("ambulance_id", "AMB-01"),
        ("requested_quantity", 1),
        ("fulfilled_quantity", 1),
        ("shortage_quantity", 0),
    ],
)
def test_inventory_order_received_reject_foreign_fields(kind, field, value):
    with pytest.raises(ValueError, match=field):
        EventRecord(
            5.0, kind, "test event",
            hospital_id="H1", item_id="SUP-DRESSING", order_id=1, quantity=5,
            **{field: value},
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("order_id", 1),
        ("quantity", 5),
        ("ambulance_id", "AMB-01"),
    ],
)
def test_inventory_consumed_rejects_order_and_ambulance_fields(field, value):
    with pytest.raises(ValueError, match=field):
        EventRecord(
            1.0, "inventory_consumed", "test event",
            hospital_id="H1", item_id="SUP-DRESSING",
            requested_quantity=3, fulfilled_quantity=2, shortage_quantity=1,
            **{field: value},
        )


def test_non_inventory_event_with_all_inventory_fields_none_is_accepted():
    event = EventRecord(
        1.0, "dispatch", "AMB-01 dispatched to P-001",
        patient_id="P-001", hospital_id="H1", ambulance_id="AMB-01",
        item_id=None, order_id=None, quantity=None,
        requested_quantity=None, fulfilled_quantity=None, shortage_quantity=None,
    )

    assert event.kind == "dispatch"
    assert event.item_id is None and event.order_id is None
    assert event.quantity is None and event.requested_quantity is None
    assert event.fulfilled_quantity is None and event.shortage_quantity is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("item_id", "SUP-DRESSING"),
        ("order_id", 1),
        ("quantity", 1),
        ("requested_quantity", 1),
        ("fulfilled_quantity", 1),
        ("shortage_quantity", 0),
    ],
)
def test_non_inventory_event_rejects_each_inventory_metadata_field(field, value):
    with pytest.raises(ValueError, match=field):
        EventRecord(
            1.0, "dispatch", "AMB-01 dispatched to P-001",
            patient_id="P-001", hospital_id="H1", ambulance_id="AMB-01",
            **{field: value},
        )


def test_valid_inventory_events_remain_accepted_after_metadata_enforcement():
    order = EventRecord(
        5.0, "inventory_order", "H1 ordered 5 of SUP-DRESSING",
        hospital_id="H1", item_id="SUP-DRESSING", order_id=1, quantity=5,
    )
    received = EventRecord(
        9.0, "inventory_received", "H1 received 5 of SUP-DRESSING",
        hospital_id="H1", item_id="SUP-DRESSING", order_id=1, quantity=5,
    )
    consumed = EventRecord(
        1.0, "inventory_consumed", "H1 consumed 2 of SUP-DRESSING",
        patient_id="P-001", hospital_id="H1", item_id="SUP-DRESSING",
        requested_quantity=3, fulfilled_quantity=2, shortage_quantity=1,
    )

    assert order.quantity == 5 and order.order_id == 1
    assert received.quantity == 5 and received.order_id == 1
    assert consumed.requested_quantity == 3
    assert consumed.fulfilled_quantity == 2
    assert consumed.shortage_quantity == 1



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
            "ambulance_assigned": 0.5,
            "waiting_ambulance": 0.0,
            "created": 0.0,
        }
    )

    assert patient.timestamps["completed"] == 7.0
    assert patient.timestamps["ambulance_assigned"] == 0.5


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
            "ambulance_assigned": 1.0,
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
            "ambulance_assigned": 1.5,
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



def test_state_transition_maps_cover_every_valid_state():
    assert set(PATIENT_STATUS_TRANSITIONS) == VALID_PATIENT_STATUS
    assert set(AMBULANCE_STATUS_TRANSITIONS) == VALID_AMBULANCE_STATUS
    assert all(
        next_states <= VALID_PATIENT_STATUS
        for next_states in PATIENT_STATUS_TRANSITIONS.values()
    )
    assert all(
        next_states <= VALID_AMBULANCE_STATUS
        for next_states in AMBULANCE_STATUS_TRANSITIONS.values()
    )


def test_patient_status_transition_rejects_skipping_process_stages():
    patient = make_valid_patient()

    with pytest.raises(ValueError, match="Invalid patient status transition"):
        patient.set_status("picked_up")

    assert patient.status == "created"


def test_patient_status_transition_allows_the_complete_allocated_path():
    patient = make_valid_patient()
    patient.record_timestamp("waiting_ambulance", 0.0)
    patient.set_status("waiting_ambulance")
    patient.assign_ambulance("AMB-01")
    patient.record_timestamp("ambulance_assigned", 0.5)
    patient.set_status("ambulance_assigned")
    patient.record_timestamp("picked_up", 1.0)
    patient.set_status("picked_up")
    patient.assign_hospital("H1")
    patient.set_status("in_transit")
    patient.record_hospital_arrival(5.0)
    patient.set_status("at_hospital")
    patient.record_timestamp("triage_wait_start", 5.0)
    patient.set_status("triage")
    patient.record_timestamp("treatment_wait_start", 6.0)
    patient.set_status("treatment")
    patient.record_timestamp("treatment_end", 7.0)
    patient.record_timestamp("completed", 7.0)
    patient.set_status("completed")

    assert patient.status == "completed"
    assert patient.assigned_ambulance == "AMB-01"
    assert patient.timestamps["ambulance_assigned"] == 0.5
    assert patient.assigned_hospital == "H1"
    assert patient.arrival_time == 5.0
    assert patient.timestamps["hospital_arrival"] == 5.0


def test_patient_status_transition_allows_unallocated_terminal_path():
    patient = make_valid_patient()
    patient.record_timestamp("waiting_ambulance", 0.0)
    patient.set_status("waiting_ambulance")
    patient.assign_ambulance("AMB-01")
    patient.record_timestamp("ambulance_assigned", 1.0)
    patient.set_status("ambulance_assigned")
    patient.record_timestamp("picked_up", 2.0)
    patient.set_status("picked_up")
    patient.record_timestamp("unallocated", 3.0)
    patient.mark_unallocated("no_eligible_hospital")

    assert patient.status == "unallocated"
    assert patient.timestamps["ambulance_assigned"] == 1.0
    assert patient.unallocated_reason == "no_eligible_hospital"


def test_patient_terminal_status_cannot_transition_again():
    patient = make_valid_patient(status="completed")

    with pytest.raises(ValueError, match="Invalid patient status transition"):
        patient.set_status("waiting_ambulance")


def test_patient_assignment_requires_the_correct_process_stage():
    patient = make_valid_patient()

    with pytest.raises(ValueError, match="waiting patient"):
        patient.assign_ambulance("AMB-01")

    patient.record_timestamp("waiting_ambulance", 0.0)
    patient.set_status("waiting_ambulance")
    with pytest.raises(ValueError, match="non-empty"):
        patient.assign_ambulance("   ")

    patient.assign_ambulance("AMB-01")
    with pytest.raises(ValueError, match="more than one ambulance"):
        patient.assign_ambulance("AMB-02")


def test_patient_hospital_assignment_requires_pickup_and_ambulance():
    patient = make_valid_patient(status="picked_up")

    with pytest.raises(ValueError, match="before an ambulance"):
        patient.assign_hospital("H1")

    patient = make_valid_patient()
    patient.record_timestamp("waiting_ambulance", 0.0)
    patient.set_status("waiting_ambulance")
    patient.assign_ambulance("AMB-01")
    patient.record_timestamp("ambulance_assigned", 0.5)
    patient.set_status("ambulance_assigned")
    patient.record_timestamp("picked_up", 1.0)
    patient.set_status("picked_up")
    patient.assign_hospital("H1")

    with pytest.raises(ValueError, match="more than one hospital"):
        patient.assign_hospital("H2")


def test_patient_hospital_arrival_requires_transit_and_keeps_fields_in_sync():
    patient = make_valid_patient(status="at_hospital", assigned_hospital="H1")

    with pytest.raises(ValueError, match="while in transit"):
        patient.record_hospital_arrival(4.0)

    patient = make_valid_patient(
        status="in_transit",
        assigned_hospital="H1",
        assigned_ambulance="AMB-01",
        timestamps={"picked_up": 2.0},
    )
    patient.record_hospital_arrival(4.0)

    assert patient.arrival_time == 4.0
    assert patient.timestamps["hospital_arrival"] == 4.0

    with pytest.raises(ValueError, match="different time"):
        patient.record_hospital_arrival(5.0)


def test_patient_rejects_mismatched_arrival_field_and_event_timestamp():
    with pytest.raises(ValueError, match="must match"):
        make_valid_patient(
            arrival_time=4.0,
            timestamps={"hospital_arrival": 5.0},
        )



def test_patient_cannot_enter_completion_state_without_completion_events():
    patient = make_valid_patient(status="treatment")

    with pytest.raises(ValueError, match="treatment-end and completion timestamps"):
        patient.set_status("completed")


def test_patient_unallocated_state_requires_reason_and_event_timestamp():
    patient = make_valid_patient(status="picked_up", assigned_ambulance="AMB-01")

    with pytest.raises(ValueError, match="must have an unallocated timestamp"):
        patient.mark_unallocated("no_eligible_hospital")


def _waiting_patient(waiting_time=1.0):
    """Build a patient in the waiting_ambulance state at a known time."""
    patient = make_valid_patient()
    patient.record_timestamp("waiting_ambulance", waiting_time)
    patient.set_status("waiting_ambulance")
    return patient


def test_ambulance_assigned_rejects_missing_assignment_timestamp():
    patient = _waiting_patient()
    patient.assign_ambulance("AMB-01")

    with pytest.raises(ValueError, match="requires its event timestamp"):
        patient.set_status("ambulance_assigned")

    assert patient.status == "waiting_ambulance"
    assert "ambulance_assigned" not in patient.timestamps


def test_ambulance_assigned_rejects_missing_ambulance_identifier():
    patient = _waiting_patient()
    patient.record_timestamp("ambulance_assigned", 2.0)

    with pytest.raises(ValueError, match="requires an assigned ambulance"):
        patient.set_status("ambulance_assigned")

    assert patient.status == "waiting_ambulance"
    assert patient.assigned_ambulance is None


def test_ambulance_assigned_allows_valid_identifier_and_timestamp():
    patient = _waiting_patient()
    patient.assign_ambulance("AMB-01")
    patient.record_timestamp("ambulance_assigned", 2.0)
    patient.set_status("ambulance_assigned")

    assert patient.status == "ambulance_assigned"
    assert patient.assigned_ambulance == "AMB-01"
    assert patient.timestamps["ambulance_assigned"] == 2.0


def test_assignment_before_waiting_is_rejected_by_chronology():
    with pytest.raises(
        ValueError,
        match=r"timestamps\['ambulance_assigned'\] cannot be earlier than "
        r"timestamps\['waiting_ambulance'\]",
    ):
        make_valid_patient(
            timestamps={
                "created": 0.0,
                "waiting_ambulance": 5.0,
                "ambulance_assigned": 4.0,
            }
        )

    patient = _waiting_patient(waiting_time=5.0)
    with pytest.raises(ValueError, match="cannot be earlier than"):
        patient.record_timestamp("ambulance_assigned", 4.0)
    assert "ambulance_assigned" not in patient.timestamps


def test_assignment_after_scene_arrival_is_rejected_by_chronology():
    with pytest.raises(
        ValueError,
        match=r"timestamps\['ambulance_at_scene'\] cannot be earlier than "
        r"timestamps\['ambulance_assigned'\]",
    ):
        make_valid_patient(
            timestamps={
                "created": 0.0,
                "waiting_ambulance": 0.0,
                "ambulance_assigned": 3.0,
                "ambulance_at_scene": 2.0,
            }
        )


def test_patient_accepts_partial_history_ending_at_assignment():
    """A horizon may end right after assignment, before scene arrival/pickup."""
    patient = make_valid_patient(
        timestamps={
            "created": 0.0,
            "waiting_ambulance": 1.0,
            "ambulance_assigned": 2.0,
        }
    )

    assert patient.timestamps["ambulance_assigned"] == 2.0
    assert "ambulance_at_scene" not in patient.timestamps
    assert "picked_up" not in patient.timestamps
