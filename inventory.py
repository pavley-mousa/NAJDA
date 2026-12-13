"""
Periodic-review inventory for one hospital.

What: on-hand stock, on-order stock, review every N minutes, order Qi, lead time.
Why: Chapter 4 requires an event-driven periodic-review order-up-to policy with target M.
Course: Chapter 4 (inventory simulation).

Policy:
    Inventory Position = On-Hand + On-Order
    Qi = max(0, M - Inventory Position)

Example:
    stock.consume(2, now=10)  # treatment uses 2 units
    # the periodic_review process places orders automatically
"""

from __future__ import annotations

import heapq
import weakref
from dataclasses import dataclass, field

import simpy

from config import InventoryItemConfig

# One drain owner per Environment: inventory clocks of different hospitals
# sharing an env must not ping-pong timeout(0) events at one timestamp.
_DRAIN_OWNERS: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


@dataclass
class InventorySnapshot:
    item_id: str
    on_hand: int
    on_order: int
    target_level: int
    stockout_units: int
    orders_placed: int
    zero_on_hand_duration: float = 0.0


@dataclass
class InventoryItemState:
    config: InventoryItemConfig
    on_hand: int
    on_order: int = 0
    stockout_units: int = 0
    orders_placed: int = 0
    level_history: list[tuple[float, int]] = field(default_factory=list)
    # Zero-on-hand interval tracking (Task 09 hardening): zero_since is the
    # start of the currently open zero-stock interval (None when on_hand>0);
    # zero_duration accumulates closed intervals only.
    zero_since: float | None = None
    zero_duration: float = 0.0

    @property
    def inventory_position(self) -> int:
        return self.on_hand + self.on_order

    def record(self, now: float) -> None:
        self.level_history.append((now, self.on_hand))


class HospitalInventory:
    """Independent inventory manager for one fictional hospital."""

    def __init__(
        self,
        env: simpy.Environment,
        hospital_id: str,
        item_configs: tuple[InventoryItemConfig, ...],
        event_log: list,
    ) -> None:
        self.env = env
        self.hospital_id = hospital_id
        self.event_log = event_log
        self.items = {
            cfg.item_id: InventoryItemState(config=cfg, on_hand=cfg.starting_on_hand)
            for cfg in item_configs
        }
        for item in self.items.values():
            item.record(0.0)
            if item.on_hand == 0:
                item.zero_since = 0.0
        # Deterministic phase coordinator (Task 09 hardening): a single
        # clock process owns all inventory transitions. Pending deliveries
        # and consumption requests are registered in heaps; periodic
        # reviews are driven by the clock for items whose periodic_review
        # process has been started. At each timestamp tau the clock
        # applies, in order: (1) deliveries due at tau from earlier orders,
        # (2) consumption demands at tau, (3) reviews due at tau, then
        # (4) zero-lead deliveries created by those reviews. Before
        # phase 1 it drains every other event scheduled at tau via the
        # public env.peek() API, so all same-timestamp registrations are
        # known regardless of process creation order.
        self._pending_deliveries: list = []  # (due, seq, item_id, qty, order_id)
        self._pending_consumptions: list = []  # (t, seq, service, patient_id, event, ack, holder)
        self._delivery_seq = 0
        self._consumption_seq = 0
        self._next_review: dict[str, float] = {}
        self._review_active: set[str] = set()
        self._wakeup_event = env.event()
        self._drain_done = None
        self._clock_failure: Exception | None = None
        env.process(self._inventory_clock())

    def _apply_consume(
        self, service: str, stamp: float, patient_id: str | None = None
    ) -> dict[str, int]:
        """Apply one consumption demand at `stamp` and record it.

        Emits exactly one ``inventory_consumed`` event per item with need>0
        (fully, partially, or completely unfulfilled), carrying requested /
        fulfilled / shortage quantities so shortages need no separate event.
        Opens a zero-on-hand interval when stock reaches zero.
        """
        used: dict[str, int] = {}
        for item in self.items.values():
            need = int(item.config.consumption_by_service.get(service, 0))
            if need <= 0:
                continue
            available = item.on_hand
            taken = min(available, need)
            short = need - taken
            item.on_hand -= taken
            if item.on_hand == 0 and item.zero_since is None:
                item.zero_since = float(stamp)
            item.stockout_units += short
            item.record(stamp)
            used[item.config.item_id] = taken
            self.event_log.append(
                _event(
                    stamp,
                    "inventory_consumed",
                    f"{self.hospital_id} consumed {taken} of {item.config.item_id}",
                    hospital_id=self.hospital_id,
                    patient_id=patient_id,
                    item_id=item.config.item_id,
                    requested_quantity=need,
                    fulfilled_quantity=taken,
                    shortage_quantity=short,
                )
            )
        return used

    def consume(self, service: str, now: float, patient_id: str | None = None) -> dict[str, int]:
        """Direct synchronous consumption (manual/unit-test path).

        Production treatment consumption goes through ``consume_async`` so
        same-timestamp deliveries/reviews are phase-ordered by the clock.
        """
        return self._apply_consume(service, now, patient_id)

    def consume_async(self, service: str, patient_id: str | None = None):
        """Phase-ordered consumption for production treatment processes.

        Registers the demand at the current simulation time and suspends
        until the inventory clock reaches phase 2 for that timestamp
        (after due deliveries, before reviews). Yields the fulfilled
        quantities dict via ``yield from``.
        """
        if self._clock_failure is not None:
            # Coordinator already failed: reject immediately with the
            # original exception instead of queueing against a dead clock.
            raise self._clock_failure
        registered_at = float(self.env.now)
        admitted = self.env.event()
        ack = self.env.event()
        holder: dict[str, int] = {}
        self._consumption_seq += 1
        heapq.heappush(
            self._pending_consumptions,
            (registered_at, self._consumption_seq, service, patient_id, admitted, ack, holder),
        )
        self._wake_clock()
        yield admitted
        try:
            holder["used"] = self._apply_consume(service, registered_at, patient_id)
        finally:
            ack.succeed()
        return holder["used"]

    def _place_order(self, item: InventoryItemState, stamp: float) -> int:
        """Compute Qi at `stamp`, record it, and register its delivery."""
        m = item.config.target_level
        qi = max(0, m - item.inventory_position)
        if qi > 0:
            item.on_order += qi
            item.orders_placed += 1
            # Composite order identity is (hospital_id, item_id, order_id);
            # order_id reuses the per-item orders_placed sequence (1-based).
            order_id = item.orders_placed
            self.event_log.append(
                _event(
                    stamp,
                    "inventory_order",
                    f"{self.hospital_id} ordered {qi} of {item.config.item_id}",
                    hospital_id=self.hospital_id,
                    item_id=item.config.item_id,
                    order_id=order_id,
                    quantity=qi,
                )
            )
            self._delivery_seq += 1
            heapq.heappush(
                self._pending_deliveries,
                (
                    float(stamp) + item.config.lead_time,
                    self._delivery_seq,
                    item.config.item_id,
                    qi,
                    order_id,
                ),
            )
            self._wake_clock()
        return qi

    def review_and_order(self, item: InventoryItemState) -> int:
        """Apply Qi = max(0, M - inventory position) at the current time."""
        return self._place_order(item, float(self.env.now))

    def _apply_delivery(self, entry) -> None:
        """Apply one registered delivery stamped at its due time."""
        due, _seq, item_id, quantity, order_id = entry
        item = self.items[item_id]
        item.on_order -= quantity
        item.on_hand += quantity
        if item.on_hand > 0 and item.zero_since is not None:
            item.zero_duration += max(0.0, float(due) - item.zero_since)
            item.zero_since = None
        item.record(due)
        self.event_log.append(
            _event(
                due,
                "inventory_received",
                f"{self.hospital_id} received {quantity} of {item.config.item_id}",
                hospital_id=self.hospital_id,
                item_id=item.config.item_id,
                order_id=order_id,
                quantity=quantity,
            )
        )

    def _next_due_time(self) -> float | None:
        candidates = [
            self._next_review[item_id]
            for item_id in self._review_active
            if item_id in self._next_review
        ]
        if self._pending_deliveries:
            candidates.append(self._pending_deliveries[0][0])
        if self._pending_consumptions:
            candidates.append(self._pending_consumptions[0][0])
        return min(candidates) if candidates else None

    def _wake_clock(self) -> None:
        """Signal the current wakeup generation, if not already signalled.

        The clock rotates to a fresh generation event each time it stops
        waiting (see _inventory_clock), so no stale getter can consume a
        later registration's signal -- the stale-Store-getter defect.
        Registrations that arrive while the clock is processing instead
        rely on the loop recomputing due times from the registries.
        """
        if not self._wakeup_event.triggered:
            self._wakeup_event.succeed()

    def _fail_pending_consumptions(self, exc: Exception) -> None:
        """Fail every still-queued consumption exactly once with `exc`.

        Entries still in the heap have untriggered admission events
        (phase 2 pops an entry before succeeding it), so each affected
        consumer raises the original clock exception on resume; already
        admitted requests are not in the heap and are never touched.
        """
        while self._pending_consumptions:
            entry = heapq.heappop(self._pending_consumptions)
            admitted = entry[4]
            if not admitted.triggered:
                admitted.fail(exc)

    def _inventory_clock(self):
        try:
            yield from self._inventory_clock_loop()
        except Exception as exc:
            self._clock_failure = exc
            self._fail_pending_consumptions(exc)
            raise

    def _inventory_clock_loop(self):
        """Process inventory transitions in deterministic timestamp phases.

        For each due timestamp tau (chronologically): drain every other
        event scheduled at tau via env.peek() so all same-timestamp
        registrations are known, then (1) apply deliveries due at tau,
        (2) release consumption demands at tau and wait for their acks,
        (3) run reviews due at tau, (4) apply zero-lead deliveries those
        reviews created. Only the clock mutates inventory state from
        registered transitions, making outcomes independent of unrelated
        process creation order. Exclusive horizon: transitions due at
        exactly H are never reached because no process runs at H.
        """
        while True:
            due = self._next_due_time()
            if due is None:
                waiting_on = self._wakeup_event
                yield waiting_on
                if self._wakeup_event is waiting_on:
                    self._wakeup_event = self.env.event()
                continue
            if due > self.env.now:
                waiting_on = self._wakeup_event
                yield self.env.any_of(
                    [self.env.timeout(due - self.env.now), waiting_on]
                )
                if self._wakeup_event is waiting_on:
                    self._wakeup_event = self.env.event()
                continue

            tau = float(due)
            # Drain all same-timestamp events so every tau registration
            # (consumptions, reviews, deliveries) is known before phases.
            # Only one clock per environment drains (others wait on its
            # completion event) so two clocks cannot ping-pong timeout(0)
            # events at tau forever.
            if tau == self.env.now:
                owner = _DRAIN_OWNERS.get(self.env)
                if owner is None or owner is self:
                    _DRAIN_OWNERS[self.env] = self
                    done = self.env.event()
                    self._drain_done = done
                    try:
                        while self.env.peek() == tau:
                            yield self.env.timeout(0)
                    finally:
                        if _DRAIN_OWNERS.get(self.env) is self:
                            del _DRAIN_OWNERS[self.env]
                        done.succeed()
                else:
                    yield owner._drain_done

            # Phase 1: deliveries due at tau (from orders placed earlier).
            while self._pending_deliveries and self._pending_deliveries[0][0] <= tau:
                self._apply_delivery(heapq.heappop(self._pending_deliveries))

            # Phase 2: consumption demands registered at tau, in
            # registration (treatment-admission) order.
            batch = []
            while self._pending_consumptions and self._pending_consumptions[0][0] <= tau:
                batch.append(heapq.heappop(self._pending_consumptions))
            for _t, _seq, _service, _pid, admitted, _ack, _holder in batch:
                admitted.succeed()
            if batch:
                yield self.env.all_of([entry[5] for entry in batch])

            # Phase 3: periodic reviews due at tau, in config order.
            for item in self.items.values():
                item_id = item.config.item_id
                if item_id in self._review_active and self._next_review.get(item_id, float("inf")) <= tau:
                    stamp = self._next_review[item_id]
                    self._place_order(item, stamp)
                    self._next_review[item_id] = stamp + item.config.review_period

            # Phase 4: zero-lead deliveries created by phase 3 (due at tau).
            while self._pending_deliveries and self._pending_deliveries[0][0] <= tau:
                self._apply_delivery(heapq.heappop(self._pending_deliveries))

    def _receive(
        self, item: InventoryItemState, quantity: int, lead_time: float, order_id: int = None
    ):
        # Compatibility shim: deliveries are applied by the inventory clock
        # from its registry; this timer merely wakes the clock at due time.
        yield self.env.timeout(lead_time)
        self._wake_clock()

    def periodic_review(self, item_id: str):
        item = self.items[item_id]
        self._review_active.add(item_id)
        if item_id not in self._next_review:
            self._next_review[item_id] = float(self.env.now) + item.config.review_period
        self._wake_clock()
        while True:
            yield self.env.timeout(item.config.review_period)
            self._wake_clock()

    def snapshots(self) -> list[InventorySnapshot]:
        result = []
        for item in self.items.values():
            open_zero = (
                max(0.0, float(self.env.now) - item.zero_since)
                if item.zero_since is not None
                else 0.0
            )
            result.append(
                InventorySnapshot(
                    item_id=item.config.item_id,
                    on_hand=item.on_hand,
                    on_order=item.on_order,
                    target_level=item.config.target_level,
                    stockout_units=item.stockout_units,
                    orders_placed=item.orders_placed,
                    # Pure reporting: closed intervals plus the elapsed part
                    # of any still-open interval measured to env.now.
                    zero_on_hand_duration=item.zero_duration + open_zero,
                )
            )
        return result


def _event(
    time: float,
    kind: str,
    message: str,
    hospital_id: str | None = None,
    patient_id: str | None = None,
    item_id: str | None = None,
    order_id: int | None = None,
    quantity: int | None = None,
    requested_quantity: int | None = None,
    fulfilled_quantity: int | None = None,
    shortage_quantity: int | None = None,
):
    from models import EventRecord

    return EventRecord(
        time=time,
        kind=kind,
        message=message,
        hospital_id=hospital_id,
        patient_id=patient_id,
        item_id=item_id,
        order_id=order_id,
        quantity=quantity,
        requested_quantity=requested_quantity,
        fulfilled_quantity=fulfilled_quantity,
        shortage_quantity=shortage_quantity,
    )
