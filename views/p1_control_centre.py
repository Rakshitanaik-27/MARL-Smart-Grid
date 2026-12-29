import streamlit as st

from views.common import kpi_row, receipt_card, twin
from views.state import header, live
from visualization import charts
from visualization.theme import C


def body(sim):
    header("⚡ Smart Grid Control Centre", sim)
    S = sim.summary()
    cap = sum(h.battery.capacity_kwh for h in sim.houses)
    stored = sum(h.battery.stored_kwh for h in sim.houses)
    if S:
        kpi_row([
            ("Total generation", f"{S['solar_kwh']:.1f} kWh", "solar PV so far", C["solar"]),
            ("Total consumption", f"{S['demand_kwh']:.1f} kWh", "household load", C["load"]),
            ("Grid dependency", f"{S['grid_dependency_pct']:.1f} %", f"import {S['grid_import_kwh']:.1f} kWh",
             C["amber"] if S["grid_dependency_pct"] > 50 else C["green"]),
            ("Battery storage", f"{stored:.1f}/{cap:.0f} kWh", f"{100*stored/cap:.0f}% community SOC", C["charge"]),
            ("P2P volume", f"{S['p2p_traded_kwh']:.2f} kWh", f"{S['trades']} trades", C["p2p"]),
            ("Community saving", f"₹{S['community_saving_inr']:.2f}", "vs grid-only households", C["green"]),
            ("Ledger", "VALID" if sim.ledger.verify_chain()["valid"] else "BROKEN",
             f"{len(sim.ledger.chain)} blocks", C["cyan"]),
        ])
    else:
        kpi_row([
            ("Households", f"{len(sim.houses)}", "connected to feeder", C["cyan"]),
            ("PV capacity", f"{sum(h.pv_kw for h in sim.houses):.1f} kWp", "rooftop solar", C["solar"]),
            ("Storage", f"{stored:.1f}/{cap:.0f} kWh", "initial battery energy", C["charge"]),
            ("Wallets", f"₹{sim.cfg.initial_wallet:.0f} each", "virtual INR", C["green"]),
            ("Ledger", "GENESIS", "block #0 created", C["cyan"]),
        ])
        st.info("Press **▶ Start** (sidebar) to run the day, or **⏭ Step** to advance 15 minutes.")
    st.write("")
    twin(sim)
    df = charts.history_frame(sim)
    c1, c2 = st.columns([3, 2])
    c1.plotly_chart(charts.energy_balance_chart(df), width="stretch", key="p1_c1")
    c2.plotly_chart(charts.cost_chart(df), width="stretch", key="p1_c2")
    rec = sim.history[-1] if sim.history else None
    if rec:
        st.markdown("#### Latest step activity")
        a, b = st.columns([3, 2])
        with a:
            if rec.receipts:
                biggest = max(rec.receipts, key=lambda r: r["delivered_kwh"])
                receipt_card(biggest)
                if len(rec.receipts) > 1:
                    st.caption(f"+{len(rec.receipts)-1} more trade(s) this step — see P2P Marketplace.")
            else:
                st.markdown(f'<div class="note">No P2P trade at {rec.sim_time}: '
                            f'supply {rec.market["total_supply"]:.3f} kWh, demand {rec.market["total_demand"]:.3f} kWh'
                            f'{" (P2P disabled)" if not sim.cfg.p2p_enabled else ""}.</div>', unsafe_allow_html=True)
        with b:
            if rec.block:
                st.markdown(f'<div class="blk"><b style="color:{C["cyan"]}">BLOCK #{rec.block["index"]} ADDED</b><br>'
                            f'tx count : {rec.block["tx_count"]}<br>hash : {rec.block["hash"][:32]}…<br>'
                            f'prev : {rec.block["previous_hash"][:32]}…<br>merkle: {rec.block["merkle_root"][:32]}…<br>'
                            f'chain verified: <b style="color:{C["green"] if rec.ledger_valid else C["red"]}">'
                            f'{rec.ledger_valid}</b></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="mono" style="color:{C["muted"]};margin-top:8px">'
                        f'Energy balance error (max house): {rec.energy_balance_error:.2e} kWh<br>'
                        f'Money conservation error: ₹{rec.money_balance_error:.2e}</div>', unsafe_allow_html=True)


live(body)
