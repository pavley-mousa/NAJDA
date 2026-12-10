"""
Synthetic incident and patient generation.

What: creates one fictional incident and its patient group.
Why: the calling population of the queueing system is finite and known.
Course: Chapter 3 (calling population, arrival process) and Chapter 2 (PMF).

Arrivals: patients are released one-by-one after exponential interarrival
times starting at the incident report time. This is a burst from a finite
population, not an infinite Poisson source over the whole horizon.
"""

from __future__ import annotations

from models import Incident, Patient
from config import SimulationConfig
from probability import sample_categorical, sample_distribution
from random_generator import RandomStreams


def generate_incident_and_patients(
    config: SimulationConfig,
    rng: RandomStreams,
) -> tuple[Incident, list[Patient]]:
    incident = Incident(
        incident_id=config.incident_id,
        location_id="LOC-INCIDENT",
        report_time=config.incident_report_time,
        patient_count=config.patient_count,
        name=config.incident_name,
        x=config.incident_x,
        y=config.incident_y,
    )
    attr_rng = rng.stream("patient_attributes")
    arrival_rng = rng.stream("arrivals")
    patients: list[Patient] = []
    t = config.incident_report_time
    for i in range(config.patient_count):
        if i == 0:
            t = config.incident_report_time
        else:
            t += sample_distribution(arrival_rng, config.arrival_distribution)
        patient = Patient(
            patient_id=f"P-{i + 1:03d}",
            incident_id=incident.incident_id,
            priority=sample_categorical(attr_rng, config.priority_pmf),
            required_service=sample_categorical(attr_rng, config.service_pmf),
            creation_time=t,
            status="created",
        )
        patient.record_timestamp("created", t)
        patients.append(patient)
    return incident, patients
