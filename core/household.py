"""
Household model: one house = PV array + load + battery + wallet + agent.

`StepFlows` is the complete energy record of one house for one step. It is the
single source of truth used by the digital twin, the wallets, the analytics
and the energy-conservation tests.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict

from core.battery import Battery
from core.profiles import HouseArchetype


@dataclass
class StepFlows:
    """All quantities in kWh for one time step (never negative)."""
    solar: float = 0.0
    demand: float = 0.0
    self_consumed: float = 0.0        # solar used directly by the house
    surplus_before_market: float = 0.0
    deficit_before_market: float = 0.0
    batt_charge_from_solar: float = 0.0
    batt_charge_from_grid: float = 0.0
    batt_discharge_to_load: float = 0.0
    batt_discharge_to_p2p: float = 0.0
    batt_loss: float = 0.0
    p2p_offer: float = 0.0            # what the house offered to sell (sent-side kWh)
    p2p_request: float = 0.0          # what the house asked to buy (delivered kWh)
    p2p_sold_sent: float = 0.0        # kWh injected into the feeder by this seller
    p2p_bought_received: float = 0.0  # kWh received by this buyer (after line loss)
    grid_import_load: float = 0.0
    grid_import_batt: float = 0.0
    grid_export: float = 0.0
    curtailed: float = 0.0
    soc_start: float = 0.0
    soc_end: float = 0.0

    @property
    def batt_charge(self) -> float:
        return self.batt_charge_from_solar + self.batt_charge_from_grid

    @property
    def batt_discharge(self) -> float:
        return self.batt_discharge_to_load + self.batt_discharge_to_p2p

    @property
    def grid_import(self) -> float:
        return self.grid_import_load + self.grid_import_batt

    def balance_error(self) -> float:
        """Inflows - outflows at the house's electrical bus (must be ~0)."""
        inflow = self.solar + self.grid_import + self.p2p_bought_received + self.batt_discharge
        outflow = (self.demand + self.batt_charge + self.p2p_sold_sent
                   + self.grid_export + self.curtailed)
        return inflow - outflow

    def to_dict(self) -> Dict:
        d = asdict(self)
        d.update(batt_charge=self.batt_charge, batt_discharge=self.batt_discharge,
                 grid_import=self.grid_import)
        return d


@dataclass
class Household:
    hid: str
    index: int
    archetype: HouseArchetype
    battery: Battery
    flows: StepFlows = field(default_factory=StepFlows)
    action: int = 3
    role: str = "balanced"            # seller | buyer | balanced (after market)

    @property
    def pv_kw(self) -> float:
        return self.archetype.pv_kw
