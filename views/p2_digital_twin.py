import streamlit as st

from core.actions import ACTION_LABELS, Action
from views.common import flows_frame, twin
from views.state import header, live
from visualization.theme import C


def body(sim):
    header("🏘️ Digital Twin — Virtual Microgrid", sim)
    sel = st.radio("Inspect household (highlights its trades)", ["All"] + sim.ids, horizontal=True,
                   key="dt_sel")
    twin(sim, None if sel == "All" else sel)
    st.caption("Hover over a house for its full state. Lines animate only when the simulation reports "
               "energy flowing on them; arrows show the physical direction. Values are kWh in the last 15-minute step.")
    rec = sim.history[-1] if sim.history else None
    if not rec:
        st.info("Run or step the simulation to see energy flows.")
        return
    if sel != "All":
        f = rec.flows[sel]
        h = next(x for x in sim.houses if x.hid == sel)
        st.markdown(f"#### {sel} — {h.archetype.description}")
        c = st.columns(4)
        c[0].metric("Solar", f"{f['solar']:.3f} kWh", f"{f['solar']/sim.cfg.dt_hours:.2f} kW")
        c[1].metric("Demand", f"{f['demand']:.3f} kWh", f"{f['demand']/sim.cfg.dt_hours:.2f} kW")
        c[2].metric("Battery SOC", f"{f['soc_end']*100:.1f} %", f"{(f['soc_end']-f['soc_start'])*100:+.2f} pp")
        c[3].metric("Agent action", ACTION_LABELS[Action(rec.actions[sel])])
        st.markdown("**Energy balance at the house bus (inflows = outflows):**")
        st.code(
            f"solar {f['solar']:.4f} + grid import {f['grid_import']:.4f} + P2P bought {f['p2p_bought_received']:.4f}"
            f" + battery discharge {f['batt_discharge']:.4f}\n"
            f"  = demand {f['demand']:.4f} + battery charge {f['batt_charge']:.4f} + P2P sold {f['p2p_sold_sent']:.4f}"
            f" + grid export {f['grid_export']:.4f} + curtailed {f['curtailed']:.4f}\n"
            f"inflow  = {f['solar']+f['grid_import']+f['p2p_bought_received']+f['batt_discharge']:.6f} kWh\n"
            f"outflow = {f['demand']+f['batt_charge']+f['p2p_sold_sent']+f['grid_export']+f['curtailed']:.6f} kWh",
            language="text")
        st.markdown(f'<div class="note">{rec.decisions[sel]["explanation"]}</div>', unsafe_allow_html=True)
    st.markdown("#### All energy flows in this step (kWh)")
    st.dataframe(flows_frame(rec), width="stretch", hide_index=True)


live(body)
