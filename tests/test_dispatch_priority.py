"""Deterministic Task 07.1 tests for ambulance priority dispatch."""

from __future__ import annotations

import pytest
import simpy

from config import DistributionSpec, default_config
from models import Patient
from random_generator import RandomStreams
from simulation import SimulationWorld, _dispatcher, _release_patients, run_simulation


def _make_world(fleet_size: int = 1) -> tuple[simpy.Environment, SimulationWorld]:
    config = default_config(
        seed=1,
        patient_count=1,
        fleet_size=fleet_size,
        horizon_minutes=300.0,
    )
    # Remove travel/service randomness so dispatch timing depends only on the
    # controlled release and ambulance-return times below.
    config.travel_noise = DistributionSpec("deterministic", {"value": 1.0})
    config.triage_time = DistributionSpec("deterministic", {"value": 1.0})
    config.treatment_time = DistributionSpec("deterministic", {"value": 1.0})

    env = simpy.Environment()
    world = SimulationWorld(env, config, RandomStreams(1))
    return env, world


def _patient(patient_id: str, priority: str, creation_time: float) -> Patient:
    patient = Patient(
        patient_id,
        "INC",
        priority,
        "general",
        creation_time,
    )
    patient.record_timestamp("created", creation_time)
    return patient


def _dispatch_ids(world: SimulationWorld) -> list[str]:
    return [
        event.patient_id
        for event in world.event_log
        if event.kind == "dispatch" and event.patient_id is not None
    ]


def _hold_first_ambulance(world: SimulationWorld):
    """Remove the first ambulance from the idle store to simulate a busy fleet."""
    ambulance = world.ambulances[0]
    world.idle_ambulances.items.remove(ambulance)
    return ambulance


def _return_ambulance_at(env, world, ambulance, when: float) -> None:
    def process():
        yield env.timeout(when)
        world.idle_ambulances.put(ambulance)

    env.process(process())


def _start_release_and_dispatcher(env, world, patients) -> None:
    env.process(_release_patients(world, patients))
    env.process(_dispatcher(world))


def test_later_critical_overtakes_earlier_normal_while_ambulance_busy():
    env, world = _make_world(fleet_size=1)
    ambulance = _hold_first_ambulance(world)

    normal = _patient("P-NORMAL", "normal", 0.0)
    critical = _patient("P-CRITICAL", "critical", 2.0)

    env.process(_release_patients(world, [normal, critical]))
    env.process(_dispatcher(world))
    _return_ambulance_at(env, world, ambulance, 5.0)

    env.run(until=6.0)

    assert _dispatch_ids(world)[:1] == ["P-CRITICAL"]
    assert critical.assigned_ambulance == ambulance.ambulance_id
    assert normal.assigned_ambulance is None
    assert normal.status == "waiting_ambulance"


def test_fifo_among_five_equal_priority_patients():
    env, world = _make_world(fleet_size=1)
    ambulance = _hold_first_ambulance(world)
    patients = [
        _patient(f"P-{index}", "normal", float(index - 1))
        for index in range(1, 6)
    ]

    _start_release_and_dispatcher(env, world, patients)
    _return_ambulance_at(env, world, ambulance, 5.0)

    env.run(until=250.0)

    assert _dispatch_ids(world) == ["P-1", "P-2", "P-3", "P-4", "P-5"]


def test_priority_first_then_fifo_across_mixed_priorities():
    env, world = _make_world(fleet_size=1)
    ambulance = _hold_first_ambulance(world)
    patients = [
        _patient("P-NORMAL-1", "normal", 0.0),
        _patient("P-CRITICAL-1", "critical", 1.0),
        _patient("P-NORMAL-2", "normal", 2.0),
        _patient("P-HIGH-1", "high", 3.0),
        _patient("P-CRITICAL-2", "critical", 4.0),
        _patient("P-NORMAL-3", "normal", 5.0),
    ]

    _start_release_and_dispatcher(env, world, patients)
    _return_ambulance_at(env, world, ambulance, 10.0)

    env.run(until=300.0)

    assert _dispatch_ids(world) == [
        "P-CRITICAL-1",
        "P-CRITICAL-2",
        "P-HIGH-1",
        "P-NORMAL-1",
        "P-NORMAL-2",
        "P-NORMAL-3",
    ]


def test_interleaved_insertions_and_removals_keep_priority_and_fifo_order():
    env, world = _make_world(fleet_size=1)
    ambulance = _hold_first_ambulance(world)
    patients = [
        _patient("P-A", "normal", 0.0),
        _patient("P-B", "normal", 1.0),
        _patient("P-C", "critical", 6.0),
        _patient("P-D", "high", 7.0),
        _patient("P-E", "normal", 8.0),
    ]

    _start_release_and_dispatcher(env, world, patients)
    # P-A is dispatched at t=5 because only P-A/P-B are queued then. While
    # P-A's trip is under way, P-C/P-D/P-E enter relative to the queued P-B.
    _return_ambulance_at(env, world, ambulance, 5.0)

    env.run(until=300.0)

    assert _dispatch_ids(world) == ["P-A", "P-C", "P-D", "P-B", "P-E"]


def test_immediate_dispatch_when_ambulance_and_patient_are_available():
    env, world = _make_world(fleet_size=1)
    patient = _patient("P-READY", "normal", 3.0)

    _start_release_and_dispatcher(env, world, [patient])

    env.run(until=3.5)

    dispatch_times = [
        event.time for event in world.event_log if event.kind == "dispatch"
    ]
    assert dispatch_times == [3.0]
    assert patient.assigned_ambulance == world.ambulances[0].ambulance_id
    assert patient.status == "ambulance_assigned"


def test_multiple_ambulances_have_no_duplicate_assignments():
    env, world = _make_world(fleet_size=2)
    patients = [
        _patient(f"P-{index}", "normal", 0.0) for index in range(1, 5)
    ]

    _start_release_and_dispatcher(env, world, patients)

    env.run(until=0.5)

    first_dispatches = [
        event for event in world.event_log if event.kind == "dispatch"
    ]
    assert len(first_dispatches) == 2
    assert len({event.ambulance_id for event in first_dispatches}) == 2
    assert len({event.patient_id for event in first_dispatches}) == 2
    assert [patient.assigned_ambulance is None for patient in patients] == [
        False,
        False,
        True,
        True,
    ]

    env.run(until=250.0)

    assert sorted(_dispatch_ids(world)) == ["P-1", "P-2", "P-3", "P-4"]
    assert all(patient.assigned_ambulance is not None for patient in patients)
    assert all(
        patient.assigned_ambulance in {"AMB-01", "AMB-02"} for patient in patients
    )


def test_empty_patient_queue_has_no_error_or_deadlock():
    env, world = _make_world(fleet_size=1)

    _start_release_and_dispatcher(env, world, [])

    env.run(until=10.0)

    assert env.now == 10.0
    assert _dispatch_ids(world) == []
    ambulance = world.ambulances[0]
    assert ambulance.status == "idle"
    assert ambulance.assigned_patient_id is None


def test_run_simulation_startup_compatibility():
    config = default_config(
        seed=3,
        patient_count=12,
        fleet_size=3,
        horizon_minutes=60.0,
    )

    result = run_simulation(config)

    assert len(result.patients) == 12
    assert len(result.ambulance_stats) == 3
    assert any(event.kind == "dispatch" for event in result.event_log)


def _dispatch_assignments(world):
    return [
        (event.time, event.patient_id, event.ambulance_id)
        for event in world.event_log
        if event.kind == "dispatch"
    ]


def test_multiple_ambulances_available_simultaneously_priority_order():
    # Both ambulances are returned at exactly t=10 (AMB-02's return process
    # spawned first). Queued: normal (t=0), critical (t=1), high (t=2).
    # Assignments at t=10 must be critical->first returned, high->second,
    # normal still waiting; no ambulance or patient assigned twice.
    env, world = _make_world(fleet_size=2)
    amb1, amb2 = world.ambulances
    for amb in (amb1, amb2):
        world.idle_ambulances.items.remove(amb)
    normal = _patient("NORMAL", "normal", 0.0)
    critical = _patient("CRITICAL", "critical", 1.0)
    high = _patient("HIGH", "high", 2.0)

    _start_release_and_dispatcher(env, world, [normal, critical, high])

    def return_at(amb):
        yield env.timeout(10.0)
        world.idle_ambulances.put(amb)

    env.process(return_at(amb2))
    env.process(return_at(amb1))
    env.run(until=11.0)

    assert _dispatch_assignments(world) == [
        (10.0, "CRITICAL", amb2.ambulance_id),
        (10.0, "HIGH", amb1.ambulance_id),
    ]
    assert critical.assigned_ambulance == amb2.ambulance_id
    assert high.assigned_ambulance == amb1.ambulance_id
    assert amb2.assigned_patient_id == "CRITICAL"
    assert amb1.assigned_patient_id == "HIGH"
    assert normal.assigned_ambulance is None
    assert normal.status == "waiting_ambulance"


def test_higher_priority_arrival_at_return_timestamp_wins():
    # Parametrized over spawn order: the critical patient is created (and
    # released) at exactly t=10, the same instant the only ambulance is
    # returned. Either process creation order must dispatch CRITICAL at
    # t=10 ahead of the long-waiting NORMAL -- never NORMAL first.
    for return_first in (False, True):
        env, world = _make_world(fleet_size=1)
        ambulance = _hold_first_ambulance(world)
        normal = _patient("NORMAL", "normal", 0.0)
        critical = _patient("CRITICAL", "critical", 10.0)

        def return_at():
            yield env.timeout(10.0)
            world.idle_ambulances.put(ambulance)

        if return_first:
            env.process(return_at())
            env.process(_release_patients(world, [normal, critical]))
            env.process(_dispatcher(world))
        else:
            _start_release_and_dispatcher(env, world, [normal, critical])
            env.process(return_at())
        env.run(until=11.0)

        assert _dispatch_assignments(world) == [
            (10.0, "CRITICAL", ambulance.ambulance_id)
        ], f"return_first={return_first}"
        assert critical.assigned_ambulance == ambulance.ambulance_id
        assert normal.assigned_ambulance is None
        assert normal.status == "waiting_ambulance"


def test_dispatch_order_reproducible_across_repeated_runs():
    config = default_config(
        seed=3, patient_count=12, fleet_size=3, horizon_minutes=60.0
    )
    runs = [run_simulation(config) for _ in range(2)]

    sequences = [
        [
            (e.time, e.patient_id, e.ambulance_id)
            for e in result.event_log
            if e.kind == "dispatch"
        ]
        for result in runs
    ]
    assert sequences[0]
    assert sequences[0] == sequences[1]
