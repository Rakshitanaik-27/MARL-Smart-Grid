"""Plotly charts built ONLY from simulation history / evaluation results."""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go

from visualization.theme import C


def history_frame(sim, house: Optional[str] = None) -> pd.DataFrame:
    rows = []
    for r in sim.history:
        ids = [house] if house else list(r.flows)
        agg = {k: sum(r.flows[h][k] for h in ids) for k in
               ["solar", "demand", "batt_charge", "batt_discharge", "p2p_sold_sent", "p2p_bought_received",
                "grid_import", "grid_export", "curtailed", "self_consumed", "batt_loss"]}
        agg["soc_pct"] = (sum(r.flows[h]["soc_end"] for h in ids) / len(ids)) * 100
        agg["net_cost"] = sum(r.costs[h]["net_cost"] for h in ids)
        agg["grid_only_cost"] = sum(r.costs[h]["grid_only_cost"] for h in ids)
        agg["p2p_traded"] = r.market["total_traded"] if not house else agg["p2p_bought_received"] + agg["p2p_sold_sent"]
        agg.update(time=r.sim_time, step=r.step, grid_price=r.grid_price, p2p_price=r.p2p_price,
                   reward=sum(r.rewards[h] for h in ids))
        rows.append(agg)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["cum_net_cost"] = df["net_cost"].cumsum()
        df["cum_grid_only_cost"] = df["grid_only_cost"].cumsum()
        df["cum_saving"] = df["cum_grid_only_cost"] - df["cum_net_cost"]
    return df


def _empty(msg="Start or step the simulation to see data"):
    f = go.Figure()
    f.add_annotation(text=msg, showarrow=False, font=dict(color=C["muted"], size=14))
    f.update_layout(height=300, xaxis=dict(visible=False), yaxis=dict(visible=False))
    return f


def energy_balance_chart(df: pd.DataFrame, title="Community energy per 15-min step (kWh)", height=340):
    if df.empty:
        return _empty()
    f = go.Figure()
    f.add_trace(go.Scatter(x=df.time, y=df.solar, name="Solar", line=dict(color=C["solar"], width=2.5),
                           fill="tozeroy", fillcolor="rgba(251,191,36,0.12)"))
    f.add_trace(go.Scatter(x=df.time, y=df.demand, name="Demand", line=dict(color=C["load"], width=2.5)))
    f.add_trace(go.Bar(x=df.time, y=df.grid_import, name="Grid import", marker_color=C["import"], opacity=0.75))
    f.add_trace(go.Bar(x=df.time, y=-df.grid_export, name="Grid export (−)", marker_color=C["export"], opacity=0.75))
    f.add_trace(go.Bar(x=df.time, y=df.p2p_traded, name="P2P traded", marker_color=C["p2p"], opacity=0.9))
    f.update_layout(title=title, barmode="relative", height=height, yaxis_title="kWh")
    return f


def battery_chart(df: pd.DataFrame, height=300, title="Battery: charge / discharge (kWh) and mean SOC"):
    if df.empty:
        return _empty()
    f = go.Figure()
    f.add_trace(go.Bar(x=df.time, y=df.batt_charge, name="Charge", marker_color=C["charge"]))
    f.add_trace(go.Bar(x=df.time, y=-df.batt_discharge, name="Discharge (−)", marker_color=C["discharge"]))
    f.add_trace(go.Scatter(x=df.time, y=df.soc_pct, name="SOC %", yaxis="y2", line=dict(color=C["green"], width=2)))
    f.update_layout(title=title, barmode="relative", height=height,
                    yaxis=dict(title="kWh"), yaxis2=dict(title="SOC %", overlaying="y", side="right",
                                                         range=[0, 100], showgrid=False))
    return f


def cost_chart(df: pd.DataFrame, height=300):
    if df.empty:
        return _empty()
    f = go.Figure()
    f.add_trace(go.Scatter(x=df.time, y=df.cum_grid_only_cost, name="Grid-only baseline cost",
                           line=dict(color=C["red"], dash="dash")))
    f.add_trace(go.Scatter(x=df.time, y=df.cum_net_cost, name="Actual net cost", line=dict(color=C["cyan"], width=2.5)))
    f.add_trace(go.Scatter(x=df.time, y=df.cum_saving, name="Cumulative saving", line=dict(color=C["green"]),
                           fill="tozeroy", fillcolor="rgba(34,197,94,0.10)"))
    f.update_layout(title="Cumulative community cost & savings (₹, virtual)", height=height, yaxis_title="₹")
    return f


def price_chart(df: pd.DataFrame, export_price: float, height=260):
    if df.empty:
        return _empty()
    f = go.Figure()
    f.add_trace(go.Scatter(x=df.time, y=df.grid_price, name="Grid import price", line=dict(color=C["red"], shape="hv")))
    f.add_trace(go.Scatter(x=df.time, y=df.p2p_price, name="P2P price", line=dict(color=C["green"], shape="hv")))
    f.add_trace(go.Scatter(x=df.time, y=[export_price] * len(df), name="Grid export price",
                           line=dict(color=C["export"], shape="hv", dash="dot")))
    f.update_layout(title="Prices (₹/kWh, illustrative)", height=height, yaxis_title="₹/kWh")
    return f


def wallet_chart(sim, height=320):
    ids = sim.ids
    w = sim.settlement.wallets
    f = go.Figure()
    f.add_trace(go.Bar(x=ids, y=[w[h].p2p_received for h in ids], name="P2P received", marker_color=C["green"]))
    f.add_trace(go.Bar(x=ids, y=[-w[h].p2p_paid for h in ids], name="P2P paid (−)", marker_color=C["blue"]))
    f.add_trace(go.Bar(x=ids, y=[w[h].grid_export_revenue for h in ids], name="Export revenue", marker_color=C["export"]))
    f.add_trace(go.Bar(x=ids, y=[-w[h].grid_expense for h in ids], name="Grid expense (−)", marker_color=C["red"]))
    f.update_layout(title="Wallet movements per house (₹)", barmode="relative", height=height, yaxis_title="₹")
    return f


def comparison_bars(data: Dict[str, Dict], metric: str, title: str, unit: str, height=320):
    keys = list(data)
    f = go.Figure(go.Bar(x=keys, y=[data[k][metric] for k in keys],
                         marker_color=[C["cyan"], C["green"], C["amber"], C["charge"], C["red"], C["blue"]][:len(keys)],
                         text=[f"{data[k][metric]:.1f}" for k in keys], textposition="outside"))
    f.update_layout(title=title, height=height, yaxis_title=unit)
    return f
