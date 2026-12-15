"""Task 07.3 tests: busy-time/utilization accounting for unfinished trips.

Deterministic geometry (hand-calculated):
- One hospital/base at (0, 0), ambulance starts there, incident at (10, 0).
- Speed 1 km/min with deterministic travel noise 1.0, pickup takes 2 min.
- Allocated trip timeline: dispatch 0 -> at scene 10 -> picked up 12 ->
  hospital arrival 22 -> parked 22.2 (return leg is the model's 0.2-minute
  minimum travel time from the hospital at the base back to itself).
- Unallocated trip: after pickup at 12 the ambulance returns straight from
  the incident to base, arriving at 22.
"""

from __future__ import annotations

import pytest

from ambulance import AmbulanceUnit
from config import (
    AmbulanceConfig,
    DistributionSpec,
    HospitalConfig,
    SimulationConfig,
)
from simulation import _effective_busy_time, run_simulation


def _config(
    horizon: float,
    patient_count: int = 1,
    fleet_size: int = 1,
    supported_services: tuple[str, ...] = ("general",),
    second_arrival_after: float = 30.0,
) -> SimulationConfig:
    return SimulationConfig(
        seed=1,
        horizon_minutes=horizon,
        patient_count=patient_count,
        ambulance_speed_km_per_min=1.0,
        pickup_minutes=2.0,
        incident_x=10.0,
        incident_y=0.0,
        arrival_distribution=DistributionSpec(
            "deterministic", {"value": second_arrival_after}
        ),
        priority_pmf={"critical": 0.0, "high": 0.0, "normal": 1.0},
        service_pmf={"trauma": 0.0, "general": 1.0, "burns": 0.0, "pediatric": 0.0},
        triage_time=DistributionSpec("deterministic", {"value": 1.0}),
        treatment_time=DistributionSpec("deterministic", {"value": 1.0}),
        travel_noise=DistributionSpec("deterministic", {"value": 1.0}),
        hospitals=(
            HospitalConfig(
                hospital_id="H1",
                name="Test Hospital",
                location_id="LOC-TEST",
                x=0.0,
                y=0.0,
                supported_services=supported_services,
                triage_staff=1,
                doctors=1,
                treatment_spaces=2,
            ),
        ),
        ambulances=tuple(
            AmbulanceConfig(f"AMB-{index:02d}", "H1", 0.0, 0.0)
            for index in range(1, fleet_size + 1)
        ),
        inventory_items=(),
    )


def _stat(result, ambulance_id="AMB-01"):
    return next(s for s in result.ambulance_stats if s["ambulance_id"] == ambulance_id)


def test_unfinished_to_scene_trip_counts_elapsed_time_to_horizon():
    result = run_simulation(_config(horizon=4.0))
    stat = _stat(result)

    assert stat["status"] == "to_scene"
    assert stat["trips"] == 0
    assert stat["busy_time"] == pytest.approx(4.0)
    assert stat["utilization"] == pytest.approx(1.0)


def test_unfinished_at_scene_trip_counts_all_elapsed_time():
    result = run_simulation(_config(horizon=11.0))
    stat = _stat(result)

    assert stat["status"] == "at_scene"
    assert stat["trips"] == 0
    assert stat["busy_time"] == pytest.approx(11.0)


def test_unfinished_to_hospital_trip_counts_all_elapsed_time():
    result = run_simulation(_config(horizon=15.0))
    stat = _stat(result)
    patient = result.patients[0]

    assert stat["status"] == "to_hospital"
    assert stat["trips"] == 0
    assert stat["busy_time"] == pytest.approx(15.0)
    assert patient.status == "in_transit"
    assert patient.assigned_hospital == "H1"


def test_unfinished_returning_allocated_trip_counts_since_dispatch():
    result = run_simulation(_config(horizon=22.1))
    stat = _stat(result)

    assert stat["status"] == "returning"
    assert stat["trips"] == 0
    assert stat["busy_time"] == pytest.approx(22.1)
    assert 0.0 <= stat["utilization"] <= 1.0


def test_completed_trip_busy_time_is_full_interval_without_extra_active_time():
    result = run_simulation(_config(horizon=100.0))
    stat = _stat(result)

    assert stat["status"] == "idle"
    assert stat["trips"] == 1
    assert stat["busy_time"] == pytest.approx(22.2)
    assert stat["utilization"] == pytest.approx(0.222)


def test_completed_plus_unfinished_trips_are_not_double_counted():
    # First trip completes at 22.2; second patient arrives/dispatches at 30
    # and is still to_scene at horizon 35 (elapsed 5 of the second trip).
    result = run_simulation(_config(horizon=35.0, patient_count=2))
    stat = _stat(result)

    assert stat["status"] == "to_scene"
    assert stat["trips"] == 1
    assert stat["busy_time"] == pytest.approx(22.2 + 5.0)
    assert 0.0 <= stat["utilization"] <= 1.0


def test_never_dispatched_ambulance_has_zero_busy_time_and_utilization():
    result = run_simulation(_config(horizon=4.0, fleet_size=2))

    idle = _stat(result, "AMB-02")
    assert idle["status"] == "idle"
    assert idle["trips"] == 0
    assert idle["busy_time"] == 0.0
    assert idle["utilization"] == 0.0
    # Contrast: the dispatched ambulance did accumulate elapsed time.
    assert _stat(result, "AMB-01")["busy_time"] == pytest.approx(4.0)


def test_unallocated_unfinished_returning_trip_counts_elapsed_time():
    # Hospital offers only trauma; the general patient is unallocated after
    # pickup at 12 and returns from the incident, arriving back at 22.
    unfinished = run_simulation(
        _config(horizon=15.0, supported_services=("trauma",))
    )
    stat = _stat(unfinished)

    assert unfinished.patients[0].status == "unallocated"
    assert stat["status"] == "returning"
    assert stat["trips"] == 0
    assert stat["busy_time"] == pytest.approx(15.0)

    completed_return = run_simulation(
        _config(horizon=30.0, supported_services=("trauma",))
    )
    completed_stat = _stat(completed_return)
    assert completed_stat["status"] == "idle"
    assert completed_stat["trips"] == 1
    assert completed_stat["busy_time"] == pytest.approx(22.0)


def test_horizon_boundary_start_contributes_zero_and_never_negative():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))
    unit.busy_time = 7.0

    unit.current_trip_started_at = 8.0
    assert _effective_busy_time(unit, now=8.0, horizon_minutes=8.0) == 7.0

    # Start recorded after the horizon: elapsed part clamps to zero.
    unit.current_trip_started_at = 10.0
    assert _effective_busy_time(unit, now=12.0, horizon_minutes=8.0) == 7.0


def test_repeated_reporting_does_not_mutate_stored_busy_time():
    unit = AmbulanceUnit(AmbulanceConfig("AMB-01", "H1", 0.0, 0.0))
    unit.busy_time = 3.0
    unit.current_trip_started_at = 2.0

    for _ in range(3):
        assert _effective_busy_time(unit, now=10.0, horizon_minutes=10.0) == 11.0

    assert unit.busy_time == 3.0
    assert unit.current_trip_started_at == 2.0

    # A completed trip (no active start) reports its accumulated time as-is.
    unit.busy_time = 22.2
    unit.current_trip_started_at = None
    for _ in range(3):
        assert _effective_busy_time(unit, now=100.0, horizon_minutes=100.0) == 22.2
    assert unit.busy_time == 22.2


def test_trip_completing_exactly_at_horizon_counts_elapsed_without_park():
    # Park timeout is scheduled at exactly H=22.2: exclusive horizon means
    # _park never runs (trips stays 0, still returning), yet busy time is
    # the full elapsed interval [0, 22.2] measured to H.
    result = run_simulation(_config(horizon=22.2))
    stat = _stat(result)
    patient = result.patients[0]

    assert patient.arrival_time == 22.0
    assert patient.timestamps["picked_up"] == 12.0
    assert stat["status"] == "returning"
    assert stat["trips"] == 0
    assert stat["busy_time"] == pytest.approx(22.2)
    assert stat["utilization"] == pytest.approx(1.0)


def test_utilization_reconstructed_independently_from_dispatch_events():
    from collections import defaultdict

    from config import default_config
    from metrics import run_kpis, waiting_times

    config = default_config(seed=5, patient_count=18, fleet_size=5, horizon_minutes=120.0)
    result = run_simulation(config)
    horizon = config.horizon_minutes

    # Independent oracle: pair each dispatch event with the next return
    # (ambulance_idle) event for the same ambulance; an unpaired dispatch
    # is unfinished and clips at H. No metrics/simulation helper is reused.
    dispatches = defaultdict(list)
    returns = defaultdict(list)
    for event in result.event_log:
        if event.kind == "dispatch":
            dispatches[event.ambulance_id].append(event.time)
        elif event.kind == "ambulance_idle":
            returns[event.ambulance_id].append(event.time)

    total_busy = 0.0
    for stat in result.ambulance_stats:
        amb = stat["ambulance_id"]
        pending_returns = list(returns[amb])
        busy = 0.0
        for start in dispatches[amb]:
            end = pending_returns.pop(0) if pending_returns else horizon
            busy += max(0.0, min(end, horizon) - start)
        assert stat["busy_time"] == pytest.approx(busy, abs=1e-9)
        assert stat["utilization"] == pytest.approx(busy / horizon)
        assert 0.0 <= stat["utilization"] <= 1.0
        total_busy += busy
    assert run_kpis(result)["mean_ambulance_util"] == pytest.approx(
        total_busy / (len(result.ambulance_stats) * horizon)
    )

    # Independent ambulance-wait reconstruction from raw timestamps.
    expected_waits = [
        p.timestamps["ambulance_assigned"] - p.timestamps["waiting_ambulance"]
        for p in result.patients
        if "waiting_ambulance" in p.timestamps and "ambulance_assigned" in p.timestamps
    ]
    assert waiting_times(result)["ambulance_wait"] == expected_waits
    assert expected_waits  # non-vacuous over this scenario


def test_no_dispatch_before_horizon_all_idle_zero_utilization():
    # Incident reported at t=100, horizon 10: the sole patient is generated
    # but never released; the ambulance never dispatches.
    config = _config(horizon=10.0)
    config.incident_report_time = 100.0
    result = run_simulation(config)
    stat = _stat(result)

    assert result.patients[0].status == "created"
    assert "waiting_ambulance" not in result.patients[0].timestamps
    assert stat["status"] == "idle"
    assert stat["trips"] == 0
    assert stat["busy_time"] == 0.0
    assert stat["utilization"] == 0.0
