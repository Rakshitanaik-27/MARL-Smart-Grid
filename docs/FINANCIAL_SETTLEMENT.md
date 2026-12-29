# Financial Settlement — how money moves

All money is **virtual INR (₹)**. Default prices are **illustrative**, not official tariffs.

| Parameter | Default |
|---|---|
| Grid import, off-peak 00:00–06:00 | ₹4.00/kWh |
| Grid import, normal 06:00–18:00 & 22:00–24:00 | ₹7.00/kWh |
| Grid import, peak 18:00–22:00 | ₹10.00/kWh |
| Grid export | ₹3.00/kWh |
| P2P price (fixed mode) | ₹6.00/kWh |
| Transaction fee | 1 % of trade value, paid by the seller to the community operator |
| Initial wallet | ₹1000 per house |

## Per-trade formulas (`core/settlement.py → settle_trade`)
```
gross payment  = delivered kWh × P2P price
fee            = gross × fee% ÷ 100
buyer pays     = gross
seller receives= gross − fee
```
**Brief example:** H1 sells 1.5 kWh to H2 at ₹6 → H2 pays ₹9.00, H1 receives ₹9.00 before fee
(with 1 % fee: ₹8.91, operator gets ₹0.09). Tested in `tests/test_settlement.py`.

Every receipt also shows:
* **Buyer saving vs grid** = kWh × (grid price − P2P price)
* **Seller gain vs export** = seller net − kWh sent × export price
* Wallet balances before and after, block number and block hash.
Open *P2P Marketplace → "Inspect the exact calculation of a trade"* to show any receipt.

## Grid bills (every step, after the market)
```
grid cost       = grid import kWh × time-of-use price   (house → utility)
export revenue  = grid export kWh × export price        (utility → house)
```
The utility is post-paid, so a balance may become negative from grid bills; a **P2P purchase
requires a positive balance** (requests are capped to what the wallet can pay).

## Wallet identity (checked continuously)
```
final balance = initial + P2P received − P2P paid − grid expenses + export revenue
```
(Fees are already deducted inside "P2P received".) The *Check ✓* column shows OK/MISMATCH.

## Money conservation
```
Σ house balances + operator fees + (utility revenue − utility payouts) = Σ initial balances
```
Shown on the Control Centre and Marketplace pages (error ≈ ₹0).

## Savings definitions
* **Household saving** = cost if the house bought all demand from the grid − actual net cost.
* **Community saving** = sum over houses.
* **P2P benefit** = cost with P2P disabled − cost with P2P enabled, same day and policy
  (Research Analytics → "Compare P2P enabled vs disabled").
* **Adjusted cost** (fair comparison of battery strategies) = net cost + battery wear
  − (change in stored energy × ₹6/kWh).
