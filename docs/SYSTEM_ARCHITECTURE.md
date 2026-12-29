# System Architecture

## Layers

```
┌──────────────────────────── Presentation (Streamlit) ────────────────────────────┐
│ app.py → views/p1..p9 pages      visualization/ (digital_twin.py, charts.py)     │
└──────────────────────────────────────┬───────────────────────────────────────────┘
                                       │ reads state / sends config & controls
┌──────────────────────────────── Simulation core ─────────────────────────────────┐
│ core/simulation.py  SmartGridSimulation.step()                                    │
│   ├─ core/profiles.py          solar & demand (kWh per 15 min)                    │
│   ├─ core/observation.py       what each agent can see                            │
│   ├─ core/energy_management.py pre-market / post-market dispatch per house        │
│   ├─ core/battery.py           SOC, power & efficiency limits                     │
│   ├─ core/p2p_market.py        matching (pro-rata / greedy / round-robin)         │
│   ├─ core/settlement.py        wallets, receipts, grid bills                      │
│   └─ core/blockchain.py        SHA-256 hash chain, Merkle root, HMAC, verify      │
└──────────────────────────────────────┬───────────────────────────────────────────┘
                                       │ actions
┌──────────────────────────────── Agents (agents/) ────────────────────────────────┐
│ mappo.py (shared actor + centralised critic)  iql.py (Q-table per house)          │
│ baselines.py (rule-based, ToU heuristic, no-battery)  registry.py (honest fallback)│
└───────────────────────────────────────────────────────────────────────────────────┘
Offline only: training/ (train_iql, train_mappo, train_all) → models/*.npz
              evaluation/evaluate.py → results/*.json, *.csv
```

## One simulation step (15 minutes)
1. **Observe** – `build_observations()` gives every agent: demand, solar, SOC, surplus/deficit,
   grid price, P2P price, export price, tariff band, battery & PV size, community imbalance.
2. **Decide** – the active policy returns one of 5 actions per house (`core/actions.py`).
3. **Pre-market dispatch** – solar first serves the house's own load; the action decides battery
   charging/discharging; the house computes its **offer** (sell) or **request** (buy).
4. **Affordability check** – a buyer's request is capped to what its wallet can pay.
5. **Market matching** – `clear_market()` produces trades (seller, buyer, kWh delivered, kWh sent).
6. **Settlement** – each trade moves money buyer → seller (minus fee) and creates a receipt.
7. **Blockchain** – each receipt becomes a transaction; it is validated, signed (HMAC), put in a
   block with a Merkle root and the previous block's hash, the block is hashed (SHA-256), and the
   whole chain is re-verified. This happens automatically – the user does nothing.
8. **Post-market dispatch** – sold energy is taken from surplus then battery; leftover surplus is
   exported (or curtailed); leftover deficit is imported from the main grid.
9. **Grid billing & rewards** – import cost and export revenue hit the wallets; each agent's reward
   is −(net ₹ cost + battery wear cost).
10. **Checks & record** – energy balance per house and money conservation are computed and stored
    in a `StepRecord`. All pages read from these records.

## Why this design
* **Single source of truth** – the dashboard never computes its own numbers; it displays
  `StepRecord`s, so the visualisation cannot disagree with the physics.
* **Same environment for training and demo** – `training/marl_env.py` wraps the very same
  `SmartGridSimulation`, so trained agents are demonstrated on the code they learned on.
* **Separation of concerns** – every module is small and testable (`tests/`).
* **Live updates** – `views/state.py` keeps one simulation in `st.session_state`; a Streamlit
  *fragment* re-runs every *tick interval* seconds while running, advancing real steps.
