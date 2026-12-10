"""
NAJDA data models (plain Python objects, independent of SimPy).

Purpose:
    Define the data records shared by the simulation modules.
    Validate values when records are created so invalid state is caught early.

Course alignment:
    Chapter 1 — entities, attributes, and system state.

Keep these records simple. Simulation behaviour belongs in the process modules,
not inside the data models.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


# Allowed labels are centralized here so validation uses one consistent source.
VALID_PRIORITIES = {"critical", "high", "normal"}
VALID_SERVICES = {"trauma", "general", "burns", "pediatric"}

# Patient states represent the supported stages in the modeled process.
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

# Ambulance states are shared with the ambulance and simulation modules.
VALID_AMBULANCE_STATUS = {
    "idle",
    "to_scene",
    "at_scene",
    "to_hospital",
    "returning",
}


def _require_non_empty_text(value: str, field_name: str) -> None:
    """Reject missing, non-string, or whitespace-only text fields."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required and must be non-empty text.")


def _require_finite_number(value: float, field_name: str) -> None:
    """Reject values that are not real finite numbers (including booleans)."""
    is_numeric = isinstance(value, (int, float)) and not isinstance(value, bool)

    if not is_numeric or not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")


def _require_non_negative_number(value: float, field_name: str) -> None:
    """Validate a finite number and ensure it cannot represent negative time."""
    _require_finite_number(value, field_name)

    if value < 0:
        raise ValueError(f"{field_name} cannot be negative.")


def _require_optional_identifier(value: str | None, field_name: str) -> None:
    """Validate an identifier only when the optional field has been supplied."""
    if value is not None:
        _require_non_empty_text(value, field_name)


@dataclass
class Incident:
    """One synthetic emergency incident and its generated patient population."""

    incident_id: str
    location_id: str
    report_time: float
    patient_count: int
    name: str
    x: float
    y: float

    def __post_init__(self) -> None:
        # Identifiers and the display name must be present before the incident is used.
        _require_non_empty_text(self.incident_id, "incident_id")
        _require_non_empty_text(self.location_id, "location_id")
        _require_non_empty_text(self.name, "name")

        # The report time cannot be negative, infinite, or NaN.
        _require_non_negative_number(self.report_time, "report_time")

        # A generated incident must contain a positive whole-number patient population.
        if (
            not isinstance(self.patient_count, int)
            or isinstance(self.patient_count, bool)
            or self.patient_count < 1
        ):
            raise ValueError("patient_count must be a positive integer.")

        # Coordinates may be negative on a Cartesian grid, but must be finite numbers.
        _require_finite_number(self.x, "x")
        _require_finite_number(self.y, "y")


@dataclass
class Patient:
    """One synthetic patient record moving through the modeled response process."""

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
        # Required identifiers make it possible to trace this patient to its incident.
        _require_non_empty_text(self.patient_id, "patient_id")
        _require_non_empty_text(self.incident_id, "incident_id")

        # Priority and service labels must match the categories supported by NAJDA.
        _require_non_empty_text(self.priority, "priority")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(
                f"Invalid priority {self.priority!r}. "
                f"Use one of {sorted(VALID_PRIORITIES)}."
            )

        _require_non_empty_text(self.required_service, "required_service")
        if self.required_service not in VALID_SERVICES:
            raise ValueError(
                f"Invalid required_service {self.required_service!r}. "
                f"Use one of {sorted(VALID_SERVICES)}."
            )

        # Creation and arrival times are simulation timestamps, so they cannot be negative.
        _require_non_negative_number(self.creation_time, "creation_time")
        if self.arrival_time is not None:
            _require_non_negative_number(self.arrival_time, "arrival_time")
            if self.arrival_time < self.creation_time:
                raise ValueError("arrival_time cannot be earlier than creation_time.")

        # A status must be one of the explicitly modeled patient states.
        _require_non_empty_text(self.status, "status")
        if self.status not in VALID_PATIENT_STATUS:
            raise ValueError(f"Invalid status {self.status!r}.")

        # Assignment identifiers remain optional until a hospital or ambulance is allocated.
        _require_optional_identifier(self.assigned_hospital, "assigned_hospital")
        _require_optional_identifier(self.assigned_ambulance, "assigned_ambulance")
        _require_optional_identifier(self.unallocated_reason, "unallocated_reason")

        # Each recorded timestamp needs a meaningful event name and a valid time value.
        if not isinstance(self.timestamps, dict):
            raise ValueError("timestamps must be a dictionary of event names and times.")

        for event_name, event_time in self.timestamps.items():
            _require_non_empty_text(event_name, "timestamp event name")
            _require_non_negative_number(event_time, f"timestamps[{event_name!r}]")
            if event_time < self.creation_time:
                raise ValueError(
                    f"timestamps[{event_name!r}] cannot be earlier than creation_time."
                )


@dataclass
class EventRecord:
    """One event-log entry generated while the simulation is running."""

    time: float
    kind: str
    message: str
    patient_id: str | None = None
    hospital_id: str | None = None
    ambulance_id: str | None = None

    def __post_init__(self) -> None:
        # Event time and description are required for a useful chronological log.
        _require_non_negative_number(self.time, "time")
        _require_non_empty_text(self.kind, "kind")
        _require_non_empty_text(self.message, "message")

        # Entity identifiers are optional because not every event concerns every entity.
        _require_optional_identifier(self.patient_id, "patient_id")
        _require_optional_identifier(self.hospital_id, "hospital_id")
        _require_optional_identifier(self.ambulance_id, "ambulance_id")
