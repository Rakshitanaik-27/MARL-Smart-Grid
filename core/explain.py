"""
Plain-English explanation of an agent's decision, generated from the REAL
observation and the REAL resulting energy flows (not a canned message).
"""
from __future__ import annotations

from core.actions import Action, ACTION_LABELS


def explain(house, obs: dict, action: int) -> str:
    f = house.flows
    a = Action(action)
    parts = [f"Observed solar {obs['solar_kwh']:.2f} kWh vs demand {obs['demand_kwh']:.2f} kWh "
             f"({'surplus' if obs['surplus_kwh'] > 0 else 'deficit'} "
             f"{max(obs['surplus_kwh'], obs['deficit_kwh']):.2f} kWh), battery {obs['soc']*100:.0f}% SOC, "
             f"{obs['tariff_band']} tariff INR {obs['grid_price']:.2f}/kWh."]
    parts.append(f"Chose '{ACTION_LABELS[a]}'.")
    res = []
    if f.batt_charge_from_solar > 1e-6:
        res.append(f"stored {f.batt_charge_from_solar:.2f} kWh of solar")
    if f.batt_charge_from_grid > 1e-6:
        res.append(f"charged {f.batt_charge_from_grid:.2f} kWh from grid at INR {obs['grid_price']:.2f}")
    if f.batt_discharge_to_load > 1e-6:
        res.append(f"discharged {f.batt_discharge_to_load:.2f} kWh to own load")
    if f.batt_discharge_to_p2p > 1e-6:
        res.append(f"discharged {f.batt_discharge_to_p2p:.2f} kWh for P2P sale")
    if f.p2p_sold_sent > 1e-6:
        res.append(f"sold {f.p2p_sold_sent:.2f} kWh on P2P")
    if f.p2p_bought_received > 1e-6:
        res.append(f"bought {f.p2p_bought_received:.2f} kWh on P2P")
    if f.grid_import_load > 1e-6:
        res.append(f"imported {f.grid_import_load:.2f} kWh from grid for load")
    if f.grid_export > 1e-6:
        res.append(f"exported {f.grid_export:.2f} kWh to grid")
    if f.curtailed > 1e-6:
        res.append(f"curtailed {f.curtailed:.2f} kWh")
    if a in (Action.SELF_SUFFICIENT, Action.DISCHARGE_SELL) and obs["deficit_kwh"] > 0 \
            and f.batt_discharge_to_load < 1e-6:
        res.append("battery at minimum SOC or power limit, so it could not discharge")
    if a in (Action.STORE_SURPLUS, Action.GRID_CHARGE, Action.SELF_SUFFICIENT) and \
            obs["surplus_kwh"] > 0 and f.batt_charge < 1e-6:
        res.append("battery full, so surplus went to market/grid")
    parts.append("Result: " + (", ".join(res) if res else "no energy exchange needed") + ".")
    return " ".join(parts)
