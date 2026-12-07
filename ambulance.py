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
from models import VALID_AMBULANCE_STATUS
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

    @property
    def ambulance_id(self) -> str:
        return self.config.ambulance_id

    def set_status(self, status: str) -> None:
        if status not in VALID_AMBULANCE_STATUS:
            raise ValueError(f"Invalid ambulance status {status!r}.")
        self.status = status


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
