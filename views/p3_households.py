import streamlit as st

from views.common import kpi_row, receipts_frame
from views.state import header, live
from visualization import charts
from visualization.theme import C


def body(sim):
    header("🏠 Household Monitoring", sim)
    hid = st.selectbox("Household", sim.ids, key="hh_sel",
                       format_func=lambda h: f"{h} — {next(x for x in sim.houses if x.hid == h).archetype.description}")
    h = next(x for x in sim.houses if x.hid == hid)
    w = sim.settlement.wallets[hid]
    df = charts.history_frame(sim, hid)
    tot = df.sum(numeric_only=True) if not df.empty else None
    g = lambda k: float(tot[k]) if tot is not None else 0.0
    kpi_row([
        ("Rooftop PV", f"{h.pv_kw:.1f} kWp", f"generated {g('solar'):.2f} kWh", C["solar"]),
        ("Consumption", f"{g('demand'):.2f} kWh", f"self-used solar {g('self_consumed'):.2f} kWh", C["load"]),
        ("Battery", f"{h.battery.soc*100:.0f} %", f"{h.battery.stored_kwh:.2f}/{h.battery.capacity_kwh:.1f} kWh · "
                                                 f"{h.battery.power_kw:.1f} kW max", C["charge"]),
        ("P2P sold / bought", f"{g('p2p_sold_sent'):.2f} / {g('p2p_bought_received'):.2f}", "kWh", C["p2p"]),
        ("Grid import / export", f"{g('grid_import'):.2f} / {g('grid_export'):.2f}", "kWh", C["import"]),
        ("Wallet", f"₹{w.balance:.2f}", f"started ₹{w.initial_balance:.0f}", C["green"]),
    ])
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.energy_balance_chart(df, f"{hid} energy per step (kWh)", 320), width="stretch", key="p3_c1")
    c2.plotly_chart(charts.battery_chart(df, 320, f"{hid} battery"), width="stretch", key="p3_c2")

    st.markdown(f"#### 💳 Virtual wallet — {hid}")
    a, b = st.columns([2, 3])
    with a:
        st.markdown(
            f'<div class="receipt">'
            f'Initial balance ........ ₹{w.initial_balance:10.2f}<br>'
            f'+ P2P money received ... ₹{w.p2p_received:10.2f}<br>'
            f'− P2P money paid ....... ₹{w.p2p_paid:10.2f}<br>'
            f'− Grid expenses ........ ₹{w.grid_expense:10.2f}<br>'
            f'+ Grid export revenue .. ₹{w.grid_export_revenue:10.2f}<br>'
            f'  (fees already deducted: ₹{w.fees_paid:.2f})<br>'
            f'= <b>Final balance ....... ₹{w.balance:10.2f}</b><br><br>'
            f'Energy bought P2P: {w.energy_bought_kwh:.3f} kWh · sold P2P: {w.energy_sold_kwh:.3f} kWh<br>'
            f'Grid import: {w.grid_import_kwh:.3f} kWh · export: {w.grid_export_kwh:.3f} kWh<br>'
            f'Trades: {w.trades} · Check: '
            f'{"✓ balance = initial + received − paid − grid + export" if abs(w.expected_balance()-w.balance)<1e-6 else "✗ MISMATCH"}'
            f'</div>', unsafe_allow_html=True)
        if not df.empty:
            gridonly = float(df.grid_only_cost.sum())
            net = float(df.net_cost.sum())
            st.markdown(f'<div class="note">Electricity cost if {hid} bought everything from the grid: '
                        f'<b>₹{gridonly:.2f}</b><br>Actual net electricity cost: <b>₹{net:.2f}</b><br>'
                        f'Household saving: <b style="color:{C["green"]}">₹{gridonly-net:.2f}</b></div>',
                        unsafe_allow_html=True)
    with b:
        rf = receipts_frame(sim, hid)
        if rf.empty:
            st.info("No P2P trades for this house yet.")
        else:
            st.dataframe(rf, width="stretch", hide_index=True, height=320)
    if not df.empty:
        with st.expander("Step-by-step data for this household"):
            st.dataframe(df.round(4), width="stretch", hide_index=True)


live(body)
