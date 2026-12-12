"""Task 07.2 tests: ambulance-assignment timestamp and queue-wait separation.

All expected values are hand-calculated from the deterministic timestamps
constructed in each test. Queue waiting is defined strictly as
``ambulance_assigned - waiting_ambulance``; travel-to-scene and scene pickup
remain separately derivable from the same patient timestamps.
"""

from __future__ import annotations

from types import SimpleNamespace

from config import default_config
from metrics import waiting_times
from models import Patient
from simulation import run_simulation


def _patient(patient_id: str, timestamps: dict[str, float], **overrides) -> Patient:
    data = {
        "patient_id": patient_id,
        "incident_id": "INC-SYN-001",
        "priority": "normal",
        "required_service": "general",
        "creation_time": timestamps["created"],
        "timestamps": dict(timestamps),
    }
    data.update(overrides)
    return Patient(**data)


def _amb_waits(patients: list[Patient]) -> list[float]:
    # waiting_times only reads result.patients, so a namespace is sufficient.
    return waiting_times(SimpleNamespace(patients=patients))["ambulance_wait"]


def _full_journey_patient() -> Patient:
    # waiting 0 -> assigned 2 (queue wait 2), scene at 10 (travel 8),
    # picked up at 12 (scene pickup 2).
    return _patient(
        "P-FULL",
        {
            "created": 0.0,
            "waiting_ambulance": 0.0,
            "ambulance_assigned": 2.0,
            "ambulance_at_scene": 10.0,
            "picked_up": 12.0,
        },
        assigned_ambulance="AMB-01",
    )


def test_assignment_timestamp_matches_dispatch_event_time():
    result = run_simulation(
        default_config(seed=7, patient_count=12, fleet_size=3, horizon_minutes=60.0)
    )
    dispatch_events = [e for e in result.event_log if e.kind == "dispatch"]
    assert dispatch_events

    by_patient_id = {p.patient_id: p for p in result.patients}
    for event in dispatch_events:
        patient = by_patient_id[event.patient_id]
        assert patient.timestamps["ambulance_assigned"] == event.time
        assert patient.assigned_ambulance == event.ambulance_id


def test_queue_wait_excludes_travel_to_scene_duration():
    patient = _full_journey_patient()

    assert _amb_waits([patient]) == [2.0]
    assignment_to_scene = (
        patient.timestamps["ambulance_at_scene"] - patient.timestamps["ambulance_assigned"]
    )
    assert assignment_to_scene == 8.0


def test_queue_wait_excludes_scene_pickup_duration():
    patient = _full_journey_patient()

    assert _amb_waits([patient]) == [2.0]
    scene_pickup = patient.timestamps["picked_up"] - patient.timestamps["ambulance_at_scene"]
    assert scene_pickup == 2.0
    # The three intervals decompose the old (incorrect) picked_up - waiting total.
    queue_wait = patient.timestamps["ambulance_assigned"] - patient.timestamps["waiting_ambulance"]
    travel = patient.timestamps["ambulance_at_scene"] - patient.timestamps["ambulance_assigned"]
    assert queue_wait + travel + scene_pickup == 12.0


def test_delayed_assignment_produces_correct_positive_queue_wait():
    patient = _patient(
        "P-DELAYED",
        {
            "created": 3.0,
            "waiting_ambulance": 3.0,
            "ambulance_assigned": 9.0,
            "ambulance_at_scene": 11.0,
            "picked_up": 13.0,
        },
        assigned_ambulance="AMB-01",
    )

    assert _amb_waits([patient]) == [6.0]


def test_immediate_assignment_produces_zero_queue_wait():
    patient = _patient(
        "P-IMMEDIATE",
        {
            "created": 5.0,
            "waiting_ambulance": 5.0,
            "ambulance_assigned": 5.0,
            "ambulance_at_scene": 7.0,
            "picked_up": 8.0,
        },
        assigned_ambulance="AMB-01",
    )

    waits = _amb_waits([patient])
    assert waits == [0.0]
    assert len(waits) == 1


def test_patient_still_waiting_at_horizon_is_excluded():
    still_waiting = _patient(
        "P-WAITING",
        {"created": 0.0, "waiting_ambulance": 1.0},
    )
    assigned = _patient(
        "P-ASSIGNED",
        {
            "created": 0.0,
            "waiting_ambulance": 0.0,
            "ambulance_assigned": 4.0,
        },
        assigned_ambulance="AMB-01",
    )

    assert _amb_waits([still_waiting, assigned]) == [4.0]
    assert _amb_waits([still_waiting]) == []


def test_patient_assigned_before_horizon_included_before_pickup():
    patient = Patient("P-ENROUTE", "INC-SYN-001", "normal", "general", 0.0)
    patient.record_timestamp("waiting_ambulance", 0.0)
    patient.set_status("waiting_ambulance")
    patient.assign_ambulance("AMB-01")
    patient.record_timestamp("ambulance_assigned", 4.0)
    patient.set_status("ambulance_assigned")

    assert "picked_up" not in patient.timestamps
    assert _amb_waits([patient]) == [4.0]
