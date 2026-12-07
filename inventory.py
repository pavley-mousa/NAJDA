"""
Periodic-review inventory for one hospital.

What: on-hand stock, on-order stock, review every N minutes, order Qi, lead time.
Why: Chapter 4 requires an event-driven (s, S)-style periodic review with target M.
Course: Chapter 4 (inventory simulation).

Policy:
    Inventory Position = On-Hand + On-Order
    Qi = max(0, M - Inventory Position)

Example:
    stock.consume(2, now=10)  # treatment uses 2 units
    # the periodic_review process places orders automatically
"""

from __future__ import annotations

from dataclasses import dataclass, field

import simpy

from config import InventoryItemConfig


@dataclass
class InventorySnapshot:
    item_id: str
    on_hand: int
    on_order: int
    target_level: int
    stockout_units: int
    orders_placed: int


@dataclass
class InventoryItemState:
    config: InventoryItemConfig
    on_hand: int
    on_order: int = 0
    stockout_units: int = 0
    orders_placed: int = 0
    level_history: list[tuple[float, int]] = field(default_factory=list)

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

    def consume(self, service: str, now: float) -> dict[str, int]:
        """Consume configured units. Record shortages; treatment still continues."""
        used: dict[str, int] = {}
        for item in self.items.values():
            need = int(item.config.consumption_by_service.get(service, 0))
            if need <= 0:
                continue
            available = item.on_hand
            taken = min(available, need)
            short = need - taken
            item.on_hand -= taken
            item.stockout_units += short
            item.record(now)
            used[item.config.item_id] = taken
            if short > 0:
                self.event_log.append(
                    _event(
                        now,
                        "inventory_stockout",
                        f"{self.hospital_id} short {short} of {item.config.item_id}",
                        hospital_id=self.hospital_id,
                    )
                )
        return used

    def review_and_order(self, item: InventoryItemState) -> int:
        """Apply Qi = max(0, M - inventory position)."""
        m = item.config.target_level
        qi = max(0, m - item.inventory_position)
        if qi > 0:
            item.on_order += qi
            item.orders_placed += 1
            self.event_log.append(
                _event(
                    self.env.now,
                    "inventory_order",
                    f"{self.hospital_id} ordered {qi} of {item.config.item_id}",
                    hospital_id=self.hospital_id,
                )
            )
            self.env.process(self._receive(item, qi, item.config.lead_time))
        return qi

    def _receive(self, item: InventoryItemState, quantity: int, lead_time: float):
        yield self.env.timeout(lead_time)
        item.on_order -= quantity
        item.on_hand += quantity
        item.record(self.env.now)
        self.event_log.append(
            _event(
                self.env.now,
                "inventory_received",
                f"{self.hospital_id} received {quantity} of {item.config.item_id}",
                hospital_id=self.hospital_id,
            )
        )

    def periodic_review(self, item_id: str):
        item = self.items[item_id]
        n = item.config.review_period
        while True:
            yield self.env.timeout(n)
            self.review_and_order(item)

    def snapshots(self) -> list[InventorySnapshot]:
        return [
            InventorySnapshot(
                item_id=item.config.item_id,
                on_hand=item.on_hand,
                on_order=item.on_order,
                target_level=item.config.target_level,
                stockout_units=item.stockout_units,
                orders_placed=item.orders_placed,
            )
            for item in self.items.values()
        ]


def _event(time: float, kind: str, message: str, hospital_id: str | None = None):
    from models import EventRecord

    return EventRecord(time=time, kind=kind, message=message, hospital_id=hospital_id)
