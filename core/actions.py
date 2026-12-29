"""
Discrete action space shared by every household agent (rule-based or MARL).

An action is a *battery / trading strategy for one 15-minute step*. The
physics engine (core.energy_management) then turns that strategy into exact
kWh flows that respect every battery and energy limit, so an agent can never
"cheat" physics: e.g. DISCHARGE_SELL with an empty battery simply sells 0 kWh.
"""
from enum import IntEnum


class Action(IntEnum):
    IDLE_SELL = 0        # battery idle; surplus -> P2P -> grid export; deficit -> P2P -> grid
    STORE_SURPLUS = 1    # surplus charges battery first; deficit bought (battery kept for later)
    GRID_CHARGE = 2      # like STORE_SURPLUS + top the battery up from the grid (tariff arbitrage)
    SELF_SUFFICIENT = 3  # surplus -> battery, deficit <- battery (classic self-consumption)
    DISCHARGE_SELL = 4   # battery covers own deficit AND offers remaining stored energy on P2P


N_ACTIONS = len(Action)

ACTION_LABELS = {
    Action.IDLE_SELL: "Idle battery / sell surplus",
    Action.STORE_SURPLUS: "Store surplus in battery",
    Action.GRID_CHARGE: "Charge battery from grid",
    Action.SELF_SUFFICIENT: "Self-consume (charge surplus, discharge deficit)",
    Action.DISCHARGE_SELL: "Discharge battery & sell on P2P",
}

ACTION_SHORT = {
    Action.IDLE_SELL: "IDLE/SELL",
    Action.STORE_SURPLUS: "STORE",
    Action.GRID_CHARGE: "GRID-CHG",
    Action.SELF_SUFFICIENT: "SELF",
    Action.DISCHARGE_SELL: "DISCH/SELL",
}
