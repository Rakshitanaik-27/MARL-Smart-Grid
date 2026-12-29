import pandas as pd
import streamlit as st

from config.settings import MATCHING_METHODS
from views.common import kpi_row, receipt_card, receipts_frame, wallets_frame
from views.state import header, live
from visualization import charts
from visualization.theme import C


def body(sim):
    header("🔁 P2P Energy Marketplace", sim)
    cfg = sim.cfg
    rec = sim.history[-1] if sim.history else None
    st.markdown(f'<div class="note"><b>Matching method: {cfg.matching_method}</b> — '
                f'{MATCHING_METHODS[cfg.matching_method]}<br>'
                f'Price mode: <b>{cfg.p2p_price_mode}</b> · feeder loss {cfg.p2p_line_loss_pct:.1f}% · '
                f'fee {cfg.transaction_fee_pct:.1f}% of trade value (paid by seller). '
                f'Unmatched demand → main grid; unmatched surplus → '
                f'{"grid export" if cfg.allow_grid_export else "curtailment"}.</div>', unsafe_allow_html=True)
    if not cfg.p2p_enabled:
        st.warning("P2P trading is DISABLED in this run: every deficit is imported from the main grid.")
    if not rec:
        st.info("Run or step the simulation to open the market.")
        return
    m = rec.market
    kpi_row([
        ("Market time", rec.sim_time, f"{rec.tariff_band} tariff", C["cyan"]),
        ("P2P price", f"₹{rec.p2p_price:.2f}", f"grid ₹{rec.grid_price:.2f} · export ₹{rec.export_price:.2f}", C["green"]),
        ("Supply offered", f"{m['total_supply']:.3f} kWh", f"{len(m['offers'])} sellers", C["solar"]),
        ("Demand requested", f"{m['total_demand']:.3f} kWh", f"{len(m['requests'])} buyers", C["red"]),
        ("Traded (delivered)", f"{m['total_traded']:.3f} kWh", f"{len(m['trades'])} trades", C["p2p"]),
    ])
    st.write("")
    a, b, c = st.columns(3)
    with a:
        st.markdown("##### 🟢 Sellers — offers")
        st.dataframe(pd.DataFrame([{"Seller": k, "Offer kWh": round(v, 4), "Sold kWh": round(m["sold_sent"][k], 4),
                                    "Unsold kWh": round(m["unmatched_offers"][k], 4)} for k, v in m["offers"].items()]),
                     hide_index=True, width="stretch")
    with b:
        st.markdown("##### 🔴 Buyers — requests")
        st.dataframe(pd.DataFrame([{"Buyer": k, "Request kWh": round(v, 4), "Received kWh": round(m["bought"][k], 4),
                                    "From grid kWh": round(m["unmatched_requests"][k], 4),
                                    "Wallet-capped kWh": round(m["capped_requests"].get(k, 0), 4)}
                                   for k, v in m["requests"].items()]), hide_index=True, width="stretch")
    with c:
        st.markdown("##### 🤝 Matched allocation")
        if m["trades"]:
            st.dataframe(pd.DataFrame([{"Trade": f"{t['seller']} → {t['buyer']}", "Delivered kWh": round(t["delivered_kwh"], 4),
                                        "Sent kWh": round(t["sent_kwh"], 4), "Loss kWh": round(t["loss_kwh"], 4)}
                                       for t in m["trades"]]), hide_index=True, width="stretch")
        else:
            reason = "no sellers" if not m["offers"] else ("no buyers" if not m["requests"] else "no match")
            st.info(f"No trade this step ({reason}).")
    if m["requests"] or m["offers"]:
        st.caption(f"Check: Σ sold {sum(m['sold_sent'].values()):.4f} kWh ≤ Σ offered {m['total_supply']:.4f} · "
                   f"Σ received {sum(m['bought'].values()):.4f} ≤ Σ requested {m['total_demand']:.4f} · "
                   f"each kWh allocated once.")
    if rec.receipts:
        st.markdown("#### 🧾 Payment receipts — this step")
        cols = st.columns(min(2, len(rec.receipts)))
        for i, rc in enumerate(rec.receipts[:6]):
            with cols[i % len(cols)]:
                receipt_card(rc)
    st.markdown("#### 📜 All completed trades")
    rf = receipts_frame(sim)
    if rf.empty:
        st.info("No trades yet.")
    else:
        f1, f2 = st.columns(2)
        s = f1.multiselect("Seller", sorted(rf.Seller.unique()), key="mk_s")
        bsel = f2.multiselect("Buyer", sorted(rf.Buyer.unique()), key="mk_b")
        mask = pd.Series(True, index=rf.index)
        if s:
            mask &= rf.Seller.isin(s)
        if bsel:
            mask &= rf.Buyer.isin(bsel)
        view = rf[mask]
        st.dataframe(view, hide_index=True, width="stretch", height=280)
        st.caption(f"{len(view)} trades · {view['Delivered kWh'].sum():.3f} kWh · buyers paid "
                   f"₹{view['Buyer pays ₹'].sum():.2f} · fees ₹{view['Fee ₹'].sum():.2f}")
        tx = st.selectbox("Inspect the exact calculation of a trade", rf["Tx ID"].tolist()[::-1], key="mk_tx")
        rc = next(r for r in sim.settlement.receipts if r.tx_id == tx)
        receipt_card(rc.to_dict() | {"calculation": rc.calculation_lines()})
    st.markdown("#### 💰 Wallets")
    st.dataframe(wallets_frame(sim), hide_index=True, width="stretch")
    st.caption(f"Community operator collected ₹{sim.settlement.operator_fees:.2f} in fees · "
               f"money conservation error ₹{sim.settlement.money_conservation_error():.2e}")
    st.plotly_chart(charts.price_chart(charts.history_frame(sim), cfg.grid_export_price), width="stretch", key="p4_c1")


live(body)
