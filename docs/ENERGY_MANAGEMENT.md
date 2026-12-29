# Energy Management — how every house works

All quantities are **kWh per 15-minute step** (kW × 0.25 h). Power in kW = energy ÷ 0.25.

## 1. Inputs per house per step
**Solar** (`core/profiles.py`):
```
P_pv(t) = PV_kWp × max(0, sin(π (t − 6.0) / 12.5))^1.3 × solar_scale × flicker(t) × 0.85
E_pv    = P_pv × 0.25 h
```
* sunrise 06:00, sunset 18:30; `0.85` = inverter/temperature derate; `flicker` = seeded cloud noise.

**Demand** = base + morning peak (07:30) + evening peak (19:30) + optional midday (work-from-home)
+ optional EV charging (21:30), each a Gaussian bump, × `demand_scale` × small seeded noise.

Six archetypes (H1–H6): H1 large PV/small family (seller), H2 large family/tiny PV (buyer), H3 working
couple, H4 work-from-home, H5 retired couple with large PV, H6 EV owner.

## 2. The lifecycle (exactly the order in the code)
| # | Step | Code |
|---|---|---|
| 1 | Self-consumption: `self = min(solar, demand)`; `surplus = solar − self`; `deficit = demand − self` | `pre_market` |
| 2 | Battery strategy from the agent's action (see table below) | `pre_market` |
| 3 | Offer = remaining surplus (+ battery energy if DISCHARGE_SELL); Request = remaining deficit | `pre_market` |
| 4 | Request capped by wallet balance ÷ P2P price | `simulation.step` |
| 5 | P2P market matching | `p2p_market.clear_market` |
| 6 | Sold energy taken from surplus first, then battery | `post_market` |
| 7 | Unsold surplus → grid export (or curtailed if export disabled) | `post_market` |
| 8 | Unmet deficit → grid import (main grid is the fallback) | `post_market` |

A house is **never buyer and seller in the same step** (surplus and deficit cannot both be > 0).

## 3. The five actions
| Action | Surplus | Deficit | Battery |
|---|---|---|---|
| 0 IDLE_SELL | offered to P2P → export | buy P2P → grid | idle |
| 1 STORE_SURPLUS | charge battery first, rest offered | buy P2P → grid | not discharged (saved for later) |
| 2 GRID_CHARGE | like 1 | like 1 | also charged from the grid (cheap-tariff arbitrage) |
| 3 SELF_SUFFICIENT | charge battery | discharge battery | classic home-battery logic |
| 4 DISCHARGE_SELL | offered | battery covers own deficit | remaining stored energy offered on P2P, discharged only if sold |

## 4. Battery model (`core/battery.py`)
* Usable window: `soc_min` (10 %) … `soc_max` (95 %) of capacity.
* Power limit: |charge| + |discharge| ≤ `power_kW × 0.25` per step.
* Efficiency: stored = charge_in × 0.95; delivered = drawn × 0.95; the difference is a **modelled loss**.
* Wear cost: ₹0.50 per kWh of throughput (only used in the reward and adjusted cost).

## 5. Energy conservation (checked every step)
For every house:
```
solar + grid_import + P2P_bought + battery_discharge
  = demand + battery_charge + P2P_sold + grid_export + curtailed
```
For the whole community over a day:
```
Σsolar + Σgrid_import = Σdemand + Σgrid_export + Σcurtailed + battery_losses + feeder_losses + Δstored
```
Both are asserted in `tests/test_energy.py` and `tests/test_simulation.py` (error < 1e-9 kWh).

## 6. Metrics
* **Grid dependency %** = grid import used by loads ÷ total demand.
* **Self-sufficiency %** = demand met locally (solar, battery, P2P) ÷ total demand.
* **Local use of solar %** = (solar − export − curtailed) ÷ solar.
* **Saving vs grid-only** = Σ demand × grid price − actual net cost.
