"""
Insert the measured evaluation numbers into README.md and docs/RESEARCH_METHODOLOGY.md.

    python -m evaluation.write_results_docs

The tables between the RESULTS markers are rebuilt from results/evaluation_results.json,
so the documents can never show numbers that the simulator did not produce.
"""
import os
import re

from agents.registry import POLICIES
from evaluation.evaluate import load_results

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START, END = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"


def tables(res) -> str:
    td = res["random_test_days"]
    best = min(td, key=lambda k: td[k]["cost_adjusted_inr"]["mean"])
    out = [f"_Generated {res['generated_at']} by `python -m evaluation.evaluate` (synthetic data, virtual ₹)._", "",
           "**20 held-out random test days, P2P enabled — mean ± std per day for 6 houses**", "",
           "| Policy | Adjusted cost ₹ (lower is better) | Net cost ₹ | Grid import kWh | P2P traded kWh | Self-sufficiency % |",
           "|---|---|---|---|---|---|"]
    for k in sorted(td, key=lambda k: td[k]["cost_adjusted_inr"]["mean"]):
        v = td[k]
        f = lambda m: f"{v[m]['mean']:.1f} ± {v[m]['std']:.1f}"
        out.append(f"| {POLICIES.get(k, k)}{' **(best)**' if k == best else ''} | {f('cost_adjusted_inr')} | "
                   f"{f('community_net_cost_inr')} | {f('grid_import_kwh')} | {f('p2p_traded_kwh')} | "
                   f"{f('self_sufficiency_pct')} |")
    out += ["", "**P2P ablation: sunny day, same weather and demand**", "",
            "| Policy | Net cost, P2P ON ₹ | Net cost, P2P OFF ₹ | P2P saving ₹ | Grid import ON / OFF kWh |",
            "|---|---|---|---|---|"]
    for k, v in res["p2p_comparison"].items():
        on, off = v["p2p_on"], v["p2p_off"]
        out.append(f"| {POLICIES.get(k, k)} | {on['community_net_cost_inr']:.2f} | {off['community_net_cost_inr']:.2f} | "
                   f"{off['community_net_cost_inr'] - on['community_net_cost_inr']:.2f} | "
                   f"{on['grid_import_kwh']:.1f} / {off['grid_import_kwh']:.1f} |")
    order = sorted(td, key=lambda k: td[k]["cost_adjusted_inr"]["mean"])
    out += ["", f"**Ranking by adjusted cost:** " + " < ".join(POLICIES.get(k, k).split(" (")[0] for k in order) +
            ". Report this ranking as measured; do not claim a policy is best unless this table shows it."]
    return "\n".join(out)


def patch(path, text):
    s = open(path, encoding="utf-8").read()
    block = f"{START}\n{text}\n{END}"
    if START in s:
        s = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda m: block, s, flags=re.S)
    else:
        s = s.replace("RESULTS_PLACEHOLDER", block).replace("RESULTS_SUMMARY_PLACEHOLDER", block)
    open(path, "w", encoding="utf-8").write(s)


if __name__ == "__main__":
    res = load_results()
    if not res:
        raise SystemExit("Run python -m evaluation.evaluate first.")
    t = tables(res)
    patch(os.path.join(ROOT, "README.md"), t)
    patch(os.path.join(ROOT, "docs", "RESEARCH_METHODOLOGY.md"), t)
    print(t)
