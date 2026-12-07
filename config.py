"""
NAJDA configuration.

What: default experiment parameters for the fictional hospital network.
Why: every run should read numbers from one place instead of hardcoded values.
Course: Chapter 6 (input modeling) and Chapter 1 (system definition).

All hospitals, travel speeds, and inventory figures are synthetic assumptions.
They are not measurements from real hospitals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


PRIORITIES = ("critical", "high", "normal")
SERVICES = ("trauma", "general", "burns", "pediatric")
STRATEGIES = (
    "nearest_eligible",
    "least_loaded",
    "nearest_capable",
)

# SimPy PriorityResource: smaller number is served first.
PRIORITY_RANK = {"critical": 0, "high": 1, "normal": 2}


@dataclass
class DistributionSpec:
    """Named probability distribution used as a synthetic input."""

    kind: str
    params: dict[str, Any]


@dataclass
class HospitalConfig:
    hospital_id: str
    name: str
    location_id: str
    x: float
    y: float
    supported_services: tuple[str, ...]
    triage_staff: int
    doctors: int
    treatment_spaces: int
    # Maximum patients waiting in triage+treatment combined. None = unlimited.
    max_waiting: int | None = None


@dataclass
class AmbulanceConfig:
    ambulance_id: str
    base_hospital_id: str
    x: float
    y: float


@dataclass
class InventoryItemConfig:
    item_id: str
    name: str
    starting_on_hand: int
    target_level: int  # M
    review_period: float  # N, simulation minutes
    lead_time: float  # minutes until an order arrives
    # Units consumed when treatment starts, by required service.
    consumption_by_service: dict[str, int]


@dataclass
class SimulationConfig:
    seed: int = 42
    horizon_minutes: float = 120.0
    allocation_strategy: str = "nearest_eligible"
    patient_count: int = 36
    ambulance_speed_km_per_min: float = 0.7  # 42 km/h on a fictional map
    pickup_minutes: float = 2.0
    incident_id: str = "INC-SYN-001"
    incident_name: str = "Synthetic riverside incident"
    incident_x: float = 5.0
    incident_y: float = 5.0
    incident_report_time: float = 0.0
    # Patients appear in a short burst after the report (finite calling population).
    arrival_distribution: DistributionSpec = field(
        default_factory=lambda: DistributionSpec("exponential", {"mean": 1.5})
    )
    priority_pmf: dict[str, float] = field(
        default_factory=lambda: {"critical": 0.20, "high": 0.35, "normal": 0.45}
    )
    service_pmf: dict[str, float] = field(
        default_factory=lambda: {
            "trauma": 0.40,
            "general": 0.35,
            "burns": 0.15,
            "pediatric": 0.10,
        }
    )
    triage_time: DistributionSpec = field(
        default_factory=lambda: DistributionSpec("exponential", {"mean": 3.0})
    )
    treatment_time: DistributionSpec = field(
        default_factory=lambda: DistributionSpec(
            "triangular", {"low": 8.0, "mode": 15.0, "high": 28.0}
        )
    )
    travel_noise: DistributionSpec = field(
        default_factory=lambda: DistributionSpec("uniform", {"low": 0.85, "high": 1.15})
    )
    hospitals: tuple[HospitalConfig, ...] = field(default_factory=tuple)
    ambulances: tuple[AmbulanceConfig, ...] = field(default_factory=tuple)
    inventory_items: tuple[InventoryItemConfig, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.allocation_strategy not in STRATEGIES:
            raise ValueError(
                f"Unknown allocation strategy {self.allocation_strategy!r}. "
                f"Choose one of {STRATEGIES}."
            )
        if self.patient_count < 1:
            raise ValueError("patient_count must be at least 1.")
        if self.horizon_minutes <= 0:
            raise ValueError("horizon_minutes must be positive.")


def default_hospitals() -> tuple[HospitalConfig, ...]:
    """Three fictional hospitals on a synthetic kilometre grid."""
    return (
        HospitalConfig(
            hospital_id="H1",
            name="Nile Emergency Center (fictional)",
            location_id="LOC-NORTH",
            x=8.0,
            y=9.0,
            supported_services=("trauma", "general", "pediatric"),
            triage_staff=2,
            doctors=3,
            treatment_spaces=4,
            max_waiting=18,
        ),
        HospitalConfig(
            hospital_id="H2",
            name="Delta Community Hospital (fictional)",
            location_id="LOC-EAST",
            x=12.0,
            y=4.0,
            supported_services=("general", "pediatric"),
            triage_staff=2,
            doctors=2,
            treatment_spaces=3,
            max_waiting=14,
        ),
        HospitalConfig(
            hospital_id="H3",
            name="Oasis Trauma Hospital (fictional)",
            location_id="LOC-WEST",
            x=2.0,
            y=3.0,
            supported_services=("trauma", "burns", "general"),
            triage_staff=2,
            doctors=3,
            treatment_spaces=4,
            max_waiting=16,
        ),
    )


def default_inventory_items() -> tuple[InventoryItemConfig, ...]:
    """Generic supply categories. Names are not real product SKUs."""
    return (
        InventoryItemConfig(
            item_id="SUP-DRESSING",
            name="Generic dressing kit",
            starting_on_hand=40,
            target_level=40,
            review_period=20.0,
            lead_time=15.0,
            consumption_by_service={
                "trauma": 2,
                "general": 1,
                "burns": 3,
                "pediatric": 1,
            },
        ),
        InventoryItemConfig(
            item_id="SUP-FLUID",
            name="Generic fluid pack",
            starting_on_hand=30,
            target_level=30,
            review_period=20.0,
            lead_time=18.0,
            consumption_by_service={
                "trauma": 2,
                "general": 1,
                "burns": 2,
                "pediatric": 1,
            },
        ),
    )


def default_ambulances(hospitals: tuple[HospitalConfig, ...], fleet_size: int = 6) -> tuple[AmbulanceConfig, ...]:
    if fleet_size < 1:
        raise ValueError("fleet_size must be at least 1.")
    fleet = []
    for i in range(fleet_size):
        home = hospitals[i % len(hospitals)]
        fleet.append(
            AmbulanceConfig(
                ambulance_id=f"AMB-{i + 1:02d}",
                base_hospital_id=home.hospital_id,
                x=home.x,
                y=home.y,
            )
        )
    return tuple(fleet)


def default_config(
    seed: int = 42,
    patient_count: int = 36,
    fleet_size: int = 6,
    horizon_minutes: float = 120.0,
    allocation_strategy: str = "nearest_eligible",
) -> SimulationConfig:
    hospitals = default_hospitals()
    return SimulationConfig(
        seed=seed,
        patient_count=patient_count,
        horizon_minutes=horizon_minutes,
        allocation_strategy=allocation_strategy,
        hospitals=hospitals,
        ambulances=default_ambulances(hospitals, fleet_size),
        inventory_items=default_inventory_items(),
    )
