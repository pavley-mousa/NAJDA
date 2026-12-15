"""
Full SimPy engine: incident → ambulances → allocation → hospital care.

What: runs one terminating replication and returns results.
Why: this is the integrated discrete-event model described in SYSTEM_MODEL.md.
Course: Chapters 1–4 working together.

Example:
    from config import default_config
    from simulation import run_simulation
    result = run_simulation(default_config(seed=1, patient_count=20))
"""

from __future__ import annotations

from dataclasses import dataclass, field

import simpy

from allocation import allocate_hospital
from ambulance import AmbulanceUnit, travel_minutes
from config import SimulationConfig
from hospital import SimulatedHospital
from incident_generator import generate_incident_and_patients
from models import EventRecord, Incident, Patient
from random_generator import RandomStreams


@dataclass
class SimulationResult:
    config: SimulationConfig
    incident: Incident
    patients: list[Patient]
    event_log: list[EventRecord]
    hospital_stats: dict[str, dict]
    ambulance_stats: list[dict]
    horizon: float
    seed: int
    strategy: str


class SimulationWorld:
    def __init__(self, env: simpy.Environment, config: SimulationConfig, rng: RandomStreams) -> None:
        self.env = env
        self.config = config
        self.rng = rng
        self.event_log: list[EventRecord] = []
        self.hospitals = {
            h.hospital_id: SimulatedHospital(
                env, h, config.inventory_items, rng, config, self.event_log
            )
            for h in config.hospitals
        }
        self.ambulances = [AmbulanceUnit(a) for a in config.ambulances]
        self.idle_ambulances: simpy.Store = simpy.Store(env)
        for amb in self.ambulances:
            self.idle_ambulances.put(amb)
        self.waiting_patients: simpy.PriorityStore = simpy.PriorityStore(env)
        # Monotonic queue-entry sequence used as the FIFO tie-breaker within
        # each priority rank. It is assigned when a patient enters the queue.
        self.next_waiting_sequence = 0

    def log(self, kind: str, message: str, **kwargs) -> None:
        self.event_log.append(EventRecord(time=self.env.now, kind=kind, message=message, **kwargs))

    def travel(self, x1, y1, x2, y2) -> float:
        return travel_minutes(x1, y1, x2, y2, self.config, self.rng)


def build_engine_world(config: SimulationConfig):
    """Create the environment, world and processes without advancing time.

    Shared by the instant ``run_simulation`` and the paced live runner
    (``api/services/live_service.py``) so both execute exactly the same
    SimPy processes; the live runner advances this environment with
    ``env.step()`` instead of ``env.run``.
    """
    rng = RandomStreams(config.seed)
    env = simpy.Environment()
    world = SimulationWorld(env, config, rng)
    incident, patients = generate_incident_and_patients(config, rng)

    env.process(_release_patients(world, patients))
    env.process(_dispatcher(world))
    for hospital in world.hospitals.values():
        for item_id in hospital.inventory.items:
            env.process(hospital.inventory.periodic_review(item_id))
    return env, world, incident, patients


def finalize_simulation(env, world, incident, patients, config: SimulationConfig) -> SimulationResult:
    """Finalize busy-time traces and build the result at the horizon."""
    for hospital in world.hospitals.values():
        hospital._accumulate_busy()

    hospital_stats = {}
    for hid, hospital in world.hospitals.items():
        hospital_stats[hid] = {
            "name": hospital.config.name,
            "supported_services": list(hospital.config.supported_services),
            "completed": len(hospital.completed_patients),
            "triage_queue": hospital.triage_queue_length(),
            "treatment_queue": hospital.treatment_queue_length(),
            "busy_doctors": hospital.busy_doctors(),
            "available_doctors": hospital.config.doctors - hospital.busy_doctors(),
            "available_spaces": hospital.config.treatment_spaces - hospital.occupied_treatment_spaces(),
            "utilization": hospital.utilization(config.horizon_minutes),
            "inventory": [s.__dict__ for s in hospital.inventory.snapshots()],
            "x": hospital.config.x,
            "y": hospital.config.y,
            "doctors": hospital.config.doctors,
            "treatment_spaces": hospital.config.treatment_spaces,
            "triage_staff": hospital.config.triage_staff,
        }

    ambulance_stats = []
    for a in world.ambulances:
        effective_busy_time = _effective_busy_time(
            a, env.now, config.horizon_minutes
        )
        ambulance_stats.append(
            {
                "ambulance_id": a.ambulance_id,
                "status": a.status,
                "x": a.x,
                "y": a.y,
                "base_hospital_id": a.config.base_hospital_id,
                "trips": a.trips,
                "busy_time": effective_busy_time,
                "utilization": effective_busy_time
                / max(config.horizon_minutes, 1e-9),
            }
        )

    return SimulationResult(
        config=config,
        incident=incident,
        patients=patients,
        event_log=world.event_log,
        hospital_stats=hospital_stats,
        ambulance_stats=ambulance_stats,
        horizon=config.horizon_minutes,
        seed=config.seed,
        strategy=config.allocation_strategy,
    )


def run_simulation(config: SimulationConfig) -> SimulationResult:
    env, world, incident, patients = build_engine_world(config)
    env.run(until=config.horizon_minutes)
    return finalize_simulation(env, world, incident, patients, config)


def _effective_busy_time(
    ambulance: AmbulanceUnit, now: float, horizon_minutes: float
) -> float:
    """Busy time including the elapsed part of a trip still under way.

    Completed trips are already accumulated in ``ambulance.busy_time`` by
    ``_park``; an active trip contributes only its elapsed portion up to the
    horizon. This reporting calculation never mutates ``busy_time``, so it
    cannot double-count when statistics are constructed repeatedly.
    """
    effective_busy_time = ambulance.busy_time
    if ambulance.current_trip_started_at is not None:
        effective_busy_time += max(
            0.0,
            min(now, horizon_minutes) - ambulance.current_trip_started_at,
        )
    return effective_busy_time


def _release_patients(world: SimulationWorld, patients: list[Patient]):
    from config import PRIORITY_RANK

    last = 0.0
    for patient in sorted(patients, key=lambda p: p.creation_time):
        delay = patient.creation_time - last
        if delay > 0:
            yield world.env.timeout(delay)
        last = patient.creation_time
        patient.record_timestamp("waiting_ambulance", world.env.now)
        patient.set_status("waiting_ambulance")
        sequence_number = world.next_waiting_sequence
        world.next_waiting_sequence += 1
        yield world.waiting_patients.put(
            simpy.PriorityItem(
                (PRIORITY_RANK[patient.priority], sequence_number), patient
            )
        )
        world.log("patient_ready", f"{patient.patient_id} waiting for ambulance", patient_id=patient.patient_id)


def _dispatcher(world: SimulationWorld):
    while True:
        # Acquire an ambulance before removing a patient from the priority
        # queue. While all ambulances are busy, patients remain queued so a
        # later higher-priority patient can still be selected first.
        ambulance: AmbulanceUnit = yield world.idle_ambulances.get()
        item = yield world.waiting_patients.get()
        patient: Patient = item.item
        world.env.process(_trip(world, ambulance, patient))


def _trip(world: SimulationWorld, ambulance: AmbulanceUnit, patient: Patient):
    env = world.env
    incident = world.config

    ambulance.current_trip_started_at = env.now
    ambulance.assign_patient(patient.patient_id)
    patient.assign_ambulance(ambulance.ambulance_id)
    patient.record_timestamp("ambulance_assigned", env.now)
    patient.set_status("ambulance_assigned")
    ambulance.set_status("to_scene")
    world.log(
        "dispatch",
        f"{ambulance.ambulance_id} dispatched to {patient.patient_id}",
        patient_id=patient.patient_id,
        ambulance_id=ambulance.ambulance_id,
    )

    to_scene = world.travel(ambulance.x, ambulance.y, incident.incident_x, incident.incident_y)
    yield env.timeout(to_scene)
    ambulance.x, ambulance.y = incident.incident_x, incident.incident_y
    ambulance.set_status("at_scene")
    patient.record_timestamp("ambulance_at_scene", env.now)
    yield env.timeout(world.config.pickup_minutes)
    patient.record_timestamp("picked_up", env.now)
    patient.set_status("picked_up")

    def travel_to(hospital) -> float:
        return travel_minutes(
            incident.incident_x,
            incident.incident_y,
            hospital.config.x,
            hospital.config.y,
            world.config,
            None,
        )

    decision = allocate_hospital(
        world.config.allocation_strategy, patient, world.hospitals, travel_to
    )
    # Fix 05: reserve the projected waiting slot atomically in this same
    # activation (no yield between decision and reservation), so another
    # allocation at the same timestamp sees this patient as accounted.
    hospital = (
        world.hospitals[decision.hospital_id]
        if decision.hospital_id is not None
        else None
    )
    reserved = hospital is not None and hospital.reserve_waiting_slot(
        patient.patient_id
    )
    if not reserved:
        reason = (
            decision.reason
            if hospital is None
            else "waiting_capacity_unavailable"
        )
        patient.record_timestamp("unallocated", env.now)
        patient.mark_unallocated(reason)
        world.log(
            "unallocated",
            f"{patient.patient_id} unallocated ({reason})",
            patient_id=patient.patient_id,
            ambulance_id=ambulance.ambulance_id,
        )
        ambulance.set_status("returning")
        home = _home(world, ambulance)
        back = world.travel(ambulance.x, ambulance.y, home.config.x, home.config.y)
        yield env.timeout(back)
        _park(world, ambulance, home)
        return

    patient.assign_hospital(hospital.hospital_id())
    ambulance.set_status("to_hospital")
    patient.set_status("in_transit")
    to_hosp = world.travel(ambulance.x, ambulance.y, hospital.config.x, hospital.config.y)
    yield env.timeout(to_hosp)
    ambulance.x, ambulance.y = hospital.config.x, hospital.config.y
    patient.record_hospital_arrival(env.now)
    world.log(
        "hospital_arrival",
        f"{patient.patient_id} arrived at {hospital.hospital_id()}",
        patient_id=patient.patient_id,
        hospital_id=hospital.hospital_id(),
        ambulance_id=ambulance.ambulance_id,
    )
    env.process(hospital.handle_patient(patient))

    ambulance.set_status("returning")
    home = _home(world, ambulance)
    back = world.travel(ambulance.x, ambulance.y, home.config.x, home.config.y)
    yield env.timeout(back)
    _park(world, ambulance, home)


def _home(world: SimulationWorld, ambulance: AmbulanceUnit):
    return world.hospitals[ambulance.config.base_hospital_id]


def _park(world: SimulationWorld, ambulance: AmbulanceUnit, home) -> None:
    ambulance.x, ambulance.y = home.config.x, home.config.y
    ambulance.clear_patient_assignment()
    ambulance.set_status("idle")
    ambulance.available_time = world.env.now
    ambulance.trips += 1
    # The active-trip start recorded by _trip is the authoritative source for
    # the completed duration; clearing it prevents any later double-counting.
    if ambulance.current_trip_started_at is not None:
        ambulance.busy_time += world.env.now - ambulance.current_trip_started_at
        ambulance.current_trip_started_at = None
    world.idle_ambulances.put(ambulance)
    world.log(
        "ambulance_idle",
        f"{ambulance.ambulance_id} returned to {home.hospital_id()}",
        ambulance_id=ambulance.ambulance_id,
        hospital_id=home.hospital_id(),
    )
