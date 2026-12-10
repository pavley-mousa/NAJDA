"""
SimPy hospital: triage queue then treatment queue with limited resources.

What: PriorityResource triage staff, doctors, and treatment spaces.
Why: Chapter 3 requires a working queueing process, not only comments.
Course: Chapter 3 (priority queues, multi-server service, utilization).

Queue discipline: synthetic priority first; FIFO among equal priorities
(SimPy keeps equal-priority requests in arrival order).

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
        self.inventory = HospitalInventory(env, config.hospital_id, inventory_items, event_log)
        self.completed_patients: list[Patient] = []
        self.busy_time_triage = 0.0
        self.busy_time_doctors = 0.0
        self.busy_time_spaces = 0.0
        self._last = 0.0
        self.queue_trace: list[tuple[float, int, int]] = []

    def hospital_id(self) -> str:
        return self.config.hospital_id

    def triage_queue_length(self) -> int:
        return len(self.triage.queue)

    def treatment_queue_length(self) -> int:
        # Patients wait for a doctor, a space, or both.
        return len(self.doctors.queue) + len(self.spaces.queue)

    def busy_triage(self) -> int:
        return self.triage.count

    def busy_doctors(self) -> int:
        return self.doctors.count

    def occupied_treatment_spaces(self) -> int:
        return self.spaces.count

    def _accumulate_busy(self) -> None:
        dt = self.env.now - self._last
        if dt > 0:
            self.busy_time_triage += dt * self.triage.count
            self.busy_time_doctors += dt * self.doctors.count
            self.busy_time_spaces += dt * self.spaces.count
            self.queue_trace.append(
                (self.env.now, self.triage_queue_length(), self.treatment_queue_length())
            )
        self._last = self.env.now

    def utilization(self, horizon: float) -> dict[str, float]:
        denom = max(horizon, 1e-9)
        return {
            "triage": self.busy_time_triage / (self.config.triage_staff * denom),
            "doctors": self.busy_time_doctors / (self.config.doctors * denom),
            "spaces": self.busy_time_spaces / (self.config.treatment_spaces * denom),
        }

    def handle_patient(self, patient: Patient):
        """Triage then treatment. Priority rank 0 = critical (served first)."""
        rank = PRIORITY_RANK[patient.priority]
        service_rng = self.rng.stream("service")

        patient.set_status("at_hospital")
        patient.record_timestamp("hospital_arrival", self.env.now)
        self._accumulate_busy()

        with self.triage.request(priority=rank) as req:
            patient.record_timestamp("triage_wait_start", self.env.now)
            patient.set_status("triage")
            yield req
            self._accumulate_busy()
            patient.record_timestamp("triage_start", self.env.now)
            triage_time = sample_distribution(service_rng, self.sim_config.triage_time)
            yield self.env.timeout(max(triage_time, 0.1))
            patient.record_timestamp("triage_end", self.env.now)
            self._accumulate_busy()

        with self.spaces.request() as space_req:
            yield space_req
            with self.doctors.request(priority=rank) as doc_req:
                patient.record_timestamp("treatment_wait_start", self.env.now)
                patient.set_status("treatment")
                yield doc_req
                self._accumulate_busy()
                patient.record_timestamp("treatment_start", self.env.now)
                self.inventory.consume(patient.required_service, self.env.now)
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


def _event(time, kind, message, patient_id=None, hospital_id=None):
    from models import EventRecord

    return EventRecord(
        time=time, kind=kind, message=message, patient_id=patient_id, hospital_id=hospital_id
    )
