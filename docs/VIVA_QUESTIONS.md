# Viva Questions & Model Answers

## A. Project & motivation
**1. What problem does your project solve?**
Rooftop-solar homes waste value by exporting surplus cheaply while neighbours import expensively.
My system lets each house's agent manage its battery and trade energy peer-to-peer, settles the
payments in virtual ₹ and records each paid trade on a tamper-evident ledger, reducing grid
dependency and cost.

**2. Why decentralised and not one central controller?**
Each house keeps control of its own assets and data; it only shares an offer/request and sees
public prices. It scales to more houses and has no single point of failure in decision-making.

**3. Is this real hardware?** No. It is a virtual simulation (digital twin) with synthetic data.

## B. Energy management
**4. What happens in one 15-minute step?** Observe → agents act → self-consumption & battery →
offers/requests → wallet check → market matching → settlement → blockchain → grid fallback/export
→ billing & reward → conservation checks. (See SYSTEM_ARCHITECTURE.md.)

**5. How do you guarantee energy is conserved?** Every house satisfies
`solar + grid_in + p2p_in + batt_out = demand + batt_in + p2p_out + export + curtailed`; tested to
1e-9 kWh on every scenario, plus a community balance including losses and stored energy change.

**6. How do you model the battery?** Capacity, SOC window 10–95 %, power limit, 95 % charge and
discharge efficiency, ₹0.50/kWh wear cost.

**7. Why 15 minutes?** Common smart-meter/settlement interval; fine enough to see solar and peaks.

## C. P2P market
**8. How are buyers and sellers matched?** Configurable: pro-rata, greedy largest-first, round-robin.

**9. How do you prevent double allocation / overselling?** Matching works on remaining capacities;
each trade reduces both sides; post-market dispatch raises an error if a house would deliver more
than offered; 900 random markets are property-tested.

**10. What if P2P supply is not enough?** The remaining request is bought from the main grid.
**And surplus left over?** Stored (if the action chose so) or exported/curtailed.

**11. Why is P2P price between export and import price?** Then both sides gain: the seller earns
more than exporting (₹6 > ₹3), the buyer pays less than the grid (₹6 < ₹7–₹10).

## D. Money
**12. Show how a payment is computed.** `gross = kWh × price`, `fee = gross × 1 %`, buyer pays gross,
seller gets gross − fee. Example 1.5 kWh × ₹6 = ₹9. (Marketplace → inspect calculation.)

**13. How do you know wallets are correct?** Identity `final = initial + received − paid − grid +
export` checked per house, and community money conservation (≈ ₹0 error).

## E. Blockchain
**14. What exactly does your blockchain secure?** The integrity of recorded P2P trades. Any change
to a recorded trade is detected by recomputing SHA-256 hashes, Merkle roots, HMAC tags and links.

**15. Is it a real blockchain like Bitcoin/Ethereum?** No — a local single-node hash-chained ledger
without network, mining or consensus. It demonstrates the data structure and tamper evidence.

**16. What is a Merkle root?** A single hash summarising all transactions of a block, built by hashing
pairs repeatedly; changing any transaction changes the root.

**17. What happens if an attacker recomputes the hash of the tampered block?** The next block's
`previous_hash` no longer matches and the HMAC tags fail → detected (shown in the demo checkbox).

**18. Why does the tamper demo not damage the ledger?** It edits a `copy.deepcopy` of the chain.

## F. MARL
**19. What is the observation, action and reward?** 16 local/public features; 5 battery/trading
strategies; reward = −(net ₹ cost + battery wear) with a terminal stored-energy value.

**20. Difference between IQL and MAPPO?** IQL: each agent learns its own Q-table from its own reward,
ignoring others (non-stationary). MAPPO: shared actor with a centralised critic during training
(CTDE); decentralised execution with local observations only.

**21. What is PPO clipping?** It limits how much the new policy's probability ratio can move from the
old one (±20 %), keeping updates stable.

**22. What is GAE?** Generalised Advantage Estimation — a smoothed estimate of how much better an
action was than expected, trading bias and variance with λ.

**23. Why NumPy instead of PyTorch?** Easy installation on any Windows laptop; I wrote back-
propagation myself and verified the gradients numerically.

**24. Did MARL beat the baselines?** Partly. On 20 held-out days MAPPO (₹459/day adjusted cost)
beat "no battery" (₹519) and IQL (₹504), roughly tied with rule-based self-consumption (₹461), and
was beaten by my hand-written time-of-use expert heuristic (₹433). I report this honestly. The
learned agents did not fully discover off-peak grid charging within the training budget. Longer
training, forecasts and imitation-learning warm starts are future work.

**25. How can agents not break physics?** They pick strategies; the energy-management layer clips
everything to battery, power, offer and demand limits.

**26. What if no checkpoint exists?** The app runs a clearly labelled rule-based FALLBACK mode and
shows the training command; it never shows random actions as MARL.

## G. Limitations & future work
**27. Main limitations?** Synthetic data, no power-flow constraints, local blockchain, simulator-only
training. (KNOWN_LIMITATIONS.md)

**28. Future work?** Real smart-meter datasets, forecasting, AC power-flow (voltage limits),
strategic bidding agents, distributed ledger with real signatures (ECDSA) and consensus,
hardware-in-the-loop testing.
