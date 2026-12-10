"""Tests for NAJDA configuration validation and default setup."""

import pytest

from config import (
    AmbulanceConfig,
    DistributionSpec,
    HospitalConfig,
    InventoryItemConfig,
    SimulationConfig,
    default_ambulances,
    default_config,
    default_hospitals,
)


def valid_hospital(**overrides):
    """Return a valid hospital configuration with selected test overrides."""
    values = {
        "hospital_id": "H1",
        "name": "Test Hospital",
        "location_id": "LOC-1",
        "x": 0.0,
        "y": 0.0,
        "supported_services": ("trauma", "general"),
        "triage_staff": 1,
        "doctors": 1,
        "treatment_spaces": 1,
    }
    values.update(overrides)
    return HospitalConfig(**values)


def valid_ambulance(**overrides):
    """Return a valid ambulance configuration with selected test overrides."""
    values = {
        "ambulance_id": "AMB-01",
        "base_hospital_id": "H1",
        "x": 0.0,
        "y": 0.0,
    }
    values.update(overrides)
    return AmbulanceConfig(**values)


def valid_inventory_item(**overrides):
    """Return a valid inventory item configuration with selected overrides."""
    values = {
        "item_id": "SUP-1",
        "name": "Test supply",
        "starting_on_hand": 5,
        "target_level": 10,
        "review_period": 5.0,
        "lead_time": 2.0,
        "consumption_by_service": {"trauma": 1},
    }
    values.update(overrides)
    return InventoryItemConfig(**values)


def valid_simulation_config(**overrides):
    """Build a complete valid network and override run-level settings."""
    hospital_configs = (valid_hospital(),)
    values = {
        "hospitals": hospital_configs,
        "ambulances": (valid_ambulance(),),
        "inventory_items": (valid_inventory_item(),),
    }
    values.update(overrides)
    return SimulationConfig(**values)


def test_default_config_contains_valid_network():
    config = default_config()

    assert len(config.hospitals) == 3
    assert len(config.ambulances) == 6
    assert len(config.inventory_items) == 2


@pytest.mark.parametrize("invalid_seed", [-1, 1.5, True])
def test_invalid_seed_rejected(invalid_seed):
    with pytest.raises(ValueError, match="seed"):
        valid_simulation_config(seed=invalid_seed)


@pytest.mark.parametrize("invalid_patient_count", [0, -1, 2.5, True])
def test_invalid_patient_count_rejected(invalid_patient_count):
    with pytest.raises(ValueError, match="patient_count"):
        valid_simulation_config(patient_count=invalid_patient_count)


@pytest.mark.parametrize("invalid_horizon", [0, -1.0, float("nan"), float("inf")])
def test_invalid_horizon_rejected(invalid_horizon):
    with pytest.raises(ValueError, match="horizon_minutes"):
        valid_simulation_config(horizon_minutes=invalid_horizon)


def test_invalid_allocation_strategy_rejected():
    with pytest.raises(ValueError, match="Unknown allocation strategy"):
        valid_simulation_config(allocation_strategy="fastest_hospital")


def test_probability_map_must_sum_to_one():
    with pytest.raises(ValueError, match="sum to 1.0"):
        valid_simulation_config(priority_pmf={"critical": 0.2, "normal": 0.2})


def test_probability_map_rejects_unknown_category():
    with pytest.raises(ValueError, match="Unsupported priority_pmf label"):
        valid_simulation_config(priority_pmf={"urgent": 1.0})


@pytest.mark.parametrize(
    "distribution",
    [
        {"kind": "unknown", "params": {}},
        {"kind": "exponential", "params": {"mean": 0}},
        {"kind": "uniform", "params": {"low": 5, "high": 1}},
        {"kind": "uniform", "params": {"low": 2, "high": 2}},
        {"kind": "normal", "params": {"mean": 0, "sd": 0}},
        {"kind": "triangular", "params": {"low": 1, "mode": 5, "high": 4}},
        {"kind": "normal", "params": {"mean": 0, "sd": -1}},
        {"kind": "exponential", "params": {}},
    ],
)
def test_invalid_distribution_rejected(distribution):
    with pytest.raises(ValueError):
        DistributionSpec(**distribution)


def test_hospital_rejects_unknown_service():
    with pytest.raises(ValueError, match="Unsupported hospital service"):
        valid_hospital(supported_services=("surgery",))


def test_hospital_rejects_zero_resource_capacity():
    with pytest.raises(ValueError, match="doctors"):
        valid_hospital(doctors=0)


def test_hospital_rejects_duplicate_service():
    with pytest.raises(ValueError, match="duplicates"):
        valid_hospital(supported_services=("trauma", "trauma"))


def test_ambulance_requires_known_base_hospital():
    with pytest.raises(ValueError, match="unknown base hospital"):
        valid_simulation_config(ambulances=(valid_ambulance(base_hospital_id="H-UNKNOWN"),))


def test_duplicate_hospital_ids_rejected():
    duplicate_hospital = valid_hospital(hospital_id="H1")
    with pytest.raises(ValueError, match="hospital_id values must be unique"):
        valid_simulation_config(hospitals=(valid_hospital(), duplicate_hospital))


def test_inventory_rejects_negative_stock():
    with pytest.raises(ValueError, match="starting_on_hand"):
        valid_inventory_item(starting_on_hand=-1)


def test_inventory_rejects_unknown_consumption_service():
    with pytest.raises(ValueError, match="Unsupported inventory service"):
        valid_inventory_item(consumption_by_service={"surgery": 2})


def test_inventory_rejects_zero_review_period():
    with pytest.raises(ValueError, match="review_period"):
        valid_inventory_item(review_period=0)


def test_default_ambulances_reject_empty_hospital_list():
    with pytest.raises(ValueError, match="At least one hospital"):
        default_ambulances((), fleet_size=3)


def test_default_ambulances_are_distributed_across_hospitals():
    hospitals = default_hospitals()
    ambulances = default_ambulances(hospitals, fleet_size=4)

    assert [ambulance.base_hospital_id for ambulance in ambulances] == ["H1", "H2", "H3", "H1"]
