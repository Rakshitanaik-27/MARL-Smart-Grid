# Examiner Demonstration Guide (≈ 15 minutes)

Before the viva: double-click `run_project.bat` (or run `python -m streamlit run app.py`).
The browser opens at http://localhost:8501. Use a wide window (or press `Ctrl` + `-` to zoom out).

Sidebar controls used below: **▶ Start/Resume**, **⏸ Pause**, **⏭ Step** (15 min),
**↺ Reset**, **⏩ To end**, and **Run until [time] ⏩ Run** (advances real simulation steps up to that time).

| # | What to do | What to point at / say |
|---|---|---|
| 1 | The app opens on **Smart Grid Control Centre**. | "This is the community energy control centre. Every number comes from the running simulation." |
| 2 | Point at the digital twin. | Six houses H1–H6, each with roof PV, battery (fill = SOC), load, agent strip, wallet; the main grid on the left; the community feeder (P2P bus) in the middle. |
| 3 | The default scenario is **1. Sunny day** (header pill). To be sure: Simulation Control → Scenario "1. Sunny day", policy of your choice → **Load scenario**. Then press **▶ Start** (or choose `12:00` → **⏩ Run** to jump). | Time in the header advances in 15-minute steps; lines start animating when energy flows. |
| 4 | At ~12:00 point at **H1**. | Large PV (6 kWp): green "Surplus … kWh", battery ≈95 % full, badge SELLER. |
| 5 | Point at **H2**. | Tiny PV (0.8 kWp), big family load → red "Deficit … kWh", battery at 10 % minimum. |
| 6 | Open **P2P Energy Marketplace**. | Sellers table (offers), Buyers table (requests), Matched allocation "H1 → H2". Explain the matching method shown at the top (greedy largest-first by default). |
| 7 | Back to **Digital Twin** (select H1 or H2 to highlight). | Green animated arc labelled e.g. **"H1 → H2: 0.55 kWh"** (exact value depends on the time/policy), H1's P2P lane sends, H2's lane receives. |
| 8 | In the marketplace, "Traded (delivered)" KPI and the trade row. | Exact kWh delivered, kWh injected and the 1 % feeder loss. |
| 9 | Show the **Payment receipt** card. | Gross = kWh × ₹6; fee 1 %; seller net; buyer saving vs grid; seller gain vs export. "Inspect the exact calculation of a trade" lets the examiner pick any trade. |
| 10 | Scroll to **Wallets** (or Household Monitoring → H1, then H2). | Initial ₹1000, money received/paid, energy bought/sold, grid expenses, fees, final balance and the ✓ identity check. |
| 11 | Open **Blockchain Security → Pipeline**. | The 9-step automatic pipeline for the latest trade, all green: created → validated → settlement checked → block → SHA-256 → previous hash linked → chain verified → CONFIRMED. Nobody pressed a "record" button. |
| 12 | Same page, KPIs + **Chain explorer**. | Transaction ID, block number, the hashed header JSON and its SHA-256; paste a Tx ID from the receipt in the lookup box. |
| 13 | Press **🔍 Verify entire chain now**. | VALID; table of per-block checks (tx hashes, signatures, Merkle, hash, link, index). |
| 14 | Tab **Tampering demonstration**: choose a block/transaction, field `energy_kwh`, new value → **🧨 Tamper copy & verify**. Then tick "Attacker also recomputes…" and run again. | Left: "TAMPERING DETECTED" with reasons (hash mismatch; with recompute: broken previous_hash link + invalid signatures). Right: original ledger still VALID. |
| 15 | Simulation Control → Scenario **3. Evening peak**, policy **MAPPO (trained MARL)** → **Load scenario**. | Starts 16:30 with charged batteries; peak tariff ₹10 from 18:00. |
| 16 | Press **▶ Start** (or run until `19:30`), then open **MARL Agent Monitoring**. | Checkpoint status READY; per-agent observations, chosen action, plain-English explanation, reward; MAPPO action-probability bars; action timeline. At the ₹10 peak the trained MAPPO agents mostly choose **SELF** — batteries discharge (▼ on the twin) to cover each house's own load — and make an occasional P2P sale (e.g. H5 → H2). H2's battery is empty, so it still imports. On this scenario MAPPO's day cost (₹273.6) is lower than rule-based (₹291.4); the ToU heuristic (₹258.8) sells more stored energy P2P — show it with *Compare all policies*. |
| 17 | **Research Analytics → ⚖ Compare P2P enabled vs disabled** (and optionally **🤖 Compare all policies**). | Same day run twice: cost, grid import, P2P kWh with and without P2P; the difference is the P2P benefit. Also the stored results table (20 held-out days). |
| 18 | Back to Control Centre, press **⏩ To end**. | Final KPIs: total generation/consumption, grid dependency, P2P volume, **community saving vs grid-only**, ledger VALID; cumulative cost & saving chart. |

## If something goes wrong
* **Header shows "FALLBACK rule-based"** → `models/*.npz` missing. Say so honestly; the demo still
  works in the labelled rule-based mode. Retrain with `train_agents.bat` (≈45–60 min) if needed.
* **No trade appears** → solar is low early in the day; run until 11:00–13:00 on the sunny day.
* **Page looks stuck while running** → press ⏸ Pause, then ▶ Resume; or use ⏭ Step.
* **Port already in use** → close other Streamlit windows or run
  `python -m streamlit run app.py --server.port 8502`.

## Good one-line answers during the demo
* "The same kWh can never be sold twice — the market works on remaining capacity and it is unit-tested."
* "The blockchain is a local hash-chained ledger; it proves tamper evidence, not a public network."
* "The agents choose strategies; physics limits are enforced by the energy-management layer."
* "All prices are illustrative virtual rupees, not official tariffs."
