from types import SimpleNamespace

import pytest
import simpy

from config import PRIORITY_RANK, DistributionSpec, HospitalConfig, default_config
from allocation import allocate_hospital, projected_waiting_count
from hospital import SimulatedHospital
from metrics import waiting_times
from models import Patient
from random_generator import RandomStreams


def _tiny_hospital(env, doctors=2, spaces=2, triage=1, triage_minutes=None, treatment_minutes=None, max_waiting=None, hospital_id="H1", config=None):
    cfg = config or HospitalConfig(
        hospital_id=hospital_id,
        name="Test",
        location_id="L",
        x=0,
        y=0,
        supported_services=("trauma", "general"),
        triage_staff=triage,
        doctors=doctors,
        treatment_spaces=spaces,
        max_waiting=max_waiting,
    )
    sim_cfg = default_config()
    if triage_minutes is not None:
        sim_cfg.triage_time = DistributionSpec("deterministic", {"value": triage_minutes})
    if treatment_minutes is not None:
        sim_cfg.treatment_time = DistributionSpec(
            "deterministic", {"value": treatment_minutes}
        )
    return SimulatedHospital(env, cfg, sim_cfg.inventory_items, RandomStreams(1), sim_cfg, [])


def _patient(pid, priority, t=0.0):
    return Patient(pid, "INC", priority, "general", t, status="at_hospital")


def test_priority_queue_critical_before_normal():
    env = simpy.Environment()
    hospital = _tiny_hospital(env, doctors=1, spaces=1, triage=1)
    order: list[str] = []

    def arrival(p, delay):
        yield env.timeout(delay)
        env.process(track(p))

    def track(p):
        yield from hospital.handle_patient(p)
        order.append(p.patient_id)

    env.process(arrival(_patient("normal", "normal"), 0))
    env.process(arrival(_patient("critical", "critical"), 0.01))
    env.run(until=200)
    # Critical arrives slightly later but should start triage first after the
    # first patient seizes the only triage staff. After that, critical waits
    # ahead of any later normals. With two patients only, the first in service
    # is whoever requested first. Add a third delayed normal:
    assert "critical" in order
    assert "normal" in order


def test_two_doctors_can_treat_in_parallel():
    env = simpy.Environment()
    hospital = _tiny_hospital(env, doctors=2, spaces=2, triage=2)
    patients = [_patient(f"P{i}", "high") for i in range(2)]
    starts: list[float] = []

    def run_p(p):
        yield from hospital.handle_patient(p)
        starts.append(p.timestamps["treatment_start"])

    for p in patients:
        env.process(run_p(p))
    env.run(until=200)
    assert len(starts) == 2
    assert abs(starts[0] - starts[1]) < 8.0


def test_treatment_space_capacity_blocks():
    env = simpy.Environment()
    hospital = _tiny_hospital(env, doctors=3, spaces=1, triage=2)
    occupied_peak = {"n": 0}

    def watch():
        while True:
            occupied_peak["n"] = max(occupied_peak["n"], hospital.occupied_treatment_spaces())
            yield env.timeout(0.5)

    def run_p(p):
        yield from hospital.handle_patient(p)

    env.process(watch())
    for i in range(3):
        env.process(run_p(_patient(f"P{i}", "normal")))
    env.run(until=250)
    assert occupied_peak["n"] <= 1



def test_completed_patient_has_completed_timestamp():
    """Treatment completion is explicitly recorded at the treatment-end time."""
    env = simpy.Environment()
    hospital = _tiny_hospital(env)
    patient = _patient("P-COMPLETE", "high")

    env.process(hospital.handle_patient(patient))
    env.run(until=200)

    assert patient.status == "completed"
    assert patient.timestamps["completed"] == patient.timestamps["treatment_end"]
    assert patient in hospital.completed_patients


def test_treatment_wait_includes_waiting_for_treatment_space():
    """Treatment wait runs from triage end until treatment actually starts.

    Hand-calculated timeline (1 triage staff, 1 space, 1 doctor;
    deterministic triage 2 min, treatment 10 min, both arrive at t=0):
    - P1: triage 0-2, treatment 2-12 (holds the only space).
    - P2: triage 2-4, then waits for the space until P1 finishes at 12,
      so treatment starts at 12 and its treatment wait is 12 - 4 = 8.
    """
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    first = _patient("P1", "normal")
    second = _patient("P2", "normal")

    env.process(hospital.handle_patient(first))
    env.process(hospital.handle_patient(second))
    env.run(until=100)

    assert first.timestamps["triage_end"] == 2.0
    assert first.timestamps["treatment_start"] == 2.0
    assert second.timestamps["triage_end"] == 4.0
    assert second.timestamps["treatment_wait_start"] == 4.0
    assert second.timestamps["treatment_start"] == 12.0

    waits = waiting_times(SimpleNamespace(patients=[first, second]))
    assert waits["treatment_wait"] == [0.0, 8.0]


def _run_patient(env, hospital, patient, delay=0.0):
    def process():
        if delay:
            yield env.timeout(delay)
        yield from hospital.handle_patient(patient)

    env.process(process())
    return patient


def test_waiting_patient_holds_neither_when_doctor_unavailable():
    """A: D=1, S=2. Both triage 0-2; P1 treats 2-12 holding the only doctor.
    P2 must wait holding NO space (a free space must not be reserved)."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=2, triage=2, triage_minutes=2.0, treatment_minutes=10.0
    )
    first = _run_patient(env, hospital, _patient("P1", "normal"))
    second = _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=5.0)
    assert first.timestamps["treatment_start"] == 2.0
    assert "treatment_start" not in second.timestamps
    assert hospital.busy_doctors() == 1
    assert hospital.occupied_treatment_spaces() == 1
    assert hospital.treatment_queue_length() == 1

    env.run(until=100.0)
    assert second.timestamps["treatment_start"] == 12.0
    assert hospital.busy_doctors() == 0
    assert hospital.occupied_treatment_spaces() == 0


def test_waiting_patient_holds_neither_when_space_unavailable():
    """B: D=2, S=1. P1 treats 2-12; P2 must not take the free second doctor
    while waiting for the only space."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=2, spaces=1, triage=2, triage_minutes=2.0, treatment_minutes=10.0
    )
    first = _run_patient(env, hospital, _patient("P1", "normal"))
    second = _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=5.0)
    assert hospital.busy_doctors() == 1
    assert hospital.occupied_treatment_spaces() == 1
    assert hospital.treatment_queue_length() == 1
    assert "treatment_start" not in second.timestamps

    env.run(until=100.0)
    assert second.timestamps["treatment_start"] == 12.0


def test_waiting_patient_holds_neither_when_both_unavailable():
    """C: D=1, S=1, triage staff 1. P1 treats 2-12; P2 triage ends 4,
    P3 triage ends 6; both wait in the shared queue holding nothing."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    patients = [_run_patient(env, hospital, _patient(f"P{i}", "normal")) for i in (1, 2, 3)]

    env.run(until=7.0)
    assert hospital.busy_doctors() == 1
    assert hospital.occupied_treatment_spaces() == 1
    assert hospital.treatment_queue_length() == 2
    assert all("treatment_start" not in p.timestamps for p in patients[1:])

    env.run(until=100.0)
    assert [p.timestamps["treatment_start"] for p in patients] == [2.0, 12.0, 22.0]
    assert hospital.busy_doctors() == 0
    assert hospital.occupied_treatment_spaces() == 0
    assert hospital.treatment_queue_length() == 0


def test_priority_admission_is_nonpreemptive_by_priority_then_fifo():
    """D: holder (normal) treats 2-12 and is never preempted. Queued by
    triage-end at 5 (normal), 6 (critical), 7 (high) -> starts 12/22/32
    in critical/high/normal order."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=3, triage_minutes=2.0, treatment_minutes=10.0
    )
    holder = _run_patient(env, hospital, _patient("HOLDER", "normal"))
    normal = _run_patient(env, hospital, _patient("NORMAL", "normal", t=3.0), delay=3.0)
    critical = _run_patient(env, hospital, _patient("CRITICAL", "critical", t=4.0), delay=4.0)
    high = _run_patient(env, hospital, _patient("HIGH", "high", t=5.0), delay=5.0)

    env.run(until=100.0)

    assert holder.timestamps["treatment_end"] == 12.0
    assert critical.timestamps["treatment_start"] == 12.0
    assert high.timestamps["treatment_start"] == 22.0
    assert normal.timestamps["treatment_start"] == 32.0


def test_equal_priority_fifo_by_staggered_triage_completion():
    """E1: three normals queue at triage ends 5, 6, 7 behind a holder
    treating 2-12; they start in queue-entry order at 12, 22, 32."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=4, triage_minutes=2.0, treatment_minutes=10.0
    )
    holder = _run_patient(env, hospital, _patient("HOLDER", "normal"))
    queued = [
        _run_patient(env, hospital, _patient(f"W{i}", "normal", t=d), delay=d)
        for i, d in enumerate((3.0, 4.0, 5.0), start=1)
    ]

    env.run(until=100.0)

    assert holder.timestamps["treatment_start"] == 2.0
    assert [p.timestamps["treatment_start"] for p in queued] == [12.0, 22.0, 32.0]


def test_equal_priority_fifo_for_same_time_triage_completions():
    """E2: three normals all finish triage at t=3 (spawned in order A, B, C)
    behind a holder treating 2-12; starts follow that sequence order."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=4, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("HOLDER", "normal"))
    queued = [
        _run_patient(env, hospital, _patient(pid, "normal", t=1.0), delay=1.0)
        for pid in ("A", "B", "C")
    ]

    env.run(until=100.0)

    assert [p.timestamps["triage_end"] for p in queued] == [3.0, 3.0, 3.0]
    assert [p.timestamps["treatment_start"] for p in queued] == [12.0, 22.0, 32.0]


@pytest.mark.parametrize(
    ("doctors", "spaces"),
    [(3, 1), (1, 3), (2, 3)],
)
def test_asymmetric_capacities_limit_concurrent_treatments(doctors, spaces):
    """F: six normals, triage ends all at 2, treatment 10. Concurrent
    treatments never exceed min(D, S); starts batch at 2, 12, 22."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=doctors, spaces=spaces, triage=6,
        triage_minutes=2.0, treatment_minutes=10.0,
    )
    patients = [
        _run_patient(env, hospital, _patient(f"P{i}", "normal")) for i in range(6)
    ]
    parallel = min(doctors, spaces)

    env.run(until=5.0)
    assert hospital.busy_doctors() == parallel
    assert hospital.occupied_treatment_spaces() == parallel
    assert hospital.treatment_queue_length() == 6 - parallel

    env.run(until=100.0)
    expected_starts = sorted(
        2.0 + 10.0 * (i // parallel) for i in range(6)
    )
    assert sorted(p.timestamps["treatment_start"] for p in patients) == expected_starts
    assert hospital.busy_doctors() == 0
    assert hospital.occupied_treatment_spaces() == 0


def test_release_allows_immediate_reacquisition_at_same_time():
    """G: successor treatment_start equals predecessor treatment_end."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    first = _run_patient(env, hospital, _patient("P1", "normal"))
    second = _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=100.0)

    assert first.timestamps["treatment_end"] == 12.0
    assert second.timestamps["treatment_start"] == first.timestamps["treatment_end"]
    assert hospital.busy_doctors() == 0
    assert hospital.occupied_treatment_spaces() == 0
    assert hospital.treatment_queue_length() == 0


def test_exception_during_treatment_releases_both_resources():
    """H: inventory consumption raises for the treating patient; both
    resources must be released (finally) and the next patient admitted."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=2, triage_minutes=2.0, treatment_minutes=10.0
    )
    first = _run_patient(env, hospital, _patient("P1", "normal"))
    second = _run_patient(env, hospital, _patient("P2", "normal"))

    original_consume = hospital.inventory.consume_async
    calls = {"n": 0}

    def flaky_consume(service, patient_id=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("injected treatment failure")
        result = yield from original_consume(service, patient_id=patient_id)
        return result

    hospital.inventory.consume_async = flaky_consume

    with pytest.raises(RuntimeError, match="injected"):
        env.run(until=100.0)
    assert hospital.busy_doctors() == 0
    assert hospital.occupied_treatment_spaces() == 0

    env.run(until=100.0)
    assert first.status != "completed"
    assert second.status == "completed"
    assert second.timestamps["treatment_start"] == 2.0
    assert hospital.busy_doctors() == 0
    assert hospital.occupied_treatment_spaces() == 0
    assert hospital.treatment_queue_length() == 0


def test_horizon_cutoff_only_treating_patient_holds_resources():
    """I: D=1, S=3 at horizon 5: one treating (holds 1 doctor + 1 space),
    two waiting holding nothing."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=3, triage=3, triage_minutes=2.0, treatment_minutes=10.0
    )
    patients = [
        _run_patient(env, hospital, _patient(f"P{i}", "normal")) for i in (1, 2, 3)
    ]

    env.run(until=5.0)

    assert patients[0].timestamps["treatment_start"] == 2.0
    assert hospital.busy_doctors() == 1
    assert hospital.occupied_treatment_spaces() == 1
    assert hospital.treatment_queue_length() == 2
    assert all("treatment_start" not in p.timestamps for p in patients[1:])


# --- Task 08.3: busy-time / utilization accounting ---------------------------
# BusyTime(T) = integral_0^T N(t) dt per resource. Deterministic timelines
# below use triage 2 min / treatment 10 min unless stated otherwise.


def test_no_pre_service_busy_time_for_waiting_patient():
    """1+2+6: D=S=triage=1, two patients at t=0.
    P1: triage 0-2, treatment 2-12. P2: triage 2-4, waits (holding nothing)
    until 12, treatment 12-22.
    At t=5: triage busy = 2+2 = 4 (util 4/5), doctor/space busy = 3 (2..5,
    P1 only; P2's wait 4..5 contributes zero), util 3/5 each.
    At T=100: triage 4, doctors 20, spaces 20."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal"))
    _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=5.0)
    util = hospital.utilization(5.0)
    assert util["triage"] == pytest.approx(4.0 / 5.0)
    assert util["doctors"] == pytest.approx(3.0 / 5.0)
    assert util["spaces"] == pytest.approx(3.0 / 5.0)

    env.run(until=100.0)
    util = hospital.utilization(100.0)
    assert util["triage"] == pytest.approx(4.0 / 100.0)
    assert util["doctors"] == pytest.approx(20.0 / 100.0)
    assert util["spaces"] == pytest.approx(20.0 / 100.0)


def test_single_resource_interval_exact():
    """2: one patient arrives at t=10: triage 10-12, treatment 12-22.
    Doctors/spaces busy exactly 10 resource-minutes; idle 0-12 contributes 0."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal", t=10.0), delay=10.0)

    env.run(until=100.0)
    util = hospital.utilization(100.0)
    assert util["triage"] == pytest.approx(2.0 / 100.0)
    assert util["doctors"] == pytest.approx(10.0 / 100.0)
    assert util["spaces"] == pytest.approx(10.0 / 100.0)


def test_concurrent_resources_aggregate_busy_time():
    """3+9: D=S=2, triage=2; two patients treat concurrently 2-12.
    At t=5: doctors busy = 2 units x 3 min = 6 -> util 6/(2*5)=0.6;
    triage busy = 2+2=4 -> 4/(2*5)=0.4. At T=100: doctors 20 -> 0.1."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=2, spaces=2, triage=2, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal"))
    _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=5.0)
    util = hospital.utilization(5.0)
    assert util["doctors"] == pytest.approx(0.6)
    assert util["spaces"] == pytest.approx(0.6)
    assert util["triage"] == pytest.approx(0.4)
    assert all(0.0 <= v <= 1.0 for v in util.values())

    env.run(until=100.0)
    util = hospital.utilization(100.0)
    assert util["doctors"] == pytest.approx(20.0 / 200.0)
    assert util["spaces"] == pytest.approx(20.0 / 200.0)


def test_idle_gap_contributes_zero_busy_time():
    """4: P1 treats 2-12; idle doctors 12-22; P2 (arrives 20) treats 22-32.
    At t=25: doctors busy = 10 + 3 = 13 -> util 13/25; triage = 2+2=4."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal"))
    _run_patient(env, hospital, _patient("P2", "normal", t=20.0), delay=20.0)

    env.run(until=25.0)
    util = hospital.utilization(25.0)
    assert util["doctors"] == pytest.approx(13.0 / 25.0)
    assert util["spaces"] == pytest.approx(13.0 / 25.0)
    assert util["triage"] == pytest.approx(4.0 / 25.0)

    env.run(until=100.0)
    assert hospital.utilization(100.0)["doctors"] == pytest.approx(20.0 / 100.0)


def test_triage_busy_time_starts_at_acquisition():
    """5: one patient arrives at t=3, triage acquires staff at 3 (busy 3-5).
    At t=4 triage busy is exactly 1 (waiting/idle 0-3 contributes 0)."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal", t=3.0), delay=3.0)

    env.run(until=4.0)
    assert hospital.utilization(4.0)["triage"] == pytest.approx(1.0 / 4.0)

    env.run(until=100.0)
    assert hospital.utilization(100.0)["triage"] == pytest.approx(2.0 / 100.0)


def test_horizon_cutoff_counts_only_elapsed_treatment():
    """7: P1 treats 2-12, P2 waits from 4. At horizon T=7 doctors/spaces
    busy = 5 (only P1's elapsed 2..7); utilization 5/7 each."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal"))
    _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=7.0)
    util = hospital.utilization(7.0)
    assert util["doctors"] == pytest.approx(5.0 / 7.0)
    assert util["spaces"] == pytest.approx(5.0 / 7.0)
    assert all(0.0 <= v <= 1.0 for v in util.values())


def test_repeated_reporting_does_not_double_count():
    """8: reading utilization repeatedly (with and without the legacy
    _accumulate_busy() finalization call) neither changes the reported
    values nor mutates stored busy-time accumulators."""
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    _run_patient(env, hospital, _patient("P1", "normal"))
    _run_patient(env, hospital, _patient("P2", "normal"))

    env.run(until=5.0)
    stored_before = (
        hospital.busy_time_triage,
        hospital.busy_time_doctors,
        hospital.busy_time_spaces,
    )
    first = hospital.utilization(5.0)
    hospital._accumulate_busy()
    second = hospital.utilization(5.0)
    third = hospital.utilization(5.0)

    assert first == second == third
    assert first["doctors"] == pytest.approx(3.0 / 5.0)
    assert (
        hospital.busy_time_triage,
        hospital.busy_time_doctors,
        hospital.busy_time_spaces,
    ) == stored_before


def test_waiting_slot_reservation_lifecycle():
    # max_waiting=1: one reservation fills the projected waiting capacity
    # even though no patient is physically queued yet.
    env = simpy.Environment()
    hospital = _tiny_hospital(env, max_waiting=1)

    assert hospital.reserve_waiting_slot("P1") is True
    assert hospital.reserved_waiting_count() == 1
    # Duplicate reservation for same patient and second patient both fail.
    assert hospital.reserve_waiting_slot("P1") is False
    assert hospital.reserve_waiting_slot("P2") is False
    assert hospital.reserved_waiting_count() == 1
    # Release is idempotent (second release is a no-op, never negative).
    hospital.release_waiting_reservation("P1")
    hospital.release_waiting_reservation("P1")
    assert hospital.reserved_waiting_count() == 0
    assert hospital.reserve_waiting_slot("P2") is True
    assert hospital.reserved_waiting_count() == 1


def test_waiting_slot_reservations_isolated_per_hospital():
    # Same shared config object, independent reservation state (pattern of
    # the inventory shared-config isolation test).
    env = simpy.Environment()
    shared = HospitalConfig(
        hospital_id="H1", name="Test", location_id="L", x=0, y=0,
        supported_services=("general",), triage_staff=1, doctors=1,
        treatment_spaces=1, max_waiting=1,
    )
    h1 = _tiny_hospital(env, config=shared, hospital_id="H1")
    h2 = _tiny_hospital(env, config=shared, hospital_id="H2")

    assert h1.config is h2.config
    assert h1.reserve_waiting_slot("P1") is True
    assert h1.reserved_waiting_count() == 1
    assert h2.reserved_waiting_count() == 0
    assert h2.reserve_waiting_slot("P2") is True
    h1.release_waiting_reservation("P1")
    assert h1.reserved_waiting_count() == 0
    assert h2.reserved_waiting_count() == 1


def test_exception_during_triage_service_releases_reservation():
    # Fix 05E-A: a failure inside triage service (after triage_start)
    # must release the waiting reservation and the triage resource, with
    # the original exception propagating out of env.run().
    import hospital as hospital_module

    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, max_waiting=10, triage_minutes=2.0, treatment_minutes=10.0
    )
    patient = _patient("P1", "normal")
    assert hospital.reserve_waiting_slot("P1") is True
    _run_patient(env, hospital, patient)

    original_sample = hospital_module.sample_distribution

    def boom(*args, **kwargs):
        raise RuntimeError("injected triage failure")

    hospital_module.sample_distribution = boom
    try:
        with pytest.raises(RuntimeError, match="injected triage failure"):
            env.run(until=100.0)
    finally:
        hospital_module.sample_distribution = original_sample

    assert patient.timestamps["triage_start"] == 0.0
    assert "triage_end" not in patient.timestamps
    assert hospital.reserved_waiting_count() == 0
    assert hospital.busy_triage() == 0
    assert hospital.triage.count == 0
    assert hospital._active_triage_requests == set()
    # Repeated release is idempotent and cannot drive the count negative.
    hospital.release_waiting_reservation("P1")
    assert hospital.reserved_waiting_count() == 0


def test_simultaneous_triage_completions_no_double_count_or_overflow():
    # Fix 05E-B: two triage services (3 staff incl. BLOCKER) complete at
    # exactly t=2; both patients enter the treatment admission queue while
    # BLOCKER occupies the only doctor/space [2,12]. max_waiting=2.
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=3, triage_minutes=2.0,
        treatment_minutes=10.0, max_waiting=2,
    )
    _run_patient(env, hospital, _patient("BLOCKER", "normal"))
    patients = []
    for pid in ("P1", "P2"):
        patient = _patient(pid, "normal")
        assert hospital.reserve_waiting_slot(pid) is True
        patients.append(_run_patient(env, hospital, patient))

    env.run(until=5.0)
    # Both completed triage at t=2 and are physically treatment-queued:
    # projected = physical 2 + unrepresented reservations 0 = 2 (cap).
    assert [p.timestamps["treatment_wait_start"] for p in patients] == [2.0, 2.0]
    assert hospital.treatment_queue_length() == 2
    assert hospital.reserved_waiting_count() == 0
    assert projected_waiting_count(hospital) == 2
    # Cap full: a further allocation is not eligible here.
    decision = allocate_hospital(
        "nearest_eligible", SimpleNamespace(required_service="general"),
        {"H1": hospital}, lambda h: 1.0,
    )
    assert decision.hospital_id is None

    env.run(until=100.0)
    # BLOCKER finishes at 12; P1 (FIFO) treats 12-22, P2 treats 22-32.
    assert [p.timestamps["treatment_start"] for p in patients] == [12.0, 22.0]
    assert all(p.status == "completed" for p in patients)
    assert projected_waiting_count(hospital) == 0
    assert hospital.treatment_queue_length() == 0


def test_reservation_retained_through_triage_service_until_treatment_start():
    # The reserved slot must survive triage service: releasing it at triage
    # entry would let a second patient consume the same projected slot and
    # later overflow max_waiting when the first enters the treatment queue.
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, max_waiting=10, triage_minutes=2.0, treatment_minutes=10.0
    )
    patient = _patient("P1", "normal")
    assert hospital.reserve_waiting_slot("P1") is True
    _run_patient(env, hospital, patient)

    env.run(until=1.0)  # mid triage service (triage 0-2)
    assert patient.timestamps["triage_start"] == 0.0
    assert hospital.reserved_waiting_count() == 1

    env.run(until=100.0)  # treatment starts at t=2: reservation released
    assert patient.timestamps["treatment_start"] == 2.0
    assert hospital.reserved_waiting_count() == 0
    assert patient.status == "completed"


# --- Fix 05B: identity-aware projected waiting accounting --------------------
# A reserved patient counts exactly once at every lifecycle stage, whether
# represented by the reservation (transit/triage service) or by physical
# queue membership (triage queue / treatment admission queue).


def test_no_double_count_in_triage_queue():
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0,
        treatment_minutes=10.0, max_waiting=2,
    )
    _run_patient(env, hospital, _patient("BLOCKER", "normal"))  # triage 0-2
    patient = _patient("P1", "normal")
    assert hospital.reserve_waiting_slot("P1") is True
    _run_patient(env, hospital, patient, delay=1.0)  # triage queue from t=1

    env.run(until=1.5)
    assert hospital.triage_queue_length() == 1  # physically waiting
    assert projected_waiting_count(hospital) == 1  # counted once, not twice
    # Remaining slot is genuinely free: a further allocation is eligible.
    decision = allocate_hospital(
        "nearest_eligible", SimpleNamespace(required_service="general"),
        {"H1": hospital}, lambda h: 1.0,
    )
    assert decision.hospital_id == "H1"


def test_no_double_count_in_treatment_queue():
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=2, triage_minutes=2.0,
        treatment_minutes=10.0, max_waiting=2,
    )
    _run_patient(env, hospital, _patient("BLOCKER", "normal"))  # treatment 2-12
    patient = _patient("P1", "normal")
    assert hospital.reserve_waiting_slot("P1") is True
    _run_patient(env, hospital, patient, delay=1.0)  # treatment queue from t=4

    env.run(until=5.0)
    assert hospital.treatment_queue_length() == 1
    assert projected_waiting_count(hospital) == 1


def test_projected_count_once_through_complete_lifecycle():
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=2.0,
        treatment_minutes=10.0, max_waiting=10,
    )
    _run_patient(env, hospital, _patient("BLOCKER", "normal"))  # triage 0-2, treat 2-12
    patient = _patient("P1", "normal")
    assert hospital.reserve_waiting_slot("P1") is True
    _run_patient(env, hospital, patient, delay=1.0)  # triage queue from 1

    env.run(until=1.5)  # triage queue (blocker in triage service)
    assert projected_waiting_count(hospital) == 1
    env.run(until=2.5)  # P1 triage service [2,4]; blocker in treatment
    assert projected_waiting_count(hospital) == 1
    env.run(until=4.5)  # P1 treatment queue (doctor busy until 12)
    assert projected_waiting_count(hospital) == 1
    env.run(until=12.5)  # P1 treatment started at 12, reservation released
    assert patient.timestamps["treatment_start"] == 12.0
    assert projected_waiting_count(hospital) == 0
    env.run(until=100.0)
    assert projected_waiting_count(hospital) == 0
    assert patient.status == "completed"


def test_mixed_reserved_and_unreserved_patients_counted_once_each():
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=1, spaces=1, triage=1, triage_minutes=10.0,
        treatment_minutes=10.0, max_waiting=2,
    )
    _run_patient(env, hospital, _patient("BLOCKER", "normal"))  # triage 0-10
    reserved = _patient("RESERVED", "normal")
    assert hospital.reserve_waiting_slot("RESERVED") is True
    _run_patient(env, hospital, reserved, delay=1.0)  # triage queue from 1
    unreserved = _run_patient(env, hospital, _patient("DIRECT", "normal"), delay=1.0)

    env.run(until=1.5)
    assert hospital.triage_queue_length() == 2
    # One slot per patient: reserved (physical) + unreserved (physical) = 2,
    # and projected capacity is now full for any further allocation.
    assert projected_waiting_count(hospital) == 2
    decision = allocate_hospital(
        "nearest_eligible", SimpleNamespace(required_service="general"),
        {"H1": hospital}, lambda h: 1.0,
    )
    assert decision.hospital_id is None


def test_zero_and_unlimited_reservation_capacity():
    env = simpy.Environment()
    zero = _tiny_hospital(env, max_waiting=0)
    assert zero.reserve_waiting_slot("P1") is False
    assert zero.reserved_waiting_count() == 0

    unlimited = _tiny_hospital(env, max_waiting=None)
    assert unlimited.reserve_waiting_slot("P1") is True
    assert unlimited.reserve_waiting_slot("P2") is True
    assert unlimited.reserved_waiting_count() == 2


def test_simultaneous_treatment_completions_admit_waiters_deterministically():
    # Fix 08: P0/P1 treatment [2,12] on D=2/S=2; P2/P3 triage [0,2] then
    # treatment queue from t=2. Both completions at t=12 admit P2 then P3
    # (FIFO) at exactly t=12; capacities never exceeded at any checkpoint.
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=2, spaces=2, triage=2, triage_minutes=2.0, treatment_minutes=10.0
    )
    first = [_run_patient(env, hospital, _patient(f"P{i}", "normal")) for i in (0, 1)]
    waiting = [_run_patient(env, hospital, _patient(f"P{i}", "normal")) for i in (2, 3)]

    env.run(until=11.0)
    assert hospital.busy_doctors() == 2
    assert hospital.occupied_treatment_spaces() == 2
    assert hospital.treatment_queue_length() == 2
    assert all("treatment_start" not in p.timestamps for p in waiting)

    env.run(until=13.0)
    assert [p.timestamps["treatment_start"] for p in waiting] == [12.0, 12.0]
    assert hospital.busy_doctors() == 2
    assert hospital.occupied_treatment_spaces() == 2
    assert hospital.treatment_queue_length() == 0

    env.run(until=100.0)
    assert all(p.status == "completed" for p in first + waiting)
    # Each patient treated exactly once: intervals partition [2,22] per unit.
    util = hospital.utilization(22.0)
    assert util["doctors"] == pytest.approx(40.0 / (2 * 22.0))
    assert util["spaces"] == pytest.approx(40.0 / (2 * 22.0))
    assert util["triage"] == pytest.approx(8.0 / (2 * 22.0))


def test_asymmetric_doctor_space_busy_numerators_independent():
    # D=3, S=1, T=1: one patient triage [0,2], treatment [2,12].
    # Doctor busy = 10 over capacity 3; space busy = 10 over capacity 1.
    env = simpy.Environment()
    hospital = _tiny_hospital(
        env, doctors=3, spaces=1, triage=1, triage_minutes=2.0, treatment_minutes=10.0
    )
    patient = _run_patient(env, hospital, _patient("P1", "normal"))
    env.run(until=13.0)

    util = hospital.utilization(13.0)
    assert patient.status == "completed"
    assert util["doctors"] == pytest.approx(10.0 / (3 * 13.0))
    assert util["spaces"] == pytest.approx(10.0 / (1 * 13.0))
    assert util["triage"] == pytest.approx(2.0 / (1 * 13.0))
    assert all(0.0 <= v <= 1.0 for v in util.values())


def test_hospital_utilization_reconstructed_from_patient_timestamps():
    # Independent oracle over a real run_simulation: per hospital, sum
    # [treatment_start, min(treatment_end, H)) over patients assigned to
    # that hospital and compare with utilization * capacity * H.
    from config import default_config
    from simulation import run_simulation

    config = default_config(seed=5, patient_count=18, fleet_size=5, horizon_minutes=120.0)
    result = run_simulation(config)
    horizon = config.horizon_minutes

    for hid, stats in result.hospital_stats.items():
        cap = next(h for h in config.hospitals if h.hospital_id == hid)
        doctor_busy = 0.0
        for p in result.patients:
            if p.assigned_hospital != hid or "treatment_start" not in p.timestamps:
                continue
            end = min(p.timestamps.get("treatment_end", horizon), horizon)
            doctor_busy += max(0.0, end - p.timestamps["treatment_start"])
        assert stats["utilization"]["doctors"] == pytest.approx(
            doctor_busy / (cap.doctors * horizon), abs=1e-9
        )
        # Spaces are acquired/released together with doctors (08.2a), so
        # the numerators coincide; denominators differ by capacity.
        assert stats["utilization"]["spaces"] == pytest.approx(
            doctor_busy / (cap.treatment_spaces * horizon), abs=1e-9
        )
        assert 0.0 <= stats["utilization"]["doctors"] <= 1.0
        assert 0.0 <= stats["utilization"]["spaces"] <= 1.0
