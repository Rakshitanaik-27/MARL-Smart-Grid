"""Small rendering helpers shared by pages."""
from __future__ import annotations

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from visualization.digital_twin import render_svg
from visualization.theme import C, kpi


def twin(sim, highlight=None, height=720):
    svg = render_svg(sim, highlight).replace('width="100%"', 'width="100%" height="100%" preserveAspectRatio="xMidYMid meet"')
    components.html(f'<html><body style="margin:0;background:{C["bg"]};height:{height - 8}px;overflow:hidden">'
                    f'{svg}</body></html>', height=height)


def kpi_row(items):
    cols = st.columns(len(items))
    for c, it in zip(cols, items):
        c.markdown(kpi(*it), unsafe_allow_html=True)


def receipts_frame(sim, house=None) -> pd.DataFrame:
    rows = [rc for rc in sim.settlement.receipts if house in (None, rc.seller, rc.buyer)]
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([{
        "Tx ID": r.tx_id, "Time": r.sim_time, "Seller": r.seller, "Buyer": r.buyer,
        "Delivered kWh": round(r.delivered_kwh, 4), "Sent kWh": round(r.sent_kwh, 4),
        "Price ₹/kWh": r.price_per_kwh, "Buyer pays ₹": round(r.gross_inr, 4),
        "Fee ₹": round(r.fee_inr, 4), "Seller gets ₹": round(r.seller_net_inr, 4),
        "Block": r.block_index, "Status": r.status,
    } for r in rows])


def receipt_card(rc: dict):
    lines = "<br>".join(rc["calculation"])
    blk = (f"Block #{rc['block_index']} · hash {rc['block_hash'][:20]}…" if rc.get("block_hash")
           else "Not on ledger (blockchain recording disabled)")
    st.markdown(
        f'<div class="receipt"><b style="color:{C["green"]}">PAYMENT RECEIPT {rc["tx_id"]}</b> '
        f'<span style="color:{C["muted"]}">· {rc["sim_time"]} · {rc["status"]}</span><br>'
        f'{rc["seller"]} ➜ {rc["buyer"]} : <b>{rc["delivered_kwh"]:.4f} kWh</b> @ ₹{rc["price_per_kwh"]:.2f}/kWh '
        f'= <b>₹{rc["gross_inr"]:.4f}</b><br><br>{lines}<br><br>'
        f'<span style="color:{C["cyan"]}">{blk}</span></div>', unsafe_allow_html=True)


def wallets_frame(sim) -> pd.DataFrame:
    rows = []
    for h, w in sim.settlement.wallets.items():
        rows.append({
            "House": h, "Initial ₹": w.initial_balance, "P2P received ₹": round(w.p2p_received, 2),
            "P2P paid ₹": round(w.p2p_paid, 2), "Energy bought kWh": round(w.energy_bought_kwh, 3),
            "Energy sold kWh": round(w.energy_sold_kwh, 3), "Grid expense ₹": round(w.grid_expense, 2),
            "Export revenue ₹": round(w.grid_export_revenue, 2), "Fees paid ₹": round(w.fees_paid, 2),
            "Final balance ₹": round(w.balance, 2),
            "Check ✓": "OK" if abs(w.expected_balance() - w.balance) < 1e-6 else "MISMATCH",
        })
    return pd.DataFrame(rows)


def flows_frame(rec) -> pd.DataFrame:
    rows = []
    for h, f in rec.flows.items():
        rows.append({"House": h, "Solar": f["solar"], "Demand": f["demand"], "Self-use": f["self_consumed"],
                     "Batt chg": f["batt_charge"], "Batt dis": f["batt_discharge"],
                     "P2P sold": f["p2p_sold_sent"], "P2P bought": f["p2p_bought_received"],
                     "Grid imp": f["grid_import"], "Grid exp": f["grid_export"], "Curtailed": f["curtailed"],
                     "SOC %": f["soc_end"] * 100, "Balance err": f["solar"] + f["grid_import"]
                     + f["p2p_bought_received"] + f["batt_discharge"] - f["demand"] - f["batt_charge"]
                     - f["p2p_sold_sent"] - f["grid_export"] - f["curtailed"]})
    return pd.DataFrame(rows).round(4)
