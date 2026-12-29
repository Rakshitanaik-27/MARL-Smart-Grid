"""
Energy management lifecycle of ONE household for ONE time step.

The lifecycle is split in two phases around the P2P market:

PRE-MARKET  (pre_market)
  1. Solar serves the household load directly (self-consumption).
  2. The agent's action decides what the battery does with surplus / deficit.
  3. The house computes its P2P *offer* (sell) or *request* (buy).

MARKET      (core.p2p_market)  -> matched trades

POST-MARKET (post_market)
  4. Sold energy is taken from solar surplus first, then from the battery.
  5. Unsold surplus -> grid export (or curtailment if export is disabled).
  6. Unmet deficit -> grid import (the main grid is the fallback supplier).
"""
from __future__ import annotations

from core.actions import Action
from core.household import Household, StepFlows

EPS = 1e-9


def pre_market(house: Household, solar: float, demand: float, action: int,
               dt: float, p2p_enabled: bool) -> StepFlows:
    b = house.battery
    b.reset_step()
    f = StepFlows(solar=solar, demand=demand, soc_start=b.soc)
    act = Action(action)
    house.action = int(act)

    # 1. direct self-consumption
    f.self_consumed = min(solar, demand)
    surplus = solar - f.self_consumed
    deficit = demand - f.self_consumed
    f.surplus_before_market = surplus
    f.deficit_before_market = deficit

    # 2. battery strategy
    if act in (Action.STORE_SURPLUS, Action.GRID_CHARGE, Action.SELF_SUFFICIENT):
        c = b.charge(surplus, dt)
        f.batt_charge_from_solar = c
        surplus -= c
    if act in (Action.SELF_SUFFICIENT, Action.DISCHARGE_SELL):
        d = b.discharge(deficit, dt)
        f.batt_discharge_to_load = d
        deficit -= d
    if act == Action.GRID_CHARGE:
        g = b.charge(b.charge_headroom(dt), dt)
        f.batt_charge_from_grid = g

    # 3. market offer / request (a house is never both buyer and seller)
    offer = surplus
    if act == Action.DISCHARGE_SELL and deficit <= EPS:
        offer += b.discharge_available(dt)  # promised, discharged only if sold
    if p2p_enabled:
        f.p2p_offer = offer if offer > EPS else 0.0
        f.p2p_request = deficit if deficit > EPS else 0.0
    # keep un-offered quantities on the flow object for post-market
    f._surplus_left = surplus   # type: ignore[attr-defined]
    f._deficit_left = deficit   # type: ignore[attr-defined]
    house.flows = f
    return f


def post_market(house: Household, sold_sent: float, bought_received: float,
                dt: float, allow_export: bool) -> StepFlows:
    f = house.flows
    b = house.battery
    surplus = f._surplus_left   # type: ignore[attr-defined]
    deficit = f._deficit_left   # type: ignore[attr-defined]

    if sold_sent > f.p2p_offer + 1e-7:
        raise ValueError(f"{house.hid}: sold {sold_sent} > offered {f.p2p_offer}")
    if bought_received > f.p2p_request + 1e-7:
        raise ValueError(f"{house.hid}: bought {bought_received} > requested {f.p2p_request}")

    # 4. deliver sold energy: solar surplus first, then battery
    from_surplus = min(sold_sent, surplus)
    surplus -= from_surplus
    from_batt_needed = sold_sent - from_surplus
    if from_batt_needed > EPS:
        got = b.discharge(from_batt_needed, dt)
        if got + 1e-7 < from_batt_needed:
            raise ValueError(f"{house.hid}: battery could not deliver promised P2P energy")
        f.batt_discharge_to_p2p = got
    f.p2p_sold_sent = sold_sent

    # 5. leftover surplus
    if surplus > EPS:
        if allow_export:
            f.grid_export = surplus
        else:
            f.curtailed = surplus

    # 6. bought energy + grid fallback
    f.p2p_bought_received = bought_received
    deficit -= bought_received
    f.grid_import_load = max(0.0, deficit)
    f.grid_import_batt = f.batt_charge_from_grid
    f.batt_loss = b.step_loss
    f.soc_end = b.soc

    if f.p2p_sold_sent > EPS:
        house.role = "seller"
    elif f.p2p_bought_received > EPS:
        house.role = "buyer"
    elif f.grid_import_load > EPS:
        house.role = "grid import"
    elif f.grid_export > EPS or f.curtailed > EPS:
        house.role = "exporting"
    elif f.batt_discharge > EPS:
        house.role = "on battery"
    elif f.batt_charge > EPS:
        house.role = "storing"
    else:
        house.role = "balanced"
    del f._surplus_left, f._deficit_left  # type: ignore[attr-defined]
    return f
