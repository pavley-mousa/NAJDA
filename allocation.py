"""
Hospital allocation strategies.

What: choose a destination hospital for a picked-up patient.
Why: the study question compares policies under the same synthetic inputs.
Course: Chapter 1 (decision rules) and Chapter 7 (scenario comparison).

Eligibility (common to all strategies, Task 08.4a; projected Fix 05):
    capable  = hospital supports the patient's required_service
    eligible = capable and projected_waiting_count < max_waiting (unless limit is None),
               where projected_waiting_count is the projected pre-treatment
               population cap: physical waiting (triage + treatment queues,
               in-service excluded -- the separate ``waiting_count`` used by
               current_load) plus reservations for allocated patients not
               yet physically waiting, each patient counted exactly once
               from allocation until treatment admission. ``max_waiting``
               is retained for compatibility though broader than physical
               waiting alone; it is not M/M/c/K total system capacity.
    A hospital whose doctors/spaces are all occupied may still be eligible
    for queue-accepting strategies while waiting capacity remains.

Strategies:
    nearest_eligible  — shortest travel time among eligible hospitals
    least_loaded      — smallest current_load among eligible hospitals
    nearest_capable   — nearest eligible hospital with BOTH a free doctor and
                        a free treatment space right now (immediate pair)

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


def projected_waiting_count(hospital) -> int:
    """Physical waiting plus allocated-but-not-yet-arrived reservations.

    Reservations make concurrent allocations respect ``max_waiting`` as a
    projected waiting-population cap: a reservation is held from allocation
    until treatment admission (covering transit, triage queue/service, and
    treatment queue), and the reserved count excludes reservations whose
    patient is already represented in a physical queue (Fix 05B), so each
    patient contributes exactly one projected slot at every stage.
    ``current_load`` keeps using the physical ``waiting_count`` only.
    """
    reserved = getattr(hospital, "reserved_waiting_count", None)
    reserved_count = reserved() if callable(reserved) else 0
    return waiting_count(hospital) + reserved_count


def is_over_waiting_limit(hospital) -> bool:
    limit = hospital.config.max_waiting
    if limit is None:
        return False
    return projected_waiting_count(hospital) >= limit


def has_treatment_capacity(hospital) -> bool:
    """True only when a doctor AND a treatment space are both currently free.

    This is nearest_capable's strategy-specific immediate-pair preference,
    not a common eligibility requirement: a free space alone (no doctor) or
    a free doctor alone (no space) is not sufficient here.
    """
    return (
        hospital.busy_doctors() < hospital.config.doctors
        and hospital.occupied_treatment_spaces() < hospital.config.treatment_spaces
    )


def current_load(hospital) -> float:
    """Bottleneck resource pressure (Candidate A, docs/SYSTEM_MODEL.md §12).

    Each component is occupied capacity plus waiting demand for one resource,
    normalized by that resource's own capacity; the load is their maximum.
    ``busy_doctors()`` and ``occupied_treatment_spaces()`` are used
    independently (they are equal in valid production snapshots after
    Task 08.2a, but are distinct resources). This is a snapshot pressure
    measure, not measured utilization, and is not clamped: it may exceed 1
    when queued demand pushes a component above capacity.
    """
    triage_pressure = (
        hospital.busy_triage() + hospital.triage_queue_length()
    ) / hospital.config.triage_staff
    doctor_pressure = (
        hospital.busy_doctors() + hospital.treatment_queue_length()
    ) / hospital.config.doctors
    space_pressure = (
        hospital.occupied_treatment_spaces() + hospital.treatment_queue_length()
    ) / hospital.config.treatment_spaces
    return max(triage_pressure, doctor_pressure, space_pressure)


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
        # Same common eligibility filter first; the free doctor+space pair is
        # an additional strategy-specific preference, never a substitute for
        # the waiting-limit check.
        candidates = [
            h
            for h in eligible_hospitals(hospitals, patient.required_service)
            if has_treatment_capacity(h)
        ]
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
