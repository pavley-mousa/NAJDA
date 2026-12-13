import pytest
import simpy

from config import InventoryItemConfig
from inventory import HospitalInventory
from metrics import run_kpis
from simulation import run_simulation


def _item(**kwargs):
    values = dict(
        item_id="SUP-DRESSING",
        name="Generic dressing kit",
        starting_on_hand=10,
        target_level=10,
        review_period=5.0,
        lead_time=4.0,
        consumption_by_service={"trauma": 3, "general": 1},
    )
    values.update(kwargs)
    return InventoryItemConfig(**values)


def test_consumption_and_shortage():
    env = simpy.Environment()
    inv = HospitalInventory(env, "H1", (_item(),), [])
    used = inv.consume("trauma", now=1.0)
    assert used["SUP-DRESSING"] == 3
    assert inv.items["SUP-DRESSING"].on_hand == 7
    inv.consume("trauma", now=2.0)
    inv.consume("trauma", now=3.0)
    inv.consume("trauma", now=4.0)  # 10 consumed, then shortage
    assert inv.items["SUP-DRESSING"].on_hand == 0
    assert inv.items["SUP-DRESSING"].stockout_units == 2


def test_replenishment_after_lead_time():
    env = simpy.Environment()
    item = _item(starting_on_hand=2, target_level=10, lead_time=3.0, review_period=1.0)
    inv = HospitalInventory(env, "H1", (item,), [])

    def scenario():
        yield env.timeout(0)
        qi = inv.review_and_order(inv.items["SUP-DRESSING"])
        assert qi == 8
        assert inv.items["SUP-DRESSING"].on_order == 8
        yield env.timeout(3.1)
        assert inv.items["SUP-DRESSING"].on_hand == 10
        assert inv.items["SUP-DRESSING"].on_order == 0

    env.process(scenario())
    env.run()


# --- Task 09.1: deterministic inventory hardening ---------------------------
# Conventions pinned here: first review at t=N then every N; position =
# on_hand + on_order; Qi = max(0, M - position); lost-sales shortages;
# SimPy numeric horizons are exclusive, so state AT an exact event time is
# observed by running to t + EPS (events at t are then processed).

EPS = 0.001


def _run_to(env, t):
    env.run(until=t + EPS)


def _state(inv, item_id="SUP-DRESSING"):
    item = inv.items[item_id]
    return item.on_hand, item.on_order, item.orders_placed, item.stockout_units


def _consume_at(env, inv, service, at):
    def process():
        yield env.timeout(at)
        inv.consume(service, env.now)

    env.process(process())


def test_first_review_at_N_then_every_N():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=5, lead_time=100.0,
               consumption_by_service={"trauma": 1}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 7.0)
    _consume_at(env, inv, "trauma", 12.0)

    env.run(until=4.999)
    assert _state(inv) == (5, 0, 0, 0)
    assert log == []

    _run_to(env, 5.0)  # review 1: Q=10-5=5
    assert _state(inv) == (5, 5, 1, 0)

    _run_to(env, 7.0)  # consume 1 -> on_hand 4, position 9
    assert _state(inv) == (4, 5, 1, 0)

    _run_to(env, 10.0)  # review 2: Q=10-9=1
    assert _state(inv) == (4, 6, 2, 0)

    _run_to(env, 12.0)  # consume 1 -> on_hand 3, position 9
    assert _state(inv) == (3, 6, 2, 0)

    _run_to(env, 15.0)  # review 3: Q=10-9=1
    assert _state(inv) == (3, 7, 3, 0)
    assert [(e.time, e.kind) for e in log] == [
        (5.0, "inventory_order"),
        (7.0, "inventory_consumed"),
        (10.0, "inventory_order"),
        (12.0, "inventory_consumed"),
        (15.0, "inventory_order"),
    ]


def test_multiple_outstanding_orders_q2_equals_4():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=5, lead_time=12.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 6.0)

    _run_to(env, 5.0)  # Q1 = 10-5 = 5
    assert _state(inv) == (5, 5, 1, 0)
    _run_to(env, 6.0)  # consume 4
    assert _state(inv) == (1, 5, 1, 0)
    _run_to(env, 10.0)  # Q2 = 10-(1+5) = 4; on_order 5+4=9 (not inflated)
    assert _state(inv) == (1, 9, 2, 0)
    _run_to(env, 17.0)  # receive Q1=5 at 5+12
    assert _state(inv) == (6, 4, 2, 0)
    _run_to(env, 22.0)  # receive Q2=4 at 10+12
    assert _state(inv) == (10, 0, 2, 0)
    assert [(e.time, e.kind, e.message) for e in log] == [
        (5.0, "inventory_order", "H1 ordered 5 of SUP-DRESSING"),
        (6.0, "inventory_consumed", "H1 consumed 4 of SUP-DRESSING"),
        (10.0, "inventory_order", "H1 ordered 4 of SUP-DRESSING"),
        (17.0, "inventory_received", "H1 received 5 of SUP-DRESSING"),
        (22.0, "inventory_received", "H1 received 4 of SUP-DRESSING"),
    ]


def test_position_exactly_equal_to_M_places_no_order():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(env, "H1", (_item(starting_on_hand=10),), log)
    env.process(inv.periodic_review("SUP-DRESSING"))

    _run_to(env, 12.0)
    assert _state(inv) == (10, 0, 0, 0)
    assert log == []


def test_position_greater_than_M_places_no_order():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(env, "H1", (_item(starting_on_hand=15),), log)
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 3.0)  # on_hand 12, still > M=10

    _run_to(env, 12.0)
    assert _state(inv) == (12, 0, 0, 0)
    assert [e.kind for e in log] == ["inventory_consumed"]  # no order placed


def test_consumption_between_cycles_affects_next_order_quantity():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1", (_item(starting_on_hand=10, lead_time=2.0),), log
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 3.0)  # 10 -> 7 at t=3

    _run_to(env, 5.0)  # review: Q = 10-7 = 3
    assert _state(inv) == (7, 3, 1, 0)
    _run_to(env, 7.0)  # delivery at 5+2
    assert _state(inv) == (10, 0, 1, 0)
    _run_to(env, 11.0)  # review at 10: position == M, no further order
    assert _state(inv) == (10, 0, 1, 0)
    assert [(e.time, e.kind) for e in log] == [
        (3.0, "inventory_consumed"),
        (5.0, "inventory_order"),
        (7.0, "inventory_received"),
    ]


def test_two_shortages_cumulative_shortage_is_4():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=2, consumption_by_service={"trauma": 3}),),
        log,
    )

    # First demand 3: taken 2, short 1. Second demand 3: taken 0, short 3.
    assert inv.consume("trauma", now=1.0) == {"SUP-DRESSING": 2}
    assert _state(inv) == (0, 0, 0, 1)
    assert inv.consume("trauma", now=2.0) == {"SUP-DRESSING": 0}
    assert _state(inv) == (0, 0, 0, 4)
    consumed = [e for e in log if e.kind == "inventory_consumed"]
    assert [(e.requested_quantity, e.fulfilled_quantity, e.shortage_quantity) for e in consumed] == [
        (3, 2, 1),
        (3, 0, 3),
    ]
    assert all(e.kind != "inventory_stockout" for e in log)


def test_exact_replenishment_timing():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=2, lead_time=3.0),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))

    env.run(until=4.999)
    assert _state(inv) == (2, 0, 0, 0)
    _run_to(env, 5.0)  # order at exactly 5, Q=8
    assert _state(inv) == (2, 8, 1, 0)
    env.run(until=7.999)
    assert _state(inv) == (2, 8, 1, 0)
    _run_to(env, 8.0)  # delivery at exactly 5+3=8, not merely "by 8.1"
    assert _state(inv) == (10, 0, 1, 0)
    assert [(e.time, e.kind) for e in log] == [
        (5.0, "inventory_order"),
        (8.0, "inventory_received"),
    ]


def test_zero_lead_time_delivers_at_order_timestamp():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=4, lead_time=0.0),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))

    _run_to(env, 5.0)
    assert _state(inv) == (4, 0, 1, 0)
    assert [(e.time, e.kind) for e in log] == [
        (5.0, "inventory_order"),
        (5.0, "inventory_received"),
    ]


def test_hospitals_have_independent_inventory():
    # Production arrangement: ONE shared InventoryItemConfig instance is
    # passed to both hospitals; only the InventoryItemState objects differ.
    env = simpy.Environment()
    log = []
    shared_config = _item(starting_on_hand=1, target_level=6, lead_time=2.0)
    h1 = HospitalInventory(env, "H1", (shared_config,), log)
    h2 = HospitalInventory(env, "H2", (shared_config,), log)

    assert h1.items["SUP-DRESSING"].config is shared_config
    assert h2.items["SUP-DRESSING"].config is shared_config
    assert h1.items["SUP-DRESSING"] is not h2.items["SUP-DRESSING"]
    assert h1.hospital_id == "H1" and h2.hospital_id == "H2"

    # Only H1 runs a review process; H2's state must never be touched by
    # H1's consumption, ordering, or delivery.
    env.process(h1.periodic_review("SUP-DRESSING"))
    _consume_at(env, h1, "trauma", 1.0)  # H1 only: taken 1, short 2, on_hand 0

    assert _state(h1) == (1, 0, 0, 0)
    assert _state(h2) == (1, 0, 0, 0)

    env.run(until=4.999)
    assert _state(h1) == (0, 0, 0, 2)
    assert _state(h2) == (1, 0, 0, 0)
    assert h2.items["SUP-DRESSING"].inventory_position == 1

    _run_to(env, 5.0)  # H1 review: Q = 6 - 0 = 6
    assert _state(h1) == (0, 6, 1, 2)
    assert _state(h2) == (1, 0, 0, 0)
    assert h2.items["SUP-DRESSING"].inventory_position == 1

    _run_to(env, 7.0)  # H1 delivery at 5 + lead 2
    assert _state(h1) == (6, 0, 1, 2)
    assert _state(h2) == (1, 0, 0, 0)
    assert h2.items["SUP-DRESSING"].inventory_position == 1
    assert [(e.time, e.kind, e.hospital_id) for e in log] == [
        (1.0, "inventory_consumed", "H1"),
        (5.0, "inventory_order", "H1"),
        (7.0, "inventory_received", "H1"),
    ]


def test_horizon_at_N_first_review_not_processed():
    # Exclusive horizon: run(until=5) does not fire the t=5 review.
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1", (_item(starting_on_hand=0, target_level=10),), log
    )
    env.process(inv.periodic_review("SUP-DRESSING"))

    env.run(until=5.0)
    assert env.now == 5.0
    assert _state(inv) == (0, 0, 0, 0)
    assert log == []


def test_horizon_at_delivery_time_delivery_remains_pending():
    # Order at t=5 (lead 3) is due at t=8; run(until=8) excludes it.
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=2, target_level=10, lead_time=3.0),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))

    env.run(until=8.0)
    assert env.now == 8.0
    assert _state(inv) == (2, 8, 1, 0)
    assert [(e.time, e.kind) for e in log] == [(5.0, "inventory_order")]


def test_on_hand_never_negative_under_repeated_demand():
    env = simpy.Environment()
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=3, consumption_by_service={"trauma": 3}),),
        [],
    )

    for now in (1.0, 2.0, 3.0, 4.0):
        inv.consume("trauma", now=now)
        assert inv.items["SUP-DRESSING"].on_hand >= 0
    # taken 3,0,0,0 -> shortages 0,3,3,3 = 9 cumulative
    assert _state(inv) == (0, 0, 0, 9)


# --- Task 09.2: structured inventory audit trail ----------------------------


def _events(log, kind):
    return [e for e in log if e.kind == kind]


def test_fully_fulfilled_consumption_event_fields():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(env, "H1", (_item(starting_on_hand=10),), log)

    used = inv.consume("trauma", now=1.0, patient_id="P1")

    assert used == {"SUP-DRESSING": 3}
    (event,) = _events(log, "inventory_consumed")
    assert event.time == 1.0
    assert event.hospital_id == "H1"
    assert event.item_id == "SUP-DRESSING"
    assert event.patient_id == "P1"
    assert event.requested_quantity == 3
    assert event.fulfilled_quantity == 3
    assert event.shortage_quantity == 0
    assert event.quantity is None
    assert inv.items["SUP-DRESSING"].on_hand == 7


def test_partially_fulfilled_consumption_event_fields():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(env, "H1", (_item(starting_on_hand=2),), log)

    inv.consume("trauma", now=1.0, patient_id="P2")

    (event,) = _events(log, "inventory_consumed")
    assert event.requested_quantity == 3
    assert event.fulfilled_quantity == 2
    assert event.shortage_quantity == 1
    assert event.requested_quantity == event.fulfilled_quantity + event.shortage_quantity
    assert inv.items["SUP-DRESSING"].on_hand == 0
    assert inv.items["SUP-DRESSING"].stockout_units == 1


def test_completely_unfulfilled_consumption_event_not_omitted():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(env, "H1", (_item(starting_on_hand=0),), log)

    inv.consume("trauma", now=1.0, patient_id="P3")

    (event,) = _events(log, "inventory_consumed")
    assert (event.requested_quantity, event.fulfilled_quantity, event.shortage_quantity) == (3, 0, 3)
    assert inv.items["SUP-DRESSING"].on_hand == 0
    assert inv.items["SUP-DRESSING"].stockout_units == 3


def test_multiple_items_one_patient_one_event_per_item():
    env = simpy.Environment()
    log = []
    item_a = _item(
        item_id="A", starting_on_hand=1,
        consumption_by_service={"trauma": 2, "general": 1},
    )
    item_b = _item(
        item_id="B", starting_on_hand=10,
        consumption_by_service={"trauma": 1, "general": 4},
    )
    inv = HospitalInventory(env, "H1", (item_a, item_b), log)

    used = inv.consume("trauma", now=2.0, patient_id="P9")

    assert used == {"A": 1, "B": 1}
    events = _events(log, "inventory_consumed")
    assert [(e.item_id, e.requested_quantity, e.fulfilled_quantity, e.shortage_quantity) for e in events] == [
        ("A", 2, 1, 1),
        ("B", 1, 1, 0),
    ]
    assert all(e.patient_id == "P9" and e.hospital_id == "H1" for e in events)


def test_zero_demand_item_produces_no_consumption_event():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(env, "H1", (_item(),), log)

    # "pediatric" is not in the item's consumption map -> need 0 for all items.
    used = inv.consume("pediatric", now=1.0, patient_id="P0")

    assert used == {}
    assert _events(log, "inventory_consumed") == []
    assert _state(inv) == (10, 0, 0, 0)


def test_multiple_orders_unique_composite_identity_and_delivery_matching():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=5, lead_time=12.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 6.0)

    _run_to(env, 22.0)
    orders = _events(log, "inventory_order")
    received = _events(log, "inventory_received")

    assert [(e.order_id, e.quantity) for e in orders] == [(1, 5), (2, 4)]
    assert all(
        e.hospital_id == "H1" and e.item_id == "SUP-DRESSING" for e in orders
    )
    # Every delivery matches exactly one originating order by composite
    # identity (hospital, item, order_id) and quantity; none orphaned.
    assert [(e.order_id, e.quantity) for e in received] == [(1, 5), (2, 4)]
    order_by_id = {(e.hospital_id, e.item_id, e.order_id): e.quantity for e in orders}
    assert len(order_by_id) == 2
    for event in received:
        key = (event.hospital_id, event.item_id, event.order_id)
        assert order_by_id[key] == event.quantity
    assert _state(inv) == (10, 0, 2, 0)


def test_structured_balance_invariants_for_multiple_outstanding():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=5, lead_time=12.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 6.0)
    _run_to(env, 22.0)

    consumed = _events(log, "inventory_consumed")
    requested = sum(e.requested_quantity for e in consumed)
    fulfilled = sum(e.fulfilled_quantity for e in consumed)
    shortage = sum(e.shortage_quantity for e in consumed)
    ordered = sum(e.quantity for e in _events(log, "inventory_order"))
    delivered = sum(e.quantity for e in _events(log, "inventory_received"))
    state = inv.items["SUP-DRESSING"]

    assert requested == fulfilled + shortage == 4
    assert state.stockout_units == shortage == 0
    assert 5 + delivered - fulfilled == state.on_hand == 10
    assert ordered - delivered == state.on_order == 0
    assert state.orders_placed == len(_events(log, "inventory_order")) == 2


def test_pending_order_at_exclusive_horizon_not_marked_delivered():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=2, target_level=10, lead_time=20.0),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))

    env.run(until=10.0)
    (order,) = _events(log, "inventory_order")
    assert (order.time, order.order_id, order.quantity) == (5.0, 1, 8)
    assert _events(log, "inventory_received") == []
    assert _state(inv) == (2, 8, 1, 0)


def test_final_result_exposes_structured_history_and_kpi_agrees():
    from config import default_config

    # Controlled low-stock configuration through the normal production path:
    # every item starts at zero and targets zero, so no replenishment ever
    # arrives and shortages are guaranteed non-vacuous.
    config = default_config(
        seed=5, patient_count=18, fleet_size=5, horizon_minutes=120.0
    )
    config.inventory_items = tuple(
        InventoryItemConfig(
            item_id=item.item_id,
            name=item.name,
            starting_on_hand=0,
            target_level=0,
            review_period=item.review_period,
            lead_time=item.lead_time,
            consumption_by_service=dict(item.consumption_by_service),
        )
        for item in config.inventory_items
    )
    result = run_simulation(config)
    consumed = [e for e in result.event_log if e.kind == "inventory_consumed"]
    assert consumed
    valid_items = {c.item_id for c in result.config.inventory_items}
    for event in consumed:
        assert event.hospital_id in result.hospital_stats
        assert event.item_id in valid_items
        assert event.patient_id is not None
        assert event.requested_quantity == event.fulfilled_quantity + event.shortage_quantity
        assert event.requested_quantity > 0
    assert all(e.kind != "inventory_stockout" for e in result.event_log)

    snapshot_stockout = sum(
        item["stockout_units"]
        for stats in result.hospital_stats.values()
        for item in stats["inventory"]
    )
    event_shortage = sum(e.shortage_quantity for e in consumed)
    assert event_shortage > 0
    assert snapshot_stockout == event_shortage
    assert run_kpis(result)["total_stockout_units"] == event_shortage > 0

    order_events = [e for e in result.event_log if e.kind == "inventory_order"]
    received_events = [e for e in result.event_log if e.kind == "inventory_received"]
    order_keys = {(e.hospital_id, e.item_id, e.order_id) for e in order_events}
    assert len(order_keys) == len(order_events)  # composite identities unique
    for event in received_events:
        assert (event.hospital_id, event.item_id, event.order_id) in order_keys

    times = [e.time for e in result.event_log]
    assert times == sorted(times)


# --- Phase 3: deterministic same-timestamp inventory phase ordering --------
# Phase order at any timestamp t: (1) receipts from previously placed
# orders, (2) treatment consumption demands, (3) periodic reviews and
# their new orders (zero-lead deliveries from phase 3 land after demand
# at t). Outcomes must not depend on process creation order.


def _consume_async_at(env, inv, service, at, patient_id, results):
    def process():
        yield env.timeout(at)
        results[patient_id] = yield from inv.consume_async(
            service, patient_id=patient_id
        )

    env.process(process())
    return results


def _kinds_at(log, t):
    return [e.kind for e in log if e.time == t]


@pytest.mark.parametrize("consumer_first", [False, True])
def test_receipt_before_consumption_same_timestamp(consumer_first):
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    results = {}
    if consumer_first:
        _consume_async_at(env, inv, "trauma", 10.0, "P1", results)
        env.process(inv.periodic_review("SUP-DRESSING"))
    else:
        env.process(inv.periodic_review("SUP-DRESSING"))
        _consume_async_at(env, inv, "trauma", 10.0, "P1", results)

    _run_to(env, 10.0)  # order@5 (Q=10), delivery@10, consumption@10, review@10 Q=4
    state = inv.items["SUP-DRESSING"]
    assert results["P1"] == {"SUP-DRESSING": 4}
    assert (state.on_hand, state.on_order, state.stockout_units) == (6, 4, 0)
    assert _kinds_at(log, 10.0) == ["inventory_received", "inventory_consumed", "inventory_order"]


def test_consumption_before_review_same_timestamp():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=10, target_level=10, lead_time=2.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    results = {}
    _consume_async_at(env, inv, "trauma", 5.0, "P1", results)

    _run_to(env, 5.0)  # consume 4 first (10->6), then review Q=4
    state = inv.items["SUP-DRESSING"]
    assert (state.on_hand, state.on_order) == (6, 4)
    assert _kinds_at(log, 5.0) == ["inventory_consumed", "inventory_order"]
    _run_to(env, 7.0)
    assert (state.on_hand, state.on_order) == (10, 0)


def test_receipt_consumption_review_all_same_timestamp():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=6, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    results = {}
    _consume_async_at(env, inv, "trauma", 10.0, "P1", results)

    _run_to(env, 10.0)
    # @5 review Q=4 (pos 6); @10: delivery +4 (10), consume -4 (6), review Q=4.
    state = inv.items["SUP-DRESSING"]
    assert results["P1"] == {"SUP-DRESSING": 4}
    assert (state.on_hand, state.on_order, state.orders_placed) == (6, 4, 2)
    assert _kinds_at(log, 10.0) == [
        "inventory_received", "inventory_consumed", "inventory_order",
    ]
    _run_to(env, 15.0)
    assert (state.on_hand, state.on_order) == (10, 0)


def test_zero_lead_review_delivery_after_same_timestamp_consumption():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=10, target_level=10, lead_time=0.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    results = {}
    _consume_async_at(env, inv, "trauma", 5.0, "P1", results)

    _run_to(env, 5.0)
    state = inv.items["SUP-DRESSING"]
    # Consumption (10->6) precedes review; review Q=4 zero-lead-delivers @5.
    assert (state.on_hand, state.on_order) == (10, 0)
    assert _kinds_at(log, 5.0) == [
        "inventory_consumed", "inventory_order", "inventory_received",
    ]


def test_simultaneous_demands_follow_registration_order():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=5, target_level=5, review_period=100.0,
               lead_time=1.0, consumption_by_service={"trauma": 3}),),
        log,
    )
    results = {}
    _consume_async_at(env, inv, "trauma", 5.0, "PA", results)
    _consume_async_at(env, inv, "trauma", 5.0, "PB", results)

    _run_to(env, 5.0)
    consumed = [e for e in log if e.kind == "inventory_consumed"]
    assert [e.patient_id for e in consumed] == ["PA", "PB"]
    assert results == {"PA": {"SUP-DRESSING": 3}, "PB": {"SUP-DRESSING": 2}}
    assert inv.items["SUP-DRESSING"].stockout_units == 1


# --- Phase 4: zero-on-hand duration -----------------------------------------


def _zero_duration(inv, item_id="SUP-DRESSING"):
    return next(s.zero_on_hand_duration for s in inv.snapshots() if s.item_id == item_id)


def test_zero_on_hand_duration_initially_empty_until_receipt():
    env = simpy.Environment()
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=3.0),),
        [],
    )
    env.process(inv.periodic_review("SUP-DRESSING"))

    _run_to(env, 5.0)  # review@5 orders 10; still zero (observed at 5.001)
    assert _zero_duration(inv) == pytest.approx(5.0, abs=0.002)
    _run_to(env, 8.0)  # delivery@8 closes [0,8]
    assert inv.items["SUP-DRESSING"].on_hand == 10
    assert _zero_duration(inv) == 8.0


def test_zero_on_hand_duration_depletion_and_repeated_demands():
    env = simpy.Environment()
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=3, target_level=10, lead_time=2.0),),
        [],
    )
    env.process(inv.periodic_review("SUP-DRESSING"))
    _consume_at(env, inv, "trauma", 2.0)  # taken 3 -> zero from t=2
    _consume_at(env, inv, "trauma", 3.0)  # still zero: no new interval
    _consume_at(env, inv, "trauma", 4.0)  # still zero

    _run_to(env, 7.0)  # review@5 Q=10, delivery@7 closes [2,7] = 5
    assert _zero_duration(inv) == 5.0
    assert inv.items["SUP-DRESSING"].stockout_units == 6  # 0 + 3 + 3, lost-sales


def test_zero_on_hand_duration_open_at_horizon_and_multiple_items():
    env = simpy.Environment()
    item_a = _item(item_id="A", starting_on_hand=0, target_level=4, lead_time=0.0)
    item_b = _item(
        item_id="B", starting_on_hand=2, target_level=4, lead_time=0.0,
        consumption_by_service={"trauma": 2},
    )
    inv = HospitalInventory(env, "H1", (item_a, item_b), [])
    env.process(inv.periodic_review("A"))
    env.process(inv.periodic_review("B"))
    _consume_at(env, inv, "trauma", 1.0)  # B: 2 -> 0 from t=1; A untouched

    _run_to(env, 10.0)
    # A: zero [0,5] closed by zero-lead delivery@5 -> 5.0
    assert _zero_duration(inv, "A") == 5.0
    # B: zero [1,5] closed by its delivery@5 -> 4.0 (independent item)
    assert _zero_duration(inv, "B") == 4.0


def test_zero_on_hand_duration_open_interval_measured_through_horizon():
    env = simpy.Environment()
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=0, lead_time=1.0),),
        [],
    )
    env.process(inv.periodic_review("SUP-DRESSING"))  # M=0: never orders

    env.run(until=10.0)
    assert _zero_duration(inv) == 10.0


def test_zero_on_hand_duration_independent_hospitals_shared_config():
    env = simpy.Environment()
    shared = _item(starting_on_hand=0, target_level=4, lead_time=0.0)
    h1 = HospitalInventory(env, "H1", (shared,), [])
    h2 = HospitalInventory(env, "H2", (shared,), [])
    env.process(h1.periodic_review("SUP-DRESSING"))  # only H1 replenishes

    _run_to(env, 7.0)
    assert _zero_duration(h1) == 5.0   # [0,5] closed by delivery@5
    assert _zero_duration(h2) == pytest.approx(7.0, abs=0.002)  # open at t=7.001


def test_run_simulation_inventory_balances_reconcile_from_events():
    from config import default_config

    result = run_simulation(
        default_config(seed=5, patient_count=18, fleet_size=5, horizon_minutes=120.0)
    )
    initial = {c.item_id: c.starting_on_hand for c in result.config.inventory_items}
    for hid, stats in result.hospital_stats.items():
        for snap in stats["inventory"]:
            item = snap["item_id"]
            consumed = [
                e for e in result.event_log
                if e.kind == "inventory_consumed"
                and e.hospital_id == hid and e.item_id == item
            ]
            ordered = sum(
                e.quantity for e in result.event_log
                if e.kind == "inventory_order"
                and e.hospital_id == hid and e.item_id == item
            )
            delivered = sum(
                e.quantity for e in result.event_log
                if e.kind == "inventory_received"
                and e.hospital_id == hid and e.item_id == item
            )
            fulfilled = sum(e.fulfilled_quantity for e in consumed)
            shortage = sum(e.shortage_quantity for e in consumed)
            assert sum(e.requested_quantity for e in consumed) == fulfilled + shortage
            assert snap["stockout_units"] == shortage
            assert initial[item] + delivered - fulfilled == snap["on_hand"]
            assert ordered - delivered == snap["on_order"]


# --- Task 01: stale Store getter wake-up regression -------------------------
# The inventory clock waits via any_of([timeout_to_next_due, wakeup.get()]).
# When the timeout wins, that cycle's Store.Get event stays queued ahead of
# later getters, so a later registration token is consumed by the stale
# getter and the clock does not wake until a subsequent token/timeout.


def _async_consumer(env, inv, service, at, patient_id, resumed):
    def process():
        yield env.timeout(at)
        used = yield from inv.consume_async(service, patient_id=patient_id)
        resumed[patient_id] = (env.now, used)

    env.process(process())
    return resumed


def test_consume_async_resumes_at_registration_after_delivery_timeout_cycle():
    # Manual order at t=0 -> delivery due t=5. The clock's wait for that
    # delivery is a timeout-won any_of cycle, leaving a stale getter.
    # P1 registers at t=10: it must resume at t=10 (its registration time),
    # not be delayed until P2's token wakes the clock at t=15.
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    inv.review_and_order(inv.items["SUP-DRESSING"])  # order 10 @ t=0, due 5

    resumed = {}
    _async_consumer(env, inv, "trauma", 10.0, "P1", resumed)
    _async_consumer(env, inv, "trauma", 15.0, "P2", resumed)
    env.run(until=30.0)  # bounded horizon

    assert resumed["P1"] == (10.0, {"SUP-DRESSING": 4})
    assert resumed["P2"] == (15.0, {"SUP-DRESSING": 4})
    consumed = [e for e in log if e.kind == "inventory_consumed"]
    assert [(e.time, e.patient_id) for e in consumed] == [(10.0, "P1"), (15.0, "P2")]


def test_consume_async_delayed_again_after_second_delivery_timeout_cycle():
    # Repeated stale-getter cycles: cycle 1 delays P1 (10->15, as above);
    # a second manual order at t=20 delivers at t=25 (another timeout-won
    # cycle), after which P3 registering at t=30 must resume at t=30 --
    # not be delayed until P4's t=35 token wakes the clock.
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    inv.review_and_order(inv.items["SUP-DRESSING"])  # order 10@0, delivery@5

    def second_order():
        yield env.timeout(20.0)
        inv.review_and_order(inv.items["SUP-DRESSING"])  # order 8@20, due 25

    env.process(second_order())
    resumed = {}
    _async_consumer(env, inv, "trauma", 10.0, "P1", resumed)
    _async_consumer(env, inv, "trauma", 15.0, "P2", resumed)
    _async_consumer(env, inv, "trauma", 30.0, "P3", resumed)
    _async_consumer(env, inv, "trauma", 35.0, "P4", resumed)
    env.run(until=45.0)  # bounded horizon

    # Second cycle checked first: P3 must resume at its registration
    # time 30, not be delayed to P4's t=35 token (and P1 likewise at 10).
    assert resumed["P3"] == (30.0, {"SUP-DRESSING": 4})
    assert resumed["P1"] == (10.0, {"SUP-DRESSING": 4})


def test_two_hospitals_shared_env_consumers_resume_promptly():
    # Two independent clocks on one env, each after a timeout-won delivery
    # cycle at t=5. Both consumers registering at t=10 must resume at 10;
    # neither hospital's wake-up may be consumed by the other's clock.
    env = simpy.Environment()
    log = []
    cfg = _item(starting_on_hand=0, target_level=10, lead_time=5.0,
                consumption_by_service={"trauma": 4})
    h1 = HospitalInventory(env, "H1", (cfg,), log)
    h2 = HospitalInventory(env, "H2", (cfg,), log)
    h1.review_and_order(h1.items["SUP-DRESSING"])
    h2.review_and_order(h2.items["SUP-DRESSING"])

    resumed = {}
    _async_consumer(env, h2, "trauma", 10.0, "PH2", resumed)
    _async_consumer(env, h1, "trauma", 10.0, "PH1", resumed)
    env.run(until=20.0)  # bounded

    assert resumed["PH1"] == (10.0, {"SUP-DRESSING": 4})
    assert resumed["PH2"] == (10.0, {"SUP-DRESSING": 4})
    assert h1.items["SUP-DRESSING"].on_hand == 6
    assert h2.items["SUP-DRESSING"].on_hand == 6


def _recording_consumer(env, inv, service, at, patient_id, failures):
    def process():
        yield env.timeout(at)
        try:
            yield from inv.consume_async(service, patient_id=patient_id)
        except RuntimeError as exc:
            failures[patient_id] = (env.now, str(exc))

    env.process(process())
    return failures


def test_drain_waiter_released_when_drain_owner_clock_raises():
    # H1's clock is drain owner at t=5 and its delivery application raises.
    # The finally-release must wake H2's waiting clock so H2 can proceed
    # when the environment is resumed. H1's pending consumption must
    # receive the same RuntimeError explicitly (not strand silently),
    # its registry must be cleaned, and its stock must be untouched.
    env = simpy.Environment()
    log = []
    cfg = _item(starting_on_hand=0, target_level=10, lead_time=5.0,
                consumption_by_service={"trauma": 4})
    h1 = HospitalInventory(env, "H1", (cfg,), log)
    h2 = HospitalInventory(env, "H2", (cfg,), log)
    h1.review_and_order(h1.items["SUP-DRESSING"])
    h2.review_and_order(h2.items["SUP-DRESSING"])

    def boom(entry):
        raise RuntimeError("injected delivery failure")

    h1._apply_delivery = boom
    resumed = {}
    failures = {}
    # PH1 registers at exactly t=5 (during H1's drain, before delivery
    # processing raises), so it is pending when the clock fails at t=5.
    _recording_consumer(env, h1, "trauma", 5.0, "PH1", failures)
    _async_consumer(env, h2, "trauma", 10.0, "PH2", resumed)

    with pytest.raises(RuntimeError, match="injected delivery failure"):
        env.run(until=20.0)
    # Clock failure handling already cleaned H1's registry before reraising.
    assert h1._pending_consumptions == []
    env.run(until=20.0)  # resume: H2's released waiter clock completes

    assert resumed["PH2"] == (10.0, {"SUP-DRESSING": 4})
    assert failures == {"PH1": (5.0, "injected delivery failure")}
    assert h1._pending_consumptions == []
    # No stock deducted for the failed demand; order remains pending.
    assert _state(h1) == (0, 10, 1, 0)
    assert [e for e in log if e.kind == "inventory_consumed" and e.hospital_id == "H1"] == []


def test_multiple_pending_consumers_all_failed_when_clock_raises():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    inv.review_and_order(inv.items["SUP-DRESSING"])  # delivery due @5

    def boom(entry):
        raise RuntimeError("injected delivery failure")

    inv._apply_delivery = boom
    failures = {}
    # Both consumers register at exactly t=5 (during the clock's drain,
    # before its delivery processing raises), so both are pending at failure.
    _recording_consumer(env, inv, "trauma", 5.0, "PA", failures)
    _recording_consumer(env, inv, "trauma", 5.0, "PB", failures)

    with pytest.raises(RuntimeError, match="injected delivery failure"):
        env.run(until=20.0)
    assert inv._pending_consumptions == []
    env.run(until=20.0)

    # Every affected consumer (not just the first) got the explicit failure
    # exactly once, delivered/resumed at the failure timestamp t=5.
    assert failures == {
        "PA": (5.0, "injected delivery failure"),
        "PB": (5.0, "injected delivery failure"),
    }
    assert inv._pending_consumptions == []
    assert _state(inv) == (0, 10, 1, 0)
    assert [e for e in log if e.kind == "inventory_consumed"] == []


def test_simultaneous_consumers_each_acknowledged_exactly_once():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=5, target_level=5, review_period=100.0,
               lead_time=1.0, consumption_by_service={"trauma": 3}),),
        log,
    )
    resumed = {}
    _async_consumer(env, inv, "trauma", 5.0, "PA", resumed)
    _async_consumer(env, inv, "trauma", 5.0, "PB", resumed)
    _async_consumer(env, inv, "trauma", 5.0, "PC", resumed)

    env.run(until=20.0)

    assert resumed == {
        "PA": (5.0, {"SUP-DRESSING": 3}),
        "PB": (5.0, {"SUP-DRESSING": 2}),
        "PC": (5.0, {"SUP-DRESSING": 0}),
    }
    assert inv._pending_consumptions == []
    consumed = [e for e in log if e.kind == "inventory_consumed"]
    assert [e.patient_id for e in consumed] == ["PA", "PB", "PC"]
    assert inv.items["SUP-DRESSING"].stockout_units == 1 + 3


def test_drain_waiter_wakeup_signalled_while_waiting_on_owner():
    # H1's clock owns the t=5 drain; H2's clock waits on H1's _drain_done.
    # A consumption registered for H2 during that wait must signal H2's own
    # _wakeup_event, be processed exactly once after H2 is released, and
    # leave H2 able to wait cleanly for a further registration.
    env = simpy.Environment()
    log = []
    cfg = _item(starting_on_hand=0, target_level=10, lead_time=5.0,
                consumption_by_service={"trauma": 4})
    h1 = HospitalInventory(env, "H1", (cfg,), log)
    h2 = HospitalInventory(env, "H2", (cfg,), log)
    h1.review_and_order(h1.items["SUP-DRESSING"])  # each: order 10 @0, due 5
    h2.review_and_order(h2.items["SUP-DRESSING"])

    resumed = {}
    _async_consumer(env, h2, "trauma", 5.0, "PH2", resumed)
    _async_consumer(env, h2, "trauma", 10.0, "PH2B", resumed)
    env.run(until=20.0)  # bounded horizon

    # H2's t=5 demand was fulfilled at t=5 (after its delivery), exactly
    # once, even though it registered while H2's clock waited on H1.
    assert resumed["PH2"] == (5.0, {"SUP-DRESSING": 4})
    consumed_h2 = [
        e for e in log
        if e.kind == "inventory_consumed" and e.hospital_id == "H2"
    ]
    assert [(e.time, e.patient_id, e.fulfilled_quantity) for e in consumed_h2] == [
        (5.0, "PH2", 4), (10.0, "PH2B", 4),
    ]
    h2_state = h2.items["SUP-DRESSING"]
    assert (h2_state.on_hand, h2_state.on_order) == (2, 0)  # 10 - 4 - 4
    assert h2._pending_consumptions == []
    # Subsequent registration at t=10 also resumed promptly (no yielding of
    # an already-processed generation stuck the clock), and the clock now
    # waits on a fresh, untriggered generation.
    assert resumed["PH2B"] == (10.0, {"SUP-DRESSING": 4})
    assert not h2._wakeup_event.triggered


def test_consumption_after_clock_failure_fails_immediately():
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    inv.review_and_order(inv.items["SUP-DRESSING"])  # delivery due @5

    def boom(entry):
        raise RuntimeError("injected delivery failure")

    inv._apply_delivery = boom
    with pytest.raises(RuntimeError, match="injected delivery failure"):
        env.run(until=20.0)
    assert inv._pending_consumptions == []

    # A request submitted after the coordinator died fails immediately
    # with the original exception -- never queued, never acknowledged.
    failures = {}
    _recording_consumer(env, inv, "trauma", 0.0, "LATE", failures)
    env.run(until=20.0)

    assert failures == {"LATE": (5.0, "injected delivery failure")}
    assert inv._pending_consumptions == []
    assert _state(inv) == (0, 10, 1, 0)  # stock untouched, order still pending
    assert [e for e in log if e.kind == "inventory_consumed"] == []


def test_already_admitted_consumption_not_failed_by_later_clock_failure():
    # PA is admitted+applied at t=5 (ack done). The clock later dies at
    # t=11 applying a second delivery while PB is pending there: PB gets
    # the failure, PA's completed consumption is not failed or replayed.
    env = simpy.Environment()
    log = []
    inv = HospitalInventory(
        env, "H1",
        (_item(starting_on_hand=0, target_level=10, lead_time=5.0,
               consumption_by_service={"trauma": 4}),),
        log,
    )
    inv.review_and_order(inv.items["SUP-DRESSING"])  # order 10@0, due 5

    original_apply = inv._apply_delivery
    calls = {"n": 0}

    def flaky_apply(entry):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("injected delivery failure")
        return original_apply(entry)

    inv._apply_delivery = flaky_apply

    def second_order():
        yield env.timeout(6.0)
        inv.review_and_order(inv.items["SUP-DRESSING"])  # order 4@6, due 11

    env.process(second_order())
    resumed, failures = {}, {}
    _async_consumer(env, inv, "trauma", 5.0, "PA", resumed)
    _recording_consumer(env, inv, "trauma", 11.0, "PB", failures)

    with pytest.raises(RuntimeError, match="injected delivery failure"):
        env.run(until=20.0)
    env.run(until=20.0)

    assert resumed["PA"] == (5.0, {"SUP-DRESSING": 4})
    assert failures == {"PB": (11.0, "injected delivery failure")}
    assert [e.patient_id for e in log if e.kind == "inventory_consumed"] == ["PA"]
    # on_hand: 10 delivered@5 - 4 consumed@5 = 6; second order still pending.
    assert _state(inv) == (6, 4, 2, 0)
    assert inv._pending_consumptions == []
