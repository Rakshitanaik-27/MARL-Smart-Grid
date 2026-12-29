"""
MAPPO: Multi-Agent Proximal Policy Optimisation (CTDE).

* Centralised Training: a critic V(s_global) sees community-wide information
  (all houses' observations aggregated) and the shared TEAM reward.
* Decentralised Execution: at run time each house uses only its OWN local
  observation and the shared actor network pi(a | o_i). Parameter sharing is
  used (one actor for all houses), as in the original MAPPO paper
  (Yu et al., 2022), so the model works for any number of houses because
  house-specific information (PV size, battery size) is in the observation.

Actor : MLP 16 -> 64 -> 64 -> 5 (softmax)
Critic: MLP 36 -> 64 -> 64 -> 1
"""
from __future__ import annotations

import json
import os
from typing import Dict, List

import numpy as np

from agents.baselines import BasePolicy
from agents.nn import MLP, softmax
from core.actions import N_ACTIONS
from core.observation import OBS_DIM, STATE_DIM

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
MAPPO_PATH = os.path.join(MODEL_DIR, "mappo_actor_critic.npz")
MAPPO_META = os.path.join(MODEL_DIR, "mappo_meta.json")
HIDDEN = 64


def make_nets(seed: int = 0):
    rng = np.random.default_rng(seed)
    actor = MLP([OBS_DIM, HIDDEN, HIDDEN, N_ACTIONS], rng, out_scale=0.01)
    critic = MLP([STATE_DIM, HIDDEN, HIDDEN, 1], rng, out_scale=1.0)
    return actor, critic


def save(actor: MLP, critic: MLP, path: str = MAPPO_PATH):
    d = {f"actor_{k}": v for k, v in actor.state_dict().items()}
    d.update({f"critic_{k}": v for k, v in critic.state_dict().items()})
    np.savez(path, **d)


def load(path: str = MAPPO_PATH):
    actor, critic = make_nets()
    data = np.load(path)
    actor.load_state_dict({k[6:]: data[k] for k in data.files if k.startswith("actor_")})
    critic.load_state_dict({k[7:]: data[k] for k in data.files if k.startswith("critic_")})
    return actor, critic


class MAPPOPolicy(BasePolicy):
    key, name, kind = "mappo", "MAPPO (centralised critic, shared actor)", "marl"

    def __init__(self, actor: MLP | None = None, stochastic: bool = False,
                 rng: np.random.Generator | None = None):
        self.stochastic = stochastic
        self.rng = rng or np.random.default_rng(0)
        self.meta = {}
        if actor is not None:
            self.actor, self.status = actor, "training"
        elif os.path.exists(MAPPO_PATH):
            self.actor, self.critic = load()
            self.status = "ready"
            if os.path.exists(MAPPO_META):
                with open(MAPPO_META) as fh:
                    self.meta = json.load(fh)
            self.status_message = (f"Loaded trained checkpoint models/mappo_actor_critic.npz "
                                   f"({self.meta.get('iterations', '?')} PPO iterations).")
        else:
            self.actor = None
            self.status = "missing"
            self.status_message = "Checkpoint models/mappo_actor_critic.npz not found."

    def probs(self, obs: np.ndarray) -> np.ndarray:
        logits, _ = self.actor.forward(obs)
        return softmax(logits)

    def act(self, obs, obs_dicts: List[Dict]):
        p = self.probs(obs)
        if self.stochastic:
            acts = [int(self.rng.choice(N_ACTIONS, p=pi)) for pi in p]
            how = "sampled from pi (training)"
        else:
            acts = [int(np.argmax(pi)) for pi in p]
            how = "greedy argmax pi(a|o)"
        det = [{"action_probabilities": [round(float(x), 3) for x in pi], "selection": how} for pi in p]
        return acts, det
