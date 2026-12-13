"""
NAJDA data models (plain Python objects, independent of SimPy).

Purpose:
    Define the data records shared by the simulation modules.
    Validate values when records are created so invalid state is caught early.

Course alignment:
    Chapter 1 — entities, attributes, and system state.

Keep these records simple. Simulation behaviour belongs in the process modules,
not inside the data models.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


# Allowed labels are centralized here so validation uses one consistent source.
VALID_PRIORITIES = {"critical", "high", "normal"}
VALID_SERVICES = {"trauma", "general", "burns", "pediatric"}

# Patient timestamps follow the actual ambulance-to-hospital process.
PATIENT_COMMON_EVENT_ORDER = (
    "created",
    "waiting_ambulance",
    "ambulance_assigned",
    "ambulance_at_scene",
    "picked_up",
)
PATIENT_HOSPITAL_EVENT_ORDER = (
    "hospital_arrival",
    "triage_wait_start",
    "triage_start",
    "triage_end",
    "treatment_wait_start",
    "treatment_start",
    "treatment_end",
    "completed",
)
PATIENT_HOSPITAL_EVENT_NAMES = frozenset(PATIENT_HOSPITAL_EVENT_ORDER)


# Patient states represent the supported stages in the modeled process.
VALID_PATIENT_STATUS = {
    "created",
    "waiting_ambulance",
    "ambulance_assigned",
    "picked_up",
    "in_transit",
    "unallocated",
    "at_hospital",
    "triage",
    "treatment",
    "completed",
}

# Ambulance states are shared with the ambulance and simulation modules.
VALID_AMBULANCE_STATUS = {
    "idle",
    "to_scene",
    "at_scene",
    "to_hospital",
    "returning",
}

# Explicit state machines prevent runtime modules from skipping process stages.
PATIENT_STATUS_TRANSITIONS = {
    "created": {"waiting_ambulance"},
    "waiting_ambulance": {"ambulance_assigned"},
    "ambulance_assigned": {"picked_up"},
    "picked_up": {"in_transit", "unallocated"},
    "in_transit": {"at_hospital"},
    "at_hospital": {"triage"},
    "triage": {"treatment"},
    "treatment": {"completed"},
    "unallocated": set(),
    "completed": set(),
}

AMBULANCE_STATUS_TRANSITIONS = {
    "idle": {"to_scene"},
    "to_scene": {"at_scene"},
    "at_scene": {"to_hospital", "returning"},
    "to_hospital": {"returning"},
    "returning": {"idle"},
}


def _require_non_empty_text(value: str, field_name: str) -> None:
    """Reject missing, non-string, or whitespace-only text fields."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required and must be non-empty text.")


def _require_finite_number(value: float, field_name: str) -> None:
    """Reject values that are not real finite numbers (including booleans)."""
    is_numeric = isinstance(value, (int, float)) and not isinstance(value, bool)

    if not is_numeric or not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")


def _require_non_negative_number(value: float, field_name: str) -> None:
    """Validate a finite number and ensure it cannot represent negative time."""
    _require_finite_number(value, field_name)

    if value < 0:
        raise ValueError(f"{field_name} cannot be negative.")


def _require_optional_identifier(value: str | None, field_name: str) -> None:
    """Validate an identifier only when the optional field has been supplied."""
    if value is not None:
        _require_non_empty_text(value, field_name)


def _validate_patient_event_order(timestamps: dict[str, float]) -> None:
    """Ensure recorded patient events follow the modeled process chronology."""
    has_unallocated_event = "unallocated" in timestamps
    has_hospital_event = any(
        event_name in timestamps for event_name in PATIENT_HOSPITAL_EVENT_NAMES
    )

    # Unallocated is an alternative outcome, not a step before hospital treatment.
    if has_unallocated_event and has_hospital_event:
        raise ValueError(
            "An unallocated patient cannot have hospital-arrival or care timestamps."
        )

    # Only events that have happened are checked; later stages are optional when
    # the simulation horizon ends before the patient journey is complete.
    if has_unallocated_event:
        expected_event_order = (*PATIENT_COMMON_EVENT_ORDER, "unallocated")
    else:
        expected_event_order = (
            *PATIENT_COMMON_EVENT_ORDER,
            *PATIENT_HOSPITAL_EVENT_ORDER,
        )

    recorded_events = [
        (event_name, timestamps[event_name])
        for event_name in expected_event_order
        if event_name in timestamps
    ]

    for (previous_name, previous_time), (current_name, current_time) in zip(
        recorded_events, recorded_events[1:]
    ):
        # Equal times are valid because SimPy can process simultaneous events.
        if current_time < previous_time:
            raise ValueError(
                f"timestamps[{current_name!r}] cannot be earlier than "
                f"timestamps[{previous_name!r}]."
            )


@dataclass
class Incident:
    """One synthetic emergency incident and its generated patient population."""

    incident_id: str
    location_id: str
    report_time: float
    patient_count: int
    name: str
    x: float
    y: float

    def __post_init__(self) -> None:
        # Identifiers and the display name must be present before the incident is used.
        _require_non_empty_text(self.incident_id, "incident_id")
        _require_non_empty_text(self.location_id, "location_id")
        _require_non_empty_text(self.name, "name")

        # The report time cannot be negative, infinite, or NaN.
        _require_non_negative_number(self.report_time, "report_time")

        # A generated incident must contain a positive whole-number patient population.
        if (
            not isinstance(self.patient_count, int)
            or isinstance(self.patient_count, bool)
            or self.patient_count < 1
        ):
            raise ValueError("patient_count must be a positive integer.")

        # Coordinates may be negative on a Cartesian grid, but must be finite numbers.
        _require_finite_number(self.x, "x")
        _require_finite_number(self.y, "y")


@dataclass
class Patient:
    """One synthetic patient record moving through the modeled response process."""

    patient_id: str
    incident_id: str
    priority: str
    required_service: str
    creation_time: float
    assigned_hospital: str | None = None
    assigned_ambulance: str | None = None
    status: str = "created"
    arrival_time: float | None = None
    timestamps: dict[str, float] = field(default_factory=dict)
    unallocated_reason: str | None = None

    def __post_init__(self) -> None:
        # Required identifiers make it possible to trace this patient to its incident.
        _require_non_empty_text(self.patient_id, "patient_id")
        _require_non_empty_text(self.incident_id, "incident_id")

        # Priority and service labels must match the categories supported by NAJDA.
        _require_non_empty_text(self.priority, "priority")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(
                f"Invalid priority {self.priority!r}. "
                f"Use one of {sorted(VALID_PRIORITIES)}."
            )

        _require_non_empty_text(self.required_service, "required_service")
        if self.required_service not in VALID_SERVICES:
            raise ValueError(
                f"Invalid required_service {self.required_service!r}. "
                f"Use one of {sorted(VALID_SERVICES)}."
            )

        # Creation and arrival times are simulation timestamps, so they cannot be negative.
        _require_non_negative_number(self.creation_time, "creation_time")
        if self.arrival_time is not None:
            _require_non_negative_number(self.arrival_time, "arrival_time")
            if self.arrival_time < self.creation_time:
                raise ValueError("arrival_time cannot be earlier than creation_time.")

        # A status must be one of the explicitly modeled patient states.
        _require_non_empty_text(self.status, "status")
        if self.status not in VALID_PATIENT_STATUS:
            raise ValueError(f"Invalid status {self.status!r}.")

        # Assignment identifiers remain optional until a hospital or ambulance is allocated.
        _require_optional_identifier(self.assigned_hospital, "assigned_hospital")
        _require_optional_identifier(self.assigned_ambulance, "assigned_ambulance")
        _require_optional_identifier(self.unallocated_reason, "unallocated_reason")

        # Each recorded timestamp needs a meaningful event name and a valid time value.
        if not isinstance(self.timestamps, dict):
            raise ValueError("timestamps must be a dictionary of event names and times.")

        for event_name, event_time in self.timestamps.items():
            _require_non_empty_text(event_name, "timestamp event name")
            _require_non_negative_number(event_time, f"timestamps[{event_name!r}]")
            if event_time < self.creation_time:
                raise ValueError(
                    f"timestamps[{event_name!r}] cannot be earlier than creation_time."
                )

        # Validate the process order after checking each event's individual time.
        _validate_patient_event_order(self.timestamps)

        # arrival_time is a convenience field for the same hospital-arrival event.
        if (
            self.arrival_time is not None
            and "hospital_arrival" in self.timestamps
            and self.arrival_time != self.timestamps["hospital_arrival"]
        ):
            raise ValueError(
                "arrival_time must match timestamps['hospital_arrival']."
            )

    def record_timestamp(self, event_name: str, event_time: float) -> None:
        """Record one patient event only when it preserves the process timeline."""
        _require_non_empty_text(event_name, "timestamp event name")
        _require_non_negative_number(event_time, f"timestamps[{event_name!r}]")

        if event_time < self.creation_time:
            raise ValueError(
                f"timestamps[{event_name!r}] cannot be earlier than creation_time."
            )

        # Keep the convenience arrival field synchronized with the event history.
        if (
            event_name == "hospital_arrival"
            and self.arrival_time is not None
            and self.arrival_time != event_time
        ):
            raise ValueError(
                "hospital_arrival timestamp must match arrival_time."
            )

        # Re-recording the same event at the same time is harmless; changing it is not.
        if event_name in self.timestamps:
            if self.timestamps[event_name] != event_time:
                raise ValueError(
                    f"Timestamp event {event_name!r} has already been recorded."
                )
            return

        # Validate a copy first so a rejected event never corrupts patient history.
        updated_timestamps = dict(self.timestamps)
        updated_timestamps[event_name] = event_time
        _validate_patient_event_order(updated_timestamps)

        self.timestamps[event_name] = event_time

    def set_status(self, new_status: str) -> None:
        """Move the patient to the next state allowed by the modeled process."""
        _require_non_empty_text(new_status, "status")
        if new_status not in VALID_PATIENT_STATUS:
            raise ValueError(f"Invalid status {new_status!r}.")

        # Repeating the current state is safe for idempotent process callbacks.
        if new_status == self.status:
            return

        allowed_next_states = PATIENT_STATUS_TRANSITIONS[self.status]
        if new_status not in allowed_next_states:
            raise ValueError(
                f"Invalid patient status transition: {self.status!r} -> {new_status!r}."
            )

        # A state change is accepted only when its matching process data exists.
        if new_status == "waiting_ambulance" and "waiting_ambulance" not in self.timestamps:
            raise ValueError("waiting_ambulance status requires its event timestamp.")
        if new_status == "ambulance_assigned":
            if self.assigned_ambulance is None:
                raise ValueError("ambulance_assigned status requires an assigned ambulance.")
            if "ambulance_assigned" not in self.timestamps:
                raise ValueError("ambulance_assigned status requires its event timestamp.")
        if new_status == "picked_up":
            if self.assigned_ambulance is None or "picked_up" not in self.timestamps:
                raise ValueError("picked_up status requires an ambulance and pickup timestamp.")
        if new_status == "in_transit":
            if self.assigned_ambulance is None or self.assigned_hospital is None:
                raise ValueError("in_transit status requires ambulance and hospital assignments.")
        if new_status == "unallocated":
            if self.unallocated_reason is None or "unallocated" not in self.timestamps:
                raise ValueError("unallocated status requires a reason and event timestamp.")
        if new_status == "at_hospital":
            if (
                self.assigned_hospital is None
                or self.arrival_time is None
                or "hospital_arrival" not in self.timestamps
            ):
                raise ValueError("at_hospital status requires a synchronized hospital arrival.")
        if new_status == "triage":
            if "triage_wait_start" not in self.timestamps:
                raise ValueError("triage status requires its waiting-start timestamp.")
        if new_status == "treatment":
            if "treatment_wait_start" not in self.timestamps:
                raise ValueError("treatment status requires its waiting-start timestamp.")
        if new_status == "completed":
            if "treatment_end" not in self.timestamps or "completed" not in self.timestamps:
                raise ValueError("completed status requires treatment-end and completion timestamps.")

        self.status = new_status

    def assign_ambulance(self, ambulance_id: str) -> None:
        """Attach one valid ambulance identifier while the patient is waiting."""
        _require_non_empty_text(ambulance_id, "assigned_ambulance")
        if self.status != "waiting_ambulance":
            raise ValueError("An ambulance can only be assigned to a waiting patient.")
        if self.assigned_ambulance is not None:
            raise ValueError("A patient cannot be assigned to more than one ambulance.")

        self.assigned_ambulance = ambulance_id

    def assign_hospital(self, hospital_id: str) -> None:
        """Attach one destination hospital after pickup and before transport."""
        _require_non_empty_text(hospital_id, "assigned_hospital")
        if self.status != "picked_up":
            raise ValueError("A hospital can only be assigned after patient pickup.")
        if self.assigned_ambulance is None:
            raise ValueError("A hospital cannot be assigned before an ambulance.")
        if self.assigned_hospital is not None:
            raise ValueError("A patient cannot be assigned to more than one hospital.")

        self.assigned_hospital = hospital_id

    def mark_unallocated(self, reason: str) -> None:
        """Record the alternative terminal outcome when allocation finds no hospital."""
        _require_non_empty_text(reason, "unallocated_reason")
        if self.status != "picked_up":
            raise ValueError("Only a picked-up patient can become unallocated.")
        if self.assigned_ambulance is None:
            raise ValueError("An unallocated patient must have an assigned ambulance.")
        if "unallocated" not in self.timestamps:
            raise ValueError("An unallocated patient must have an unallocated timestamp.")
        if self.assigned_hospital is not None:
            raise ValueError("An allocated patient cannot become unallocated.")

        self.unallocated_reason = reason
        self.set_status("unallocated")

    def record_hospital_arrival(self, arrival_time: float) -> None:
        """Synchronize arrival_time with the hospital-arrival event timestamp."""
        _require_non_negative_number(arrival_time, "arrival_time")
        if arrival_time < self.creation_time:
            raise ValueError("arrival_time cannot be earlier than creation_time.")
        if self.status != "in_transit":
            raise ValueError("Hospital arrival can only be recorded while in transit.")
        if self.assigned_hospital is None:
            raise ValueError("Hospital arrival requires an assigned hospital.")
        if self.assigned_ambulance is None:
            raise ValueError("Hospital arrival requires an assigned ambulance.")
        if "picked_up" not in self.timestamps:
            raise ValueError("Hospital arrival requires a recorded pickup event.")
        if self.arrival_time is not None and self.arrival_time != arrival_time:
            raise ValueError("arrival_time has already been recorded at a different time.")

        # Record the event first; then update the matching convenience field.
        self.record_timestamp("hospital_arrival", arrival_time)
        self.arrival_time = arrival_time


INVENTORY_METADATA_FIELDS = (
    "item_id",
    "order_id",
    "quantity",
    "requested_quantity",
    "fulfilled_quantity",
    "shortage_quantity",
)

@dataclass
class EventRecord:
    """One event-log entry generated while the simulation is running.

    Inventory events (Task 09.2) additionally carry optional structured
    fields: ``item_id`` identifies the stock item; ``order_id`` is the
    per-(hospital, item) order sequence whose composite identity with
    ``hospital_id``/``item_id`` pairs an order with its delivery;
    ``quantity`` is the ordered/delivered amount on inventory_order /
    inventory_received events; and ``requested_quantity`` /
    ``fulfilled_quantity`` / ``shortage_quantity`` decompose one
    inventory_consumed event (requested = fulfilled + shortage). All
    inventory fields must be None on non-inventory events (enforced).
    """

    time: float
    kind: str
    message: str
    patient_id: str | None = None
    hospital_id: str | None = None
    ambulance_id: str | None = None
    item_id: str | None = None
    order_id: int | None = None
    quantity: int | None = None
    requested_quantity: int | None = None
    fulfilled_quantity: int | None = None
    shortage_quantity: int | None = None

    def __post_init__(self) -> None:
        # Event time and description are required for a useful chronological log.
        _require_non_negative_number(self.time, "time")
        _require_non_empty_text(self.kind, "kind")
        _require_non_empty_text(self.message, "message")

        # Entity identifiers are optional because not every event concerns every entity.
        _require_optional_identifier(self.patient_id, "patient_id")
        _require_optional_identifier(self.hospital_id, "hospital_id")
        _require_optional_identifier(self.ambulance_id, "ambulance_id")
        _require_optional_identifier(self.item_id, "item_id")

        # Inventory quantities, when present, must be real non-negative ints
        # (booleans are rejected even though bool subclasses int).
        if self.order_id is not None and (
            isinstance(self.order_id, bool)
            or not isinstance(self.order_id, int)
            or self.order_id < 1
        ):
            raise ValueError("order_id must be a positive integer.")
        for field_name in (
            "quantity",
            "requested_quantity",
            "fulfilled_quantity",
            "shortage_quantity",
        ):
            value = getattr(self, field_name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError(f"{field_name} must be a non-negative integer.")

        # Kind-specific inventory contracts (Task 09.2 hardening). These
        # apply only to inventory event kinds; all other EventRecord
        # construction remains backward compatible with optional fields.
        if self.kind in ("inventory_order", "inventory_received"):
            for field_name in ("hospital_id", "item_id", "order_id", "quantity"):
                if getattr(self, field_name) is None:
                    raise ValueError(f"{self.kind} event requires {field_name}.")
            for field_name in (
                "patient_id",
                "ambulance_id",
                "requested_quantity",
                "fulfilled_quantity",
                "shortage_quantity",
            ):
                if getattr(self, field_name) is not None:
                    raise ValueError(
                        f"{self.kind} event must not set {field_name}."
                    )
            if self.quantity <= 0:
                raise ValueError("quantity must be positive for inventory events.")
        elif self.kind == "inventory_consumed":
            for field_name in (
                "hospital_id",
                "item_id",
                "requested_quantity",
                "fulfilled_quantity",
                "shortage_quantity",
            ):
                if getattr(self, field_name) is None:
                    raise ValueError(f"{self.kind} event requires {field_name}.")
            for field_name in ("order_id", "quantity", "ambulance_id"):
                if getattr(self, field_name) is not None:
                    raise ValueError(
                        f"{self.kind} event must not set {field_name}."
                    )
            if self.requested_quantity <= 0:
                raise ValueError(
                    "requested_quantity must be positive for inventory_consumed events."
                )
            if self.fulfilled_quantity > self.requested_quantity:
                raise ValueError(
                    "fulfilled_quantity cannot exceed requested_quantity."
                )
            if self.requested_quantity != self.fulfilled_quantity + self.shortage_quantity:
                raise ValueError(
                    "requested_quantity must equal fulfilled_quantity + shortage_quantity."
                )
        else:
            # Inventory metadata belongs only to inventory event kinds;
            # hospital_id/patient_id remain shared across event types.
            for field_name in INVENTORY_METADATA_FIELDS:
                if getattr(self, field_name) is not None:
                    raise ValueError(
                        f"Inventory metadata field {field_name} is not allowed "
                        f"for non-inventory event kind {self.kind!r}."
                    )
