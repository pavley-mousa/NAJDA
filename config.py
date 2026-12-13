"""
NAJDA configuration.

What:
    Stores the synthetic parameters used by the emergency-network simulation.

Why:
    Central configuration keeps assumptions visible and prevents unexplained
    parameter values from being scattered across simulation modules.

Course alignment:
    Chapter 1 — system definition.
    Chapter 6 — input distributions and parameterization.

All hospitals, capacities, speeds, and inventory quantities are fictional
modelling assumptions. They are not measurements from real hospitals.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


# Keep supported values in one place so all configuration checks agree.
PRIORITIES = ("critical", "high", "normal")
SERVICES = ("trauma", "general", "burns", "pediatric")
STRATEGIES = (
    "nearest_eligible",
    "least_loaded",
    "nearest_capable",
)

# SimPy PriorityResource serves smaller priority numbers first.
PRIORITY_RANK = {"critical": 0, "high": 1, "normal": 2}


def _require_text(value: str, field_name: str) -> None:
    """Reject missing or whitespace-only text configuration values."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be non-empty text.")


def _require_number(
    value: float,
    field_name: str,
    minimum: float | None = None,
    allow_minimum: bool = True,
) -> None:
    """Validate a finite number and optionally enforce a lower bound."""
    is_number = isinstance(value, (int, float)) and not isinstance(value, bool)

    if not is_number or not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")

    if minimum is not None:
        below_minimum = value < minimum if allow_minimum else value <= minimum
        if below_minimum:
            comparison = "at least" if allow_minimum else "greater than"
            raise ValueError(f"{field_name} must be {comparison} {minimum}.")


def _require_integer(
    value: int,
    field_name: str,
    minimum: int = 0,
) -> None:
    """Validate a whole-number configuration value and its minimum."""
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ValueError(f"{field_name} must be an integer of at least {minimum}.")


def _validate_probability_map(
    probability_map: dict[str, float],
    allowed_labels: tuple[str, ...],
    field_name: str,
) -> None:
    """Check that a probability map uses supported labels and sums to one."""
    if not isinstance(probability_map, dict) or not probability_map:
        raise ValueError(f"{field_name} must be a non-empty dictionary.")

    for label, probability in probability_map.items():
        # Reject labels that the simulation cannot process.
        if label not in allowed_labels:
            raise ValueError(f"Unsupported {field_name} label: {label!r}.")

        # Every category probability must be finite and non-negative.
        _require_number(probability, f"{field_name}[{label!r}]", minimum=0.0)

    # Allow tiny floating-point rounding differences around a total of one.
    probability_total = sum(probability_map.values())
    if not math.isclose(probability_total, 1.0, rel_tol=0.0, abs_tol=1e-8):
        raise ValueError(
            f"{field_name} probabilities must sum to 1.0; got {probability_total}."
        )


@dataclass
class DistributionSpec:
    """Named probability distribution and its numeric parameters."""

    kind: str
    params: dict[str, Any]

    def __post_init__(self) -> None:
        # Normalize the distribution name once for case-insensitive validation.
        _require_text(self.kind, "distribution kind")
        normalized_kind = self.kind.lower()
        supported_kinds = {
            "bernoulli",
            "binomial",
            "deterministic",
            "exponential",
            "geometric",
            "normal",
            "poisson",
            "triangular",
            "uniform",
        }

        if normalized_kind not in supported_kinds:
            raise ValueError(
                f"Unsupported distribution kind {self.kind!r}. "
                f"Choose one of {sorted(supported_kinds)}."
            )

        # Parameter names and values must be readable numeric configuration data.
        if not isinstance(self.params, dict):
            raise ValueError("distribution params must be a dictionary.")

        for parameter_name, parameter_value in self.params.items():
            _require_text(parameter_name, "distribution parameter name")
            _require_number(parameter_value, f"distribution parameter {parameter_name!r}")

        # Validate the parameters required by the selected distribution.
        if normalized_kind == "deterministic":
            self._require_parameters(("value",))
        elif normalized_kind == "bernoulli":
            self._require_parameters(("p",))
            _require_number(self.params["p"], "Bernoulli p", minimum=0.0)
            if self.params["p"] > 1.0:
                raise ValueError("Bernoulli p must be between 0 and 1.")
        elif normalized_kind == "binomial":
            self._require_parameters(("n", "p"))
            _require_integer(self.params["n"], "binomial n", minimum=0)
            _require_number(self.params["p"], "Binomial p", minimum=0.0)
            if self.params["p"] > 1.0:
                raise ValueError("Binomial p must be between 0 and 1.")
        elif normalized_kind == "poisson":
            self._require_parameters(("lam",))
            _require_number(self.params["lam"], "Poisson lam", minimum=0.0)
        elif normalized_kind == "geometric":
            self._require_parameters(("p",))
            _require_number(self.params["p"], "Geometric p", minimum=0.0, allow_minimum=False)
            if self.params["p"] > 1.0:
                raise ValueError("Geometric p must be at most 1.")
        elif normalized_kind == "exponential":
            self._require_parameters(("mean",))
            _require_number(self.params["mean"], "exponential mean", minimum=0.0, allow_minimum=False)
        elif normalized_kind == "uniform":
            self._require_parameters(("low", "high"))
            if self.params["low"] >= self.params["high"]:
                raise ValueError("uniform low must be less than high.")
        elif normalized_kind == "triangular":
            self._require_parameters(("low", "mode", "high"))
            low_value = self.params["low"]
            mode_value = self.params["mode"]
            high_value = self.params["high"]
            if not low_value < high_value or not low_value <= mode_value <= high_value:
                raise ValueError("triangular parameters must satisfy low <= mode <= high and low < high.")
        elif normalized_kind == "normal":
            self._require_parameters(("mean", "sd"))
            _require_number(
                self.params["sd"],
                "normal sd",
                minimum=0.0,
                allow_minimum=False,
            )

            # An optional lower bound defines a properly truncated normal model.
            if "min" in self.params:
                _require_number(self.params["min"], "normal min")

    def _require_parameters(self, required_names: tuple[str, ...]) -> None:
        """Report missing parameters before a simulation attempts to sample them."""
        missing_names = [name for name in required_names if name not in self.params]
        if missing_names:
            raise ValueError(
                f"{self.kind} distribution is missing parameters: {', '.join(missing_names)}."
            )


@dataclass
class HospitalConfig:
    """Fictional hospital identity, location, service capability, and capacity."""

    hospital_id: str
    name: str
    location_id: str
    x: float
    y: float
    supported_services: tuple[str, ...]
    triage_staff: int
    doctors: int
    treatment_spaces: int
    # Projected pre-treatment capacity cap (Fix 05/05A/05B): maximum number
    # of patients committed to this hospital from allocation until treatment
    # admission -- in transit, in either physical waiting queue, or receiving
    # triage service -- each counted exactly once via an identity-aware
    # reservation released at treatment start. None means unlimited; 0 means
    # no patient can be allocated. The historical field name ``max_waiting``
    # is retained for backward compatibility even though the enforced
    # projected population is broader than physical queue waiting alone.
    max_waiting: int | None = None

    def __post_init__(self) -> None:
        # Hospital identity fields are used as keys and labels across the simulation.
        _require_text(self.hospital_id, "hospital_id")
        _require_text(self.name, "hospital name")
        _require_text(self.location_id, "hospital location_id")

        # Cartesian coordinates may be negative but must be finite.
        _require_number(self.x, "hospital x coordinate")
        _require_number(self.y, "hospital y coordinate")

        # A hospital must support at least one known service category.
        if not isinstance(self.supported_services, (tuple, list)) or not self.supported_services:
            raise ValueError("supported_services must contain at least one service.")
        for service_name in self.supported_services:
            if service_name not in SERVICES:
                raise ValueError(f"Unsupported hospital service {service_name!r}.")
        if len(set(self.supported_services)) != len(self.supported_services):
            raise ValueError("supported_services cannot contain duplicates.")

        # Each active service resource needs a positive whole-number capacity.
        _require_integer(self.triage_staff, "triage_staff", minimum=1)
        _require_integer(self.doctors, "doctors", minimum=1)
        _require_integer(self.treatment_spaces, "treatment_spaces", minimum=1)

        # A zero limit is allowed and means no patient can be allocated (projected cap 0).
        if self.max_waiting is not None:
            _require_integer(self.max_waiting, "max_waiting", minimum=0)


@dataclass
class AmbulanceConfig:
    """One ambulance and the fictional hospital where it is based."""

    ambulance_id: str
    base_hospital_id: str
    x: float
    y: float

    def __post_init__(self) -> None:
        # Both identifiers are needed to connect the ambulance to the hospital network.
        _require_text(self.ambulance_id, "ambulance_id")
        _require_text(self.base_hospital_id, "base_hospital_id")

        # Ambulance coordinates must be finite values on the synthetic map.
        _require_number(self.x, "ambulance x coordinate")
        _require_number(self.y, "ambulance y coordinate")


@dataclass
class InventoryItemConfig:
    """Synthetic supply item and its periodic-review replenishment parameters."""

    item_id: str
    name: str
    starting_on_hand: int
    target_level: int  # M: desired inventory position after review.
    review_period: float  # N: minutes between inventory reviews.
    lead_time: float  # Minutes between placing and receiving an order.
    # Units consumed when treatment starts, indexed by required service.
    consumption_by_service: dict[str, int]

    def __post_init__(self) -> None:
        # Item identity is used to keep each supply category separate at each hospital.
        _require_text(self.item_id, "inventory item_id")
        _require_text(self.name, "inventory item name")

        # Inventory quantities are whole numbers and cannot be negative.
        _require_integer(self.starting_on_hand, "starting_on_hand")
        _require_integer(self.target_level, "target_level")

        # Reviews must recur after a positive interval; deliveries may have zero lead time.
        _require_number(self.review_period, "review_period", minimum=0.0, allow_minimum=False)
        _require_number(self.lead_time, "lead_time", minimum=0.0)

        # Only supported services may define consumption amounts.
        if not isinstance(self.consumption_by_service, dict):
            raise ValueError("consumption_by_service must be a dictionary.")
        for service_name, quantity in self.consumption_by_service.items():
            if service_name not in SERVICES:
                raise ValueError(f"Unsupported inventory service {service_name!r}.")
            _require_integer(quantity, f"consumption_by_service[{service_name!r}]")


@dataclass
class SimulationConfig:
    """Complete configuration for one synthetic NAJDA simulation run."""

    seed: int = 42
    horizon_minutes: float = 120.0
    allocation_strategy: str = "nearest_eligible"
    patient_count: int = 36
    ambulance_speed_km_per_min: float = 0.7  # 42 km/h on the fictional kilometre grid.
    pickup_minutes: float = 2.0
    incident_id: str = "INC-SYN-001"
    incident_name: str = "Synthetic riverside incident"
    incident_x: float = 5.0
    incident_y: float = 5.0
    incident_report_time: float = 0.0
    # A finite calling population is released gradually after the incident report.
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
        # Validate the run-level settings before any SimPy objects are created.
        _require_integer(self.seed, "seed")
        _require_integer(self.patient_count, "patient_count", minimum=1)
        _require_number(self.horizon_minutes, "horizon_minutes", minimum=0.0, allow_minimum=False)
        _require_number(
            self.ambulance_speed_km_per_min,
            "ambulance_speed_km_per_min",
            minimum=0.0,
            allow_minimum=False,
        )
        _require_number(self.pickup_minutes, "pickup_minutes", minimum=0.0)
        _require_number(self.incident_report_time, "incident_report_time", minimum=0.0)
        _require_number(self.incident_x, "incident_x")
        _require_number(self.incident_y, "incident_y")
        _require_text(self.incident_id, "incident_id")
        _require_text(self.incident_name, "incident_name")

        # Allocation strategy must be one of the implemented interchangeable policies.
        if self.allocation_strategy not in STRATEGIES:
            raise ValueError(
                f"Unknown allocation strategy {self.allocation_strategy!r}. "
                f"Choose one of {STRATEGIES}."
            )

        # Distribution specs validate their own parameters when they are constructed.
        for field_name in ("arrival_distribution", "triage_time", "treatment_time", "travel_noise"):
            if not isinstance(getattr(self, field_name), DistributionSpec):
                raise ValueError(f"{field_name} must be a DistributionSpec.")

        # Patient attributes use probability maps containing only supported categories.
        _validate_probability_map(self.priority_pmf, PRIORITIES, "priority_pmf")
        _validate_probability_map(self.service_pmf, SERVICES, "service_pmf")

        # A usable simulation needs hospitals and ambulances, not just parameter values.
        if not isinstance(self.hospitals, (tuple, list)) or not self.hospitals:
            raise ValueError("hospitals must contain at least one HospitalConfig.")
        if not isinstance(self.ambulances, (tuple, list)) or not self.ambulances:
            raise ValueError("ambulances must contain at least one AmbulanceConfig.")

        # Confirm every network entry has the expected configuration type.
        if not all(isinstance(hospital, HospitalConfig) for hospital in self.hospitals):
            raise ValueError("Every hospitals entry must be a HospitalConfig.")
        if not all(isinstance(ambulance, AmbulanceConfig) for ambulance in self.ambulances):
            raise ValueError("Every ambulances entry must be an AmbulanceConfig.")
        if not all(isinstance(item, InventoryItemConfig) for item in self.inventory_items):
            raise ValueError("Every inventory_items entry must be an InventoryItemConfig.")

        # IDs must be unique because dictionaries use them as keys in the simulation engine.
        hospital_ids = [hospital.hospital_id for hospital in self.hospitals]
        ambulance_ids = [ambulance.ambulance_id for ambulance in self.ambulances]
        inventory_item_ids = [item.item_id for item in self.inventory_items]
        if len(hospital_ids) != len(set(hospital_ids)):
            raise ValueError("hospital_id values must be unique.")
        if len(ambulance_ids) != len(set(ambulance_ids)):
            raise ValueError("ambulance_id values must be unique.")
        if len(inventory_item_ids) != len(set(inventory_item_ids)):
            raise ValueError("inventory item_id values must be unique.")

        # Every ambulance must return to a hospital that exists in this network.
        known_hospital_ids = set(hospital_ids)
        for ambulance in self.ambulances:
            if ambulance.base_hospital_id not in known_hospital_ids:
                raise ValueError(
                    f"Ambulance {ambulance.ambulance_id!r} references unknown base hospital "
                    f"{ambulance.base_hospital_id!r}."
                )


def default_hospitals() -> tuple[HospitalConfig, ...]:
    """Create three fictional hospitals on the synthetic kilometre grid."""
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
    """Create generic supply categories with synthetic stock assumptions."""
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


def default_ambulances(
    hospitals: tuple[HospitalConfig, ...],
    fleet_size: int = 6,
) -> tuple[AmbulanceConfig, ...]:
    """Distribute a configurable fleet across the supplied hospital bases."""
    # Validate the fleet size before using it in a range or modulo operation.
    _require_integer(fleet_size, "fleet_size", minimum=1)

    # An empty hospital collection would make the round-robin assignment impossible.
    if not hospitals:
        raise ValueError("At least one hospital is required to create ambulances.")

    ambulance_configs = []
    for ambulance_index in range(fleet_size):
        # Rotate through hospitals so the fleet is distributed across the network.
        base_hospital = hospitals[ambulance_index % len(hospitals)]
        ambulance_number = ambulance_index + 1

        ambulance_configs.append(
            AmbulanceConfig(
                ambulance_id=f"AMB-{ambulance_number:02d}",
                base_hospital_id=base_hospital.hospital_id,
                x=base_hospital.x,
                y=base_hospital.y,
            )
        )

    return tuple(ambulance_configs)


def default_config(
    seed: int = 42,
    patient_count: int = 36,
    fleet_size: int = 6,
    horizon_minutes: float = 120.0,
    allocation_strategy: str = "nearest_eligible",
) -> SimulationConfig:
    """Build the standard fictional hospital network and one simulation setup."""
    # Create the hospital list first so ambulances can reference valid hospital IDs.
    hospital_configs = default_hospitals()

    # Use the same validated defaults for every standard simulation run.
    return SimulationConfig(
        seed=seed,
        patient_count=patient_count,
        horizon_minutes=horizon_minutes,
        allocation_strategy=allocation_strategy,
        hospitals=hospital_configs,
        ambulances=default_ambulances(hospital_configs, fleet_size),
        inventory_items=default_inventory_items(),
    )
