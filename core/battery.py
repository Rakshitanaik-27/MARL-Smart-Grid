"""
Battery energy storage model with capacity, power and efficiency limits.

Conventions (all values in kWh for ONE time step):
* charge(e_in):  e_in kWh flows INTO the battery terminals;
                 only e_in * eta_c is stored, the rest is conversion loss.
* discharge(e_out): e_out kWh is DELIVERED to the house;
                 e_out / eta_d is drawn from the stored energy.
Every method returns what actually happened, which may be less than requested
because of SOC limits or the power limit (power_kw * dt).
"""
from __future__ import annotations

from dataclasses import dataclass

EPS = 1e-12


@dataclass
class Battery:
    capacity_kwh: float
    power_kw: float
    soc_min: float
    soc_max: float
    eta_c: float
    eta_d: float
    stored_kwh: float = 0.0

    # cumulative counters for the step (reset by the simulator)
    step_charge_in: float = 0.0
    step_discharge_out: float = 0.0
    step_loss: float = 0.0

    @property
    def soc(self) -> float:
        return 0.0 if self.capacity_kwh <= 0 else self.stored_kwh / self.capacity_kwh

    def reset_step(self) -> None:
        self.step_charge_in = 0.0
        self.step_discharge_out = 0.0
        self.step_loss = 0.0

    def max_power_energy(self, dt: float) -> float:
        return self.power_kw * dt

    def charge_headroom(self, dt: float) -> float:
        """Max kWh that can still be fed INTO the terminals this step."""
        space = max(0.0, self.soc_max * self.capacity_kwh - self.stored_kwh) / self.eta_c
        power_left = max(0.0, self.max_power_energy(dt) - self.step_charge_in - self.step_discharge_out)
        return max(0.0, min(space, power_left))

    def discharge_available(self, dt: float) -> float:
        """Max kWh that can still be DELIVERED this step."""
        avail = max(0.0, self.stored_kwh - self.soc_min * self.capacity_kwh) * self.eta_d
        power_left = max(0.0, self.max_power_energy(dt) - self.step_charge_in - self.step_discharge_out)
        return max(0.0, min(avail, power_left))

    def charge(self, e_in: float, dt: float) -> float:
        e = max(0.0, min(e_in, self.charge_headroom(dt)))
        if e <= EPS:
            return 0.0
        self.stored_kwh += e * self.eta_c
        self.step_charge_in += e
        self.step_loss += e * (1 - self.eta_c)
        return e

    def discharge(self, e_out: float, dt: float) -> float:
        e = max(0.0, min(e_out, self.discharge_available(dt)))
        if e <= EPS:
            return 0.0
        drawn = e / self.eta_d
        self.stored_kwh -= drawn
        self.step_discharge_out += e
        self.step_loss += drawn - e
        return e
