"""
Ambulance objects and travel-time helper.

What: one-patient-per-trip vehicles with idle / travelling / returning states.
Why: transportation is a limited resource in front of the hospital queues.
Course: Chapter 3 (limited servers) and Chapter 1 (activities).

Travel times use Euclidean distance on the fictional kilometre grid, divided
by a configured speed, then multiplied by uniform noise. No live GPS or roads.
"""

from __future__ import annotations

import math

from config import AmbulanceConfig, SimulationConfig
from models import AMBULANCE_STATUS_TRANSITIONS, VALID_AMBULANCE_STATUS
from probability import sample_distribution
from random_generator import RandomStreams


class AmbulanceUnit:
    def __init__(self, config: AmbulanceConfig) -> None:
        self.config = config
        self.status = "idle"
        self.x = config.x
        self.y = config.y
        self.available_time = 0.0
        self.assigned_patient_id: str | None = None
        self.busy_time = 0.0
        self.trips = 0
        # Start time of the trip currently under way; None while idle. This is
        # the single authoritative trip-start record (see simulation._trip).
        self.current_trip_started_at: float | None = None

    @property
    def ambulance_id(self) -> str:
        return self.config.ambulance_id

    def set_status(self, status: str) -> None:
        """Move the ambulance through a physically valid trip sequence."""
        if status not in VALID_AMBULANCE_STATUS:
            raise ValueError(f"Invalid ambulance status {status!r}.")
        if status == self.status:
            return

        allowed_next_states = AMBULANCE_STATUS_TRANSITIONS[self.status]
        if status not in allowed_next_states:
            raise ValueError(
                f"Invalid ambulance status transition: {self.status!r} -> {status!r}."
            )

        self.status = status

    def assign_patient(self, patient_id: str) -> None:
        """Assign one patient when this ambulance is available for dispatch."""
        if not isinstance(patient_id, str) or not patient_id.strip():
            raise ValueError("patient_id is required and must be non-empty text.")
        if self.status != "idle" or self.assigned_patient_id is not None:
            raise ValueError("Only an unassigned idle ambulance can accept a patient.")

        self.assigned_patient_id = patient_id

    def clear_patient_assignment(self) -> None:
        """Release the patient assignment only after the ambulance returns."""
        if self.status != "returning":
            raise ValueError("An ambulance assignment can only be cleared while returning.")
        if self.assigned_patient_id is None:
            raise ValueError("The ambulance has no patient assignment to clear.")

        self.assigned_patient_id = None


def euclidean(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


def travel_minutes(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    config: SimulationConfig,
    rng: RandomStreams | None = None,
) -> float:
    distance = euclidean(x1, y1, x2, y2)
    base = distance / max(config.ambulance_speed_km_per_min, 1e-6)
    if rng is None:
        noise = 1.0
    else:
        noise = sample_distribution(rng.stream("travel"), config.travel_noise)
    return max(base * noise, 0.2)
