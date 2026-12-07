"""
NAJDA data models (plain Python objects, no SimPy yet).

What: Patient, Incident, and related records used by the simulation.
Why: the conceptual model in docs/SYSTEM_MODEL.md becomes inspectable objects.
Course: Chapter 1 (entities and attributes).

Example:
    patient = Patient(patient_id="P-001", incident_id="INC-SYN-001",
                      priority="high", required_service="trauma", creation_time=0.0)
"""

from __future__ import annotations

from dataclasses import dataclass, field


VALID_PRIORITIES = {"critical", "high", "normal"}
VALID_SERVICES = {"trauma", "general", "burns", "pediatric"}
VALID_PATIENT_STATUS = {
    "created",
    "waiting_ambulance",
    "ambulance_assigned",
    "picked_up",
    "in_transit",
    "unallocated",
    "at_hospital",
    "triage",
    "treatment",
    "completed",
}

VALID_AMBULANCE_STATUS = {
    "idle",
    "to_scene",
    "at_scene",
    "to_hospital",
    "returning",
}


@dataclass
class Incident:
    incident_id: str
    location_id: str
    report_time: float
    patient_count: int
    name: str
    x: float
    y: float


@dataclass
class Patient:
    patient_id: str
    incident_id: str
    priority: str
    required_service: str
    creation_time: float
    assigned_hospital: str | None = None
    assigned_ambulance: str | None = None
    status: str = "created"
    arrival_time: float | None = None
    timestamps: dict[str, float] = field(default_factory=dict)
    unallocated_reason: str | None = None

    def __post_init__(self) -> None:
        if not self.patient_id:
            raise ValueError("patient_id is required.")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(
                f"Invalid priority {self.priority!r}. Use one of {sorted(VALID_PRIORITIES)}."
            )
        if self.required_service not in VALID_SERVICES:
            raise ValueError(
                f"Invalid required_service {self.required_service!r}. "
                f"Use one of {sorted(VALID_SERVICES)}."
            )
        if self.creation_time < 0:
            raise ValueError("creation_time cannot be negative.")
        if self.status not in VALID_PATIENT_STATUS:
            raise ValueError(f"Invalid status {self.status!r}.")


@dataclass
class EventRecord:
    time: float
    kind: str
    message: str
    patient_id: str | None = None
    hospital_id: str | None = None
    ambulance_id: str | None = None
