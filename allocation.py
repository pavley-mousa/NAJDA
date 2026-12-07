"""
Hospital allocation strategies.

What: choose a destination hospital for a picked-up patient.
Why: the study question compares policies under the same synthetic inputs.
Course: Chapter 1 (decision rules) and Chapter 7 (scenario comparison).

Eligibility:
    capable  = hospital supports the patient's required_service
    eligible = capable and the hospital is not over its waiting limit

Strategies:
    nearest_eligible  — shortest travel time among eligible hospitals
    least_loaded      — smallest current load among eligible hospitals
    nearest_capable   — nearest capable hospital that still has treatment capacity

If the filtered set is empty, the patient is unallocated.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AllocationDecision:
    hospital_id: str | None
    strategy: str
    reason: str
    travel_minutes: float | None = None


def is_capable(hospital, required_service: str) -> bool:
    return required_service in hospital.config.supported_services


def waiting_count(hospital) -> int:
    return hospital.triage_queue_length() + hospital.treatment_queue_length()


def is_over_waiting_limit(hospital) -> bool:
    limit = hospital.config.max_waiting
    if limit is None:
        return False
    return waiting_count(hospital) >= limit


def has_treatment_capacity(hospital) -> bool:
    """True when at least one treatment space is currently free."""
    return hospital.occupied_treatment_spaces() < hospital.config.treatment_spaces


def current_load(hospital) -> float:
    """Load in [0, inf): queues plus busy servers, scaled by configured capacity."""
    capacity = (
        hospital.config.triage_staff
        + hospital.config.doctors
        + hospital.config.treatment_spaces
    )
    busy = (
        hospital.busy_triage()
        + hospital.busy_doctors()
        + hospital.occupied_treatment_spaces()
        + waiting_count(hospital)
    )
    return busy / max(capacity, 1)


def eligible_hospitals(hospitals: dict, required_service: str) -> list:
    return [
        h
        for h in hospitals.values()
        if is_capable(h, required_service) and not is_over_waiting_limit(h)
    ]


def allocate_hospital(
    strategy: str,
    patient,
    hospitals: dict,
    travel_time_fn,
) -> AllocationDecision:
    capable = [h for h in hospitals.values() if is_capable(h, patient.required_service)]
    if strategy == "nearest_eligible":
        candidates = eligible_hospitals(hospitals, patient.required_service)
        return _nearest(strategy, candidates, travel_time_fn, empty_reason="no_eligible_hospital")
    if strategy == "least_loaded":
        candidates = eligible_hospitals(hospitals, patient.required_service)
        if not candidates:
            return AllocationDecision(None, strategy, "no_eligible_hospital")
        chosen = min(candidates, key=lambda h: (current_load(h), travel_time_fn(h)))
        return AllocationDecision(
            chosen.config.hospital_id,
            strategy,
            "least_loaded_eligible",
            travel_time_fn(chosen),
        )
    if strategy == "nearest_capable":
        candidates = [h for h in capable if has_treatment_capacity(h)]
        return _nearest(
            strategy,
            candidates,
            travel_time_fn,
            empty_reason="no_capable_hospital_with_capacity",
        )
    raise ValueError(f"Unknown strategy {strategy!r}.")


def _nearest(strategy: str, candidates: list, travel_time_fn, empty_reason: str) -> AllocationDecision:
    if not candidates:
        return AllocationDecision(None, strategy, empty_reason)
    chosen = min(candidates, key=travel_time_fn)
    return AllocationDecision(
        chosen.config.hospital_id,
        strategy,
        "nearest_among_filtered",
        travel_time_fn(chosen),
    )
