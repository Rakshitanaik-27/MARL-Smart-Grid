# Multi-Agent Reinforcement Learning (MARL) — explained simply

## Reinforcement learning in one minute
An **agent** looks at the situation (**observation**), picks an **action**, and receives a
**reward**. By trying many times it learns a **policy** — a rule "in this situation, do this" —
that maximises total reward over time.

## Why "multi-agent"
Every house has its own agent. Agents influence each other through the P2P market (one house's
surplus is another's supply), so the environment each agent sees changes as the others learn.

## This project's MARL problem
| Element | Definition (code) |
|---|---|
| Agents | One per house (6 by default) |
| Time step | 15 minutes, 96 steps = one episode (one day) |
| Observation (16 numbers) | hour (sin, cos), demand kW, solar kW, SOC, net kW, grid price, P2P price, export price, battery size, PV size, community imbalance, fraction of day left, tariff band (3 one-hot) — `core/observation.py` |
| Actions (5) | IDLE_SELL, STORE_SURPLUS, GRID_CHARGE, SELF_SUFFICIENT, DISCHARGE_SELL — `core/actions.py` |
| Reward per step | −(grid cost − export revenue + P2P paid − P2P received + battery wear) in ₹; at the last step + (stored energy change × ₹6) so agents do not simply drain the battery |
| Physics safety | Agents choose *strategies*; `core/energy_management.py` enforces every limit, so an agent can never violate physics |

## Algorithm 1 — IQL (Independent Q-Learning), `agents/iql.py`
* Each house owns a **Q-table** `Q_i(state, action)` = expected future reward.
* State = 12 time bins × 5 SOC bins × 5 net-power bins = **300 states**.
* Update after every step: `Q(s,a) ← Q(s,a) + α [ r + γ·max Q(s′,·) − Q(s,a) ]`,
  γ = 0.99, α = max(0.02, 0.2 / visits^0.3), ε-greedy exploration from 1.0 to 0.02, 24 000 episodes.
* "Independent" = each learner treats other houses as part of the environment. Simple and fully
  decentralised, but the environment looks non-stationary to each learner.
* The dashboard shows the real **Q-values** behind each decision.

## Algorithm 2 — MAPPO (Multi-Agent PPO), `agents/mappo.py`, `training/train_mappo.py`
* **CTDE — Centralised Training, Decentralised Execution.**
  * *Actor* `π(a | o_i)`: neural network 16→64→64→5. At run time each house uses **only its own
    observation**. One actor is shared by all houses (parameter sharing); house differences are in
    the observation (PV and battery size), so it works for any number of houses.
  * *Critic* `V(s)`: neural network 36→64→64→1 that sees the agent's observation **plus community
    aggregates**. Used only during training.
* Reward used for learning: 0.7 × own reward + 0.3 × community mean (cooperative shaping).
* Advantages with **GAE** (γ = 0.99, λ = 0.95); policy updated with the **PPO clipped objective**
  (clip 0.2) + entropy bonus; Adam optimiser; gradient clipping.
* Implemented in **pure NumPy** with hand-written back-propagation (gradient checked numerically in
  `tests/test_marl.py`) so it runs on any Windows laptop without PyTorch/GPU.
* The dashboard shows the real **action probabilities** π(a|o) behind each decision.

## Baselines (for comparison, never presented as MARL)
* **Rule-based self-consumption** – always SELF_SUFFICIENT (store surplus, cover deficit).
* **Time-of-use expert heuristic** – hand-written rules: grid-charge off-peak, save battery for
  the evening peak, sell stored energy at peak when nearly full.
* **No battery** – batteries idle.

## Training procedure
`python -m training.train_all` (≈45–60 min, never started by the dashboard). The shipped MAPPO
checkpoint was trained for 1 000 iterations and then continued for 800 more with `--resume`. Each episode is a
**random day** (solar 30–110 %, demand 60–160 %, random initial SOC, sometimes small batteries or
P2P disabled) so agents learn general behaviour. Checkpoints: `models/iql_qtables.npz`,
`models/mappo_actor_critic.npz` (+ `_meta.json` with hyper-parameters and training time).
Training curves: `results/*_training_log.csv` (shown on the MARL Agent Monitoring page).

## Honest status rules in the app
* If a checkpoint file is missing, the registry returns a policy named
  **"FALLBACK rule-based (requested MAPPO unavailable)"** and the header turns red. Random actions
  are never shown as MARL decisions; at run time MARL agents act greedily (deterministically).
* How good the trained agents are is **measured, not assumed** — see `RESEARCH_METHODOLOGY.md` and
  the Research Analytics page. Report those numbers as they are.
