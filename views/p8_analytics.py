import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from agents.registry import POLICIES
from evaluation.evaluate import compare_p2p, load_results, run_once
from views.state import get_sim, header, live
from visualization import charts
from visualization.theme import C

ROWS = [("community_net_cost_inr", "Net electricity cost (₹)"), ("community_saving_inr", "Saving vs grid-only (₹)"),
        ("cost_adjusted_inr", "Cost incl. battery wear & stored-energy change (₹)"),
        ("grid_import_kwh", "Grid import (kWh)"), ("grid_export_kwh", "Grid export (kWh)"),
        ("p2p_traded_kwh", "P2P traded (kWh)"), ("grid_dependency_pct", "Grid dependency (%)"),
        ("self_sufficiency_pct", "Self-sufficiency (%)"), ("renewable_utilisation_pct", "Local use of solar (%)"),
        ("peak_grid_import_kw", "Peak grid import (kW)"), ("trades", "P2P trades"), ("blocks", "Ledger blocks")]


def table(d: dict) -> pd.DataFrame:
    return pd.DataFrame({k: {lbl: round(v.get(m, float("nan")), 2) for m, lbl in ROWS} for k, v in d.items()})


def current(sim):
    header("📊 Research Analytics", sim)
    df = charts.history_frame(sim)
    st.markdown("#### Current run")
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.energy_balance_chart(df), width="stretch", key="p8_c1")
    c2.plotly_chart(charts.battery_chart(df), width="stretch", key="p8_c2")
    c3, c4 = st.columns(2)
    c3.plotly_chart(charts.cost_chart(df), width="stretch", key="p8_c3")
    c4.plotly_chart(charts.wallet_chart(sim), width="stretch", key="p8_c4")
    if not df.empty:
        f = go.Figure()
        f.add_trace(go.Scatter(x=df.time, y=df.grid_import.cumsum(), name="Cum. grid import", line=dict(color=C["import"])))
        f.add_trace(go.Scatter(x=df.time, y=df.grid_export.cumsum(), name="Cum. grid export", line=dict(color=C["export"])))
        f.add_trace(go.Scatter(x=df.time, y=df.p2p_traded.cumsum(), name="Cum. P2P traded", line=dict(color=C["p2p"])))
        f.update_layout(title="Cumulative grid import / export and P2P volume (kWh)", height=300)
        st.plotly_chart(f, width="stretch", key="p8_c5")


live(current)

sim = get_sim()
cfg = st.session_state.cfg
st.markdown("#### Live experiments on the current configuration")
st.caption("These buttons run complete days with the real simulator right now (blockchain off for speed). "
           "Same seed = same weather & demand, so differences come only from the setting being compared.")
e1, e2 = st.columns(2)
if e1.button("⚖ Compare P2P enabled vs disabled", type="primary", width="stretch"):
    st.session_state.cmp_p2p = compare_p2p(cfg.copy(blockchain_enabled=False))
if e2.button("🤖 Compare all policies (P2P on)", width="stretch"):
    st.session_state.cmp_pol = {k: run_once(cfg.copy(policy=k, blockchain_enabled=False, p2p_enabled=True))
                                for k in POLICIES}
r = st.session_state.get("cmp_p2p")
if r:
    on, off = r["p2p_on"], r["p2p_off"]
    st.markdown(f"##### P2P on vs off — policy: {on['policy_used']}")
    a, b = st.columns([3, 2])
    a.dataframe(table({"P2P ON": on, "P2P OFF": off}), width="stretch")
    with b:
        d_cost = off["community_net_cost_inr"] - on["community_net_cost_inr"]
        d_imp = off["grid_import_kwh"] - on["grid_import_kwh"]
        st.metric("Community cost reduction from P2P", f"₹{d_cost:.2f}",
                  f"{100*d_cost/max(abs(off['community_net_cost_inr']),1e-9):.1f}% of P2P-off cost")
        st.metric("Grid import avoided by P2P", f"{d_imp:.2f} kWh")
        st.metric("Community saving vs grid-only (P2P on)", f"₹{on['community_saving_inr']:.2f}")
    st.plotly_chart(charts.comparison_bars({"P2P ON": on, "P2P OFF": off}, "community_net_cost_inr",
                                           "Community net cost (₹)", "₹"), width="stretch", key="p8_c6")
r = st.session_state.get("cmp_pol")
if r:
    st.markdown("##### Policy comparison on this scenario")
    st.dataframe(table({POLICIES[k]: v for k, v in r.items()}), width="stretch")
    st.plotly_chart(charts.comparison_bars({k: v for k, v in r.items()}, "cost_adjusted_inr",
                                           "Cost incl. battery wear & stored energy change (₹, lower is better)", "₹"),
                    width="stretch", key="p8_c7")

st.markdown("#### Stored evaluation results (results/evaluation_results.json)")
res = load_results()
if not res:
    st.info("No stored evaluation. Generate with `python -m evaluation.evaluate`.")
else:
    st.caption(f"Generated {res['generated_at']} by evaluation/evaluate.py — {res['note']}")
    td = res["random_test_days"]
    rows = []
    for k, v in td.items():
        rows.append({"Policy": POLICIES.get(k, k), "Actually ran": v["policy_used"],
                     **{lbl: f"{v[m]['mean']:.1f} ± {v[m]['std']:.1f}" for m, lbl in ROWS if m in v}})
    st.markdown("**20 held-out randomised test days (mean ± std):**")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    f = go.Figure(go.Bar(x=[POLICIES.get(k, k) for k in td], y=[td[k]["cost_adjusted_inr"]["mean"] for k in td],
                         error_y=dict(array=[td[k]["cost_adjusted_inr"]["std"] for k in td]),
                         marker_color=[C["green"], C["cyan"], C["amber"], C["blue"], C["red"]]))
    f.update_layout(title="Mean daily community cost on test days (₹, incl. wear & stored energy; lower = better)", height=340)
    st.plotly_chart(f, width="stretch", key="p8_c8")
    sc = st.selectbox("Scenario", list(next(iter(res["scenarios"].values()))), key="an_sc")
    st.dataframe(table({POLICIES.get(k, k): v[sc] for k, v in res["scenarios"].items()}), width="stretch")
    st.markdown("**P2P on vs off (sunny day) for every policy:**")
    st.dataframe(pd.DataFrame({POLICIES.get(k, k): {
        "Cost P2P ON ₹": round(v["p2p_on"]["community_net_cost_inr"], 2),
        "Cost P2P OFF ₹": round(v["p2p_off"]["community_net_cost_inr"], 2),
        "P2P saving ₹": round(v["p2p_off"]["community_net_cost_inr"] - v["p2p_on"]["community_net_cost_inr"], 2),
        "Grid import ON kWh": round(v["p2p_on"]["grid_import_kwh"], 2),
        "Grid import OFF kWh": round(v["p2p_off"]["grid_import_kwh"], 2)} for k, v in res["p2p_comparison"].items()}),
        width="stretch")
