"""
Export the synthetic solar & demand profiles used by the simulator to CSV,
so the examiner can inspect the exact input data.

    python -m data.export_profiles
"""
import csv
import os

from config.settings import SimConfig
from core.profiles import community_profiles, hours_axis
from core.scenarios import SCENARIOS, apply_scenario

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    for key in ("sunny", "cloudy", "high_community_demand"):
        cfg = apply_scenario(SimConfig(), key)
        archs, solar, demand = community_profiles(cfg)
        path = os.path.join(HERE, f"profiles_{key}.csv")
        with open(path, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["step", "time"] + [f"{a.name}_solar_kwh" for a in archs] + [f"{a.name}_demand_kwh" for a in archs])
            for t in range(cfg.steps_per_day):
                m = t * cfg.step_minutes
                w.writerow([t, f"{m // 60:02d}:{m % 60:02d}"] + [round(x, 5) for x in solar[:, t]]
                           + [round(x, 5) for x in demand[:, t]])
        print("wrote", path)
