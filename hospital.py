"""
SimPy hospital: triage queue then treatment queue with limited resources.

What: PriorityResource triage staff, doctors, and treatment spaces.
Why: Chapter 3 requires a working queueing process, not only comments.
Course: Chapter 3 (priority queues, multi-server service, utilization).

Queue discipline: synthetic priority first; FIFO among equal priorities.
Triage uses SimPy's PriorityResource. Treatment admission is coordinated:
patients wait in one shared priority queue holding neither resource, and a
single coordinator process grants a doctor and a treatment space atomically
(Task 08.2a), preserving non-preemptive priority with FIFO tie-breaking.

Assumption: one triage stage and one emergency-treatment stage per hospital.
This is not a full hospital department model.
"""

from __future__ import annotations

import simpy

from config import PRIORITY_RANK, HospitalConfig, InventoryItemConfig
from inventory import HospitalInventory
from models import Patient
from probability import sample_distribution
from random_generator import RandomStreams


class SimulatedHospital:
    def __init__(
        self,
        env: simpy.Environment,
        config: HospitalConfig,
        inventory_items: tuple[InventoryItemConfig, ...],
        rng: RandomStreams,
        sim_config,
        event_log: list,
    ) -> None:
        self.env = env
        self.config = config
        self.rng = rng
        self.sim_config = sim_config
        self.event_log = event_log
        self.triage = simpy.PriorityResource(env, capacity=config.triage_staff)
        self.doctors = simpy.PriorityResource(env, capacity=config.doctors)
        self.spaces = simpy.Resource(env, capacity=config.treatment_spaces)
        # Coordinated treatment admission (Task 08.2a): one shared queue and
        # one coordinator process, the only issuer of doctor/space requests.
        # Notifications use a buffered Store so a wake-up can never be lost.
        self._treatment_admission_queue: simpy.PriorityStore = simpy.PriorityStore(env)
        self._next_treatment_sequence = 0
        self._treatment_wakeup: simpy.Store = simpy.Store(env)
        env.process(self._treatment_coordinator())
        self.inventory = HospitalInventory(env, config.hospital_id, inventory_items, event_log)
        self.completed_patients: list[Patient] = []
        self.busy_time_triage = 0.0
        self.busy_time_doctors = 0.0
        self.busy_time_spaces = 0.0
        self._last = 0.0
        self.queue_trace: list[tuple[float, int, int]] = []
        # Requests whose occupancy interval is still open (Task 08.3). Each
        # carries SimPy's usage_since grant timestamp; busy_time_* above only
        # ever accumulates *closed* intervals at actual release.
        self._active_triage_requests: set = set()
        self._active_doctor_requests: set = set()
        self._active_space_requests: set = set()

    def hospital_id(self) -> str:
        return self.config.hospital_id

    def triage_queue_length(self) -> int:
        return len(self.triage.queue)

    def treatment_queue_length(self) -> int:
        # Patients waiting in the shared treatment admission queue. They hold
        # neither a doctor nor a space while waiting.
        return len(self._treatment_admission_queue.items)

    def busy_triage(self) -> int:
        return self.triage.count

    def busy_doctors(self) -> int:
        return self.doctors.count

    def occupied_treatment_spaces(self) -> int:
        return self.spaces.count

    def _accumulate_busy(self) -> None:
        """Record a queue-trace sample at current patient-event boundaries.

        Busy time itself is NOT accumulated here. Task 08.3 accounts it per
        occupancy interval: ``busy_time_*`` grows only at actual release by
        ``now - request.usage_since`` (see ``_finish_interval``), so waiting
        or idle time before a grant can never be charged at post-grant counts
        retroactively. This method is retained for the queue trace (and for
        the horizon finalization call in simulation.py, where it is a
        harmless trace sample); ``utilization`` adds still-active intervals
        purely, without mutating any accumulator.
        """
        dt = self.env.now - self._last
        if dt > 0:
            self.queue_trace.append(
                (self.env.now, self.triage_queue_length(), self.treatment_queue_length())
            )
        self._last = self.env.now

    def _finish_interval(self, active: set, request, stored_attr: str) -> None:
        """Close one occupancy interval at release: add its exact duration
        (grant ``usage_since`` to now) to the stored busy-time accumulator."""
        active.discard(request)
        if request.usage_since is not None:
            elapsed = max(0.0, self.env.now - request.usage_since)
            setattr(self, stored_attr, getattr(self, stored_attr) + elapsed)

    def _effective_busy_time(self, stored: float, active: set, horizon: float) -> float:
        """Stored (closed) busy time plus elapsed parts of still-active
        intervals up to min(now, horizon). Pure: mutates nothing, so repeated
        reporting never double-counts."""
        end = min(self.env.now, horizon)
        return stored + sum(
            max(0.0, end - request.usage_since)
            for request in active
            if request.usage_since is not None
        )

    def utilization(self, horizon: float) -> dict[str, float]:
        denom = max(horizon, 1e-9)
        return {
            "triage": self._effective_busy_time(
                self.busy_time_triage, self._active_triage_requests, horizon
            )
            / (self.config.triage_staff * denom),
            "doctors": self._effective_busy_time(
                self.busy_time_doctors, self._active_doctor_requests, horizon
            )
            / (self.config.doctors * denom),
            "spaces": self._effective_busy_time(
                self.busy_time_spaces, self._active_space_requests, horizon
            )
            / (self.config.treatment_spaces * denom),
        }

    def _notify_treatment_coordinator(self) -> None:
        """Post a buffered wake-up token; tokens are never lost if the
        coordinator is currently busy granting admissions."""
        self._treatment_wakeup.put(1)

    def _treatment_coordinator(self):
        """Admit waiting patients only when a doctor AND a space are free.

        This process is the sole issuer of doctor/space requests. It checks
        both capacities and issues both requests in the same activation, with
        no yield in between, so a granted pair is atomic at the current
        simulation instant and a waiting patient holds neither resource. If
        a request is unexpectedly not granted immediately, any grant already
        obtained is rolled back and an invariant error is raised instead of
        waiting while holding one resource.
        """
        while True:
            while (
                self._treatment_admission_queue.items
                and self.doctors.count < self.config.doctors
                and self.spaces.count < self.config.treatment_spaces
            ):
                item = yield self._treatment_admission_queue.get()
                patient, admitted = item.item
                rank = item.priority[0]

                space_req = self.spaces.request()
                if not space_req.triggered:
                    space_req.cancel()
                    raise RuntimeError(
                        "Treatment admission invariant violated: space request "
                        "was not granted immediately after a capacity check."
                    )
                doc_req = self.doctors.request(priority=rank)
                if not doc_req.triggered:
                    self.spaces.release(space_req)
                    doc_req.cancel()
                    raise RuntimeError(
                        "Treatment admission invariant violated: doctor "
                        "request was not granted immediately after a capacity "
                        "check; the space grant was rolled back."
                    )
                # Both grants are live at this instant (usage_since set by
                # SimPy); open their occupancy intervals for Task 08.3.
                self._active_space_requests.add(space_req)
                self._active_doctor_requests.add(doc_req)
                admitted.succeed((space_req, doc_req))

            yield self._treatment_wakeup.get()

    def handle_patient(self, patient: Patient):
        """Triage then treatment. Priority rank 0 = critical (served first)."""
        rank = PRIORITY_RANK[patient.priority]
        service_rng = self.rng.stream("service")

        patient.set_status("at_hospital")
        patient.record_timestamp("hospital_arrival", self.env.now)
        self._accumulate_busy()

        req = self.triage.request(priority=rank)
        patient.record_timestamp("triage_wait_start", self.env.now)
        patient.set_status("triage")
        yield req
        # Grant instant is req.usage_since (set by SimPy at acquisition);
        # busy time accrues from there, never from queueing before it.
        self._active_triage_requests.add(req)
        self._accumulate_busy()
        try:
            patient.record_timestamp("triage_start", self.env.now)
            triage_time = sample_distribution(service_rng, self.sim_config.triage_time)
            yield self.env.timeout(max(triage_time, 0.1))
            patient.record_timestamp("triage_end", self.env.now)
            # Treatment waiting starts at triage end, before requesting a
            # space and a doctor, so the wait includes time spent queueing
            # for either resource (treatment_start - treatment_wait_start).
            patient.record_timestamp("treatment_wait_start", self.env.now)
            self._accumulate_busy()
        finally:
            if req.triggered:
                self._finish_interval(
                    self._active_triage_requests, req, "busy_time_triage"
                )
                self.triage.release(req)
            else:
                req.cancel()

        # Enter the shared treatment admission queue holding neither resource.
        # The coordinator grants a doctor and a space atomically and only
        # then signals this patient's personal admission event.
        admitted = self.env.event()
        sequence = self._next_treatment_sequence
        self._next_treatment_sequence += 1
        self._treatment_admission_queue.put(
            simpy.PriorityItem((rank, sequence), (patient, admitted))
        )
        self._notify_treatment_coordinator()
        space_req, doc_req = yield admitted

        try:
            patient.set_status("treatment")
            # Queue-trace sample at admission (busy time itself is accounted
            # per occupancy interval, opened by the coordinator at grant).
            self._accumulate_busy()
            patient.record_timestamp("treatment_start", self.env.now)
            self.inventory.consume(
                patient.required_service, self.env.now, patient_id=patient.patient_id
            )
            treat_time = sample_distribution(service_rng, self.sim_config.treatment_time)
            yield self.env.timeout(max(treat_time, 0.1))
            patient.record_timestamp("treatment_end", self.env.now)
            patient.record_timestamp("completed", self.env.now)
            patient.set_status("completed")
            self.completed_patients.append(patient)
            self._accumulate_busy()
            self.event_log.append(
                _event(
                    self.env.now,
                    "treatment_complete",
                    f"{patient.patient_id} completed at {self.config.hospital_id}",
                    patient_id=patient.patient_id,
                    hospital_id=self.config.hospital_id,
                )
            )
        finally:
            # Close each occupancy interval at its actual grant start before
            # releasing, so busy time is grant..release exactly (Task 08.3).
            self._finish_interval(
                self._active_doctor_requests, doc_req, "busy_time_doctors"
            )
            self.doctors.release(doc_req)
            self._finish_interval(
                self._active_space_requests, space_req, "busy_time_spaces"
            )
            self.spaces.release(space_req)
            self._notify_treatment_coordinator()


def _event(time, kind, message, patient_id=None, hospital_id=None):
    from models import EventRecord

    return EventRecord(
        time=time, kind=kind, message=message, patient_id=patient_id, hospital_id=hospital_id
    )
