"""Blockchain ledger: hashing, linking, verification, tamper detection."""
import pytest

from core.blockchain import GENESIS_PREV, Blockchain, sha256_hex
from core.settlement import SettlementEngine


def chain_with_trades(n_blocks=3):
    s = SettlementEngine(["H1", "H2", "H3"], 1000.0)
    bc = Blockchain(["H1", "H2", "H3"])
    for k in range(n_blocks):
        rc = s.settle_trade(k, f"12:{k:02d}", "H1", "H2", 0.5 + k, 0.5 + k, 6.0, 1.0, 7.0, 3.0)
        tx = bc.build_transaction(rc)
        assert bc.validate_transaction(tx, s.verify_receipt(rc)) == []
        bc.add_block([tx], rc.sim_time)
    return bc


def test_genesis_block():
    bc = Blockchain(["H1"])
    g = bc.chain[0]
    assert g.index == 0 and g.previous_hash == GENESIS_PREV and g.hash == g.compute_hash()
    assert len(g.hash) == 64


def test_sha256_known_vector():
    assert sha256_hex("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_blocks_are_linked_and_valid():
    bc = chain_with_trades()
    for i in range(1, len(bc.chain)):
        assert bc.chain[i].previous_hash == bc.chain[i - 1].hash
    assert bc.verify_chain()["valid"]


@pytest.mark.parametrize("field,value", [("energy_kwh", 99.0), ("total_payment_inr", 0.01),
                                         ("buyer", "H3"), ("seller", "H3"), ("price_per_kwh", 1.0)])
def test_tampering_detected_and_original_untouched(field, value):
    bc = chain_with_trades()
    before = bc.export_json()
    fake = bc.tampered_copy(1, 0, field, value)
    res = bc.verify_chain(fake)
    assert not res["valid"] and res["issues"]
    assert bc.export_json() == before          # original ledger not corrupted
    assert bc.verify_chain()["valid"]


def test_smart_attacker_who_rehashes_is_still_detected():
    bc = chain_with_trades()
    fake = bc.tampered_copy(1, 0, "energy_kwh", 99.0, recompute_block_hash=True)
    res = bc.verify_chain(fake)
    assert not res["valid"]
    assert any("previous_hash" in i for i in res["issues"])     # next block link broken
    assert any("signature" in i for i in res["issues"])         # HMAC tags no longer match


def test_duplicate_transaction_rejected():
    s = SettlementEngine(["H1", "H2"], 1000.0)
    bc = Blockchain(["H1", "H2"])
    rc = s.settle_trade(0, "t", "H1", "H2", 1.0, 1.0, 6.0, 0.0, 7.0, 3.0)
    tx = bc.build_transaction(rc)
    bc.add_block([tx], "t")
    assert "duplicate transaction id (double spend)" in bc.validate_transaction(tx, [])
