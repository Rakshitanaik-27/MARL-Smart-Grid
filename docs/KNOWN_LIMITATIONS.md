# Known Limitations (be ready to state these honestly in the viva)

## Scope / provenance
* The original `MARL-Smart-Grid` project folder was **not accessible** in the environment where this
  demo was built (no repository or computer folder was connected). Therefore nothing could be
  inspected or reused from it; this folder is a **complete standalone implementation**. Its
  original IQL/MAPPO code and checkpoints are not used. If you want to plug in your own trained
  model, implement a policy class with `act(obs, obs_dicts) -> (actions, details)` and register it
  in `agents/registry.py`.

## Data and physics
* Solar and demand profiles are **synthetic** (formula-based, seeded noise), not measured data.
* One-day episodes at 15-minute resolution; no seasons, no multi-day weather.
* The network is modelled as a single lossy community bus: **no power-flow (voltage/thermal)
  constraints**, no reactive power, no frequency. Feeder loss is a flat percentage.
* Battery model: constant efficiency, linear wear cost, no temperature or ageing dynamics.
* Agents know the current 15-minute demand and solar exactly (no forecasting error).

## Market and money
* Prices are **illustrative virtual ₹**, not real DISCOM tariffs. No taxes or fixed charges.
* A single P2P price per step (fixed or midpoint); no strategic bidding by agents.
* The grid is assumed always available with unlimited capacity.

## Blockchain
* **Local single-node prototype**: no distributed peers, no consensus, no mining, no smart
  contracts, not Ethereum. Ledger kept in memory (exportable as JSON).
* HMAC-SHA256 with simulator-held keys stands in for digital signatures; it shows tamper
  evidence, not protection against someone who controls the program.

## MARL
* Agents were trained only in this simulator; performance numbers are simulation results.
* IQL uses a coarse 300-state discretisation; MAPPO is a small NumPy network trained for a limited
  number of iterations on a laptop CPU. Results depend on the random seed.
* Learned agents are **not guaranteed** to beat the hand-written expert heuristic; the measured
  comparison is reported as-is in `results/evaluation_results.json` and the Analytics page.
* No real hardware, smart meters or inverters are connected — everything is virtual.

## Application
* Streamlit re-runs pages; very long runs with >10 houses may feel slower.
* The live simulation advances while you are on a "live" page (all pages except the parameter
  form part of Simulation Control and the Architecture page).
