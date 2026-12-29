# Blockchain Security

## What it is — honestly
A **local, single-node, permissioned blockchain ledger** implemented in `core/blockchain.py` using
Python's standard `hashlib` (SHA-256) and `hmac`. It provides **tamper evidence** for every
completed P2P payment.

It is **NOT**: a distributed network, Ethereum, a cryptocurrency, mined (no proof-of-work), or
governed by a consensus protocol. Signing keys are generated and held by the simulator.

## Automatic pipeline (runs inside `SmartGridSimulation.step()`; the user does nothing)
```
P2P trade completed (market match)
 → settlement moves money, creates a Receipt
 → transaction JSON created: tx_id, step, time, seller, buyer, energy_kwh, price, total, fee, status
 → tx_hash = SHA-256(canonical JSON)
 → buyer_sig / seller_sig = HMAC-SHA256(house key, tx_hash)   (simulated signatures)
 → validation: energy > 0, buyer ≠ seller, total = energy × price, unique tx_id,
               settlement re-check (fee, wallet deltas, sufficient funds)
 → all valid transactions of the step go into ONE block
 → merkle_root = Merkle tree of tx hashes
 → header = {index, timestamp, sim_time, merkle_root, previous_hash, tx_count}
 → block hash = SHA-256(header)
 → previous_hash = hash of the block before (genesis previous_hash = 64 zeros)
 → verify_chain() re-checks the whole ledger
 → receipt status = "CONFIRMED ON LEDGER" + block number + hash shown in the UI
```
Rejected transactions are kept in `ledger.rejected` with the reasons.

## What `verify_chain()` checks for every block
1. Each transaction's content still hashes to its stored `tx_hash`.
2. Buyer and seller HMAC tags are valid for that hash.
3. The Merkle root matches the transactions.
4. The block hash matches the header.
5. `previous_hash` equals the actual hash of the previous block; indices are sequential.

## Why tampering is detected
Changing *anything* in an old transaction changes its SHA-256 hash (avalanche effect) → the stored
`tx_hash`/Merkle root no longer match. If an attacker also recomputes that block's hashes, the
**next** block's `previous_hash` no longer matches, and the HMAC tags fail because the attacker
does not have the houses' keys. To hide the change the attacker would have to rewrite every later
block *and* forge signatures.

## Tampering demonstration (Blockchain Security page → tab 3)
1. Choose a block, a transaction and a field (e.g. `energy_kwh`), and a new value.
2. The app makes a **deep copy** (`tampered_copy`) — the original ledger is never touched.
3. Verification of the copy fails and lists every violation.
4. The original ledger is verified again and is still VALID.
Optionally tick "attacker also recomputes hashes" to show the broken chain link.

## What is secured and what is not
| Secured (detected) | Not covered by this prototype |
|---|---|
| Changing kWh, price, payment, buyer or seller of any recorded trade | An attacker controlling the whole program (keys are local) |
| Deleting/reordering blocks | Network attacks, Sybil attacks, double-spending across nodes |
| Inserting a fake transaction without valid HMAC tags | Real digital signatures (ECDSA) / PKI |
| Recording the same trade twice (duplicate tx_id) | Persistence: the ledger lives in memory (exportable as JSON) |
