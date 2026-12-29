import json

import pandas as pd
import streamlit as st

from views.common import kpi_row
from views.state import header, live
from visualization.theme import C


def pipeline(sim):
    rc = next((r for r in reversed(sim.settlement.receipts) if r.block_index is not None), None)
    if rc is None:
        st.info("No P2P trade has been recorded yet. Run the simulation (sunny day, from ~08:00) — every "
                "completed trade is recorded automatically.")
        return
    blk, tx = sim.ledger.find_tx(rc.tx_id)
    prev = sim.ledger.chain[blk.index - 1]
    settle_errs = sim.settlement.verify_receipt(rc)
    ver = sim.ledger.verify_chain()
    steps = [
        ("P2P trade completed", f"{rc.seller} → {rc.buyer} {rc.delivered_kwh:.4f} kWh at {rc.sim_time}", True),
        ("Transaction details created", f"{rc.tx_id} · tx_hash {tx['tx_hash'][:16]}…", True),
        ("Transaction validated", "energy > 0, buyer ≠ seller, payment = kWh × price, unique ID, "
                                  "HMAC tags from buyer & seller", True),
        ("Payment settlement checked", "wallet deltas & fee re-computed independently" if not settle_errs
         else "; ".join(settle_errs), not settle_errs),
        ("Transaction added to a block", f"Block #{blk.index} with {len(blk.transactions)} tx · Merkle root "
                                         f"{blk.merkle_root[:16]}…", True),
        ("SHA-256 hash generated", blk.hash, blk.compute_hash() == blk.hash),
        ("Previous block hash linked", f"prev = {blk.previous_hash[:24]}… = hash(Block #{prev.index})",
         blk.previous_hash == prev.hash),
        ("Ledger integrity verified", f"{ver['blocks']} blocks / {ver['transactions']} tx re-hashed",
         ver["valid"]),
        ("Transaction confirmation", rc.status, rc.status.startswith("CONFIRMED")),
    ]
    st.markdown("#### Automatic security pipeline — latest recorded trade")
    for i, (name, detail, ok) in enumerate(steps, 1):
        col = C["green"] if ok else C["red"]
        st.markdown(f'<div class="blk" style="border-left-color:{col};margin-bottom:4px">'
                    f'<b style="color:{col}">{"✔" if ok else "✘"} {i}. {name}</b><br>'
                    f'<span style="color:{C["muted"]}">{detail}</span></div>', unsafe_allow_html=True)


def chain_strip(sim, n=6):
    blocks = sim.ledger.chain[-n:]
    cols = st.columns(len(blocks))
    for c, b in zip(cols, blocks):
        c.markdown(f'<div class="blk"><b style="color:{C["cyan"]}">#{b.index}</b> '
                   f'<span style="color:{C["muted"]}">{b.sim_time}</span><br>'
                   f'tx: {len(b.transactions)}<br>prev: {b.previous_hash[:10]}…<br>'
                   f'hash: <span style="color:{C["green"]}">{b.hash[:10]}…</span></div>', unsafe_allow_html=True)
    st.caption("Each block stores the hash of the block before it ← so changing any old block breaks every later link.")


def body(sim):
    header("🔗 Blockchain Security — Local Ledger", sim)
    L = sim.ledger
    ver = L.verify_chain()
    kpi_row([
        ("Chain status", "VALID" if ver["valid"] else "BROKEN", "full re-verification", C["green"] if ver["valid"] else C["red"]),
        ("Blocks", f"{len(L.chain)}", "incl. genesis #0", C["cyan"]),
        ("Transactions", f"{ver['transactions']}", "confirmed trades", C["p2p"]),
        ("Rejected", f"{len(L.rejected)}", "failed validation", C["amber"]),
        ("Recording", "AUTOMATIC" if sim.cfg.blockchain_enabled else "DISABLED", "on every trade",
         C["cyan"] if sim.cfg.blockchain_enabled else C["red"]),
    ])
    if not sim.cfg.blockchain_enabled:
        st.warning("Blockchain recording is disabled in Simulation Control — trades settle but are NOT recorded.")
    st.write("")
    t1, t2, t3, t4 = st.tabs(["Pipeline", "Chain explorer", "Tampering demonstration", "What is secured?"])
    with t1:
        pipeline(sim)
        st.markdown("#### Latest blocks")
        chain_strip(sim)
    with t2:
        rows = [{"Block": b.index, "Sim time": b.sim_time, "Tx": len(b.transactions),
                 "Previous hash": b.previous_hash, "Merkle root": b.merkle_root, "Block hash": b.hash}
                for b in L.chain]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=260)
        bi = st.number_input("Inspect block #", 0, len(L.chain) - 1, len(L.chain) - 1, key="bc_blk")
        b = L.chain[int(bi)]
        st.markdown("**Block header (this exact JSON is hashed with SHA-256):**")
        st.code(json.dumps(b.header(), indent=2, sort_keys=True), language="json")
        st.markdown(f"`SHA-256(header)` = **`{b.compute_hash()}`**  · stored = `{b.hash}` · "
                    f"{'✔ match' if b.compute_hash() == b.hash else '✘ MISMATCH'}")
        if b.transactions:
            st.markdown("**Transactions in this block:**")
            st.dataframe(pd.DataFrame(b.transactions), hide_index=True, width="stretch")
        q = st.text_input("Look up a transaction ID (e.g. from a receipt)", key="bc_q")
        if q:
            fb, ft = L.find_tx(q.strip())
            if ft:
                st.success(f"Found in block #{fb.index} (hash {fb.hash[:24]}…)")
                st.json(ft)
            else:
                st.error("Transaction ID not on the ledger.")
        if st.button("🔍 Verify entire chain now", key="bc_ver"):
            v = L.verify_chain()
            msg = f"Chain {'VALID' if v['valid'] else 'INVALID'} — {v['blocks']} blocks, {v['transactions']} transactions checked."
            if v["valid"]:
                st.success(msg)
            else:
                st.error(msg)
            st.dataframe(pd.DataFrame(v["checks"]), hide_index=True, width="stretch", height=240)
        st.download_button("⬇ Export ledger (JSON)", L.export_json(), "ledger.json", "application/json")
    with t3:
        tx_blocks = [b.index for b in L.chain if b.transactions]
        if not tx_blocks:
            st.info("Record at least one trade first (run the sunny-day scenario).")
        else:
            st.markdown("A **deep copy** of the ledger is modified. The original ledger is never touched.")
            c1, c2, c3 = st.columns(3)
            bsel = c1.selectbox("Block to tamper", tx_blocks, key="tp_b")
            blk = L.chain[bsel]
            tpos = c2.selectbox("Transaction", range(len(blk.transactions)), key="tp_t",
                                format_func=lambda i: f"{blk.transactions[i]['tx_id']} {blk.transactions[i]['seller']}→{blk.transactions[i]['buyer']}")
            fld = c3.selectbox("Field to change", ["energy_kwh", "total_payment_inr", "buyer", "seller", "price_per_kwh"], key="tp_f")
            orig = blk.transactions[tpos][fld]
            if isinstance(orig, (int, float)):
                newv = st.number_input(f"New value (original {orig})", value=float(orig) * 10 + 1.0, key="tp_v")
            else:
                newv = st.text_input(f"New value (original {orig})", value="H99", key="tp_vs")
            smart = st.checkbox("Attacker also recomputes this block's hashes (smarter attack)", key="tp_smart")
            if st.button("🧨 Tamper copy & verify", type="primary", key="tp_go"):
                fake = L.tampered_copy(bsel, tpos, fld, newv, recompute_block_hash=smart)
                st.session_state.tamper = {"fake": L.verify_chain(fake), "orig": L.verify_chain(),
                                           "desc": f"Block #{bsel}, tx {blk.transactions[tpos]['tx_id']}: "
                                                   f"{fld} {orig} → {newv}" + (" (hashes recomputed)" if smart else "")}
            res = st.session_state.get("tamper")
            if res:
                a, b2 = st.columns(2)
                with a:
                    st.markdown("##### Tampered copy")
                    st.caption(res["desc"])
                    if res["fake"]["valid"]:
                        st.warning("Copy still verifies (no effective change).")
                    else:
                        st.error(f"TAMPERING DETECTED — {len(res['fake']['issues'])} integrity violation(s)")
                        for i in res["fake"]["issues"][:8]:
                            st.markdown(f"- {i}")
                with b2:
                    st.markdown("##### Original ledger")
                    if res["orig"]["valid"]:
                        st.success(f"Original ledger still VALID ({res['orig']['blocks']} blocks)")
                    else:
                        st.error("Original ledger invalid!")
                    st.caption("Original verified independently after the demonstration.")
    with t4:
        st.markdown("""
**What the ledger secures (tamper-evidence):**
- Every settled P2P trade (buyer, seller, kWh, price, payment, fee, time) is hashed with **SHA-256**.
- Transaction hashes are combined into a **Merkle root** stored in the block header.
- The header (index, time, Merkle root, previous hash) is hashed → the **block hash**.
- Each block stores the **previous block's hash**, so blocks form a chain back to the **genesis block**.
- Each transaction carries **HMAC-SHA256 tags** for buyer and seller (simulated signing keys).
- Before recording, the transaction and its **payment settlement** are re-checked independently.
- `verify_chain()` recomputes every hash and link; any edit to any past trade is detected.

**Honest limitations:** this is a **local, single-node, permissioned prototype**. There is **no
distributed network, no consensus, no mining / proof-of-work, no Ethereum or smart contracts**.
The signing keys are held by the same program, so it proves *tamper evidence* of the stored
record, not security against someone who controls the whole computer. See `docs/BLOCKCHAIN_SECURITY.md`.
""")


live(body)
