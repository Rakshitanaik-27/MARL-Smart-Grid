"""
Independent Q-Learning (IQL) household agents.

Each house has its OWN Q-table Q_i(s, a) and learns only from its OWN reward,
treating the other houses as part of the environment (that is what makes it
"independent" and fully decentralised).

State discretisation (300 states):
    hour bin   : 12 bins of 2 h
    SOC bin    : 5 bins of 20 %
    net bin    : 5 bins of (solar - demand) in kW:
                 < -1.5 | -1.5..-0.3 | -0.3..0.3 | 0.3..1.5 | > 1.5
Update rule (Watkins Q-learning):
    Q(s,a) <- Q(s,a) + alpha * (r + gamma * max_a' Q(s',a') - Q(s,a))
"""
from __future__ import annotations

import json
import os
from typing import Dict, List

import numpy as np

from agents.baselines import BasePolicy
from core.actions import N_ACTIONS

N_HOUR, N_SOC, N_NET = 12, 5, 5
N_STATES = N_HOUR * N_SOC * N_NET
NET_EDGES = [-1.5, -0.3, 0.3, 1.5]
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
IQL_PATH = os.path.join(MODEL_DIR, "iql_qtables.npz")
IQL_META = os.path.join(MODEL_DIR, "iql_meta.json")


def discretise(o: Dict, dt: float = 0.25) -> int:
    hb = min(N_HOUR - 1, int(o["hour"] // 2))
    sb = min(N_SOC - 1, max(0, int(o["soc"] * N_SOC)))
    net_kw = (o["solar_kwh"] - o["demand_kwh"]) / dt
    nb = int(np.searchsorted(NET_EDGES, net_kw))
    return (hb * N_SOC + sb) * N_NET + nb


class IQLPolicy(BasePolicy):
    key, name, kind = "iql", "IQL (Independent Q-Learning)", "marl"

    def __init__(self, n_houses: int, q: np.ndarray | None = None, explore_eps: float = 0.0,
                 rng: np.random.Generator | None = None):
        self.n = n_houses
        self.rng = rng or np.random.default_rng(0)
        self.eps = explore_eps
        self.meta = {}
        if q is not None:
            self.q = q
            self.status = "training"
        elif os.path.exists(IQL_PATH):
            self.q = np.load(IQL_PATH)["q"]
            self.status = "ready"
            if os.path.exists(IQL_META):
                with open(IQL_META) as fh:
                    self.meta = json.load(fh)
            self.status_message = (f"Loaded trained checkpoint models/iql_qtables.npz "
                                   f"({self.meta.get('episodes', '?')} training episodes).")
        else:
            self.q = None
            self.status = "missing"
            self.status_message = "Checkpoint models/iql_qtables.npz not found."

    def table_for(self, i: int) -> np.ndarray:
        return self.q[i % self.q.shape[0]]

    def act(self, obs, obs_dicts: List[Dict]):
        acts, det = [], []
        for i, o in enumerate(obs_dicts):
            s = discretise(o)
            qv = self.table_for(i)[s]
            if self.eps > 0 and self.rng.random() < self.eps:
                a, how = int(self.rng.integers(N_ACTIONS)), "exploration (training only)"
            else:
                a, how = int(np.argmax(qv)), "greedy argmax Q"
            acts.append(a)
            det.append({"state_id": int(s), "q_values": [round(float(x), 3) for x in qv],
                        "selection": how})
        return acts, det


def new_q(n_houses: int) -> np.ndarray:
    return np.zeros((n_houses, N_STATES, N_ACTIONS))
