"""
Train MAPPO (shared actor + centralised critic) with PPO-clip and GAE.

    python -m training.train_mappo --iterations 200

Saves models/mappo_actor_critic.npz, models/mappo_meta.json and
results/mappo_training_log.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import time
from datetime import datetime

import numpy as np

from agents.mappo import MAPPO_META, MAPPO_PATH, make_nets, save
from agents.nn import Adam, softmax
from core.actions import N_ACTIONS
from core.observation import global_state
from training.marl_env import MARLEnv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REWARD_SCALE = 0.1
INDIV_WEIGHT = 0.7   # reward = 0.7 * own reward + 0.3 * community mean (cooperative shaping)


def collect(env, actor, critic, rng, episodes):
    O, S, A, LP, R, V, D = [], [], [], [], [], [], []
    ep_rewards, ep_costs = [], []
    for _ in range(episodes):
        obs, _ = env.reset()
        ep_r, ep_c = 0.0, 0.0
        while True:
            st = global_state(obs)
            logits, _ = actor.forward(obs)
            p = softmax(logits)
            a = np.array([rng.choice(N_ACTIONS, p=pi) for pi in p])
            v, _ = critic.forward(st)
            nxt, r, done, rec = env.step(a)
            team = (INDIV_WEIGHT * r + (1 - INDIV_WEIGHT) * r.mean()) * REWARD_SCALE
            O.append(obs); S.append(st); A.append(a)
            LP.append(np.log(p[np.arange(len(a)), a] + 1e-12)); R.append(team)
            V.append(v[:, 0]); D.append(done)
            ep_r += r.sum(); ep_c += sum(c["net_cost"] for c in rec.costs.values())
            if done:
                break
            obs = nxt[0]
        ep_rewards.append(ep_r); ep_costs.append(ep_c)
    return O, S, A, LP, R, V, D, ep_rewards, ep_costs


def gae(R, V, D, gamma=0.99, lam=0.95):
    T = len(R)
    adv = [None] * T
    last = np.zeros_like(R[0])
    for t in reversed(range(T)):
        nv = np.zeros_like(V[t]) if D[t] else V[t + 1]
        delta = R[t] + gamma * nv - V[t]
        last = delta + gamma * lam * (0 if D[t] else 1) * last
        adv[t] = last
    ret = [a + v for a, v in zip(adv, V)]
    return adv, ret


def train(iterations=1000, episodes_per_iter=8, epochs=4, minibatch=768, clip=0.2,
          ent_coef=0.005, lr=5e-4, seed=7, verbose=True, resume=False):
    rng = np.random.default_rng(seed)
    env = MARLEnv(rng)
    actor, critic = make_nets(seed)
    prev = {}
    if resume and os.path.exists(MAPPO_PATH):          # continue from the saved checkpoint
        from agents.mappo import load
        actor, critic = load()
        with open(MAPPO_META) as fh:
            prev = json.load(fh)
    opt_a, opt_c = Adam(actor.params(), lr=lr), Adam(critic.params(), lr=lr * 2)
    log = []
    t0 = time.time()
    for it in range(iterations):
        O, S, A, LP, R, V, D, epr, epc = collect(env, actor, critic, rng, episodes_per_iter)
        adv, ret = gae(R, V, D)
        obs = np.concatenate(O); st = np.concatenate(S); act = np.concatenate(A)
        oldlp = np.concatenate(LP); advs = np.concatenate(adv); rets = np.concatenate(ret)
        advs = (advs - advs.mean()) / (advs.std() + 1e-8)
        N = len(act)
        kls, ents = [], []
        for _ in range(epochs):
            idx = rng.permutation(N)
            for s in range(0, N, minibatch):
                b = idx[s:s + minibatch]
                m = len(b)
                # ---- actor (PPO clipped surrogate + entropy bonus)
                logits, acts = actor.forward(obs[b])
                p = softmax(logits)
                lp = np.log(p[np.arange(m), act[b]] + 1e-12)
                ratio = np.exp(lp - oldlp[b])
                A_ = advs[b]
                unclipped = ratio * A_
                use_unclipped = (unclipped <= np.clip(ratio, 1 - clip, 1 + clip) * A_) | \
                                ((ratio > 1 - clip) & (ratio < 1 + clip))
                # d(-surrogate)/d lp = -ratio*A where unclipped term is active
                dlp = np.where(use_unclipped, -ratio * A_, 0.0) / m
                onehot = np.zeros_like(p); onehot[np.arange(m), act[b]] = 1
                dlogits = dlp[:, None] * (onehot - p)
                # entropy H = -sum p log p ; dH/dz_k = -p_k (log p_k + H)
                logp = np.log(p + 1e-12)
                H = -(p * logp).sum(axis=1)
                dH = -p * (logp + H[:, None])
                dlogits += -ent_coef * dH / m
                opt_a.step(actor.params(), actor.backward(acts, dlogits))
                # ---- critic (MSE to GAE returns)
                v, cacts = critic.forward(st[b])
                dv = (v[:, 0] - rets[b])[:, None] * 2 / m
                opt_c.step(critic.params(), critic.backward(cacts, dv))
                kls.append(float((oldlp[b] - lp).mean()))
                ents.append(float(H.mean()))
        log.append({"iteration": it + 1, "mean_team_reward": round(float(np.mean(epr)), 3),
                    "mean_net_cost_inr": round(float(np.mean(epc)), 3),
                    "entropy": round(float(np.mean(ents)), 4), "approx_kl": round(float(np.mean(kls)), 5)})
        if verbose and (it + 1) % 10 == 0:
            print(f"[MAPPO] iter {it+1}/{iterations} reward={np.mean(epr):.1f} "
                  f"entropy={np.mean(ents):.3f} kl={np.mean(kls):.4f} ({time.time()-t0:.0f}s)")
    os.makedirs(os.path.dirname(MAPPO_PATH), exist_ok=True)
    save(actor, critic)
    meta = {"algorithm": "MAPPO", "iterations": iterations + prev.get("iterations", 0), "episodes_per_iter": episodes_per_iter,
            "total_episodes": iterations * episodes_per_iter + prev.get("total_episodes", 0), "ppo_epochs": epochs, "clip": clip,
            "entropy_coef": ent_coef, "reward": f"{INDIV_WEIGHT}*own + {1-INDIV_WEIGHT:.1f}*mean, scale {REWARD_SCALE}", "lr": lr, "gamma": 0.99, "gae_lambda": 0.95, "seed": seed,
            "actor": "16-64-64-5 tanh", "critic": "36-64-64-1 tanh",
            "trained_at": datetime.now().isoformat(timespec="seconds"),
            "train_seconds": round(time.time() - t0 + prev.get("train_seconds", 0), 1)}
    with open(MAPPO_META, "w") as fh:
        json.dump(meta, fh, indent=2)
    log_path = os.path.join(ROOT, "results", "mappo_training_log.csv")
    offset = prev.get("iterations", 0)
    for row in log:
        row["iteration"] += offset
    append = resume and offset and os.path.exists(log_path)
    with open(log_path, "a" if append else "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(log[0]))
        if not append:
            w.writeheader()
        w.writerows(log)
    return actor, critic, meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--iterations", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--resume", action="store_true", help="continue from models/mappo_actor_critic.npz")
    a = ap.parse_args()
    train(a.iterations, seed=a.seed, resume=a.resume)
