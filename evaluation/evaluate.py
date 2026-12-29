"""
Evaluation of every policy on every scenario + held-out random test days.

    python -m evaluation.evaluate

Writes results/evaluation_results.json and results/evaluation_scenarios.csv.
Every number comes from actually running SmartGridSimulation; nothing is
typed in by hand. The dashboard's Research Analytics page reads these files
and can also re-run any comparison live.
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime
from typing import Dict, List

import numpy as np

from agents.registry import POLICIES, make_policy
from config.settings import SimConfig
from core.scenarios import SCENARIOS, apply_scenario
from core.simulation import SmartGridSimulation
from training.marl_env import random_config

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
METRICS = ["community_net_cost_inr", "cost_adjusted_inr", "community_saving_inr", "grid_import_kwh",
           "grid_export_kwh", "p2p_traded_kwh", "grid_dependency_pct", "self_sufficiency_pct",
           "renewable_utilisation_pct", "peak_grid_import_kw", "batt_discharge_kwh", "trades"]


def run_once(cfg: SimConfig) -> Dict:
    sim = SmartGridSimulation(cfg)
    sim.run()
    s = sim.summary()
    s["policy_used"] = sim.policy.name
    s["policy_status"] = sim.policy.status
    return s


def compare_p2p(cfg: SimConfig) -> Dict[str, Dict]:
    """Run the SAME day twice: P2P on vs P2P off."""
    return {"p2p_on": run_once(cfg.copy(p2p_enabled=True)),
            "p2p_off": run_once(cfg.copy(p2p_enabled=False))}


def evaluate_all(test_days: int = 20, verbose: bool = True) -> Dict:
    out = {"generated_at": datetime.now().isoformat(timespec="seconds"),
           "note": "All values produced by running the simulator; synthetic profiles; virtual INR.",
           "scenarios": {}, "random_test_days": {}, "p2p_comparison": {}}
    for pol in POLICIES:
        out["scenarios"][pol] = {}
        for sc in SCENARIOS:
            cfg = apply_scenario(SimConfig(policy=pol, blockchain_enabled=False), sc)
            out["scenarios"][pol][sc] = run_once(cfg)
        # held-out test days (seeds never used in training: training rng is separate)
        rng = np.random.default_rng(2024)
        rows = []
        for _ in range(test_days):
            cfg = random_config(rng).copy(policy=pol, p2p_enabled=True)
            rows.append(run_once(cfg))
        out["random_test_days"][pol] = {
            m: {"mean": float(np.mean([r[m] for r in rows])), "std": float(np.std([r[m] for r in rows]))}
            for m in METRICS}
        out["random_test_days"][pol]["policy_used"] = rows[0]["policy_used"]
        cmp = compare_p2p(apply_scenario(SimConfig(policy=pol, blockchain_enabled=False), "sunny"))
        out["p2p_comparison"][pol] = cmp
        if verbose:
            print(f"{pol:14s} test-day mean cost (adj.) = "
                  f"INR {out['random_test_days'][pol]['cost_adjusted_inr']['mean']:.1f}  "
                  f"[{rows[0]['policy_used']}]")
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "evaluation_results.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    with open(os.path.join(RESULTS, "evaluation_scenarios.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["policy", "scenario"] + METRICS)
        for pol, scs in out["scenarios"].items():
            for sc, s in scs.items():
                w.writerow([pol, sc] + [round(s[m], 3) for m in METRICS])
    return out


def load_results():
    p = os.path.join(RESULTS, "evaluation_results.json")
    if not os.path.exists(p):
        return None
    with open(p) as fh:
        return json.load(fh)


if __name__ == "__main__":
    evaluate_all()
