"""Battery physics and per-house energy management (conservation, limits)."""
import itertools

import numpy as np
import pytest

from core.actions import Action
from core.battery import Battery
from core.energy_management import post_market, pre_market
from core.household import Household
from core.profiles import ARCHETYPES

DT = 0.25


def make_battery(stored=5.0):
    return Battery(10.0, 3.0, 0.1, 0.95, 0.95, 0.95, stored_kwh=stored)


def test_battery_respects_capacity_and_power():
    b = make_battery(9.4)
    b.reset_step()
    e = b.charge(5.0, DT)
    assert e <= 3.0 * DT + 1e-12                      # power limit 0.75 kWh per step
    assert b.stored_kwh <= 0.95 * 10 + 1e-9           # never above soc_max
    b.reset_step()
    b.stored_kwh = 1.2
    out = b.discharge(5.0, DT)
    assert b.stored_kwh >= 0.1 * 10 - 1e-9             # never below soc_min
    assert out <= (1.2 - 1.0) * 0.95 + 1e-9


def test_battery_efficiency_losses():
    b = make_battery(5.0)
    b.reset_step()
    b.charge(0.5, DT)
    assert b.stored_kwh == pytest.approx(5.0 + 0.5 * 0.95)
    assert b.step_loss == pytest.approx(0.5 * 0.05)
    b.reset_step()
    before = b.stored_kwh
    out = b.discharge(0.4, DT)
    assert before - b.stored_kwh == pytest.approx(out / 0.95)


def test_battery_negative_requests_do_nothing():
    b = make_battery(5.0)
    b.reset_step()
    assert b.charge(-1.0, DT) == 0.0
    assert b.discharge(-1.0, DT) == 0.0
    assert b.stored_kwh == 5.0


@pytest.mark.parametrize("action", list(Action))
def test_house_energy_conserved_for_every_action(action):
    rng = np.random.default_rng(0)
    for _ in range(200):
        h = Household("H1", 0, ARCHETYPES[0], make_battery(float(rng.uniform(1, 9.5))))
        solar, demand = float(rng.uniform(0, 1.5)), float(rng.uniform(0, 1.5))
        f = pre_market(h, solar, demand, int(action), DT, True)
        sold = float(rng.uniform(0, 1)) * f.p2p_offer
        bought = float(rng.uniform(0, 1)) * f.p2p_request
        f = post_market(h, sold, bought, DT, True)
        assert abs(f.balance_error()) < 1e-9
        for k, v in f.to_dict().items():
            if isinstance(v, float):
                assert v >= -1e-12, f"negative {k}"
        assert not (f.p2p_offer > 0 and f.p2p_request > 0), "house is both buyer and seller"
        assert 0.1 - 1e-9 <= h.battery.soc <= 0.95 + 1e-9


def test_cannot_sell_more_than_offered():
    h = Household("H1", 0, ARCHETYPES[0], make_battery())
    f = pre_market(h, 1.0, 0.2, int(Action.IDLE_SELL), DT, True)
    assert f.p2p_offer == pytest.approx(0.8)
    with pytest.raises(ValueError):
        post_market(h, 0.9, 0.0, DT, True)


def test_cannot_buy_more_than_remaining_demand():
    h = Household("H2", 1, ARCHETYPES[1], make_battery())
    f = pre_market(h, 0.1, 0.6, int(Action.IDLE_SELL), DT, True)
    assert f.p2p_request == pytest.approx(0.5)
    with pytest.raises(ValueError):
        post_market(h, 0.0, 0.6, DT, True)


def test_example_house_lifecycle_from_brief():
    """H1: solar 5, demand 2 -> surplus 3.  H2: solar 1, demand 3 -> deficit 2 (energy per step)."""
    big = Battery(10, 100, 0.1, 0.95, 0.95, 0.95, stored_kwh=9.5)   # full battery, cannot absorb more
    h1 = Household("H1", 0, ARCHETYPES[0], big)
    f1 = pre_market(h1, 5.0, 2.0, int(Action.IDLE_SELL), DT, True)
    assert f1.surplus_before_market == pytest.approx(3.0) and f1.p2p_offer == pytest.approx(3.0)
    h2 = Household("H2", 1, ARCHETYPES[1], Battery(5, 2.5, 0.1, 0.95, 0.95, 0.95, stored_kwh=0.5))
    f2 = pre_market(h2, 1.0, 3.0, int(Action.IDLE_SELL), DT, True)
    assert f2.deficit_before_market == pytest.approx(2.0) and f2.p2p_request == pytest.approx(2.0)


def test_discharge_sell_only_discharges_what_is_sold():
    h = Household("H1", 0, ARCHETYPES[0], make_battery(8.0))
    f = pre_market(h, 0.0, 0.0, int(Action.DISCHARGE_SELL), DT, True)
    assert f.p2p_offer > 0
    stored = h.battery.stored_kwh
    f = post_market(h, 0.0, 0.0, DT, True)           # nothing sold
    assert h.battery.stored_kwh == pytest.approx(stored)
    assert f.batt_discharge == 0.0
