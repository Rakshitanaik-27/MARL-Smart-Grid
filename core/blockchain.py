"""
Local, permissioned, single-node blockchain ledger for P2P energy trades.

WHAT THIS IS
  * A hash-linked chain of blocks stored in memory (exportable as JSON).
  * Each block holds the settled P2P transactions of ONE simulation step.
  * Every transaction gets a SHA-256 hash; the block stores the Merkle root of
    those hashes, the previous block's hash, and its own SHA-256 hash.
  * Each transaction carries an HMAC-SHA256 authentication tag made with a
    per-house secret key held by the simulator (simulated "signature").
  * verify_chain() recomputes everything and reports the first inconsistency.

WHAT THIS IS NOT (honest limitations)
  * Not distributed: one node, no peer network, no consensus protocol.
  * No mining / proof-of-work / proof-of-stake.
  * Not Ethereum and no smart contracts.
  * HMAC keys are generated and held by the same program, so this demonstrates
    *tamper evidence* (any change is detected), not protection against someone
    who controls the whole program.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

GENESIS_PREV = "0" * 64


def sha256_hex(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def canonical(obj) -> str:
    """Deterministic JSON (sorted keys, fixed float format) -> stable hashes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def merkle_root(hashes: List[str]) -> str:
    if not hashes:
        return sha256_hex("EMPTY")
    level = list(hashes)
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [sha256_hex(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


TX_FIELDS = ["tx_id", "step", "sim_time", "seller", "buyer", "energy_kwh", "price_per_kwh",
             "total_payment_inr", "fee_inr", "seller_net_inr", "status"]


@dataclass
class Block:
    index: int
    timestamp: float                 # wall-clock time when the block was created
    sim_time: str                    # simulated time of the trades
    transactions: List[Dict]
    previous_hash: str
    merkle_root: str = ""
    hash: str = ""

    def header(self) -> Dict:
        return {"index": self.index, "timestamp": round(self.timestamp, 6),
                "sim_time": self.sim_time, "merkle_root": self.merkle_root,
                "previous_hash": self.previous_hash, "tx_count": len(self.transactions)}

    def compute_hash(self) -> str:
        return sha256_hex(canonical(self.header()))

    def to_dict(self):
        return asdict(self)


class Blockchain:
    def __init__(self, house_ids: List[str], key_seed: int = 0):
        # simulated per-house signing keys (deterministic for reproducibility)
        self._keys = {h: hashlib.sha256(f"key|{h}|{key_seed}".encode()).digest() for h in house_ids}
        self.chain: List[Block] = []
        self.rejected: List[Dict] = []
        self.event_log: List[Dict] = []
        self._create_genesis()

    # ----------------------------------------------------------- construction
    def _create_genesis(self):
        g = Block(0, time.time(), "GENESIS", [], GENESIS_PREV)
        g.merkle_root = merkle_root([])
        g.hash = g.compute_hash()
        self.chain.append(g)

    def ensure_key(self, house: str):
        if house not in self._keys:
            self._keys[house] = hashlib.sha256(f"key|{house}|0".encode()).digest()

    @staticmethod
    def tx_core(tx: Dict) -> Dict:
        return {k: tx[k] for k in TX_FIELDS}

    def tx_hash(self, tx: Dict) -> str:
        return sha256_hex(canonical(self.tx_core(tx)))

    def sign(self, house: str, tx_hash: str) -> str:
        return hmac.new(self._keys[house], tx_hash.encode(), hashlib.sha256).hexdigest()

    def build_transaction(self, receipt) -> Dict:
        tx = {
            "tx_id": receipt.tx_id, "step": receipt.step, "sim_time": receipt.sim_time,
            "seller": receipt.seller, "buyer": receipt.buyer,
            "energy_kwh": round(receipt.delivered_kwh, 6),
            "price_per_kwh": round(receipt.price_per_kwh, 4),
            "total_payment_inr": round(receipt.gross_inr, 6),
            "fee_inr": round(receipt.fee_inr, 6),
            "seller_net_inr": round(receipt.seller_net_inr, 6),
            "status": "CONFIRMED",
        }
        h = self.tx_hash(tx)
        tx["tx_hash"] = h
        tx["buyer_sig"] = self.sign(receipt.buyer, h)
        tx["seller_sig"] = self.sign(receipt.seller, h)
        return tx

    def validate_transaction(self, tx: Dict, settlement_errors: List[str]) -> List[str]:
        errs = list(settlement_errors)
        if tx["energy_kwh"] <= 0:
            errs.append("energy must be positive")
        if tx["buyer"] == tx["seller"]:
            errs.append("buyer == seller")
        if abs(tx["total_payment_inr"] - tx["energy_kwh"] * tx["price_per_kwh"]) > 1e-3:
            errs.append("payment != energy x price")
        if any(tx["tx_id"] == t["tx_id"] for b in self.chain for t in b.transactions):
            errs.append("duplicate transaction id (double spend)")
        return errs

    def add_block(self, transactions: List[Dict], sim_time: str) -> Block:
        prev = self.chain[-1]
        blk = Block(prev.index + 1, time.time(), sim_time, transactions, prev.hash)
        blk.merkle_root = merkle_root([t["tx_hash"] for t in transactions])
        blk.hash = blk.compute_hash()
        self.chain.append(blk)
        for t in transactions:
            self.event_log.append({"tx_id": t["tx_id"], "block": blk.index, "hash": blk.hash})
        return blk

    # ----------------------------------------------------------- verification
    def verify_chain(self, chain: Optional[List[Block]] = None) -> Dict:
        chain = self.chain if chain is None else chain
        issues = []
        checks = []
        for i, b in enumerate(chain):
            row = {"block": b.index, "tx_hashes_ok": True, "signatures_ok": True,
                   "merkle_ok": True, "hash_ok": True, "link_ok": True, "index_ok": True}
            for t in b.transactions:
                h = self.tx_hash(t)
                if h != t.get("tx_hash"):
                    row["tx_hashes_ok"] = False
                    issues.append(f"Block {b.index}: transaction {t['tx_id']} content changed "
                                  f"(recomputed hash {h[:12]}... != stored {t.get('tx_hash','')[:12]}...)")
                for role in ("buyer", "seller"):
                    key = self._keys.get(t[role])
                    if key is None or not hmac.compare_digest(
                            hmac.new(key, t.get("tx_hash", "").encode(), hashlib.sha256).hexdigest(),
                            t.get(f"{role}_sig", "")):
                        row["signatures_ok"] = False
                        issues.append(f"Block {b.index}: {role} signature invalid on {t['tx_id']}")
            if merkle_root([t.get("tx_hash", "") for t in b.transactions]) != b.merkle_root:
                row["merkle_ok"] = False
                issues.append(f"Block {b.index}: Merkle root does not match its transactions")
            if b.compute_hash() != b.hash:
                row["hash_ok"] = False
                issues.append(f"Block {b.index}: block hash does not match block contents")
            if i == 0:
                if b.previous_hash != GENESIS_PREV:
                    row["link_ok"] = False
                    issues.append("Genesis block previous hash altered")
            else:
                if b.previous_hash != chain[i - 1].hash:
                    row["link_ok"] = False
                    issues.append(f"Block {b.index}: previous_hash does not equal hash of block "
                                  f"{chain[i-1].index} (chain broken)")
                if b.index != chain[i - 1].index + 1:
                    row["index_ok"] = False
                    issues.append(f"Block {b.index}: index out of sequence")
            checks.append(row)
        return {"valid": not issues, "issues": issues, "checks": checks, "blocks": len(chain),
                "transactions": sum(len(b.transactions) for b in chain)}

    # ----------------------------------------------------- tamper demonstration
    def tampered_copy(self, block_index: int, tx_pos: int, field_name: str, new_value,
                      recompute_block_hash: bool = False) -> List[Block]:
        """Deep-copy the chain and alter one transaction. Original is untouched."""
        fake = copy.deepcopy(self.chain)
        blk = fake[block_index]
        blk.transactions[tx_pos][field_name] = new_value
        if recompute_block_hash:  # a smarter attacker re-hashes the altered block
            for t in blk.transactions:
                t["tx_hash"] = self.tx_hash(t)
            blk.merkle_root = merkle_root([t["tx_hash"] for t in blk.transactions])
            blk.hash = blk.compute_hash()
        return fake

    def find_tx(self, tx_id: str):
        for b in self.chain:
            for t in b.transactions:
                if t["tx_id"] == tx_id:
                    return b, t
        return None, None

    def export_json(self) -> str:
        return json.dumps([b.to_dict() for b in self.chain], indent=2)
