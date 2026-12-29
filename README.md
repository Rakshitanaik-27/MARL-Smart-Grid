# MARL Framework for Decentralized Energy Management in Smart Grids
### HOD / External-Examiner Demonstration Build

A working virtual smart-grid community. Six houses generate solar power, run batteries and trade
energy peer-to-peer (P2P). They pay each other in virtual ₹, and every paid trade is recorded
automatically in a SHA-256 hash-chained ledger. Trained multi-agent reinforcement learning
(MAPPO and IQL) agents make the energy decisions. Everything is shown in a 9-page control-centre
dashboard with a live digital twin.

> **Honesty notes.** The data are synthetic, all prices are illustrative virtual ₹, and the
> blockchain is a local single-node prototype. The original `MARL-Smart-Grid` folder was not
> available when this build was made, so this is a complete standalone implementation. See
> `docs/KNOWN_LIMITATIONS.md`.

---

## 1. Run it on Windows 11 (first time)
1. Install **Python 3.10–3.13 (64-bit)** from https://www.python.org/downloads/ and tick
   **"Add python.exe to PATH"** during installation.
2. Copy the `MARL-Smart-Grid-HOD-Demo` folder anywhere, for example `C:\Projects\MARL-Smart-Grid-HOD-Demo`.
3. Double-click **`setup_windows.bat`**. It creates `.venv`, installs the packages (needs internet,
   2–4 minutes) and runs the automated tests.
4. Double-click **`run_project.bat`**. Your browser opens at **http://localhost:8501**.

### Or from a VS Code terminal
Open the folder in VS Code (**File → Open Folder…** → `MARL-Smart-Grid-HOD-Demo`), then open a
terminal (**Terminal → New Terminal**) and run:
```bash
python -m venv .venv
```
```bash
.venv\Scripts\activate
```
```bash
pip install -r requirements.txt
```
```bash
python -m streamlit run app.py
```
In VS Code, select the `.venv` interpreter with **Ctrl+Shift+P → "Python: Select Interpreter"**.

No GPU or PyTorch is needed, and trained checkpoints are already included in `models/`.
The dashboard never starts training by itself.

## 2. What you can demonstrate
| Page | Highlights |
|---|---|
| Smart Grid Control Centre | KPIs (generation, consumption, grid dependency, storage, P2P volume, ₹ savings, ledger status), live digital twin, latest receipt and block |
| Digital Twin | Houses with PV, battery SOC, load, agent, wallet. Animated lines for P2P, grid import/export and battery charge/discharge. Trade arcs such as "H1 → H2: 0.55 kWh". Per-house energy-balance equation |
| Household Monitoring | Per-house energy and battery charts, full wallet statement, trades |
| P2P Energy Marketplace | Offers, requests, matched allocation, unmatched and wallet-capped requests, payment receipts showing the exact maths, all trades, wallets |
| Blockchain Security | Automatic 9-step pipeline, chain explorer (headers, SHA-256, Merkle root, previous hash), transaction lookup, full verification, tampering demonstration on a copy, JSON export |
| MARL Agent Monitoring | Checkpoint status, observations, actions, plain-English explanations, rewards, MAPPO probabilities and IQL Q-values, action timeline, training curves |
| Simulation Control | 8 scenarios, policy choice, every parameter (houses, solar, demand, battery, prices, fee, loss, matching, P2P and ledger switches), profile preview, live timeline |
| Research Analytics | Energy, battery, cost, wallet and import/export charts; live P2P on/off and all-policy comparisons; stored evaluation on 20 held-out days |
| System Architecture | Architecture, data-flow, MARL, P2P and blockchain diagrams, plus a module map |

Sidebar controls: Start, Pause/Resume, Step (15 min), Reset, To end, **Run until** a chosen time,
tick interval and steps per tick.

Step-by-step examiner script: **`docs/DEMONSTRATION_GUIDE.md`**.

## 3. Project structure
```
app.py                    Streamlit entry point (navigation only)
config/settings.py        all parameters, ToU tariff
core/                     profiles, battery, household, energy_management, p2p_market,
                          settlement, blockchain, observation, explain, scenarios, simulation
agents/                   mappo.py, iql.py, nn.py (NumPy MLP + Adam), baselines.py, registry.py
training/                 marl_env.py, train_iql.py, train_mappo.py, train_all.py
evaluation/evaluate.py    experiments -> results/
visualization/            digital_twin.py (SVG), charts.py (Plotly), theme.py
views/                    the 9 dashboard pages + shared state/runner
models/                   trained checkpoints (+ metadata)
results/                  evaluation results and training logs
data/                     exported synthetic profiles (CSV) + exporter
tests/                    pytest suite
docs/                     all documentation
```

## 4. Useful commands
```bash
python -m pytest -q
```
```bash
python -m evaluation.evaluate
```
```bash
python -m training.train_all
```
```bash
python -m data.export_profiles
```
These run, in order: all automated tests; the evaluation of every policy and scenario (rewrites
`results/`, about 1 minute); a full retrain (about 45–60 minutes, also available as `train_agents.bat`);
and an export of the input profiles to `data/`.

## 5. Documentation
`docs/PROJECT_OVERVIEW.md` · `SYSTEM_ARCHITECTURE.md` · `ENERGY_MANAGEMENT.md` · `P2P_TRADING.md` ·
`FINANCIAL_SETTLEMENT.md` · `BLOCKCHAIN_SECURITY.md` · `MARL_EXPLANATION.md` ·
`RESEARCH_METHODOLOGY.md` · `DEMONSTRATION_GUIDE.md` · `VIVA_QUESTIONS.md` · `KNOWN_LIMITATIONS.md`

## 6. Results summary
<!-- RESULTS:START -->
_Generated 2026-11-30T07:47:31 by `python -m evaluation.evaluate` (synthetic data, virtual ₹)._

**20 held-out random test days, P2P enabled — mean ± std per day for 6 houses**

| Policy | Adjusted cost ₹ (lower is better) | Net cost ₹ | Grid import kWh | P2P traded kWh | Self-sufficiency % |
|---|---|---|---|---|---|
| Time-of-use expert heuristic (baseline) **(best)** | 432.6 ± 204.2 | 339.6 ± 188.4 | 61.9 ± 21.6 | 18.3 ± 4.2 | 66.9 ± 9.3 |
| MAPPO (trained MARL) | 459.3 ± 218.9 | 359.2 ± 208.0 | 56.4 ± 22.9 | 14.8 ± 3.4 | 64.4 ± 10.1 |
| Rule-based self-consumption (baseline) | 460.7 ± 219.8 | 379.7 ± 202.8 | 52.7 ± 21.8 | 12.2 ± 3.4 | 58.9 ± 11.0 |
| IQL (trained MARL) | 504.3 ± 228.7 | 407.5 ± 229.8 | 62.7 ± 24.6 | 29.0 ± 6.8 | 62.5 ± 12.1 |
| No battery (baseline) | 518.8 ± 206.1 | 518.8 ± 206.1 | 75.6 ± 21.2 | 18.9 ± 5.0 | 39.4 ± 3.1 |

**P2P ablation: sunny day, same weather and demand**

| Policy | Net cost, P2P ON ₹ | Net cost, P2P OFF ₹ | P2P saving ₹ | Grid import ON / OFF kWh |
|---|---|---|---|---|
| MAPPO (trained MARL) | 82.83 | 133.15 | 50.32 | 35.9 / 50.9 |
| IQL (trained MARL) | 124.46 | 163.32 | 38.86 | 45.5 / 60.5 |
| Time-of-use expert heuristic (baseline) | 62.95 | 144.22 | 81.27 | 47.4 / 64.4 |
| Rule-based self-consumption (baseline) | 81.43 | 135.41 | 53.97 | 29.7 / 43.5 |
| No battery (baseline) | 289.62 | 357.73 | 68.11 | 65.8 / 83.3 |

**Ranking by adjusted cost:** Time-of-use expert heuristic < MAPPO < Rule-based self-consumption < IQL < No battery. Report this ranking as measured; do not claim a policy is best unless this table shows it.
<!-- RESULTS:END -->
