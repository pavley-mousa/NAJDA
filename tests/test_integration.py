from config import default_config
from experiments import compare_strategies, mmc_verification
from metrics import run_kpis
from random_generator import RandomStreams
from simulation import run_simulation


def test_end_to_end_simulation_runs():
    cfg = default_config(seed=5, patient_count=18, fleet_size=5, horizon_minutes=120)
    result = run_simulation(cfg)
    kpis = run_kpis(result)
    assert kpis["generated"] == 18
    assert kpis["completed"] + kpis["unallocated"] + kpis["still_in_system"] == 18
    assert result.hospital_stats["H1"]["name"].startswith("Nile")
    assert len(result.ambulance_stats) == 5
    assert any(e.kind == "dispatch" for e in result.event_log)


def test_full_run_reproducible():
    cfg_a = default_config(seed=11, patient_count=12, fleet_size=4)
    cfg_b = default_config(seed=11, patient_count=12, fleet_size=4)
    a = run_kpis(run_simulation(cfg_a))
    b = run_kpis(run_simulation(cfg_b))
    assert a["completed"] == b["completed"]
    assert a["mean_response_time"] == b["mean_response_time"]


def test_unallocated_when_service_unsupported():
    cfg = default_config(seed=3, patient_count=8, fleet_size=4)
    # Force every patient to need a service nobody offers.
    cfg.service_pmf = {"trauma": 0.0, "general": 0.0, "burns": 0.0, "pediatric": 1.0}
    cfg.hospitals = tuple(
        type(h)(
            **{
                **h.__dict__,
                "supported_services": ("trauma", "general", "burns"),
            }
        )
        for h in cfg.hospitals
    )
    result = run_simulation(cfg)
    kpis = run_kpis(result)
    assert kpis["unallocated"] == 8
    assert kpis["completed"] == 0


def test_mmc_utilisation_near_theory():
    check = mmc_verification(lam=3.0, mu=5.0, c=1, horizon=400.0, seed=2)
    assert check["rho_abs_error"] < 0.12


def test_strategy_comparison_returns_three_rows():
    table = compare_strategies(patient_count=10, fleet_size=4, horizon=80, replications=2, seed=4)
    assert [row.strategy for row in table] == [
        "nearest_eligible",
        "least_loaded",
        "nearest_capable",
    ]
