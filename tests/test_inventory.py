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
