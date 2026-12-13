"""Task 10 / Fix 03 tests: run_replications must preserve the complete
base configuration (only the seed changes per replication)."""

import copy

from config import (
    AmbulanceConfig,
    DistributionSpec,
    HospitalConfig,
    InventoryItemConfig,
    default_config,
)
from experiments import run_replications
from metrics import run_kpis


def _custom_base():
    config = default_config(
        seed=42, patient_count=4, fleet_size=1, horizon_minutes=30.0,
        allocation_strategy="least_loaded",
    )
    config.ambulance_speed_km_per_min = 2.5
    config.pickup_minutes = 3.5
    config.incident_id = "INC-X"
    config.incident_name = "Custom incident"
    config.incident_x = 6.0
    config.incident_y = 1.0
    config.incident_report_time = 1.0
    config.arrival_distribution = DistributionSpec("deterministic", {"value": 7.0})
    config.priority_pmf = {"critical": 0.0, "high": 0.0, "normal": 1.0}
    config.service_pmf = {"trauma": 0.0, "general": 1.0, "burns": 0.0, "pediatric": 0.0}
    config.triage_time = DistributionSpec("deterministic", {"value": 2.0})
    config.treatment_time = DistributionSpec("deterministic", {"value": 3.0})
    config.travel_noise = DistributionSpec("deterministic", {"value": 1.2})
    config.hospitals = (
        HospitalConfig(
            hospital_id="HX", name="Custom Hospital", location_id="LOC-X",
            x=3.5, y=-2.0, supported_services=("general",),
            triage_staff=1, doctors=1, treatment_spaces=2, max_waiting=3,
        ),
    )
    config.ambulances = (AmbulanceConfig("AMB-X", "HX", 3.5, -2.0),)
    config.inventory_items = (
        InventoryItemConfig(
            item_id="SUP-X", name="Custom supply", starting_on_hand=7,
            target_level=9, review_period=3.0, lead_time=2.0,
            consumption_by_service={"general": 2},
        ),
    )
    return config


def _assert_custom_preserved(cfg, expected_seed):
    assert cfg.seed == expected_seed
    # Experiment settings
    assert cfg.patient_count == 4
    assert cfg.horizon_minutes == 30.0
    assert cfg.allocation_strategy == "least_loaded"
    # Movement / incident settings
    assert cfg.ambulance_speed_km_per_min == 2.5
    assert cfg.pickup_minutes == 3.5
    assert cfg.incident_id == "INC-X"
    assert cfg.incident_name == "Custom incident"
    assert (cfg.incident_x, cfg.incident_y, cfg.incident_report_time) == (6.0, 1.0, 1.0)
    # Distributions / PMFs
    assert cfg.arrival_distribution == DistributionSpec("deterministic", {"value": 7.0})
    assert cfg.triage_time == DistributionSpec("deterministic", {"value": 2.0})
    assert cfg.treatment_time == DistributionSpec("deterministic", {"value": 3.0})
    assert cfg.travel_noise == DistributionSpec("deterministic", {"value": 1.2})
    assert cfg.priority_pmf == {"critical": 0.0, "high": 0.0, "normal": 1.0}
    assert cfg.service_pmf == {"trauma": 0.0, "general": 1.0, "burns": 0.0, "pediatric": 0.0}
    # Hospitals (full dataclass equality)
    assert cfg.hospitals == _custom_base().hospitals
    # Ambulances (full dataclass equality)
    assert cfg.ambulances == _custom_base().ambulances
    # Inventory (full dataclass equality incl. consumption dict)
    assert cfg.inventory_items == _custom_base().inventory_items


def test_replications_preserve_complete_custom_configuration():
    results = run_replications(_custom_base(), replications=3)

    assert len(results) == 3
    for i, result in enumerate(results):
        _assert_custom_preserved(result.config, expected_seed=42 + i)
        assert len(result.patients) == 4
        assert result.config.hospitals[0].hospital_id == "HX"


def test_replication_seeds_deterministic_and_reproducible():
    base = _custom_base()
    first = run_replications(base, replications=3)
    second = run_replications(base, replications=3)

    assert [r.config.seed for r in first] == [42, 43, 44]
    assert [r.config.seed for r in second] == [42, 43, 44]
    assert [run_kpis(r) for r in first] == [run_kpis(r) for r in second]


def test_base_configuration_unchanged_after_replications():
    base = _custom_base()
    snapshot = copy.deepcopy(base)

    run_replications(base, replications=2)

    assert base == snapshot
    assert base.seed == 42


def test_replication_configurations_are_mutation_isolated():
    base = _custom_base()
    results = run_replications(base, replications=2)

    # Mutate replication 0's nested configuration aggressively.
    results[0].config.hospitals[0].doctors = 99
    results[0].config.inventory_items[0].consumption_by_service["general"] = 99
    results[0].config.priority_pmf["normal"] = 0.123
    results[0].config.arrival_distribution.params["value"] = 999.0

    # Base and the other replication keep the custom values.
    assert base.hospitals[0].doctors == 1
    assert base.inventory_items[0].consumption_by_service["general"] == 2
    assert results[1].config.hospitals[0].doctors == 1
    assert results[1].config.inventory_items[0].consumption_by_service["general"] == 2
    assert results[1].config.arrival_distribution.params["value"] == 7.0
    assert results[0].config.hospitals[0] is not results[1].config.hospitals[0]
    assert results[0].config.hospitals[0] is not base.hospitals[0]


def test_default_configuration_still_works():
    base = default_config(
        seed=7, patient_count=3, fleet_size=2, horizon_minutes=50.0
    )
    results = run_replications(base, replications=2)

    assert [r.config.seed for r in results] == [7, 8]
    expected = default_config(
        seed=7, patient_count=3, fleet_size=2, horizon_minutes=50.0
    )
    for result in results:
        cfg = result.config
        assert cfg.hospitals == expected.hospitals
        assert cfg.ambulances == expected.ambulances
        assert cfg.inventory_items == expected.inventory_items
        assert cfg.arrival_distribution == expected.arrival_distribution
        assert cfg.priority_pmf == expected.priority_pmf
        assert cfg.horizon_minutes == 50.0
        assert len(result.patients) == 3
