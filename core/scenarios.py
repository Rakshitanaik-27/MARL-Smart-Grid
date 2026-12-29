"""
Pre-defined, realistic test scenarios. Each scenario is just a set of changes
applied to the base SimConfig, so every assumption is visible.
"""
from __future__ import annotations

from config.settings import SimConfig

SCENARIOS = {
    "sunny": {
        "title": "1. Sunny day - high solar generation",
        "changes": dict(solar_scale=1.0, cloud_variability=0.03, demand_scale=1.0, initial_soc=0.4,
                        p2p_enabled=True, start_step=0),
        "story": "Clear sky. Large-PV houses (H1, H5) have big midday surpluses; H2 has a deficit.",
    },
    "cloudy": {
        "title": "2. Cloudy day - reduced solar generation",
        "changes": dict(solar_scale=0.35, cloud_variability=0.35, demand_scale=1.0, initial_soc=0.4,
                        p2p_enabled=True, start_step=0),
        "story": "Heavy cloud cuts PV to roughly a third, so the community relies more on the grid.",
    },
    "evening_peak": {
        "title": "3. Evening peak - high electricity demand",
        "changes": dict(solar_scale=1.0, demand_scale=1.25, initial_soc=0.85, p2p_enabled=True,
                        start_step=66),  # 16:30
        "story": "Starts 16:30 with batteries charged from the day. Peak tariff 18:00-22:00.",
    },
    "low_demand": {
        "title": "4. Low demand - surplus energy",
        "changes": dict(solar_scale=1.0, demand_scale=0.55, initial_soc=0.6, p2p_enabled=True, start_step=0),
        "story": "Holiday-style low load. Large surplus; batteries fill and the rest is exported.",
    },
    "battery_shortage": {
        "title": "5. Battery shortage",
        "changes": dict(solar_scale=0.8, battery_scale=0.4, initial_soc=0.10, demand_scale=1.05,
                        p2p_enabled=True, start_step=0),
        "story": "Small, empty batteries (40 % of normal size, 10 % SOC). Storage cannot buffer much.",
    },
    "high_community_demand": {
        "title": "6. High community demand",
        "changes": dict(solar_scale=0.9, demand_scale=1.6, initial_soc=0.5, p2p_enabled=True, start_step=0),
        "story": "Heatwave-style load (+60 %). Few sellers, many buyers - P2P supply is scarce.",
    },
    "p2p_enabled": {
        "title": "7. P2P trading enabled",
        "changes": dict(solar_scale=1.0, cloud_variability=0.03, demand_scale=1.0, initial_soc=0.4,
                        p2p_enabled=True, start_step=0),
        "story": "Reference sunny day with the P2P marketplace ON.",
    },
    "p2p_disabled": {
        "title": "8. P2P trading disabled",
        "changes": dict(solar_scale=1.0, cloud_variability=0.03, demand_scale=1.0, initial_soc=0.4,
                        p2p_enabled=False, start_step=0),
        "story": "Same day with the marketplace OFF: surplus can only be stored or exported cheaply.",
    },
}


def apply_scenario(cfg: SimConfig, key: str) -> SimConfig:
    base = SimConfig(n_houses=cfg.n_houses, seed=cfg.seed, policy=cfg.policy,
                     matching_method=cfg.matching_method,
                     grid_price_offpeak=cfg.grid_price_offpeak, grid_price_normal=cfg.grid_price_normal,
                     grid_price_peak=cfg.grid_price_peak, grid_export_price=cfg.grid_export_price,
                     p2p_price=cfg.p2p_price, p2p_price_mode=cfg.p2p_price_mode,
                     transaction_fee_pct=cfg.transaction_fee_pct, initial_wallet=cfg.initial_wallet,
                     blockchain_enabled=cfg.blockchain_enabled, p2p_line_loss_pct=cfg.p2p_line_loss_pct)
    return base.copy(scenario=key, **SCENARIOS[key]["changes"])
