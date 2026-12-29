"""
Observation builder: what each household agent can "see" before deciding.

Each agent observes only LOCAL measurements plus PUBLIC market signals that a
community market operator would broadcast (prices and the community-wide
supply/demand imbalance). It never sees other houses' private batteries.
"""
from __future__ import annotations

import math
from typing import Dict, List

import numpy as np

OBS_NAMES = [
    "hour_sin", "hour_cos", "demand_kw", "solar_kw", "soc", "net_kw",
    "grid_price", "p2p_price", "export_price", "battery_kwh", "pv_kw",
    "community_net_kw", "day_remaining", "band_offpeak", "band_normal", "band_peak",
]
OBS_DIM = len(OBS_NAMES)


def build_observations(sim) -> (np.ndarray, List[Dict]):
    cfg = sim.cfg
    t = sim.t
    hour = (t % cfg.steps_per_day) * cfg.dt_hours
    dt = cfg.dt_hours
    grid_p = cfg.grid_import_price(t)
    p2p_p = cfg.p2p_price_at(t)
    band = cfg.tariff_band(t)
    comm_net_kw = float((sim.solar[:, t] - sim.demand[:, t]).sum() / dt / cfg.n_houses)
    remaining = (cfg.steps_per_day - t) / cfg.steps_per_day
    vecs, dicts = [], []
    for i, h in enumerate(sim.houses):
        s, d = float(sim.solar[i, t]), float(sim.demand[i, t])
        raw = {
            "hour": hour, "demand_kwh": d, "solar_kwh": s, "soc": h.battery.soc,
            "surplus_kwh": max(0.0, s - d), "deficit_kwh": max(0.0, d - s),
            "grid_price": grid_p, "p2p_price": p2p_p, "export_price": cfg.grid_export_price,
            "tariff_band": band, "battery_kwh": h.battery.capacity_kwh, "pv_kw": h.pv_kw,
            "community_net_kw": comm_net_kw,
        }
        v = np.array([
            math.sin(2 * math.pi * hour / 24), math.cos(2 * math.pi * hour / 24),
            d / dt / 5.0, s / dt / 5.0, h.battery.soc, (s - d) / dt / 5.0,
            grid_p / 10.0, p2p_p / 10.0, cfg.grid_export_price / 10.0,
            h.battery.capacity_kwh / 10.0, h.pv_kw / 6.0, comm_net_kw / 5.0, remaining,
            float(band == "off-peak"), float(band == "normal"), float(band == "peak"),
        ], dtype=np.float64)
        vecs.append(v)
        dicts.append(raw)
    return np.stack(vecs), dicts


def global_state(obs: np.ndarray) -> np.ndarray:
    """Centralised-critic input for MAPPO: per-agent obs + community aggregates."""
    agg = np.concatenate([obs.mean(axis=0), obs[:, [2, 3, 4, 5]].std(axis=0)])
    return np.concatenate([obs, np.repeat(agg[None, :], obs.shape[0], axis=0)], axis=1)


STATE_DIM = OBS_DIM + OBS_DIM + 4
