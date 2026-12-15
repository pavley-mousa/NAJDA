"""Request schemas for the NAJDA Simulation API.

Every field mirrors a real ``SimulationConfig`` field (see config.py).
All fields are optional: omitted fields keep the engine's actual default
from ``default_config()``. Unknown fields are rejected (HTTP 422) and
numeric bounds that the engine itself enforces are mirrored here so
requests fail at the API boundary instead of mid-simulation.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DistributionSpecRequest(_Strict):
    """Mirror of DistributionSpec (kind + numeric params)."""

    kind: str = Field(description="Distribution kind supported by the engine sampler.")
    params: dict[str, float] = Field(default_factory=dict)


class HospitalRequest(_Strict):
    hospital_id: str
    name: str
    location_id: str
    x: float
    y: float
    supported_services: list[str]
    triage_staff: int
    doctors: int
    treatment_spaces: int
    max_waiting: int | None = None


class AmbulanceRequest(_Strict):
    ambulance_id: str
    base_hospital_id: str
    x: float
    y: float


class InventoryItemRequest(_Strict):
    item_id: str
    name: str
    starting_on_hand: int
    target_level: int
    review_period: float
    lead_time: float
    consumption_by_service: dict[str, int]


class SimulationConfigRequest(_Strict):
    """Optional overrides applied onto the engine default configuration."""

    seed: int | None = None
    horizon_minutes: float | None = Field(default=None, gt=0)
    allocation_strategy: str | None = None
    patient_count: int | None = Field(default=None, ge=1)
    ambulance_speed_km_per_min: float | None = Field(default=None, gt=0)
    pickup_minutes: float | None = Field(default=None, ge=0)
    incident_id: str | None = None
    incident_name: str | None = None
    incident_x: float | None = None
    incident_y: float | None = None
    incident_report_time: float | None = Field(default=None, ge=0)
    arrival_distribution: DistributionSpecRequest | None = None
    priority_pmf: dict[str, float] | None = None
    service_pmf: dict[str, float] | None = None
    triage_time: DistributionSpecRequest | None = None
    treatment_time: DistributionSpecRequest | None = None
    travel_noise: DistributionSpecRequest | None = None
    hospitals: list[HospitalRequest] | None = None
    ambulances: list[AmbulanceRequest] | None = None
    inventory_items: list[InventoryItemRequest] | None = None


class LiveStartRequest(_Strict):
    """Start a paced live run of the existing engine.

    ``speed`` is simulated minutes per real second (1× = 1). It changes
    only wall-clock pacing, never engine calculations or event order.
    """

    config: SimulationConfigRequest = Field(default_factory=SimulationConfigRequest)
    speed: float = Field(default=1.0, gt=0)


class LiveSpeedRequest(_Strict):
    speed: float = Field(gt=0)


class ReplicationsRequest(_Strict):
    config: SimulationConfigRequest = Field(default_factory=SimulationConfigRequest)
    replications: int = Field(default=8, gt=0, le=100)


class CompareRequest(_Strict):
    config: SimulationConfigRequest = Field(default_factory=SimulationConfigRequest)
    replications: int = Field(default=6, gt=0, le=100)
    strategies: list[str] | None = Field(
        default=None,
        description="Optional subset of supported allocation strategies (engine STRATEGIES).",
    )
