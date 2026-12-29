"""
Shared Streamlit session state + the live simulation runner.

The SmartGridSimulation object lives in st.session_state so every page shows
the SAME running community. `live(body)` wraps a page body in a Streamlit
fragment that re-runs every `speed` seconds while the simulation is running;
each re-run advances the simulation by `steps_per_tick` real steps and then
redraws the page from the new state.
"""
from __future__ import annotations

import streamlit as st

from config.settings import SimConfig
from core.scenarios import SCENARIOS, apply_scenario
from core.simulation import SmartGridSimulation
from visualization.theme import C, pill


def init_state():
    ss = st.session_state
    if "cfg" not in ss:
        ss.cfg = apply_scenario(SimConfig(), "sunny")
    if "sim" not in ss:
        ss.sim = SmartGridSimulation(ss.cfg)
    ss.setdefault("running", False)
    ss.setdefault("speed", 1.0)
    ss.setdefault("steps_per_tick", 1)


def get_sim() -> SmartGridSimulation:
    init_state()
    return st.session_state.sim


def reset_sim(cfg: SimConfig | None = None):
    ss = st.session_state
    if cfg is not None:
        ss.cfg = cfg
    ss.sim = SmartGridSimulation(ss.cfg)
    ss.running = False


def load_scenario(key: str, policy: str | None = None):
    cfg = apply_scenario(st.session_state.cfg, key)
    if policy:
        cfg = cfg.copy(policy=policy)
    reset_sim(cfg)


def header(title: str, sim: SmartGridSimulation):
    rec = sim.history[-1] if sim.history else None
    t = rec.sim_time if rec else "not started"
    state = "RUNNING" if st.session_state.running and not sim.done else ("COMPLETE" if sim.done else "PAUSED")
    scol = {"RUNNING": C["green"], "PAUSED": C["amber"], "COMPLETE": C["cyan"]}[state]
    pol = sim.policy
    pcol = C["red"] if pol.status == "fallback" else (C["green"] if pol.kind == "marl" else C["blue"])
    sc = SCENARIOS.get(sim.cfg.scenario, {}).get("title", sim.cfg.scenario)
    st.markdown(
        f'<div class="hdr"><div class="title">{title}</div><div>'
        f'{pill(state, scol)}{pill(sc, C["cyan"])}{pill(pol.name, pcol)}'
        f'{pill("P2P ON" if sim.cfg.p2p_enabled else "P2P OFF", C["green"] if sim.cfg.p2p_enabled else C["red"])}'
        f'{pill("LEDGER ON" if sim.cfg.blockchain_enabled else "LEDGER OFF", C["cyan"] if sim.cfg.blockchain_enabled else C["red"])}'
        f'</div><div class="meta">t = {t} · step {len(sim.history)}/{sim.steps_total}</div></div>',
        unsafe_allow_html=True)
    if pol.status == "fallback":
        st.warning(pol.status_message)


def live(body):
    """Run `body(sim)` inside an auto-refreshing fragment while running."""
    init_state()
    interval = st.session_state.speed if st.session_state.running else None

    @st.fragment(run_every=interval)
    def _fragment():
        sim = st.session_state.sim
        if st.session_state.running and not sim.done:
            for _ in range(int(st.session_state.steps_per_tick)):
                if sim.done:
                    break
                sim.step()
            if sim.done:
                st.session_state.running = False
        body(sim)

    _fragment()


def sidebar_controls():
    init_state()
    ss = st.session_state
    sim = ss.sim
    with st.sidebar:
        st.markdown(f"<div style='color:{C['cyan']};font-weight:700;letter-spacing:1px'>⚡ SIMULATION</div>",
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        if not ss.running:
            label = "▶ Start" if not sim.history else "▶ Resume"
            if c1.button(label, width="stretch", disabled=sim.done, type="primary"):
                ss.running = True
                st.rerun()
        else:
            if c1.button("⏸ Pause", width="stretch"):
                ss.running = False
                st.rerun()
        if c2.button("⏭ Step", width="stretch", disabled=sim.done or ss.running):
            sim.step()
            st.rerun()
        c3, c4 = st.columns(2)
        if c3.button("↺ Reset", width="stretch"):
            reset_sim()
            st.rerun()
        if c4.button("⏩ To end", width="stretch", disabled=sim.done):
            ss.running = False
            sim.run()
            st.rerun()
        times = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
        r1, r2 = st.columns([3, 2])
        target = r1.selectbox("Run until (sim time)", times, index=48, key="run_until",
                              label_visibility="collapsed")
        if r2.button("⏩ Run", width="stretch", disabled=sim.done, help="Advance real steps up to this time"):
            ss.running = False
            tgt = times.index(target)
            while not sim.done and sim.t <= tgt:
                sim.step()
            st.rerun()
        ss.speed = st.select_slider("Tick interval (s)", [0.5, 1.0, 1.5, 2.0, 3.0], value=ss.speed)
        ss.steps_per_tick = st.select_slider("Steps per tick", [1, 2, 4, 8], value=ss.steps_per_tick)
        st.caption(f"Scenario: **{SCENARIOS.get(sim.cfg.scenario, {}).get('title', sim.cfg.scenario)}**  \n"
                   f"Policy: **{sim.policy.name}**  \n"
                   f"Progress: {len(sim.history)}/{sim.steps_total} steps (15 min each)")
        st.progress(len(sim.history) / max(sim.steps_total, 1))
