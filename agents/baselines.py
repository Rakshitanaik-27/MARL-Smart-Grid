"""
Non-learning baseline policies (used for comparison and as an honest
fallback when a MARL checkpoint is missing).
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np

from core.actions import Action


class BasePolicy:
    key = "base"
    name = "Base"
    kind = "baseline"            # baseline | marl
    status = "ready"             # ready | missing | fallback
    status_message = ""

    def act(self, obs: np.ndarray, obs_dicts: List[Dict]):
        raise NotImplementedError

    def info(self) -> Dict:
        return {"key": self.key, "name": self.name, "kind": self.kind,
                "status": self.status, "message": self.status_message}


class NoBatteryPolicy(BasePolicy):
    key, name = "no_battery", "No battery (batteries idle)"
    status_message = "Batteries never used. Shows the value of storage by comparison."

    def act(self, obs, obs_dicts):
        return [int(Action.IDLE_SELL)] * len(obs_dicts), \
               [{"rule": "always IDLE_SELL"} for _ in obs_dicts]


class RuleBasedPolicy(BasePolicy):
    key, name = "rule_based", "Rule-based self-consumption"
    status_message = "Classic home-battery logic: store any surplus, discharge for any deficit."

    def act(self, obs, obs_dicts):
        return [int(Action.SELF_SUFFICIENT)] * len(obs_dicts), \
               [{"rule": "surplus -> battery, deficit <- battery"} for _ in obs_dicts]


class TouHeuristicPolicy(BasePolicy):
    key, name = "tou_heuristic", "Time-of-use expert heuristic"
    status_message = ("Hand-written expert rules: charge from grid off-peak, keep battery for "
                      "the evening peak, sell stored energy at peak when nearly full.")

    def act(self, obs, obs_dicts):
        acts, det = [], []
        for o in obs_dicts:
            band, soc, h = o["tariff_band"], o["soc"], o["hour"]
            if band == "off-peak" and soc < 0.6:
                a, why = Action.GRID_CHARGE, "off-peak and SOC < 60% -> grid charge"
            elif band == "peak":
                a, why = (Action.DISCHARGE_SELL, "peak and SOC > 60% -> discharge & sell") if soc > 0.6 \
                    else (Action.SELF_SUFFICIENT, "peak -> cover own deficit from battery")
            elif band == "normal" and 6 <= h < 18:
                a, why = Action.STORE_SURPLUS, "daytime -> save battery for the peak"
            else:
                a, why = Action.SELF_SUFFICIENT, "default self-consumption"
            acts.append(int(a))
            det.append({"rule": why})
        return acts, det
