"""
Central configuration for the smart-grid simulation.

Every number the simulation uses (prices, battery limits, time-step length,
wallet balances ...) lives here in ONE dataclass, so the examiner can see and
change every assumption from the Simulation Control page.

IMPORTANT: all prices are *illustrative example values in virtual INR*.
They are NOT official electricity tariffs of any Indian DISCOM.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, replace
from typing import Dict, List


# Time-of-use (ToU) tariff bands: (start_hour, end_hour, label)
TOU_BANDS = [
    (0, 6, "off-peak"),
    (6, 18, "normal"),
    (18, 22, "peak"),
    (22, 24, "normal"),
]


@dataclass
class SimConfig:
    # ---- time -----------------------------------------------------------
    step_minutes: int = 15                 # 15-minute resolution
    steps_per_day: int = 96                # 24 h * 4

    # ---- community ------------------------------------------------------
    n_houses: int = 6
    seed: int = 42                         # makes every run reproducible

    # ---- solar / demand scaling (scenario knobs) -------------------------
    solar_scale: float = 1.0               # 1.0 = clear sky, 0.3 = heavy cloud
    cloud_variability: float = 0.05        # random cloud flicker (0 = smooth)
    demand_scale: float = 1.0              # multiplies every household load
    demand_noise: float = 0.08             # +/- relative noise on demand

    # ---- battery --------------------------------------------------------
    battery_scale: float = 1.0             # multiplies each house's battery capacity
    initial_soc: float = 0.5               # fraction of capacity at start
    soc_min: float = 0.10                  # depth-of-discharge protection
    soc_max: float = 0.95
    charge_efficiency: float = 0.95
    discharge_efficiency: float = 0.95
    battery_degradation_cost: float = 0.50  # INR per kWh of throughput (wear)

    # ---- prices (virtual INR) ------------------------------------------
    grid_price_offpeak: float = 4.0        # INR/kWh import 00-06
    grid_price_normal: float = 7.0         # INR/kWh import 06-18, 22-24
    grid_price_peak: float = 10.0          # INR/kWh import 18-22
    grid_export_price: float = 3.0         # INR/kWh paid for exported energy
    p2p_price_mode: str = "fixed"          # "fixed" or "midpoint"
    p2p_price: float = 6.0                 # INR/kWh when mode == fixed
    transaction_fee_pct: float = 1.0       # % of trade value, deducted from seller

    # ---- P2P market -----------------------------------------------------
    p2p_enabled: bool = True
    matching_method: str = "greedy_largest_first"      # "pro_rata" | "greedy_largest_first" | "round_robin"
    p2p_line_loss_pct: float = 1.0         # % of energy lost on the community feeder
    allow_grid_export: bool = True

    # ---- wallets & ledger ----------------------------------------------
    initial_wallet: float = 1000.0         # INR in each house wallet at t=0
    blockchain_enabled: bool = True

    # ---- policy ---------------------------------------------------------
    policy: str = "rule_based"             # see agents.registry.POLICIES

    # ---- scenario label (informational) --------------------------------
    scenario: str = "sunny"
    start_step: int = 0                    # 0 = 00:00

    @property
    def dt_hours(self) -> float:
        return self.step_minutes / 60.0

    def grid_import_price(self, step: int) -> float:
        hour = (step % self.steps_per_day) * self.dt_hours
        for start, end, label in TOU_BANDS:
            if start <= hour < end:
                return {
                    "off-peak": self.grid_price_offpeak,
                    "normal": self.grid_price_normal,
                    "peak": self.grid_price_peak,
                }[label]
        return self.grid_price_normal

    def tariff_band(self, step: int) -> str:
        hour = (step % self.steps_per_day) * self.dt_hours
        for start, end, label in TOU_BANDS:
            if start <= hour < end:
                return label
        return "normal"

    def p2p_price_at(self, step: int) -> float:
        """P2P clearing price. Midpoint mode splits the grid spread fairly."""
        if self.p2p_price_mode == "midpoint":
            return round((self.grid_import_price(step) + self.grid_export_price) / 2.0, 4)
        return self.p2p_price

    def validate(self) -> List[str]:
        """Return a list of human-readable warnings (empty = OK)."""
        w = []
        if not (0 <= self.soc_min < self.soc_max <= 1):
            w.append("SOC limits must satisfy 0 <= soc_min < soc_max <= 1.")
        if self.p2p_price_mode == "fixed":
            if self.p2p_price <= self.grid_export_price:
                w.append("P2P price <= grid export price: sellers earn less than exporting.")
            if self.p2p_price >= self.grid_price_peak:
                w.append("P2P price >= peak grid price: buyers never save by trading P2P.")
        if not (0 <= self.transaction_fee_pct < 100):
            w.append("Transaction fee must be between 0 and 100 %.")
        if not (0 <= self.p2p_line_loss_pct < 50):
            w.append("Line loss must be between 0 and 50 %.")
        return w

    def to_dict(self) -> Dict:
        return asdict(self)

    def copy(self, **changes) -> "SimConfig":
        return replace(self, **changes)


MATCHING_METHODS = {
    "pro_rata": "Pro-rata (fair share): every buyer receives a share of the total supply "
                "proportional to its request; every seller contributes proportionally to its offer.",
    "greedy_largest_first": "Greedy largest-first: the largest seller is matched with the largest "
                            "buyer, repeatedly, until supply or demand runs out (fewest trades).",
    "round_robin": "Round-robin: buyers take turns receiving 0.1 kWh slices from the seller with "
                   "the most remaining surplus, so no single buyer is favoured.",
}
