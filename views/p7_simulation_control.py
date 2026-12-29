import json

import plotly.graph_objects as go
import streamlit as st

from agents.registry import POLICIES
from config.settings import MATCHING_METHODS, SimConfig
from core.profiles import community_profiles, hours_axis
from core.scenarios import SCENARIOS, apply_scenario
from views.state import get_sim, header, live, load_scenario, reset_sim
from visualization import charts
from visualization.theme import C

sim = get_sim()
cfg: SimConfig = st.session_state.cfg
header("🎛️ Simulation Control", sim)

st.markdown("#### 1 · Scenario")
c1, c2, c3 = st.columns([2, 2, 1])
sc = c1.selectbox("Scenario", list(SCENARIOS), index=list(SCENARIOS).index(cfg.scenario) if cfg.scenario in SCENARIOS else 0,
                  format_func=lambda k: SCENARIOS[k]["title"], key="sc_pick")
pol = c2.selectbox("Agent / baseline policy", list(POLICIES), index=list(POLICIES).index(cfg.policy),
                   format_func=lambda k: POLICIES[k], key="pol_pick")
c1.caption(SCENARIOS[sc]["story"])
c2.caption("MARL policies need checkpoints in models/. If missing, a labelled rule-based fallback runs.")
c3.write("")
if c3.button("Load scenario", type="primary", width="stretch"):
    load_scenario(sc, pol)
    st.success(f"Loaded {SCENARIOS[sc]['title']} with {POLICIES[pol]} — press ▶ Start.")
    st.rerun()

st.markdown("#### 2 · Parameters")
with st.form("params"):
    a, b, c, d = st.columns(4)
    with a:
        st.markdown("**Community & solar**")
        n_houses = st.slider("Household count", 2, 12, cfg.n_houses)
        solar_scale = st.slider("Solar level (1 = clear sky)", 0.0, 1.3, float(cfg.solar_scale), 0.05)
        cloud = st.slider("Cloud variability", 0.0, 0.6, float(cfg.cloud_variability), 0.01)
        seed = st.number_input("Random seed", 0, 10_000, cfg.seed)
    with b:
        st.markdown("**Demand & battery**")
        demand_scale = st.slider("Demand level", 0.3, 2.0, float(cfg.demand_scale), 0.05)
        noise = st.slider("Demand noise ±", 0.0, 0.3, float(cfg.demand_noise), 0.01)
        battery_scale = st.slider("Battery size ×", 0.0, 2.0, float(cfg.battery_scale), 0.1)
        init_soc = st.slider("Initial SOC", 0.0, 1.0, float(cfg.initial_soc), 0.05)
        soc_min, soc_max = st.slider("SOC operating window", 0.0, 1.0, (float(cfg.soc_min), float(cfg.soc_max)), 0.05)
        eta = st.slider("Charge / discharge efficiency", 0.80, 1.0, float(cfg.charge_efficiency), 0.01)
    with c:
        st.markdown("**Prices (virtual ₹/kWh, illustrative)**")
        p_off = st.number_input("Grid import off-peak (00–06)", 0.0, 50.0, float(cfg.grid_price_offpeak), 0.5)
        p_norm = st.number_input("Grid import normal", 0.0, 50.0, float(cfg.grid_price_normal), 0.5)
        p_peak = st.number_input("Grid import peak (18–22)", 0.0, 50.0, float(cfg.grid_price_peak), 0.5)
        p_exp = st.number_input("Grid export price", 0.0, 50.0, float(cfg.grid_export_price), 0.5)
        mode = st.radio("P2P price mode", ["fixed", "midpoint"], index=["fixed", "midpoint"].index(cfg.p2p_price_mode),
                        horizontal=True, help="midpoint = (grid import + export) / 2 at each step")
        p2p = st.number_input("P2P price (fixed mode)", 0.0, 50.0, float(cfg.p2p_price), 0.5)
    with d:
        st.markdown("**Market, money & ledger**")
        p2p_on = st.toggle("Enable P2P trading", cfg.p2p_enabled)
        bc_on = st.toggle("Enable blockchain recording", cfg.blockchain_enabled)
        export_on = st.toggle("Allow grid export", cfg.allow_grid_export)
        method = st.selectbox("Matching method", list(MATCHING_METHODS), index=list(MATCHING_METHODS).index(cfg.matching_method))
        fee = st.number_input("Transaction fee %", 0.0, 20.0, float(cfg.transaction_fee_pct), 0.5)
        loss = st.number_input("Feeder loss %", 0.0, 20.0, float(cfg.p2p_line_loss_pct), 0.5)
        wallet = st.number_input("Initial wallet ₹", 0.0, 100000.0, float(cfg.initial_wallet), 100.0)
    st.caption(MATCHING_METHODS[method])
    go_btn = st.form_submit_button("Apply parameters & reset simulation", type="primary")
if go_btn:
    new = cfg.copy(n_houses=int(n_houses), solar_scale=solar_scale, cloud_variability=cloud, seed=int(seed),
                   demand_scale=demand_scale, demand_noise=noise, battery_scale=battery_scale, initial_soc=init_soc,
                   soc_min=soc_min, soc_max=max(soc_max, soc_min + 0.05), charge_efficiency=eta, discharge_efficiency=eta,
                   grid_price_offpeak=p_off, grid_price_normal=p_norm, grid_price_peak=p_peak, grid_export_price=p_exp,
                   p2p_price_mode=mode, p2p_price=p2p, p2p_enabled=p2p_on, blockchain_enabled=bc_on,
                   allow_grid_export=export_on, matching_method=method, transaction_fee_pct=fee,
                   p2p_line_loss_pct=loss, initial_wallet=wallet, policy=pol, scenario="custom")
    reset_sim(new)
    st.success("Parameters applied; simulation reset to the start of the day.")
    st.rerun()
for w in cfg.validate():
    st.warning(w)

st.markdown("#### 3 · Profiles for this configuration (the exact inputs the simulator will use)")
archs, solar, demand = community_profiles(cfg)
hrs = hours_axis(cfg)
fig = go.Figure()
for i, a in enumerate(archs):
    fig.add_trace(go.Scatter(x=hrs, y=solar[i] / cfg.dt_hours, name=f"{a.name} PV", line=dict(width=1.5)))
fig.add_trace(go.Scatter(x=hrs, y=demand.sum(0) / cfg.dt_hours / len(archs), name="Mean demand", line=dict(color=C["load"], width=3, dash="dash")))
fig.update_layout(title="Solar power per house and mean household demand (kW)", height=300, xaxis_title="hour")
st.plotly_chart(fig, width="stretch", key="p7_c1")


def timeline(sim):
    st.markdown("#### 4 · Live simulation timeline")
    st.progress(len(sim.history) / max(sim.steps_total, 1),
                text=f"{len(sim.history)}/{sim.steps_total} steps · "
                     f"{sim.history[-1].sim_time if sim.history else 'not started'}")
    st.plotly_chart(charts.energy_balance_chart(charts.history_frame(sim), height=280), width="stretch", key="p7_c2")


live(timeline)
with st.expander("Active configuration (JSON)"):
    st.code(json.dumps(cfg.to_dict(), indent=2), language="json")
