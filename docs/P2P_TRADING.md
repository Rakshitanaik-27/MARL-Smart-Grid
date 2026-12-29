# Peer-to-Peer (P2P) Energy Trading

## Idea
A house with **surplus** solar sells it to a neighbour with a **deficit**, at a price between the
grid export price (what the seller would otherwise get, ₹3) and the grid import price (what the
buyer would otherwise pay, ₹4–₹10). Both gain.

## Order book (every 15 minutes)
* **Offers** – `{seller: kWh it can inject}` (solar surplus after the battery decision, plus
  battery energy if the agent chose DISCHARGE_SELL).
* **Requests** – `{buyer: kWh it needs delivered}` (deficit after battery), capped by wallet balance.

## Feeder loss
A configurable % (default 1 %) of P2P energy is lost in the community cables. If the buyer
receives `q` kWh, the seller must inject `q ÷ (1 − loss)`. The buyer pays only for energy
**delivered**. Matching is done in delivered kWh, so each seller's capacity is `offer × (1 − loss)`.

## Matching methods (`core/p2p_market.py`, select in Simulation Control)
1. **Pro-rata (fair share)** – total traded = min(supply, demand). Each seller contributes in
   proportion to its offer, each buyer receives in proportion to its request.
   Example: H1 offers 1.5; H2 wants 2, H3 wants 1 → H2 gets 1.0, H3 gets 0.5.
2. **Greedy largest-first (default)** – repeatedly match the largest remaining seller with the
   largest remaining buyer. Produces the fewest, largest trades (easy to follow in a demo).
3. **Round-robin** – buyers take turns receiving 0.1 kWh slices from the seller with most left.

### Worked example from the brief
H1 surplus 3 kWh; H2 needs 2 kWh; H3 needs 1 kWh (no loss): every method gives
H1→H2 = 2 kWh and H1→H3 = 1 kWh. H1 sells 3, nothing goes to the grid. (`tests/test_p2p_market.py`)

## Guarantees (unit-tested on 900 random markets)
* A seller never sells more than it offered (no overselling).
* A buyer never receives more than it requested.
* The same kWh is never allocated twice (sum of a seller's trades = what it is debited).
* All quantities ≥ 0, and the market clears: traded = min(supply capacity, demand).
* A house cannot be both buyer and seller in one step.

## After the market
* Unmatched requests → **main-grid import** (fallback supplier).
* Unmatched offers → **grid export** (or curtailment if export is disabled); battery energy that
  was offered but not sold stays in the battery.

## Price
* `fixed` mode: one configurable P2P price (default ₹6/kWh).
* `midpoint` mode: (grid import price + export price) ÷ 2 at that time of day, so the gain is
  shared equally between buyer and seller.
