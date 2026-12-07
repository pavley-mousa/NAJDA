"""
Command-line entry point for one NAJDA replication.

Usage:
    python main.py
    python main.py --seed 1 --patients 40 --strategy least_loaded
"""

from __future__ import annotations

import argparse
import json

from config import STRATEGIES, default_config
from metrics import run_kpis
from simulation import run_simulation


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="NAJDA multi-hospital emergency simulation")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--patients", type=int, default=36)
    parser.add_argument("--ambulances", type=int, default=6)
    parser.add_argument("--horizon", type=float, default=120.0)
    parser.add_argument("--strategy", choices=STRATEGIES, default="nearest_eligible")
    parser.add_argument("--json", action="store_true", help="print KPIs as JSON")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = default_config(
        seed=args.seed,
        patient_count=args.patients,
        fleet_size=args.ambulances,
        horizon_minutes=args.horizon,
        allocation_strategy=args.strategy,
    )
    result = run_simulation(config)
    kpis = run_kpis(result)
    if args.json:
        print(json.dumps(kpis, indent=2, default=str))
        return
    print("NAJDA simulation complete (synthetic academic model)")
    print(f"  strategy           : {result.strategy}")
    print(f"  seed               : {result.seed}")
    print(f"  patients generated : {kpis['generated']}")
    print(f"  completed          : {kpis['completed']}")
    print(f"  unallocated        : {kpis['unallocated']}")
    print(f"  still in system    : {kpis['still_in_system']}")
    print(f"  mean response time : {kpis['mean_response_time']:.2f} min")
    print(f"  mean system time   : {kpis['mean_system_time']:.2f} min")
    print(f"  stockout units     : {kpis['total_stockout_units']}")


if __name__ == "__main__":
    main()
