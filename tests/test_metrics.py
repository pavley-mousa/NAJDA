"""Task 10 / Bug Fix F1 tests: population accounting in run_kpis.

Definitions under test:
- entered = patients released into the simulation (``waiting_ambulance``
  timestamp present — stamped by _release_patients at release).
- not_yet_released = generated patients with no ``waiting_ambulance``
  timestamp (still scheduled for a future release at the horizon).
- still_in_system = entered - completed - unallocated.

Invariants: generated = entered + not_yet_released and
entered = completed + unallocated + still_in_system.
"""

from types import SimpleNamespace

import pytest
import simpy

from config import (
    AmbulanceConfig,
    DistributionSpec,
    HospitalConfig,
    SimulationConfig,
    default_config,
)
from incident_generator import generate_incident_and_patients
from metrics import run_kpis, summarise_samples, waiting_times
from models import Incident, Patient
from random_generator import RandomStreams
from simulation import SimulationResult, SimulationWorld, _dispatcher, _release_patients, run_simulation


def _result(patients):
    return SimpleNamespace(patients=patients, hospital_stats={}, ambulance_stats=[])


def _patient(patient_id, status, timestamps, creation_time=0.0):
    return Patient(
        patient_id,
        "INC",
        "normal",
        "general",
        creation_time,
        status=status,
        timestamps=dict(timestamps),
    )


def _assert_invariants(kpis):
    assert kpis["generated"] == kpis["entered"] + kpis["not_yet_released"]
    assert kpis["entered"] == (
        kpis["completed"] + kpis["unallocated"] + kpis["still_in_system"]
    )


def test_audit_scenario_short_horizon_counts_only_entered_patients():
    # Confirmed audit reproduction: seed 5, 18 generated, horizon 10 ->
    # 5 entered, 13 not yet released, 5 still in system, 0 completed.
    result = run_simulation(
        default_config(seed=5, patient_count=18, fleet_size=5, horizon_minutes=10.0)
    )
    kpis = run_kpis(result)

    assert kpis["generated"] == 18
    assert kpis["entered"] == 5
    assert kpis["not_yet_released"] == 13
    assert kpis["completed"] == 0
    assert kpis["unallocated"] == 0
    assert kpis["still_in_system"] == 5
    _assert_invariants(kpis)


def test_zero_generated_patients():
    kpis = run_kpis(_result([]))

    assert kpis["generated"] == 0
    assert kpis["entered"] == 0
    assert kpis["not_yet_released"] == 0
    assert kpis["completed"] == 0
    assert kpis["unallocated"] == 0
    assert kpis["still_in_system"] == 0
    _assert_invariants(kpis)


def test_all_patients_completed():
    entered_ts = {"created": 0.0, "waiting_ambulance": 0.0}
    patients = [
        _patient(f"P{i}", "completed", entered_ts) for i in range(3)
    ]
    kpis = run_kpis(_result(patients))

    assert kpis["generated"] == 3
    assert kpis["entered"] == 3
    assert kpis["not_yet_released"] == 0
    assert kpis["completed"] == 3
    assert kpis["still_in_system"] == 0
    _assert_invariants(kpis)


def test_unallocated_patients_are_entered_and_terminal():
    entered_ts = {"created": 0.0, "waiting_ambulance": 0.0}
    patients = [
        _patient(f"P{i}", "unallocated", entered_ts) for i in range(2)
    ]
    kpis = run_kpis(_result(patients))

    assert kpis["entered"] == 2
    assert kpis["unallocated"] == 2
    assert kpis["still_in_system"] == 0
    _assert_invariants(kpis)


def test_mixed_population_categories():
    completed = [
        _patient(f"C{i}", "completed", {"created": 0.0, "waiting_ambulance": 0.0})
        for i in range(2)
    ]
    unallocated = [
        _patient("U1", "unallocated", {"created": 0.0, "waiting_ambulance": 1.0})
    ]
    entered_incomplete = [
        _patient("W1", "waiting_ambulance", {"created": 0.0, "waiting_ambulance": 2.0}),
        _patient(
            "A1", "ambulance_assigned",
            {"created": 0.0, "waiting_ambulance": 3.0, "ambulance_assigned": 4.0},
            creation_time=0.0,
        ),
    ]
    not_yet_released = [
        _patient(
            f"F{i}", "created", {"created": 20.0 + i}, creation_time=20.0 + i
        )
        for i in range(3)
    ]
    patients = completed + unallocated + entered_incomplete + not_yet_released

    kpis = run_kpis(_result(patients))

    assert kpis["generated"] == 8
    assert kpis["entered"] == 5
    assert kpis["not_yet_released"] == 3
    assert kpis["completed"] == 2
    assert kpis["unallocated"] == 1
    assert kpis["still_in_system"] == 2
    _assert_invariants(kpis)


# --- Bug Fix F2: response time = hospital arrival - incident report --------


def _result_with_incident(patients, incident, config):
    return SimulationResult(
        config=config,
        incident=incident,
        patients=patients,
        event_log=[],
        hospital_stats={},
        ambulance_stats=[],
        horizon=config.horizon_minutes,
        seed=config.seed,
        strategy=config.allocation_strategy,
    )


def _generated_patients(patient_count=3, report_time=10.0, interarrival=3.0):
    config = default_config(
        seed=1, patient_count=patient_count, fleet_size=1, horizon_minutes=100.0
    )
    config.incident_report_time = report_time
    config.arrival_distribution = DistributionSpec(
        "deterministic", {"value": interarrival}
    )
    incident, patients = generate_incident_and_patients(config, RandomStreams(1))
    assert incident.report_time == report_time
    assert all(p.incident_id == incident.incident_id for p in patients)
    return config, incident, patients


def test_response_time_uses_incident_report_time_exact_example():
    # Report 10.0, creation 13.5, hospital arrival 20.0 -> response 10.0
    # (current creation-based calculation incorrectly yields 6.5).
    config, incident, _ = _generated_patients(patient_count=1)
    patient = Patient(
        "P-EXACT", incident.incident_id, "normal", "general", 13.5,
        arrival_time=20.0, timestamps={"created": 13.5},
    )
    result = _result_with_incident([patient], incident, config)

    assert waiting_times(result)["response_time"] == [10.0]
    assert run_kpis(result)["mean_response_time"] == 10.0


def test_response_time_coincident_report_and_creation_unchanged():
    # First generated patient: creation == incident report time (10.0).
    config, incident, patients = _generated_patients(patient_count=1)
    assert patients[0].creation_time == incident.report_time == 10.0
    patients[0].arrival_time = 25.0
    result = _result_with_incident(patients, incident, config)

    assert waiting_times(result)["response_time"] == [15.0]
    assert run_kpis(result)["mean_response_time"] == 15.0


def test_response_time_multiple_patients_with_different_offsets():
    # Creations 10/13/16 (report 10), arrivals 20/25/30 -> responses 10/15/20.
    config, incident, patients = _generated_patients(patient_count=3)
    assert [p.creation_time for p in patients] == [10.0, 13.0, 16.0]
    for patient, arrival in zip(patients, (20.0, 25.0, 30.0)):
        patient.arrival_time = arrival
    result = _result_with_incident(patients, incident, config)

    assert waiting_times(result)["response_time"] == [10.0, 15.0, 20.0]
    kpis = run_kpis(result)
    assert kpis["mean_response_time"] == 15.0
    summary = kpis["waits"]["response_time"]
    assert summary["n"] == 3
    assert summary["mean"] == kpis["mean_response_time"] == 15.0


def test_patients_without_hospital_arrival_excluded_from_response_samples():
    config, incident, patients = _generated_patients(patient_count=3)
    patients[0].arrival_time = 20.0
    patients[1].arrival_time = None
    patients[2].arrival_time = 30.0
    result = _result_with_incident(patients, incident, config)

    # Only the two arrived patients contribute: 20-10 and 30-10.
    assert waiting_times(result)["response_time"] == [10.0, 20.0]
    assert run_kpis(result)["mean_response_time"] == 15.0


# --- F3 boundary verification: events scheduled exactly at the horizon H ---
# SimPy's run(until=H) does not process events scheduled exactly at H.
# These tests use the real dispatcher/hospital processes (or a full
# run_simulation) so the boundary arises from actual event scheduling,
# not from manually omitted timestamps.


def _world_result(world, patients):
    incident = Incident("INC", "LOC", 0.0, len(patients), "test", 0.0, 0.0)
    return _result_with_incident(patients, incident, world.config)


def _hospital_patient(patient_id, arrival_time=0.0):
    # Realistic entered+arrived state: released and ambulance-assigned,
    # with arrival_time and the matching hospital_arrival timestamp both
    # set to the actual arrival instant handle_patient() will record.
    patient = _patient(
        patient_id, "at_hospital",
        {
            "created": 0.0,
            "waiting_ambulance": 0.0,
            "ambulance_assigned": 0.0,
            "hospital_arrival": arrival_time,
        },
    )
    patient.arrival_time = arrival_time
    return patient


def _handle_at(env, hospital, patient, delay):
    def process():
        if delay:
            yield env.timeout(delay)
        yield from hospital.handle_patient(patient)

    env.process(process())
    return patient


def test_ambulance_assignment_exactly_at_horizon_remains_censored():
    # The only ambulance is held out of the idle store and returned by a
    # timeout(10) process; run(until=10) never processes that return, so
    # the dispatcher (waiting on the idle store) never assigns anyone.
    config = default_config(seed=1, patient_count=1, fleet_size=1, horizon_minutes=10.0)
    env = simpy.Environment()
    world = SimulationWorld(env, config, RandomStreams(1))
    ambulance = world.ambulances[0]
    world.idle_ambulances.items.remove(ambulance)
    patient = _patient("P1", "created", {"created": 0.0})

    def return_ambulance():
        yield env.timeout(10.0)
        world.idle_ambulances.put(ambulance)

    env.process(_release_patients(world, [patient]))
    env.process(_dispatcher(world))
    env.process(return_ambulance())
    env.run(until=10.0)

    assert env.now == 10.0
    assert patient.status == "waiting_ambulance"
    assert "ambulance_assigned" not in patient.timestamps
    kpis = run_kpis(_world_result(world, [patient]))
    assert kpis["censored"]["ambulance_wait"] == 1
    assert kpis["censored"]["response_time"] == 1
    assert waiting_times(_world_result(world, [patient]))["ambulance_wait"] == []


def test_triage_start_exactly_at_horizon_remains_censored():
    # One triage staff: P0 triage service is [0, 2]; its timeout(2) freeing
    # the staff is scheduled exactly at H=2 and is not processed, so P1's
    # triage grant at t=2 never happens within run(until=2).
    config = default_config(seed=1, patient_count=2, fleet_size=1, horizon_minutes=2.0)
    config.triage_time = DistributionSpec("deterministic", {"value": 2.0})
    config.treatment_time = DistributionSpec("deterministic", {"value": 10.0})
    config.hospitals[0].triage_staff = 1
    env = simpy.Environment()
    world = SimulationWorld(env, config, RandomStreams(1))
    hospital = world.hospitals["H1"]
    first = _handle_at(env, hospital, _hospital_patient("P0", arrival_time=0.0), 0.0)
    second = _handle_at(env, hospital, _hospital_patient("P1", arrival_time=1.0), 1.0)

    env.run(until=2.0)

    assert second.timestamps["triage_wait_start"] == 1.0
    assert "triage_start" not in second.timestamps
    assert "triage_end" not in first.timestamps
    kpis = run_kpis(_world_result(world, [first, second]))
    assert kpis["censored"] == {
        "ambulance_wait": 0,
        "triage_wait": 1,
        "treatment_wait": 0,
        "response_time": 0,  # both patients already arrived at the hospital
        "system_time": 2,
    }
    # P0's own triage wait completed at t=0 (sample [0.0]); P1's is censored.
    assert waiting_times(_world_result(world, [first, second]))["triage_wait"] == [0.0]


def test_treatment_start_exactly_at_horizon_remains_censored():
    # One doctor/space: P0 treatment is [2, 12]; P1 waits in the shared
    # admission queue from t=3. P0's completion timeout at exactly H=12 is
    # not processed, so the coordinator never admits P1 within the run.
    config = default_config(seed=1, patient_count=2, fleet_size=1, horizon_minutes=12.0)
    config.triage_time = DistributionSpec("deterministic", {"value": 2.0})
    config.treatment_time = DistributionSpec("deterministic", {"value": 10.0})
    config.hospitals[0].doctors = 1
    config.hospitals[0].treatment_spaces = 1
    env = simpy.Environment()
    world = SimulationWorld(env, config, RandomStreams(1))
    hospital = world.hospitals["H1"]
    first = _handle_at(env, hospital, _hospital_patient("P0", arrival_time=0.0), 0.0)
    second = _handle_at(env, hospital, _hospital_patient("P1", arrival_time=1.0), 1.0)

    env.run(until=12.0)

    assert first.timestamps["treatment_start"] == 2.0
    assert "treatment_end" not in first.timestamps
    assert second.timestamps["treatment_wait_start"] == 3.0
    assert "treatment_start" not in second.timestamps
    kpis = run_kpis(_world_result(world, [first, second]))
    assert kpis["censored"]["treatment_wait"] == 1
    assert kpis["censored"]["triage_wait"] == 0
    assert kpis["censored"]["response_time"] == 0  # both already arrived
    # P0's own treatment wait completed at t=2 (sample [0.0]); P1's is censored.
    assert waiting_times(_world_result(world, [first, second]))["treatment_wait"] == [0.0]


def test_hospital_arrival_exactly_at_horizon_response_remains_pending():
    # Full production path: dispatch@0, scene@10, picked@12, hospital
    # arrival would be @22 == H. The arrival timeout at exactly 22 is not
    # processed by run(until=22): no arrival_time, no response sample.
    config = SimulationConfig(
        seed=1,
        horizon_minutes=22.0,
        patient_count=1,
        ambulance_speed_km_per_min=1.0,
        pickup_minutes=2.0,
        incident_x=10.0,
        incident_y=0.0,
        arrival_distribution=DistributionSpec("deterministic", {"value": 30.0}),
        priority_pmf={"critical": 0.0, "high": 0.0, "normal": 1.0},
        service_pmf={"trauma": 0.0, "general": 1.0, "burns": 0.0, "pediatric": 0.0},
        triage_time=DistributionSpec("deterministic", {"value": 1.0}),
        treatment_time=DistributionSpec("deterministic", {"value": 1.0}),
        travel_noise=DistributionSpec("deterministic", {"value": 1.0}),
        hospitals=(
            HospitalConfig(
                hospital_id="H1", name="Test", location_id="LOC",
                x=0.0, y=0.0, supported_services=("general",),
                triage_staff=1, doctors=1, treatment_spaces=1,
            ),
        ),
        ambulances=(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0),),
        inventory_items=(),
    )
    result = run_simulation(config)
    patient = result.patients[0]
    kpis = run_kpis(result)

    assert patient.status == "in_transit"
    assert patient.arrival_time is None
    assert "hospital_arrival" not in patient.timestamps
    assert kpis["entered"] == 1
    assert kpis["still_in_system"] == 1
    assert kpis["censored"]["response_time"] == 1
    assert waiting_times(result)["response_time"] == []


# --- Bug Fix F4: within-run summaries are descriptive, not inferential ------
# Patient observations within one replication are correlated (shared queues,
# resources, dispatch priorities), so run_kpis must not present patient-level
# t confidence intervals. The generic summarise_samples CI capability is
# retained for independent samples (e.g. replication means in experiments).


def test_summarise_empty_sample_explicit_behavior():
    summary = summarise_samples("empty", [])

    assert summary.n == 0
    assert summary.mean == 0.0
    assert summary.variance == 0.0
    assert summary.sd == 0.0
    assert (summary.p25, summary.p50, summary.p75) == (0.0, 0.0, 0.0)
    assert summary.ci95_low is None and summary.ci95_high is None


def test_summarise_single_observation_behavior():
    summary = summarise_samples("one", [5.0])

    assert summary.n == 1
    assert summary.mean == 5.0
    assert summary.variance == 0.0
    assert summary.sd == 0.0
    assert (summary.p25, summary.p50, summary.p75) == (5.0, 5.0, 5.0)
    assert summary.ci95_low is None and summary.ci95_high is None


def test_summarise_two_observations_descriptive_values():
    summary = summarise_samples("two", [2.0, 4.0])

    assert summary.n == 2
    assert summary.mean == 3.0
    assert summary.variance == pytest.approx(2.0)  # sample variance, ddof=1
    assert summary.sd == pytest.approx(2.0**0.5)
    assert (summary.p25, summary.p50, summary.p75) == (2.5, 3.0, 3.5)


def test_summarise_generic_helper_preserves_independent_sample_ci():
    # Independent observations (the experiments.py replication-means use):
    # t CI with df=1: mean 3 +/- 12.7062047361747 * (sqrt(2)/sqrt(2)).
    summary = summarise_samples("replications", [2.0, 4.0])

    assert summary.ci95_low == pytest.approx(3.0 - 12.7062047361747)
    assert summary.ci95_high == pytest.approx(3.0 + 12.7062047361747)


def test_summarise_linear_percentile_interpolation_explicit():
    # Linear interpolation on [1,2,3,4]: p25=1.75, p50=2.5, p75=3.25.
    summary = summarise_samples("quartiles", [1.0, 2.0, 3.0, 4.0])

    assert summary.mean == 2.5
    assert summary.variance == pytest.approx(5.0 / 3.0)
    assert (summary.p25, summary.p50, summary.p75) == (1.75, 2.5, 3.25)


def test_run_kpis_within_run_summaries_have_no_inferential_ci():
    # Four entered patients with ambulance waits 1,2,3,4 (creation=report=0).
    patients = [
        _patient(
            f"P{i}", "ambulance_assigned",
            {"created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": float(i)},
        )
        for i in (1, 2, 3, 4)
    ]
    result = _result(patients)
    kpis = run_kpis(result)

    summary = kpis["waits"]["ambulance_wait"]
    assert summary["n"] == 4
    assert summary["mean"] == 2.5
    assert summary["variance"] == pytest.approx(5.0 / 3.0)
    assert summary["p25"] == 1.75 and summary["p50"] == 2.5 and summary["p75"] == 3.25
    # Every within-run patient summary: descriptive only, CI always None.
    for key, item in kpis["waits"].items():
        assert item["ci95_low"] is None, key
        assert item["ci95_high"] is None, key
    # Existing KPI means unchanged by the CI suppression.
    assert kpis["mean_ambulance_wait"] == 2.5
    assert waiting_times(result)["ambulance_wait"] == [1.0, 2.0, 3.0, 4.0]


# --- Bug Fix F3: explicit censored observation counts -----------------------
# A stage wait is censored when its start timestamp exists but its end
# timestamp does not (patient still in that stage at the horizon).
# Response time is pending for entered, nonterminal patients with no
# hospital arrival yet. Counts across stages may overlap.


def _chain(**timestamps):
    return timestamps


def _arrived(patient, arrival):
    patient.arrival_time = arrival
    return patient


def test_censored_ambulance_wait_patient_still_waiting():
    patient = _patient(
        "WAMB", "waiting_ambulance", {"created": 0.0, "waiting_ambulance": 1.0}
    )
    kpis = run_kpis(_result([patient]))

    assert kpis["censored"] == {
        "ambulance_wait": 1,
        "triage_wait": 0,
        "treatment_wait": 0,
        "response_time": 1,
        "system_time": 1,
    }
    assert waiting_times(_result([patient]))["ambulance_wait"] == []


def test_assigned_patient_ambulance_wait_no_longer_censored():
    patient = _patient(
        "ASG", "ambulance_assigned",
        {"created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 2.0},
    )
    kpis = run_kpis(_result([patient]))

    assert kpis["censored"]["ambulance_wait"] == 0
    assert kpis["censored"]["response_time"] == 1
    assert waiting_times(_result([patient]))["ambulance_wait"] == [2.0]


def test_censored_triage_wait_and_started_triage_not_censored():
    waiting = _arrived(
        _patient(
            "WTRI", "triage",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 5.0, "triage_wait_start": 5.0,
            },
        ),
        5.0,
    )
    started = _arrived(
        _patient(
            "STRI", "triage",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 5.0, "triage_wait_start": 5.0,
                "triage_start": 7.0,
            },
        ),
        5.0,
    )
    kpis = run_kpis(_result([waiting, started]))

    assert kpis["censored"]["triage_wait"] == 1
    assert kpis["censored"]["response_time"] == 0
    assert waiting_times(_result([waiting, started]))["triage_wait"] == [2.0]


def test_censored_treatment_wait_and_started_treatment_not_censored():
    base = {
        "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
        "ambulance_at_scene": 3.0, "picked_up": 4.0,
        "hospital_arrival": 5.0, "triage_wait_start": 5.0,
        "triage_start": 7.0, "triage_end": 9.0, "treatment_wait_start": 9.0,
    }
    waiting = _arrived(_patient("WTREAT", "triage", base), 5.0)
    started = _arrived(
        _patient("STREAT", "treatment", {**base, "treatment_start": 11.0}), 5.0
    )
    kpis = run_kpis(_result([waiting, started]))

    assert kpis["censored"]["treatment_wait"] == 1
    assert kpis["censored"]["triage_wait"] == 0
    assert waiting_times(_result([waiting, started]))["treatment_wait"] == [2.0]


def test_response_pending_in_transit_and_not_pending_after_arrival():
    travelling = _patient(
        "TRANSIT", "in_transit",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
            "ambulance_at_scene": 3.0, "picked_up": 5.0,
        },
    )
    arrived = _arrived(
        _patient(
            "ARRIVED", "triage",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 6.0, "triage_wait_start": 6.0,
            },
        ),
        6.0,
    )
    kpis = run_kpis(_result([travelling, arrived]))

    assert kpis["censored"]["response_time"] == 1
    assert kpis["censored"]["triage_wait"] == 1  # arrived patient now waits for triage


def test_not_yet_released_patient_excluded_from_all_censored_counts():
    patient = _patient(
        "FUTURE", "created", {"created": 20.0}, creation_time=20.0
    )
    kpis = run_kpis(_result([patient]))

    assert kpis["entered"] == 0
    assert kpis["censored"] == {
        "ambulance_wait": 0,
        "triage_wait": 0,
        "treatment_wait": 0,
        "response_time": 0,
        "system_time": 0,
    }
    _assert_invariants(kpis)


def test_terminal_unallocated_patient_not_response_pending():
    patient = _patient(
        "UNALLOC", "unallocated",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
            "ambulance_at_scene": 3.0, "picked_up": 4.0, "unallocated": 5.0,
        },
    )
    kpis = run_kpis(_result([patient]))

    assert kpis["unallocated"] == 1
    assert kpis["censored"] == {
        "ambulance_wait": 0,
        "triage_wait": 0,
        "treatment_wait": 0,
        "response_time": 0,
        "system_time": 0,
    }
    _assert_invariants(kpis)


def test_mixed_population_censored_counts_overlap_and_samples_unchanged():
    completed = _arrived(
        _patient(
            "C1", "completed",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 2.0,
                "ambulance_at_scene": 4.0, "picked_up": 6.0,
                "hospital_arrival": 8.0, "triage_wait_start": 8.0,
                "triage_start": 10.0, "triage_end": 12.0,
                "treatment_wait_start": 12.0, "treatment_start": 14.0,
                "treatment_end": 18.0, "completed": 18.0,
            },
        ),
        8.0,
    )
    unallocated = _patient(
        "U1", "unallocated",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
            "ambulance_at_scene": 2.0, "picked_up": 3.0, "unallocated": 4.0,
        },
    )
    waiting_amb = _patient(
        "WAMB", "waiting_ambulance", {"created": 0.0, "waiting_ambulance": 2.0}
    )
    waiting_triage = _arrived(
        _patient(
            "WTRI", "triage",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 5.0, "triage_wait_start": 5.0,
            },
        ),
        5.0,
    )
    waiting_treatment = _arrived(
        _patient(
            "WTREAT", "triage",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 5.0, "triage_wait_start": 5.0,
                "triage_start": 7.0, "triage_end": 9.0,
                "treatment_wait_start": 9.0,
            },
        ),
        5.0,
    )
    treatment_started = _arrived(
        _patient(
            "TSTART", "treatment",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 5.0, "triage_wait_start": 5.0,
                "triage_start": 7.0, "triage_end": 9.0,
                "treatment_wait_start": 9.0, "treatment_start": 11.0,
            },
        ),
        5.0,
    )
    travelling = _patient(
        "TRANSIT", "in_transit",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
            "ambulance_at_scene": 3.0, "picked_up": 5.0,
        },
    )
    arrived_waiting_triage = _arrived(
        _patient(
            "ARRIVED", "triage",
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "ambulance_at_scene": 3.0, "picked_up": 4.0,
                "hospital_arrival": 6.0, "triage_wait_start": 6.0,
            },
        ),
        6.0,
    )
    assigned_to_scene = _patient(
        "TO_SCENE", "ambulance_assigned",
        {"created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 3.0},
    )
    not_released = _patient(
        "FUTURE", "created", {"created": 20.0}, creation_time=20.0
    )
    patients = [
        completed, unallocated, waiting_amb, waiting_triage, waiting_treatment,
        treatment_started, travelling, arrived_waiting_triage,
        assigned_to_scene, not_released,
    ]
    result = _result(patients)
    kpis = run_kpis(result)

    # F1 population counts (unchanged by F3).
    assert kpis["generated"] == 10
    assert kpis["entered"] == 9
    assert kpis["not_yet_released"] == 1
    assert kpis["completed"] == 1
    assert kpis["unallocated"] == 1
    assert kpis["still_in_system"] == 7
    _assert_invariants(kpis)
    # F3 censored counts (overlaps allowed across stages).
    assert kpis["censored"] == {
        "ambulance_wait": 1,   # waiting_amb only
        "triage_wait": 2,      # waiting_triage + arrived_waiting_triage
        "treatment_wait": 1,   # waiting_treatment only
        "response_time": 3,    # waiting_amb + travelling + assigned_to_scene
        "system_time": 7,      # all entered nonterminal patients (no treatment_end)
    }
    # Completed samples unchanged (censored durations never mixed in).
    waits = waiting_times(result)
    assert waits["ambulance_wait"] == [2.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 3.0]
    assert waits["triage_wait"] == [2.0, 2.0, 2.0]
    assert waits["treatment_wait"] == [2.0, 2.0]
    assert waits["response_time"] == [8.0, 5.0, 5.0, 5.0, 6.0]
    assert abs(kpis["mean_response_time"] - 29.0 / 5.0) < 1e-9


def test_horizon_boundary_release_exactly_at_horizon_not_entered():
    # Exclusive horizon: the patient created at exactly t=10 is released by
    # a timeout(10) event run(until=10) does not process -> not entered,
    # hence excluded from every censored count.
    config = default_config(
        seed=1, patient_count=3, fleet_size=2, horizon_minutes=10.0
    )
    config.arrival_distribution = DistributionSpec(
        "deterministic", {"value": 10.0}
    )
    result = run_simulation(config)
    kpis = run_kpis(result)

    assert kpis["generated"] == 3
    assert kpis["entered"] == 1
    assert kpis["not_yet_released"] == 2
    assert kpis["still_in_system"] == 1
    assert kpis["censored"] == {
        "ambulance_wait": 0,
        "triage_wait": 0,
        "treatment_wait": 0,
        "response_time": 1,
        "system_time": 1,
    }
    _assert_invariants(kpis)


# --- Bug Fix F5: queue lengths over time (reconstructed from timestamps) ----
# Membership is [entry, exit): entry +1, exit -1, grouped per timestamp,
# series begins (0, 0) and ends with a final point at the horizon H.


def _queue_result(patients, horizon=10.0, hospital_ids=("H1", "H2")):
    config = default_config(
        seed=1, patient_count=max(len(patients), 1), fleet_size=1,
        horizon_minutes=horizon,
    )
    incident = Incident("INC", "LOC", 0.0, max(len(patients), 1), "test", 0.0, 0.0)
    return SimulationResult(
        config=config,
        incident=incident,
        patients=patients,
        event_log=[],
        hospital_stats={
            hid: {"inventory": [], "available_spaces": 1, "treatment_queue": 0}
            for hid in hospital_ids
        },
        ambulance_stats=[],
        horizon=horizon,
        seed=config.seed,
        strategy=config.allocation_strategy,
    )


def _qpatient(patient_id, timestamps, hospital=None, status="waiting_ambulance", creation=0.0):
    patient = _patient(patient_id, status, timestamps, creation_time=creation)
    patient.assigned_hospital = hospital
    return patient


def _pts(series):
    return [(p["time"], p["length"]) for p in series]


def test_queue_lengths_empty_simulation_all_zero():
    kpis = run_kpis(_queue_result([]))

    assert _pts(kpis["queue_lengths"]["ambulance"]) == [(0.0, 0), (10.0, 0)]
    for stage in ("triage", "treatment"):
        for hid in ("H1", "H2"):
            assert _pts(kpis["queue_lengths"][stage][hid]) == [(0.0, 0), (10.0, 0)]


def test_ambulance_queue_entry_and_stays_through_horizon():
    patient = _qpatient("P1", {"created": 0.0, "waiting_ambulance": 0.0})
    kpis = run_kpis(_queue_result([patient]))

    assert _pts(kpis["queue_lengths"]["ambulance"]) == [(0.0, 1), (10.0, 1)]


def test_ambulance_queue_entry_then_exit():
    patient = _qpatient(
        "P1", {"created": 0.0, "waiting_ambulance": 2.0, "ambulance_assigned": 5.0},
        status="ambulance_assigned",
    )
    kpis = run_kpis(_queue_result([patient]))

    assert _pts(kpis["queue_lengths"]["ambulance"]) == [
        (0.0, 0), (2.0, 1), (5.0, 0), (10.0, 0),
    ]


def test_ambulance_queue_simultaneous_entries_grouped():
    p1 = _qpatient(
        "P1", {"created": 0.0, "waiting_ambulance": 2.0, "ambulance_assigned": 4.0},
        status="ambulance_assigned",
    )
    p2 = _qpatient("P2", {"created": 0.0, "waiting_ambulance": 2.0})
    kpis = run_kpis(_queue_result([p1, p2]))

    assert _pts(kpis["queue_lengths"]["ambulance"]) == [
        (0.0, 0), (2.0, 2), (4.0, 1), (10.0, 1),
    ]


def test_ambulance_queue_simultaneous_exits_grouped():
    patients = [
        _qpatient(
            f"P{i}", {"created": 0.0, "waiting_ambulance": 1.0, "ambulance_assigned": 5.0},
            status="ambulance_assigned",
        )
        for i in (1, 2)
    ]
    kpis = run_kpis(_queue_result(patients))

    assert _pts(kpis["queue_lengths"]["ambulance"]) == [
        (0.0, 0), (1.0, 2), (5.0, 0), (10.0, 0),
    ]


def test_same_timestamp_entry_and_exit_single_post_transition_point():
    # P1 enters and leaves at t=5 (net 0); P2 entered at 3 and stays.
    instant = _qpatient(
        "INSTANT",
        {"created": 0.0, "waiting_ambulance": 5.0, "ambulance_assigned": 5.0},
        status="ambulance_assigned",
    )
    persistent = _qpatient(
        "PERSIST", {"created": 0.0, "waiting_ambulance": 3.0}
    )
    kpis = run_kpis(_queue_result([instant, persistent]))

    series = _pts(kpis["queue_lengths"]["ambulance"])
    assert series == [(0.0, 0), (3.0, 1), (5.0, 1), (10.0, 1)]
    assert [t for t, _ in series].count(5.0) == 1  # no intermediate state


def test_triage_queues_independent_per_hospital():
    h1_patient = _qpatient(
        "P1",
        {"created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
         "hospital_arrival": 2.0, "triage_wait_start": 2.0, "triage_start": 6.0},
        hospital="H1", status="triage",
    )
    h2_patient = _qpatient(
        "P2",
        {"created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
         "hospital_arrival": 3.0, "triage_wait_start": 3.0},
        hospital="H2", status="triage",
    )
    kpis = run_kpis(_queue_result([h1_patient, h2_patient]))

    assert _pts(kpis["queue_lengths"]["triage"]["H1"]) == [
        (0.0, 0), (2.0, 1), (6.0, 0), (10.0, 0),
    ]
    assert _pts(kpis["queue_lengths"]["triage"]["H2"]) == [
        (0.0, 0), (3.0, 1), (10.0, 1),
    ]


def test_treatment_queues_independent_per_hospital():
    def treatment_patient(pid, hospital, wait_start):
        return _qpatient(
            pid,
            {
                "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
                "hospital_arrival": 2.0, "triage_wait_start": 2.0,
                "triage_start": 3.0, "triage_end": 4.0,
                "treatment_wait_start": float(wait_start),
            },
            hospital=hospital, status="triage",
        )

    patients = [
        treatment_patient("P1", "H1", 4),
        treatment_patient("P2", "H2", 5),
    ]
    # P1 additionally starts treatment at 8.
    patients[0].timestamps["treatment_start"] = 8.0
    patients[0].status = "treatment"
    kpis = run_kpis(_queue_result(patients))

    assert _pts(kpis["queue_lengths"]["treatment"]["H1"]) == [
        (0.0, 0), (4.0, 1), (8.0, 0), (10.0, 0),
    ]
    assert _pts(kpis["queue_lengths"]["treatment"]["H2"]) == [
        (0.0, 0), (5.0, 1), (10.0, 1),
    ]


def test_patient_in_service_not_counted_as_waiting():
    # In triage service [3,7] and treatment service [11, ...]: waiting
    # series drop to zero at triage_start / treatment_start.
    patient = _qpatient(
        "P1",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
            "hospital_arrival": 2.0, "triage_wait_start": 2.0, "triage_start": 3.0,
            "triage_end": 7.0, "treatment_wait_start": 7.0, "treatment_start": 11.0,
        },
        hospital="H1", status="treatment",
    )
    patient.arrival_time = 2.0
    kpis = run_kpis(_queue_result([patient]))

    assert _pts(kpis["queue_lengths"]["triage"]["H1"]) == [
        (0.0, 0), (2.0, 1), (3.0, 0), (10.0, 0),
    ]
    # Horizon is 10: treatment_start (11) is beyond it, so still queued at H.
    assert _pts(kpis["queue_lengths"]["treatment"]["H1"]) == [
        (0.0, 0), (7.0, 1), (10.0, 1),
    ]


def test_future_unreleased_patient_contributes_to_no_queue():
    # Production unreleased patients have no waiting_ambulance stamp at all
    # (their release event has not been processed by the horizon).
    future = _qpatient(
        "FUTURE", {"created": 20.0},
        status="created", creation=20.0,
    )
    kpis = run_kpis(_queue_result([future]))

    assert kpis["queue_lengths"]["ambulance"] == [
        {"time": 0.0, "length": 0}, {"time": 10.0, "length": 0},
    ]
    assert kpis["entered"] == 0 and kpis["not_yet_released"] == 1


def test_completed_patient_no_final_queue_occupancy_anywhere():
    patient = _qpatient(
        "DONE",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 1.0,
            "ambulance_at_scene": 2.0, "picked_up": 3.0,
            "hospital_arrival": 4.0, "triage_wait_start": 4.0,
            "triage_start": 5.0, "triage_end": 6.0,
            "treatment_wait_start": 6.0, "treatment_start": 7.0,
            "treatment_end": 9.0, "completed": 9.0,
        },
        hospital="H1", status="completed",
    )
    patient.arrival_time = 4.0
    kpis = run_kpis(_queue_result([patient]))

    for series in (
        kpis["queue_lengths"]["ambulance"],
        kpis["queue_lengths"]["triage"]["H1"],
        kpis["queue_lengths"]["treatment"]["H1"],
    ):
        assert series[-1] == {"time": 10.0, "length": 0}
        assert all(p["length"] >= 0 for p in series)
        times = [p["time"] for p in series]
        assert times == sorted(times) and len(set(times)) == len(times)


def test_final_queue_lengths_match_independent_reconstruction():
    # Amb: P1 in [0,3), P2 in [2,inf) -> at H=20 length 1 (P2 only).
    # Triage H1: P1 in [10,inf) -> 1. Treatment H1: nobody -> 0.
    p1 = _qpatient(
        "P1",
        {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 3.0,
            "hospital_arrival": 10.0, "triage_wait_start": 10.0,
        },
        hospital="H1", status="triage",
    )
    p1.arrival_time = 10.0
    p2 = _qpatient(
        "P2", {"created": 0.0, "waiting_ambulance": 2.0},
        hospital="H2", status="waiting_ambulance",
    )
    kpis = run_kpis(_queue_result([p1, p2], horizon=20.0))

    assert kpis["queue_lengths"]["ambulance"][-1] == {"time": 20.0, "length": 1}
    assert kpis["queue_lengths"]["triage"]["H1"][-1] == {"time": 20.0, "length": 1}
    assert kpis["queue_lengths"]["triage"]["H2"][-1] == {"time": 20.0, "length": 0}
    assert kpis["queue_lengths"]["treatment"]["H1"][-1] == {"time": 20.0, "length": 0}
    # F1/F2/F3 values unchanged by the new section.
    assert (kpis["entered"], kpis["still_in_system"]) == (2, 2)
    assert kpis["censored"] == {
        "ambulance_wait": 1, "triage_wait": 1, "treatment_wait": 0, "response_time": 1,
        "system_time": 2,
    }
    assert kpis["mean_ambulance_wait"] == 3.0
    assert kpis["mean_response_time"] == 10.0


def test_ambulance_queue_exact_horizon_assignment_not_processed():
    # Real dispatcher scheduling: the only ambulance is returned by a
    # timeout(10) process; run(until=10) never processes it, so the queued
    # patient is still waiting (and counted) through H=10.
    config = default_config(seed=1, patient_count=1, fleet_size=1, horizon_minutes=10.0)
    env = simpy.Environment()
    world = SimulationWorld(env, config, RandomStreams(1))
    ambulance = world.ambulances[0]
    world.idle_ambulances.items.remove(ambulance)
    patient = _patient("P1", "created", {"created": 0.0})

    def return_ambulance():
        yield env.timeout(10.0)
        world.idle_ambulances.put(ambulance)

    env.process(_release_patients(world, [patient]))
    env.process(_dispatcher(world))
    env.process(return_ambulance())
    env.run(until=10.0)

    result = _result_with_incident(
        [patient],
        Incident("INC", "LOC", 0.0, 1, "test", 0.0, 0.0),
        config,
    )
    result.horizon = 10.0
    kpis = run_kpis(result)
    assert _pts(kpis["queue_lengths"]["ambulance"]) == [(0.0, 1), (10.0, 1)]
    assert kpis["censored"]["ambulance_wait"] == 1


# --- F5 boundary fix: only timestamps strictly before H are processed ------
# SimPy run(until=H) never processes events scheduled exactly at H, so
# queue reconstruction must ignore entry/exit timestamps >= H equally.


def _stage_patient(stage, entry, exit_time):
    """Patient entering `stage` queue at `entry`, exiting at `exit_time`."""
    if stage == "ambulance":
        timestamps = {"created": 0.0, "waiting_ambulance": float(entry)}
        status = "waiting_ambulance"
        if exit_time is not None:
            timestamps["ambulance_assigned"] = float(exit_time)
            status = "ambulance_assigned"
        return _qpatient("P", timestamps, status=status)
    if stage == "triage":
        timestamps = {
            "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 0.0,
            "hospital_arrival": float(entry), "triage_wait_start": float(entry),
        }
        if exit_time is not None:
            timestamps["triage_start"] = float(exit_time)
        patient = _qpatient("P", timestamps, hospital="H1", status="triage")
        patient.arrival_time = float(entry)
        return patient
    # treatment
    timestamps = {
        "created": 0.0, "waiting_ambulance": 0.0, "ambulance_assigned": 0.0,
        "hospital_arrival": 0.0, "triage_wait_start": 0.0,
        "triage_start": max(0.0, float(entry) - 2.0),
        "triage_end": float(entry), "treatment_wait_start": float(entry),
    }
    status = "triage"
    if exit_time is not None:
        timestamps["treatment_start"] = float(exit_time)
        status = "treatment"
    patient = _qpatient("P", timestamps, hospital="H1", status=status)
    patient.arrival_time = 0.0
    return patient


def _stage_series(kpis, stage):
    if stage == "ambulance":
        return _pts(kpis["queue_lengths"]["ambulance"])
    return _pts(kpis["queue_lengths"][stage]["H1"])


@pytest.mark.parametrize("stage", ["ambulance", "triage", "treatment"])
def test_queue_exit_exactly_at_horizon_is_not_applied(stage):
    # Entry 8 < H=10, exit exactly at H=10: exit must NOT remove occupancy.
    patient = _stage_patient(stage, entry=8.0, exit_time=10.0)
    kpis = run_kpis(_queue_result([patient]))

    assert _stage_series(kpis, stage) == [(0.0, 0), (8.0, 1), (10.0, 1)]


@pytest.mark.parametrize("stage", ["ambulance", "triage", "treatment"])
def test_queue_entry_exactly_at_horizon_creates_no_occupancy(stage):
    # Entry exactly at H=10: not processed under exclusive horizon.
    patient = _stage_patient(stage, entry=10.0, exit_time=None)
    kpis = run_kpis(_queue_result([patient]))

    assert _stage_series(kpis, stage) == [(0.0, 0), (10.0, 0)]


@pytest.mark.parametrize("stage", ["ambulance", "triage", "treatment"])
def test_queue_exit_strictly_before_horizon_still_removes(stage):
    # Completed exit at 5 < H=10 removes the patient normally.
    patient = _stage_patient(stage, entry=2.0, exit_time=5.0)
    kpis = run_kpis(_queue_result([patient]))

    assert _stage_series(kpis, stage) == [
        (0.0, 0), (2.0, 1), (5.0, 0), (10.0, 0),
    ]


# --- Final hardening: system-time censoring, precise transit keys,
# --- doctor/space bottleneck keys, summary input validation, queue area ----


def test_system_time_censored_only_for_entered_nonterminal_without_completion():
    entered_incomplete = _patient(
        "OPEN", "treatment",
        {"created": 0.0, "waiting_ambulance": 0.0, "treatment_start": 5.0},
    )
    completed = _patient(
        "DONE", "completed",
        {"created": 0.0, "waiting_ambulance": 0.0, "treatment_end": 9.0},
    )
    unallocated = _patient(
        "UNALLOC", "unallocated",
        {"created": 0.0, "waiting_ambulance": 0.0, "unallocated": 3.0},
    )
    future = _patient("FUTURE", "created", {"created": 20.0}, creation_time=20.0)

    kpis = run_kpis(_result([entered_incomplete, completed, unallocated, future]))

    assert kpis["censored"]["system_time"] == 1
    assert waiting_times(_result([entered_incomplete, completed, unallocated, future]))[
        "system_time"
    ] == [9.0]


def test_precise_transit_and_ambulance_state_keys():
    base = {"created": 0.0, "waiting_ambulance": 0.0}
    patients = [
        _patient("TO_SCENE", "ambulance_assigned", {**base, "ambulance_assigned": 1.0}),
        # At the scene (status still ambulance_assigned until pickup):
        # must NOT count as to_scene under the timestamp-based definition.
        _patient(
            "AT_SCENE", "ambulance_assigned",
            {**base, "ambulance_assigned": 1.0, "ambulance_at_scene": 3.0},
        ),
        _patient("PICKED", "picked_up", {**base, "ambulance_assigned": 1.0, "ambulance_at_scene": 2.0, "picked_up": 3.0}),
        _patient("TO_HOSP", "in_transit", {**base, "ambulance_assigned": 1.0, "ambulance_at_scene": 2.0, "picked_up": 3.0}),
    ]
    result = _result(patients)
    result.ambulance_stats = [
        {"status": "idle", "utilization": 0.0},
        {"status": "to_scene", "utilization": 0.5},
        {"status": "returning", "utilization": 0.25},
        {"status": "to_hospital", "utilization": 0.75},
    ]
    kpis = run_kpis(result)

    assert kpis["patients_to_scene"] == 1  # AT_SCENE excluded (arrived at scene)
    assert kpis["patients_at_scene"] == 1
    assert kpis["patients_picked_up"] == 1  # current picked_up status only
    assert kpis["patients_picked_up_total"] == 2  # cumulative pickup events
    assert kpis["patients_to_hospital"] == 1
    # Legacy alias retained: union of assigned/picked_up/in_transit statuses.
    assert kpis["in_transit"] == 4
    assert kpis["ambulances_returning"] == 1
    assert kpis["ambulances_active"] == 3
    assert kpis["available_ambulances"] == 1


def test_hospitals_blocked_by_doctors_and_spaces_separately():
    def stats(available_doctors, available_spaces, treatment_queue):
        return {
            "inventory": [],
            "available_doctors": available_doctors,
            "available_spaces": available_spaces,
            "treatment_queue": treatment_queue,
        }

    result = _result([])
    result.hospital_stats = {
        "DOC_FULL": stats(0, 2, 2),     # doctors saturated, spaces free
        "SPACE_FULL": stats(2, 0, 1),   # spaces saturated, doctors free
        "BOTH_FULL": stats(0, 0, 1),    # both saturated
        "FREE_WITH_QUEUE": stats(1, 1, 1),  # queue exists, resources available
        "EMPTY_FULL": stats(0, 0, 0),   # resources full but no queue
    }
    kpis = run_kpis(result)

    assert kpis["hospitals_blocked_by_doctors"] == ["DOC_FULL", "BOTH_FULL"]
    assert kpis["hospitals_blocked_by_spaces"] == ["SPACE_FULL", "BOTH_FULL"]
    # Backlog = any nonempty treatment queue, even with resources available.
    assert kpis["hospitals_with_treatment_backlog"] == [
        "DOC_FULL", "SPACE_FULL", "BOTH_FULL", "FREE_WITH_QUEUE",
    ]
    # Legacy key restored to its published spaces-only meaning (Fix 02):
    # DOC_FULL (doctors only) must NOT appear here.
    assert kpis["hospitals_at_capacity"] == [
        "SPACE_FULL", "BOTH_FULL",
    ]


def _capacity_kpis(available_doctors, available_spaces, treatment_queue):
    result = _result([])
    result.hospital_stats = {
        "H": {
            "inventory": [],
            "available_doctors": available_doctors,
            "available_spaces": available_spaces,
            "treatment_queue": treatment_queue,
        }
    }
    return run_kpis(result)


def test_hospitals_at_capacity_spaces_only_legacy_case_a():
    kpis = _capacity_kpis(available_doctors=2, available_spaces=0, treatment_queue=1)
    assert kpis["hospitals_at_capacity"] == ["H"]
    assert kpis["hospitals_blocked_by_spaces"] == ["H"]
    assert kpis["hospitals_blocked_by_doctors"] == []
    assert kpis["hospitals_with_treatment_backlog"] == ["H"]


def test_hospitals_at_capacity_doctors_only_excluded_case_b():
    kpis = _capacity_kpis(available_doctors=0, available_spaces=2, treatment_queue=1)
    assert kpis["hospitals_at_capacity"] == []
    assert kpis["hospitals_blocked_by_doctors"] == ["H"]
    assert kpis["hospitals_with_treatment_backlog"] == ["H"]


def test_hospitals_at_capacity_both_blocked_case_c():
    kpis = _capacity_kpis(available_doctors=0, available_spaces=0, treatment_queue=1)
    assert kpis["hospitals_at_capacity"] == ["H"]
    assert kpis["hospitals_blocked_by_doctors"] == ["H"]
    assert kpis["hospitals_blocked_by_spaces"] == ["H"]
    assert kpis["hospitals_with_treatment_backlog"] == ["H"]


def test_hospitals_at_capacity_queue_with_free_resources_case_d():
    kpis = _capacity_kpis(available_doctors=1, available_spaces=1, treatment_queue=2)
    assert kpis["hospitals_at_capacity"] == []
    assert kpis["hospitals_blocked_by_doctors"] == []
    assert kpis["hospitals_blocked_by_spaces"] == []
    assert kpis["hospitals_with_treatment_backlog"] == ["H"]


def test_hospitals_at_capacity_no_queue_case_e():
    kpis = _capacity_kpis(available_doctors=0, available_spaces=0, treatment_queue=0)
    assert kpis["hospitals_at_capacity"] == []
    assert kpis["hospitals_blocked_by_doctors"] == []
    assert kpis["hospitals_blocked_by_spaces"] == []
    assert kpis["hospitals_with_treatment_backlog"] == []


@pytest.mark.parametrize(
    "samples,match",
    [
        ([float("inf")], "finite"),
        ([float("nan")], "finite"),
        ([1.0, float("inf")], "finite"),
        ([True, 1.0], "numeric"),
        (["3"], "numeric"),
    ],
)
def test_summarise_samples_rejects_nonfinite_and_nonnumeric_inputs(samples, match):
    with pytest.raises(ValueError, match=match):
        summarise_samples("invalid", samples)


def test_summarise_samples_preserves_legitimate_negative_observations():
    # Generic helper: negative values are mathematically valid observations.
    summary = summarise_samples("signed", [-5.0, 5.0])

    assert summary.mean == 0.0
    assert summary.variance == pytest.approx(50.0)
    assert summary.sd == pytest.approx(50.0**0.5)
    assert (summary.p25, summary.p50, summary.p75) == (-2.5, 0.0, 2.5)
    assert summary.ci95_low is not None and summary.ci95_high is not None


def test_waiting_times_rejects_negative_durations_at_kpi_boundary():
    # Corrupted timestamps (assigned before waiting) must not silently
    # produce a negative duration sample.
    patient = _patient(
        "NEG", "ambulance_assigned",
        {"created": 0.0, "waiting_ambulance": 10.0, "ambulance_assigned": 12.0},
    )
    patient.timestamps["ambulance_assigned"] = 5.0  # corrupt after construction
    with pytest.raises(ValueError, match="non-negative"):
        waiting_times(_result([patient]))


def test_queue_area_equals_sum_of_truncated_waits():
    # Ambulance queue: P1 waits [2,5), P2 waits [4,H), P3 waits [8,9), H=10.
    # Hand area: (5-2) + (10-4) + (9-8) = 3 + 6 + 1 = 10.
    patients = [
        _qpatient("P1", {"created": 0.0, "waiting_ambulance": 2.0, "ambulance_assigned": 5.0}, status="ambulance_assigned"),
        _qpatient("P2", {"created": 0.0, "waiting_ambulance": 4.0}),
        _qpatient("P3", {"created": 0.0, "waiting_ambulance": 8.0, "ambulance_assigned": 9.0}, status="ambulance_assigned"),
    ]
    kpis = run_kpis(_queue_result(patients, horizon=10.0))
    series = kpis["queue_lengths"]["ambulance"]

    assert _pts(series) == [
        (0.0, 0), (2.0, 1), (4.0, 2), (5.0, 1), (8.0, 2), (9.0, 1), (10.0, 1),
    ]
    area = sum(
        point["length"] * (series[i + 1]["time"] - point["time"])
        for i, point in enumerate(series[:-1])
    )
    assert area == (5.0 - 2.0) + (10.0 - 4.0) + (9.0 - 8.0) == 10.0
