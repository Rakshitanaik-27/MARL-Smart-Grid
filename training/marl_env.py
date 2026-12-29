"""
Training environment wrapper.

It reuses EXACTLY the same SmartGridSimulation used by the dashboard, so the
agents are trained on the same physics, market and settlement code they are
evaluated and demonstrated on. Each training episode randomises the day
(solar level, demand level, initial battery SOC, random seed) so the agents
learn a general strategy rather than memorising one day.
"""
from __future__ import annotations

import numpy as np

from agents.baselines import RuleBasedPolicy
from config.settings import SimConfig
from core.observation import build_observations
from core.simulation import SmartGridSimulation


def random_config(rng: np.random.Generator, n_houses: int = 6) -> SimConfig:
    return SimConfig(
        n_houses=n_houses,
        seed=int(rng.integers(1_000_000)),
        solar_scale=float(rng.uniform(0.3, 1.1)),
        cloud_variability=float(rng.uniform(0.0, 0.3)),
        demand_scale=float(rng.uniform(0.6, 1.6)),
        initial_soc=float(rng.uniform(0.1, 0.9)),
        battery_scale=float(rng.choice([0.4, 1.0, 1.0, 1.0])),
        p2p_enabled=bool(rng.random() < 0.85),
        blockchain_enabled=False,          # ledger not needed for learning; speeds training
        start_step=0,
    )


class MARLEnv:
    def __init__(self, rng: np.random.Generator, n_houses: int = 6):
        self.rng = rng
        self.n = n_houses
        self.sim = None

    def reset(self):
        cfg = random_config(self.rng, self.n)
        self.sim = SmartGridSimulation(cfg, policy=RuleBasedPolicy())
        return build_observations(self.sim)

    def step(self, actions):
        rec = self.sim.step(list(actions))
        rewards = np.array([rec.rewards[h] for h in self.sim.ids])
        done = self.sim.done
        nxt = None if done else build_observations(self.sim)
        return nxt, rewards, done, rec
