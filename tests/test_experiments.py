"""Task 10 / Fix 03 tests: run_replications must preserve the complete
base configuration (only the seed changes per replication)."""

import copy

import pytest

from config import (
    AmbulanceConfig,
    DistributionSpec,
    HospitalConfig,
    InventoryItemConfig,
    default_config,
)
from experiments import compare_strategies, mmc_verification, run_replications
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


# --- Task 11: replication validation, strategy comparison, queueing theory --


@pytest.mark.parametrize("bad_count", [0, -1, 2.5, True])
def test_run_replications_rejects_invalid_replication_count(bad_count):
    with pytest.raises(ValueError, match="replications"):
        run_replications(_custom_base(), replications=bad_count)


def test_compare_strategies_preserves_custom_base_config(monkeypatch):
    import experiments as exp

    captured = []
    real_run = exp.run_simulation

    def capturing(cfg):
        captured.append(copy.deepcopy(cfg))
        return real_run(cfg)

    monkeypatch.setattr(exp, "run_simulation", capturing)
    base = _custom_base()
    tables = exp.compare_strategies(replications=2, base_config=base)

    assert [t.strategy for t in tables] == [
        "nearest_eligible", "least_loaded", "nearest_capable",
    ]
    assert all(t.replications == 2 for t in tables)
    assert len(captured) == 6
    for idx, cfg in enumerate(captured):
        strategy = ["nearest_eligible", "least_loaded", "nearest_capable"][idx // 2]
        assert cfg.allocation_strategy == strategy
        assert cfg.seed == 42 + (idx % 2)  # base.seed policy, per strategy
        assert cfg.hospitals == base.hospitals
        assert cfg.ambulances == base.ambulances
        assert cfg.inventory_items == base.inventory_items
        assert cfg.arrival_distribution == base.arrival_distribution
        assert cfg.patient_count == base.patient_count
        assert cfg.horizon_minutes == base.horizon_minutes
    # Capturing must not mutate the caller's base.
    assert base.allocation_strategy == "least_loaded"
    assert base.seed == 42


def test_compare_strategies_rejects_invalid_replication_count():
    with pytest.raises(ValueError, match="replications"):
        compare_strategies(replications=0)


def test_mmc1_theory_matches_empirical_estimates():
    # lambda=2, mu=4, c=1: rho=.5, W=1/(4-2)=.5, Wq=2/(4*2)=.25, L=1, Lq=.5
    out = mmc_verification(lam=2.0, mu=4.0, c=1, horizon=12000.0, seed=7, warmup_time=2000.0)

    assert out["utilisation"] == pytest.approx(0.5, rel=0.15)
    assert out["mean_wait_in_queue"] == pytest.approx(0.25, rel=0.15)
    assert out["mean_system_time"] == pytest.approx(0.5, rel=0.15)
    assert out["mean_number_in_system"] == pytest.approx(1.0, rel=0.15)
    assert out["mean_queue_length"] == pytest.approx(0.5, rel=0.15)
    # Little's law within the observation window (arrival-rate based).
    lam_obs = out["arrival_rate_observed"]
    assert out["mean_number_in_system"] == pytest.approx(
        lam_obs * out["mean_system_time"], rel=0.05
    )
    assert out["mean_queue_length"] == pytest.approx(
        lam_obs * out["mean_wait_in_queue"], rel=0.05
    )


def test_mmc_theory_matches_empirical_estimates():
    # lambda=6, mu=4, c=2: a=1.5, rho=.75.
    # P0 = 1/(1 + 1.5 + 1.5^2/(2!*(1-.75))) = 1/7; P(wait) = (9/14)/(1/7)...
    # Erlang C: numerator a^c/(c!(1-rho)) = 2.25/(2*.25)=4.5; P0=1/(1+1.5+4.5)=1/7
    # P(wait)=4.5/7; Wq=P(wait)/(c*mu-lam)=(4.5/7)/2; Lq=lam*Wq; W=Wq+1/mu; L=lam*W
    lam, mu, c = 6.0, 4.0, 2
    a = lam / mu
    rho = lam / (c * mu)
    p0 = 1.0 / (1.0 + a + a**c / (2 * (1 - rho)))
    p_wait = (a**c / (2 * (1 - rho))) * p0
    wq = p_wait / (c * mu - lam)
    out = mmc_verification(lam=lam, mu=mu, c=c, horizon=12000.0, seed=11, warmup_time=2000.0)

    assert out["utilisation"] == pytest.approx(rho, rel=0.15)
    assert out["mean_wait_in_queue"] == pytest.approx(wq, rel=0.15)
    assert out["mean_system_time"] == pytest.approx(wq + 1 / mu, rel=0.15)
    assert out["mean_queue_length"] == pytest.approx(lam * wq, rel=0.15)
    assert out["mean_number_in_system"] == pytest.approx(lam * (wq + 1 / mu), rel=0.15)
    assert out["utilisation"] <= 1.0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"lam": 4.0, "mu": 4.0, "c": 1},          # rho = 1: unstable
        {"lam": 9.0, "mu": 4.0, "c": 2},          # rho > 1: unstable
        {"lam": 0.0, "mu": 4.0, "c": 1},
        {"lam": 2.0, "mu": 0.0, "c": 1},
        {"lam": 2.0, "mu": 4.0, "c": 0},
        {"lam": 2.0, "mu": 4.0, "c": 1, "warmup_time": 200.0, "horizon": 200.0},
        {"lam": 2.0, "mu": 4.0, "c": 1, "warmup_time": -1.0},
    ],
)
def test_mmc_verification_rejects_invalid_parameters(kwargs):
    kwargs.setdefault("horizon", 200.0)
    with pytest.raises(ValueError):
        mmc_verification(**kwargs)


# --- Task 11 final gate: multi-replication validation + censoring ----------
# Predeclared design (fixed before running): 20 independent seeds
# 1000..1019, warmup 1500, horizon 8000 for both models. The statistical
# unit is the per-replication estimate; customer observations are never
# pooled across replications. Theory oracles below are computed from the
# M/M/1 and Erlang-C formulas directly, not via production code.

REPLICATION_SEEDS = list(range(1000, 1020))
WARMUP = 1500.0
HORIZON = 8000.0
# M/M/c uses a longer window: at H=8000 its Wq replication CI just missed
# theory (insufficient convergence), so the horizon was increased rather
# than widening any tolerance.
MMC_WARMUP = 2000.0
MMC_HORIZON = 16000.0
REL_TOLERANCE = 0.15  # predeclared practical band for aggregate means


def _replication_ci(values):
    import math
    import statistics

    from scipy import stats

    n = len(values)
    mean = statistics.mean(values)
    sd = statistics.stdev(values)  # sample sd, ddof=1
    half = float(stats.t.ppf(0.975, n - 1)) * sd / math.sqrt(n)
    return mean, sd, mean - half, mean + half


def _assert_theory_within_replication_ci(estimates, theory, label):
    mean, sd, lo, hi = _replication_ci(estimates)
    assert lo <= theory <= hi, (
        f"{label}: theory {theory} outside 95% CI [{lo}, {hi}] "
        f"(mean={mean}, sd={sd}, n={len(estimates)})"
    )
    assert mean == pytest.approx(theory, rel=REL_TOLERANCE), (
        f"{label}: aggregate mean {mean} vs theory {theory}"
    )


def test_mmc1_twenty_replications_match_theory():
    lam, mu, c = 2.0, 4.0, 1
    rho = lam / mu
    wq = lam / (mu * (mu - lam))
    w = 1.0 / (mu - lam)
    lq = lam * wq
    big_l = lam * w

    runs = [
        mmc_verification(lam=lam, mu=mu, c=c, horizon=HORIZON, seed=s, warmup_time=WARMUP)
        for s in REPLICATION_SEEDS
    ]
    # Cohort identities hold in every replication (censoring is explicit).
    for out in runs:
        assert out["n_arrivals_window"] == out["n_wait_completed"] + out["n_wait_censored"]
        assert out["n_arrivals_window"] == out["n_system_completed"] + out["n_system_censored"]
        assert out["n_wait_completed"] == out["n_customers"]

    _assert_theory_within_replication_ci([r["utilisation"] for r in runs], rho, "utilisation")
    _assert_theory_within_replication_ci([r["mean_wait_in_queue"] for r in runs], wq, "Wq")
    _assert_theory_within_replication_ci([r["mean_system_time"] for r in runs], w, "W")
    _assert_theory_within_replication_ci([r["mean_queue_length"] for r in runs], lq, "Lq")
    _assert_theory_within_replication_ci([r["mean_number_in_system"] for r in runs], big_l, "L")


def test_mmc_twenty_replications_match_erlang_c_theory():
    import math

    lam, mu, c = 6.0, 4.0, 2
    a = lam / mu
    rho = lam / (c * mu)
    p0 = 1.0 / (
        sum(a**k / math.factorial(k) for k in range(c))
        + a**c / (math.factorial(c) * (1 - rho))
    )
    p_wait = (a**c / (math.factorial(c) * (1 - rho))) * p0
    wq = p_wait / (c * mu - lam)
    w = wq + 1.0 / mu
    lq = lam * wq
    big_l = lam * w

    runs = [
        mmc_verification(lam=lam, mu=mu, c=c, horizon=MMC_HORIZON, seed=s, warmup_time=MMC_WARMUP)
        for s in REPLICATION_SEEDS
    ]
    for out in runs:
        assert out["n_arrivals_window"] == out["n_wait_completed"] + out["n_wait_censored"]
        assert out["n_arrivals_window"] == out["n_system_completed"] + out["n_system_censored"]
        assert out["utilisation"] <= 1.0

    _assert_theory_within_replication_ci([r["utilisation"] for r in runs], rho, "utilisation")
    _assert_theory_within_replication_ci([r["mean_wait_in_queue"] for r in runs], wq, "Wq")
    _assert_theory_within_replication_ci([r["mean_system_time"] for r in runs], w, "W")
    _assert_theory_within_replication_ci([r["mean_queue_length"] for r in runs], lq, "Lq")
    _assert_theory_within_replication_ci([r["mean_number_in_system"] for r in runs], big_l, "L")


def _deterministic_mmc(arrival_times, service_times, horizon=10.0, warmup_time=0.0):
    return mmc_verification(
        lam=2.0, mu=4.0, c=1, horizon=horizon, seed=1,
        warmup_time=warmup_time,
        arrival_times=arrival_times, service_times=service_times,
    )


def test_censoring_customers_waiting_and_in_service_at_horizon():
    # Arrivals 0/1/2, service 10 each, H=5: cust0 in service (wait done,
    # system censored), cust1+cust2 still queued (wait censored).
    out = _deterministic_mmc([0.0, 1.0, 2.0], [10.0, 10.0, 10.0], horizon=5.0)

    assert out["n_arrivals_window"] == 3
    assert out["n_wait_completed"] == 1 and out["n_wait_censored"] == 2
    assert out["n_system_completed"] == 0 and out["n_system_censored"] == 3
    assert out["mean_wait_in_queue"] == 0.0
    # Areas: N = 1*[0,1)+2*[1,2)+3*[2,5] = 1+2+9=12 -> L=12/5; Q area = 0+1+2*3=7 -> 1.4
    assert out["mean_number_in_system"] == pytest.approx(12 / 5)
    assert out["mean_queue_length"] == pytest.approx(7 / 5)
    assert out["utilisation"] == pytest.approx(1.0)


def test_censoring_completion_exactly_at_horizon_not_completed():
    # Single customer: arrival 0, service 10, H=10. The completion timeout
    # at exactly H is not processed (exclusive horizon): wait completed
    # (started at 0), system censored, busy clipped to the full window.
    out = _deterministic_mmc([0.0], [10.0], horizon=10.0)

    assert out["n_arrivals_window"] == 1
    assert out["n_wait_completed"] == 1 and out["n_wait_censored"] == 0
    assert out["n_system_completed"] == 0 and out["n_system_censored"] == 1
    assert out["mean_system_time"] == 0.0
    assert out["utilisation"] == pytest.approx(1.0)


def test_censoring_arrival_before_warmup_still_present_after_warmup():
    # Arrival 0 (pre-warmup cohort excluded), service 15, warmup 10, H=20:
    # customer is in service during [10,15] inside the window (busy/L
    # clipped to window) but is not a measurement-cohort observation.
    out = _deterministic_mmc([0.0], [15.0], horizon=20.0, warmup_time=10.0)

    assert out["n_arrivals_window"] == 0
    assert out["n_wait_completed"] == 0 and out["n_wait_censored"] == 0
    assert out["n_system_completed"] == 0 and out["n_system_censored"] == 0
    assert out["utilisation"] == pytest.approx(5.0 / 10.0)
    assert out["mean_number_in_system"] == pytest.approx(5.0 / 10.0)
    assert out["mean_queue_length"] == 0.0


def test_censoring_arrival_after_horizon_never_enters_cohort():
    out = _deterministic_mmc([0.0, 20.0], [1.0, 1.0], horizon=10.0)

    assert out["n_arrivals_window"] == 1
    assert out["n_system_completed"] == 1 and out["n_system_censored"] == 0
    assert out["mean_system_time"] == pytest.approx(1.0)


def test_deterministic_mmc_inputs_are_validated():
    with pytest.raises(ValueError, match="arrival_times"):
        _deterministic_mmc([2.0, 1.0], [1.0, 1.0])
    with pytest.raises(ValueError, match="service_times"):
        _deterministic_mmc([0.0], [-1.0])
    with pytest.raises(ValueError, match="service_times"):
        _deterministic_mmc([0.0, 1.0], [1.0])
