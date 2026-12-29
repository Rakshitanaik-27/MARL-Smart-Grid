"""
Policy registry. Creates the requested policy and, if a MARL checkpoint is
missing, returns a CLEARLY LABELLED rule-based fallback instead of pretending.
"""
from __future__ import annotations

from agents.baselines import NoBatteryPolicy, RuleBasedPolicy, TouHeuristicPolicy

POLICIES = {
    "mappo": "MAPPO (trained MARL)",
    "iql": "IQL (trained MARL)",
    "tou_heuristic": "Time-of-use expert heuristic (baseline)",
    "rule_based": "Rule-based self-consumption (baseline)",
    "no_battery": "No battery (baseline)",
}


class FallbackPolicy(RuleBasedPolicy):
    """Wraps the rule-based policy and says loudly why it is being used."""

    def __init__(self, wanted_key: str, reason: str):
        self.key = "fallback_rule_based"
        self.name = f"FALLBACK rule-based (requested {wanted_key.upper()} unavailable)"
        self.status = "fallback"
        self.status_message = reason + " Running clearly-labelled rule-based simulation mode instead. " \
                                       "Train with:  python -m training.train_all"
        self.wanted = wanted_key


def make_policy(key: str, cfg):
    if key == "no_battery":
        return NoBatteryPolicy()
    if key == "rule_based":
        return RuleBasedPolicy()
    if key == "tou_heuristic":
        return TouHeuristicPolicy()
    if key == "iql":
        from agents.iql import IQLPolicy
        p = IQLPolicy(cfg.n_houses)
        return p if p.status == "ready" else FallbackPolicy("iql", p.status_message)
    if key == "mappo":
        from agents.mappo import MAPPOPolicy
        p = MAPPOPolicy()
        return p if p.status == "ready" else FallbackPolicy("mappo", p.status_message)
    raise ValueError(f"Unknown policy {key}")


def checkpoint_status():
    from agents.iql import IQLPolicy
    from agents.mappo import MAPPOPolicy
    return {"iql": IQLPolicy(6).info() | {"meta": IQLPolicy(6).meta},
            "mappo": MAPPOPolicy().info() | {"meta": MAPPOPolicy().meta}}
