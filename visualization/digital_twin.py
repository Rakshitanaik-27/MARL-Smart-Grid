"""
Digital-twin SVG renderer.

Draws the virtual community from the CURRENT simulation state:
houses (roof PV, load, battery, agent), the community feeder (P2P bus), the
main-grid substation, and animated flow lines. A line is only animated when
the simulation reports a non-zero energy flow on it, and the arrow direction
follows the physical direction of that flow. Every number shown is read from
the latest StepRecord.
"""
from __future__ import annotations

import html
import math
from typing import Dict, List, Optional

from core.actions import ACTION_SHORT, Action
from visualization.theme import C

W, H = 1280, 770
BUS_Y = 385
CARD_H = 222
TOP_Y, BOT_Y = 46, 522
GRID_X = 95

STYLE = f"""
<style>
  .dt text {{ font-family: Inter, Segoe UI, sans-serif; }}
  .mono {{ font-family: 'JetBrains Mono', Consolas, monospace; }}
  .flow {{ stroke-dasharray: 9 7; animation: dash 0.9s linear infinite; }}
  .flowslow {{ stroke-dasharray: 9 7; animation: dash 1.6s linear infinite; }}
  @keyframes dash {{ to {{ stroke-dashoffset: -32; }} }}
  .glow {{ filter: drop-shadow(0 0 4px currentColor); }}
  .house:hover .card {{ stroke: {C['cyan']}; }}
</style>
"""


def _e(s) -> str:
    return html.escape(str(s))


def _fmt(x: float) -> str:
    return f"{x:.2f}"


def _line(x1, y1, x2, y2, color, active, width=3.0, slow=False):
    if not active:
        return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#1d3557" stroke-width="{width}" />'
    cls = "flowslow" if slow else "flow"
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" '
            f'class="{cls}" style="color:{color}" marker-end="url(#arr-{color[1:]})" />')


def _marker(color):
    return (f'<marker id="arr-{color[1:]}" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="5" '
            f'markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>')


def _layout(n: int):
    cols = math.ceil(n / 2)
    x_start, x_end = 250, 1255
    sp = (x_end - x_start) / cols
    pos = []
    for i in range(n):
        row = 0 if i < cols else 1
        col = i if row == 0 else i - cols
        pos.append((x_start + sp * (col + 0.5), TOP_Y if row == 0 else BOT_Y, row))
    return pos, min(220.0, sp - 18)


def _house_svg(h: Dict, xc: float, y0: float, cw: float, row: int) -> str:
    """h: dict with all per-house values for this step."""
    x0, x1 = xc - cw / 2, xc + cw / 2
    out = [f'<g class="house"><title>{_e(h["tooltip"])}</title>']
    role_col = {"seller": C["green"], "buyer": C["cyan"], "grid import": C["red"], "exporting": C["export"],
                "on battery": C["discharge"], "storing": C["charge"], "balanced": C["muted"]}.get(h["role"], C["muted"])
    out.append(f'<rect class="card" x="{x0}" y="{y0}" width="{cw}" height="{CARD_H}" rx="12" '
               f'fill="{C["panel"]}" stroke="{role_col}" stroke-opacity="0.65" stroke-width="1.6"/>')
    # roof + PV panels
    ax, ay = x0 + 14, y0 + 74
    bx, by = xc - 12, y0 + 16
    cx2 = x1 - 62
    out.append(f'<polygon points="{ax},{ay} {bx},{by} {cx2},{ay}" fill="#13294a" stroke="#2a4a78"/>')
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = -uy * 15, ux * 15
    pv_ratio = h["pv_ratio"]
    panel_fill = C["solar"] if pv_ratio > 0.02 else "#1e3a5f"
    for k in range(3):
        t0, t1 = 0.10 + k * 0.29, 0.10 + k * 0.29 + 0.26
        p = [(ax + ux * L * t0, ay + uy * L * t0), (ax + ux * L * t1, ay + uy * L * t1)]
        q = [(p[1][0] + nx, p[1][1] + ny), (p[0][0] + nx, p[0][1] + ny)]
        pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in p + q)
        out.append(f'<polygon points="{pts}" fill="{panel_fill}" fill-opacity="{0.15 + 0.85 * pv_ratio:.2f}" '
                   f'stroke="#0f2340" stroke-width="1"/>')
    # sun glyph + solar value
    out.append(f'<circle cx="{xc + 14}" cy="{y0 + 20}" r="7" fill="{C["solar"]}" '
               f'fill-opacity="{0.25 + 0.75 * pv_ratio:.2f}"/>')
    out.append(f'<text x="{x1 - 12}" y="{y0 + 24}" fill="{C["solar"]}" font-size="12" class="mono" '
               f'text-anchor="end">PV {h["solar_kw"]:.2f} kW</text>')
    # body
    out.append(f'<rect x="{x0 + 22}" y="{y0 + 74}" width="{cw - 92}" height="92" fill="#0e2240" stroke="#2a4a78"/>')
    out.append(f'<text x="{x0 + 32}" y="{y0 + 100}" fill="{C["text"]}" font-size="20" font-weight="700">{_e(h["id"])}</text>')
    out.append(f'<text x="{x0 + 32}" y="{y0 + 118}" fill="{C["muted"]}" font-size="10">{h["pv_kw"]:.1f} kWp · {h["cap"]:.1f} kWh</text>')
    out.append(f'<text x="{x0 + 32}" y="{y0 + 138}" fill="{C["load"]}" font-size="12" class="mono">Load {h["load_kw"]:.2f} kW</text>')
    net_col = C["green"] if h["net_kwh"] >= 0 else C["red"]
    out.append(f'<text x="{x0 + 32}" y="{y0 + 156}" fill="{net_col}" font-size="11" class="mono">'
               f'{"Surplus" if h["net_kwh"] >= 0 else "Deficit"} {abs(h["net_kwh"]):.2f} kWh</text>')
    # battery
    bxl, byt, bw, bh = x1 - 52, y0 + 70, 30, 92
    out.append(f'<rect x="{bxl + 9}" y="{byt - 6}" width="12" height="6" fill="#2a4a78"/>')
    out.append(f'<rect x="{bxl}" y="{byt}" width="{bw}" height="{bh}" rx="4" fill="#081528" stroke="#2f5585" stroke-width="1.5"/>')
    soc = max(0.0, min(1.0, h["soc"]))
    soc_col = C["green"] if soc > 0.5 else (C["amber"] if soc > 0.2 else C["red"])
    fh = (bh - 6) * soc
    out.append(f'<rect x="{bxl + 3}" y="{byt + 3 + (bh - 6 - fh):.1f}" width="{bw - 6}" height="{fh:.1f}" rx="2" fill="{soc_col}" fill-opacity="0.85"/>')
    out.append(f'<text x="{bxl + bw / 2}" y="{byt + bh + 14}" fill="{C["text"]}" font-size="11" text-anchor="middle" class="mono">{soc * 100:.0f}%</text>')
    if h["charge"] > 1e-4:
        out.append(f'<text x="{bxl + bw / 2}" y="{byt - 12}" fill="{C["charge"]}" font-size="10.5" text-anchor="middle" class="mono">▲{h["charge"]:.2f}</text>')
    elif h["discharge"] > 1e-4:
        out.append(f'<text x="{bxl + bw / 2}" y="{byt - 12}" fill="{C["discharge"]}" font-size="10.5" text-anchor="middle" class="mono">▼{h["discharge"]:.2f}</text>')
    # agent strip
    sy = y0 + 178
    out.append(f'<rect x="{x0 + 8}" y="{sy}" width="{cw - 16}" height="36" rx="7" fill="#0a1830" stroke="#1f3c66"/>')
    out.append(f'<circle cx="{x0 + 20}" cy="{sy + 12}" r="4" fill="{C["cyan"]}"/>')
    out.append(f'<text x="{x0 + 29}" y="{sy + 16}" fill="{C["cyan"]}" font-size="10.5" class="mono">AGENT {_e(h["action"])}</text>')
    out.append(f'<text x="{x1 - 14}" y="{sy + 16}" fill="{role_col}" font-size="10" font-weight="700" text-anchor="end">{_e(h["role"].upper())}</text>')
    out.append(f'<text x="{x0 + 20}" y="{sy + 30}" fill="{C["muted"]}" font-size="10" class="mono">Wallet ₹{h["wallet"]:.2f}</text>')
    out.append(f'<text x="{x1 - 14}" y="{sy + 30}" fill="{C["muted"]}" font-size="10" class="mono" text-anchor="end">Δ ₹{h["wallet_delta"]:+.2f}</text>')
    out.append("</g>")
    return "".join(out)


def house_values(sim) -> List[Dict]:
    rec = sim.history[-1] if sim.history else None
    dt = sim.cfg.dt_hours
    prev_bal = {}
    vals = []
    for i, hh in enumerate(sim.houses):
        w = sim.settlement.wallets[hh.hid]
        if rec is None:
            t = min(sim.t, sim.cfg.steps_per_day - 1)
            s, d = float(sim.solar[i, t]), float(sim.demand[i, t])
            f = {"solar": s, "demand": d, "batt_charge": 0, "batt_discharge": 0, "p2p_sold_sent": 0,
                 "p2p_bought_received": 0, "grid_import": 0, "grid_export": 0, "curtailed": 0}
            act, role, delta = "—", "balanced", 0.0
        else:
            f = rec.flows[hh.hid]
            act = ACTION_SHORT[Action(rec.actions[hh.hid])]
            role = hh.role
            c = rec.costs[hh.hid]
            delta = c["p2p_received"] - c["p2p_paid"] - c["grid_cost"] + c["export_revenue"]
        tip = (f"{hh.hid} — {hh.archetype.description}\n"
               f"Solar: {f['solar']:.3f} kWh   Demand: {f['demand']:.3f} kWh\n"
               f"Battery: {hh.battery.soc*100:.1f}% ({hh.battery.stored_kwh:.2f}/{hh.battery.capacity_kwh:.1f} kWh)\n"
               f"Charge {f['batt_charge']:.3f} / Discharge {f['batt_discharge']:.3f} kWh\n"
               f"P2P sold {f['p2p_sold_sent']:.3f} / bought {f['p2p_bought_received']:.3f} kWh\n"
               f"Grid import {f['grid_import']:.3f} / export {f['grid_export']:.3f} kWh\n"
               f"Wallet ₹{w.balance:.2f}")
        vals.append({
            "id": hh.hid, "pv_kw": hh.pv_kw, "cap": hh.battery.capacity_kwh,
            "solar_kw": f["solar"] / dt, "load_kw": f["demand"] / dt,
            "pv_ratio": min(1.0, (f["solar"] / dt) / max(hh.pv_kw, 1e-6)),
            "net_kwh": f["solar"] - f["demand"], "soc": hh.battery.soc,
            "charge": f["batt_charge"], "discharge": f["batt_discharge"],
            "sold": f["p2p_sold_sent"], "bought": f["p2p_bought_received"],
            "gimp": f["grid_import"], "gexp": f["grid_export"], "curt": f["curtailed"],
            "action": act, "role": role, "wallet": w.balance, "wallet_delta": delta, "tooltip": tip,
        })
    return vals


def render_svg(sim, highlight: Optional[str] = None) -> str:
    rec = sim.history[-1] if sim.history else None
    n = len(sim.houses)
    pos, cw = _layout(n)
    vals = house_values(sim)
    colors = [C["p2p"], C["import"], C["export"], C["solar"], C["charge"], C["discharge"]]
    parts = [STYLE, f'<svg class="dt" viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg">',
             "<defs>" + "".join(_marker(c) for c in colors) +
             '<linearGradient id="busg" x1="0" x2="1"><stop offset="0" stop-color="#0e7490"/>'
             '<stop offset="1" stop-color="#1d4ed8"/></linearGradient></defs>',
             f'<rect width="{W}" height="{H}" fill="{C["bg"]}"/>']
    # grid pattern
    for gx in range(0, W, 40):
        parts.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{H}" stroke="#0b1c33" stroke-width="1"/>')
    for gy in range(0, H, 40):
        parts.append(f'<line x1="0" y1="{gy}" x2="{W}" y2="{gy}" stroke="#0b1c33" stroke-width="1"/>')

    # ---- main bus
    parts.append(f'<rect x="200" y="{BUS_Y - 7}" width="{W - 225}" height="14" rx="7" fill="url(#busg)" opacity="0.9"/>')
    parts.append(f'<text x="{W - 30}" y="{BUS_Y + 26}" fill="{C["cyan"]}" font-size="10.5" font-weight="600" '
                 f'text-anchor="end" letter-spacing="2" opacity="0.8">COMMUNITY FEEDER · P2P ENERGY BUS (virtual)</text>')

    # ---- grid substation
    gi = sum(v["gimp"] for v in vals)
    ge = sum(v["gexp"] for v in vals)
    gy0 = BUS_Y - 90
    parts.append(f'<rect x="20" y="{gy0}" width="150" height="180" rx="12" fill="{C["panel"]}" stroke="{C["border"]}"/>')
    tx = GRID_X
    parts.append(f'<path d="M{tx-30},{gy0+120} L{tx-10},{gy0+30} L{tx+10},{gy0+30} L{tx+30},{gy0+120} '
                 f'M{tx-22},{gy0+85} L{tx+22},{gy0+85} M{tx-16},{gy0+58} L{tx+16},{gy0+58} '
                 f'M{tx-34},{gy0+42} L{tx+34},{gy0+42}" stroke="{C["muted"]}" stroke-width="2" fill="none"/>')
    parts.append(f'<text x="{tx}" y="{gy0+18}" fill="{C["text"]}" font-size="12" font-weight="700" text-anchor="middle">MAIN GRID</text>')
    band = rec.tariff_band if rec else sim.cfg.tariff_band(min(sim.t, 95))
    gp = rec.grid_price if rec else sim.cfg.grid_import_price(min(sim.t, 95))
    parts.append(f'<text x="{tx}" y="{gy0+142}" fill="{C["muted"]}" font-size="10.5" text-anchor="middle">{_e(band)} ₹{gp:.2f}/kWh</text>')
    parts.append(f'<text x="{tx}" y="{gy0+158}" fill="{C["import"]}" font-size="11" text-anchor="middle" class="mono">IMP {gi:.2f} kWh</text>')
    parts.append(f'<text x="{tx}" y="{gy0+173}" fill="{C["export"]}" font-size="11" text-anchor="middle" class="mono">EXP {ge:.2f} kWh</text>')
    # grid <-> bus lines
    parts.append(_line(170, BUS_Y - 10, 200, BUS_Y - 10, C["import"], gi > 1e-4, 4))
    parts.append(_line(200, BUS_Y + 10, 170, BUS_Y + 10, C["export"], ge > 1e-4, 4))

    # ---- house drop lines (P2P lane + grid lane)
    for v, (xc, y0, row) in zip(vals, pos):
        hy = y0 + CARD_H if row == 0 else y0
        xp, xg = xc - 14, xc + 14
        # P2P lane
        if v["sold"] > 1e-4:
            parts.append(_line(xp, hy, xp, BUS_Y, C["p2p"], True))
        elif v["bought"] > 1e-4:
            parts.append(_line(xp, BUS_Y, xp, hy, C["p2p"], True))
        else:
            parts.append(_line(xp, hy, xp, BUS_Y, C["p2p"], False))
        # grid lane
        if v["gexp"] > 1e-4:
            parts.append(_line(xg, hy, xg, BUS_Y, C["export"], True))
        elif v["gimp"] > 1e-4:
            parts.append(_line(xg, BUS_Y, xg, hy, C["import"], True))
        else:
            parts.append(_line(xg, hy, xg, BUS_Y, C["export"], False))
        ly = (hy + BUS_Y) / 2 + (4 if row == 0 else 0)
        p2p_txt = f"P2P {'+' if v['sold'] > 1e-4 else '-' if v['bought'] > 1e-4 else ''}" \
                  f"{_fmt(v['sold'] or v['bought'])}"
        g_txt = f"GRID {'+' if v['gexp'] > 1e-4 else '-' if v['gimp'] > 1e-4 else ''}{_fmt(v['gexp'] or v['gimp'])}"
        parts.append(f'<text x="{xp - 6}" y="{ly}" fill="{C["p2p"]}" font-size="10" text-anchor="end" class="mono">{p2p_txt}</text>')
        parts.append(f'<text x="{xg + 6}" y="{ly}" fill="{C["import"] if v["gimp"] > 1e-4 else C["export"]}" '
                     f'font-size="10" class="mono">{g_txt}</text>')

    # ---- trade arcs
    xmap = {v["id"]: p[0] for v, p in zip(vals, pos)}
    trades = rec.market["trades"] if rec else []
    for k, tr in enumerate(sorted(trades, key=lambda t: -t["delivered_kwh"])[:10]):
        xs, xb = xmap[tr["seller"]] - 14, xmap[tr["buyer"]] - 14
        up = (k % 2 == 0)
        off = 38 + 16 * (k // 2)
        peak = BUS_Y - off if up else BUS_Y + off          # apex of the quadratic curve
        ctrl = BUS_Y - 2 * off if up else BUS_Y + 2 * off
        mx = (xs + xb) / 2
        hl = highlight and (tr["seller"] == highlight or tr["buyer"] == highlight)
        wdt = 3.2 if hl or not highlight else 1.6
        parts.append(f'<path d="M{xs},{BUS_Y} Q{mx},{ctrl} {xb},{BUS_Y}" fill="none" '
                     f'stroke="{C["p2p"]}" stroke-width="{wdt}" class="flow glow" style="color:{C["p2p"]}" '
                     f'marker-end="url(#arr-{C["p2p"][1:]})"/>')
        ty = peak + 4
        label = f'{tr["seller"]} → {tr["buyer"]}: {tr["delivered_kwh"]:.2f} kWh'
        parts.append(f'<rect x="{mx - 70}" y="{ty - 12}" width="140" height="16" rx="4" fill="#062a1a" '
                     f'stroke="{C["p2p"]}" stroke-width="0.8"/>')
        parts.append(f'<text x="{mx}" y="{ty}" fill="{C["p2p"]}" font-size="10.5" text-anchor="middle" '
                     f'class="mono" font-weight="600">{_e(label)}</text>')
    if len(trades) > 10:
        parts.append(f'<text x="{W - 20}" y="{BUS_Y + 30}" fill="{C["muted"]}" font-size="10" text-anchor="end">'
                     f'+{len(trades) - 10} smaller trades (see Marketplace)</text>')

    # ---- houses
    for v, (xc, y0, row) in zip(vals, pos):
        parts.append(_house_svg(v, xc, y0, cw, row))

    # ---- legend
    leg = [("Solar PV", C["solar"]), ("Load", C["load"]), ("Batt charge", C["charge"]),
           ("Batt discharge", C["discharge"]), ("P2P transfer", C["p2p"]), ("Grid import", C["import"]),
           ("Grid export", C["export"])]
    lx = 22
    for name, col in leg:
        parts.append(f'<rect x="{lx}" y="{H - 22}" width="12" height="4" fill="{col}"/>')
        parts.append(f'<text x="{lx + 16}" y="{H - 17}" fill="{C["muted"]}" font-size="10.5">{name}</text>')
        lx += 22 + 7 * len(name) + 10
    t_label = rec.sim_time if rec else "--:-- (not started)"
    parts.append(f'<text x="{W - 20}" y="{H - 14}" fill="{C["cyan"]}" font-size="12" text-anchor="end" class="mono">'
                 f'Step energy shown in kWh per 15 min · last step {t_label}</text>')
    parts.append("</svg>")
    return "".join(parts)
