"""
Synthetic but physically-shaped solar and demand profiles.

No real metered data is shipped with this project, so profiles are generated
from transparent formulas (documented in docs/ENERGY_MANAGEMENT.md):

* Solar:  P(t) = capacity_kW * max(0, sin(pi * (t - sunrise) / daylength))^1.3
                 * solar_scale * cloud_flicker(t)
  -> energy per step = P(t) * dt
* Demand: base load + morning peak + evening peak (Gaussian bumps) shaped by a
  household archetype, scaled and with small reproducible noise.

All randomness uses a seeded numpy Generator, so the same config gives the
same day every time (important for a fair P2P on/off comparison).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np

from config.settings import SimConfig

SUNRISE_H = 6.0
SUNSET_H = 18.5


@dataclass(frozen=True)
class HouseArchetype:
    name: str
    description: str
    pv_kw: float            # rooftop PV peak power (kWp)
    battery_kwh: float      # usable battery capacity (nameplate)
    battery_kw: float       # max charge/discharge power
    base_kw: float          # always-on load
    morning_kw: float       # extra load around 07:30
    evening_kw: float       # extra load around 19:30
    midday_kw: float = 0.0  # work-from-home / daytime load
    ev_kw: float = 0.0      # EV charging around 21:00


ARCHETYPES: List[HouseArchetype] = [
    HouseArchetype("H1", "Large rooftop PV, small family (frequent seller)", 6.0, 10.0, 3.0, 0.25, 0.6, 1.2),
    HouseArchetype("H2", "Large joint family, very small PV (frequent buyer)", 0.8, 5.0, 2.5, 0.60, 1.2, 2.2, midday_kw=2.4),
    HouseArchetype("H3", "Working couple, medium PV, evening load", 4.0, 8.0, 3.0, 0.20, 0.8, 1.8),
    HouseArchetype("H4", "Work-from-home office, medium PV", 3.5, 6.0, 2.5, 0.30, 0.5, 1.0, midday_kw=1.2),
    HouseArchetype("H5", "Retired couple, large PV, low load", 5.0, 8.0, 3.0, 0.20, 0.4, 0.8),
    HouseArchetype("H6", "EV owner, medium PV, high night load", 3.0, 10.0, 3.5, 0.30, 0.6, 1.5, ev_kw=3.0),
]


def archetype_for(index: int) -> HouseArchetype:
    """Houses beyond six reuse archetypes with a slight size variation."""
    base = ARCHETYPES[index % len(ARCHETYPES)]
    if index < len(ARCHETYPES):
        return base
    k = 1.0 + 0.1 * ((index // len(ARCHETYPES)) % 3) * (-1) ** index
    return HouseArchetype(
        f"H{index + 1}", base.description + " (variant)",
        round(base.pv_kw * k, 2), round(base.battery_kwh * k, 2), base.battery_kw,
        base.base_kw, base.morning_kw * k, base.evening_kw, base.midday_kw, base.ev_kw,
    )


def _gauss(h: np.ndarray, centre: float, width: float) -> np.ndarray:
    d = np.minimum(np.abs(h - centre), 24 - np.abs(h - centre))  # wrap around midnight
    return np.exp(-0.5 * (d / width) ** 2)


def hours_axis(cfg: SimConfig) -> np.ndarray:
    return np.arange(cfg.steps_per_day) * cfg.dt_hours + cfg.dt_hours / 2.0  # step mid-point


def solar_profile_kwh(arch: HouseArchetype, cfg: SimConfig, rng: np.random.Generator) -> np.ndarray:
    h = hours_axis(cfg)
    day_len = SUNSET_H - SUNRISE_H
    shape = np.clip(np.sin(np.pi * (h - SUNRISE_H) / day_len), 0, None) ** 1.3
    shape[(h < SUNRISE_H) | (h > SUNSET_H)] = 0.0
    flicker = 1.0 - cfg.cloud_variability * rng.random(len(h))
    power_kw = arch.pv_kw * shape * cfg.solar_scale * flicker * 0.85  # 0.85 = inverter/temperature derate
    return np.clip(power_kw * cfg.dt_hours, 0, None)


def demand_profile_kwh(arch: HouseArchetype, cfg: SimConfig, rng: np.random.Generator) -> np.ndarray:
    h = hours_axis(cfg)
    p = (arch.base_kw
         + arch.morning_kw * _gauss(h, 7.5, 1.0)
         + arch.evening_kw * _gauss(h, 19.5, 1.6)
         + arch.midday_kw * _gauss(h, 13.0, 2.5)
         + arch.ev_kw * _gauss(h, 21.5, 0.9))
    noise = 1.0 + cfg.demand_noise * (2 * rng.random(len(h)) - 1)
    return np.clip(p * cfg.demand_scale * noise * cfg.dt_hours, 0.01 * cfg.dt_hours, None)


def community_profiles(cfg: SimConfig):
    """Return (archetypes, solar[n, T], demand[n, T]) in kWh per step."""
    rng = np.random.default_rng(cfg.seed)
    archs = [archetype_for(i) for i in range(cfg.n_houses)]
    solar = np.stack([solar_profile_kwh(a, cfg, rng) for a in archs])
    demand = np.stack([demand_profile_kwh(a, cfg, rng) for a in archs])
    return archs, solar, demand
