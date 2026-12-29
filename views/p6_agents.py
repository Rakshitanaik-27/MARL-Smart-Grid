import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from agents.registry import checkpoint_status
from core.actions import ACTION_LABELS, ACTION_SHORT, Action, N_ACTIONS
from core.observation import OBS_NAMES
from views.state import header, live
from visualization.theme import C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def status_cards(sim):
    cs = checkpoint_status()
    cols = st.columns(3)
    for c, key in zip(cols[:2], ["mappo", "iql"]):
        s = cs[key]
        ok = s["status"] == "ready"
        meta = s.get("meta") or {}
        extra = (f"trained {meta.get('trained_at', '?')} · {meta.get('train_seconds', '?')} s"
                 if ok else "run: python -m training.train_all")
        c.markdown(f'<div class="blk" style="border-left-color:{C["green"] if ok else C["red"]}">'
                   f'<b>{key.upper()} checkpoint: {"READY" if ok else "MISSING"}</b><br>'
                   f'<span style="color:{C["muted"]}">{s["message"]}<br>{extra}</span></div>', unsafe_allow_html=True)
    p = sim.policy
    col = C["red"] if p.status == "fallback" else (C["green"] if p.kind == "marl" else C["blue"])
    cols[2].markdown(f'<div class="blk" style="border-left-color:{col}"><b>Active policy: {p.name}</b><br>'
                     f'<span style="color:{C["muted"]}">type: {p.kind} · status: {p.status}<br>{p.status_message}</span></div>',
                     unsafe_allow_html=True)


def body(sim):
    header("🤖 MARL Agent Monitoring", sim)
    status_cards(sim)
    rec = sim.history[-1] if sim.history else None
    if not rec:
        st.info("Run or step the simulation to see agent decisions.")
    else:
        st.markdown(f"#### Decisions at {rec.sim_time} ({rec.tariff_band} tariff ₹{rec.grid_price:.2f}/kWh)")
        rows = []
        for h, d in rec.decisions.items():
            o = d["observation"]
            f = rec.flows[h]
            rows.append({"House": h, "Demand kWh": round(o["demand_kwh"], 3), "Solar kWh": round(o["solar_kwh"], 3),
                         "SOC %": round(o["soc"] * 100, 1), "Surplus kWh": round(o["surplus_kwh"], 3),
                         "Deficit kWh": round(o["deficit_kwh"], 3), "Grid ₹": o["grid_price"], "P2P ₹": o["p2p_price"],
                         "Action": ACTION_SHORT[Action(d["action"])], "Reward": round(d["reward"], 3),
                         "Result: grid imp": round(f["grid_import"], 3), "P2P sold": round(f["p2p_sold_sent"], 3),
                         "P2P bought": round(f["p2p_bought_received"], 3)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        hid = st.selectbox("Agent details", sim.ids, key="ag_sel")
        d = rec.decisions[hid]
        a, b = st.columns([3, 2])
        with a:
            st.markdown(f"**{hid} selected:** `{ACTION_LABELS[Action(d['action'])]}` · reward **{d['reward']:.3f}**")
            st.markdown(f'<div class="note">{d["explanation"]}</div>', unsafe_allow_html=True)
            st.markdown("**Observation vector given to the policy (normalised):**")
            st.dataframe(pd.DataFrame([d["obs_vector"]], columns=OBS_NAMES), hide_index=True, width="stretch")
        with b:
            det = d["policy_detail"]
            names = [ACTION_SHORT[Action(i)] for i in range(N_ACTIONS)]
            if "action_probabilities" in det:
                fig = go.Figure(go.Bar(x=names, y=det["action_probabilities"], marker_color=C["cyan"]))
                fig.update_layout(title="MAPPO actor π(a | o) — action probabilities", height=280, yaxis_range=[0, 1])
                st.plotly_chart(fig, width="stretch", key="p6_c1")
            elif "q_values" in det:
                fig = go.Figure(go.Bar(x=names, y=det["q_values"], marker_color=C["green"]))
                fig.update_layout(title=f"IQL Q-values for state #{det['state_id']}", height=280)
                st.plotly_chart(fig, width="stretch", key="p6_c2")
            else:
                st.markdown(f"**Rule applied:** {det.get('rule', '—')}")
            st.caption(f"Selection: {det.get('selection', 'deterministic rule')}")
        # action timeline
        if len(sim.history) > 1:
            z = [[r.actions[h] for r in sim.history] for h in sim.ids]
            fig = go.Figure(go.Heatmap(z=z, x=[r.sim_time for r in sim.history], y=sim.ids, zmin=0, zmax=N_ACTIONS - 1,
                                       colorscale=[[0, "#334155"], [0.25, C["solar"]], [0.5, C["charge"]],
                                                   [0.75, C["green"]], [1, C["discharge"]]],
                                       colorbar=dict(tickvals=list(range(N_ACTIONS)), ticktext=names)))
            fig.update_layout(title="Action timeline per agent", height=280)
            st.plotly_chart(fig, width="stretch", key="p6_c3")
            rw = pd.DataFrame({h: [r.rewards[h] for r in sim.history] for h in sim.ids},
                              index=[r.sim_time for r in sim.history]).cumsum()
            fig = go.Figure([go.Scatter(x=rw.index, y=rw[h], name=h) for h in sim.ids])
            fig.update_layout(title="Cumulative reward per agent (reward = −(net ₹ cost + battery wear))", height=300)
            st.plotly_chart(fig, width="stretch", key="p6_c4")
    st.markdown("#### Training curves (from results/*_training_log.csv)")
    c1, c2 = st.columns(2)
    for c, (fname, x, y, title) in zip([c1, c2], [
        ("mappo_training_log.csv", "iteration", "mean_team_reward", "MAPPO: mean team reward per iteration"),
        ("iql_training_log.csv", "episode", "team_reward", "IQL: team reward per episode (rolling 100)")]):
        p = os.path.join(ROOT, "results", fname)
        if os.path.exists(p):
            df = pd.read_csv(p)
            yy = df[y].rolling(100 if "iql" in fname else 10, min_periods=1).mean()
            fig = go.Figure(go.Scatter(x=df[x], y=yy, line=dict(color=C["cyan"])))
            fig.update_layout(title=title, height=280, xaxis_title=x, yaxis_title="reward")
            c.plotly_chart(fig, width="stretch", key=f"p6_train_{fname}")
            c.caption("Each episode is a different randomised day, so raw rewards vary with weather and demand.")
        else:
            c.info(f"{fname} not found — train with `python -m training.train_all`.")


live(body)
