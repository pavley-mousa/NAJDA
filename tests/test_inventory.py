import simpy

from config import InventoryItemConfig
from inventory import HospitalInventory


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
