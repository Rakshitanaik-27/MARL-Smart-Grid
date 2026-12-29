"""
Train Independent Q-Learning agents.

    python -m training.train_iql --episodes 3000

Saves models/iql_qtables.npz, models/iql_meta.json and results/iql_training_log.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import time
from datetime import datetime

import numpy as np

from agents.iql import IQL_META, IQL_PATH, discretise, new_q
from core.actions import N_ACTIONS
from training.marl_env import MARLEnv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def train(episodes=24000, alpha=0.2, gamma=0.99, eps_start=1.0, eps_end=0.02, seed=3,
          n_houses=6, verbose=True):
    rng = np.random.default_rng(seed)
    env = MARLEnv(rng, n_houses)
    q = new_q(n_houses)
    visits = np.zeros_like(q)
    log = []
    t0 = time.time()
    for ep in range(episodes):
        eps = max(eps_end, eps_start - (eps_start - eps_end) * ep / (0.7 * episodes))
        obs, od = env.reset()
        states = [discretise(o) for o in od]
        ep_r, ep_cost = 0.0, 0.0
        while True:
            acts = []
            for i, s in enumerate(states):
                if rng.random() < eps:
                    acts.append(int(rng.integers(N_ACTIONS)))
                else:
                    acts.append(int(np.argmax(q[i, s])))
            nxt, r, done, rec = env.step(acts)
            ep_r += r.sum()
            ep_cost += sum(c["net_cost"] for c in rec.costs.values())
            ns = None if done else [discretise(o) for o in nxt[1]]
            for i, s in enumerate(states):
                visits[i, s, acts[i]] += 1
                lr = max(0.02, alpha / visits[i, s, acts[i]] ** 0.3)   # visit-count decaying step size
                target = r[i] if done else r[i] + gamma * q[i, ns[i]].max()
                q[i, s, acts[i]] += lr * (target - q[i, s, acts[i]])
            if done:
                break
            states = ns
        log.append({"episode": ep + 1, "epsilon": round(eps, 4), "team_reward": round(ep_r, 3),
                    "net_cost_inr": round(ep_cost, 3)})
        if verbose and (ep + 1) % 250 == 0:
            recent = np.mean([l["team_reward"] for l in log[-250:]])
            print(f"[IQL] episode {ep+1}/{episodes} eps={eps:.2f} mean team reward(last 250)={recent:.1f} "
                  f"({time.time()-t0:.0f}s)")
    os.makedirs(os.path.dirname(IQL_PATH), exist_ok=True)
    np.savez(IQL_PATH, q=q)
    meta = {"algorithm": "IQL", "episodes": episodes, "alpha": f"max(0.02, {alpha}/visits^0.3)", "gamma": gamma,
            "eps_start": eps_start, "eps_end": eps_end, "seed": seed, "n_houses": n_houses,
            "states": int(q.shape[1]), "actions": int(q.shape[2]),
            "states_visited_pct": float((np.abs(q).sum(axis=2) > 0).mean() * 100),
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "train_seconds": round(time.time() - t0, 1)}
    with open(IQL_META, "w") as fh:
        json.dump(meta, fh, indent=2)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    with open(os.path.join(ROOT, "results", "iql_training_log.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(log[0]))
        w.writeheader()
        w.writerows(log)
    return q, meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", type=int, default=24000)
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()
    train(a.episodes, seed=a.seed)
