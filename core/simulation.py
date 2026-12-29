"""
SmartGridSimulation: the engine that advances the virtual community by one
15-minute step at a time.

One call to step() performs the full pipeline:

  observe -> agents decide -> pre-market dispatch -> P2P offers/requests
  -> wallet affordability check -> market matching -> financial settlement
  -> transaction validation -> blockchain block -> post-market dispatch
  (grid fallback / export) -> grid billing -> rewards -> conservation checks
  -> history record

Everything the dashboard shows is read from `self.history` (one StepRecord per
step) and the live objects (houses, wallets, ledger). Nothing is hard-coded.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

from config.settings import SimConfig
from core.battery import Battery
from core.blockchain import Blockchain
from core.energy_management import pre_market, post_market
from core.household import Household
from core.observation import build_observations
from core.p2p_market import clear_market, MarketResult
from core.profiles import community_profiles
from core.settlement import SettlementEngine
from core import explain

TERMINAL_ENERGY_VALUE = 6.0  # INR/kWh credited for energy left in the battery at day end


@dataclass
class StepRecord:
    step: int
    sim_time: str
    hour: float
    tariff_band: str
    grid_price: float
    p2p_price: float
    export_price: float
    flows: Dict[str, Dict]
    actions: Dict[str, int]
    decisions: Dict[str, Dict]
    rewards: Dict[str, float]
    costs: Dict[str, Dict]
    receipts: List[Dict]
    market: Dict
    block: Optional[Dict]
    ledger_valid: Optional[bool]
    rejected: List[Dict]
    energy_balance_error: float
    money_balance_error: float


def fmt_time(step: int, cfg: SimConfig) -> str:
    minutes = (step % cfg.steps_per_day) * cfg.step_minutes
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class SmartGridSimulation:
    def __init__(self, cfg: SimConfig, policy=None):
        from agents.registry import make_policy
        self.cfg = cfg
        self.policy = policy if policy is not None else make_policy(cfg.policy, cfg)
        self.archetypes, self.solar, self.demand = community_profiles(cfg)
        self.houses: List[Household] = []
        for i, a in enumerate(self.archetypes):
            cap = a.battery_kwh * cfg.battery_scale
            b = Battery(cap, a.battery_kw, cfg.soc_min, cfg.soc_max,
                        cfg.charge_efficiency, cfg.discharge_efficiency,
                        stored_kwh=cap * min(max(cfg.initial_soc, cfg.soc_min), cfg.soc_max))
            self.houses.append(Household(a.name, i, a, b))
        self.ids = [h.hid for h in self.houses]
        self.initial_stored = {h.hid: h.battery.stored_kwh for h in self.houses}
        self.settlement = SettlementEngine(self.ids, cfg.initial_wallet)
        self.ledger = Blockchain(self.ids, key_seed=cfg.seed)
        self.t = cfg.start_step
        self.history: List[StepRecord] = []
        self.last_market: Optional[MarketResult] = None

    # ------------------------------------------------------------------ status
    @property
    def done(self) -> bool:
        return self.t >= self.cfg.steps_per_day

    @property
    def steps_total(self) -> int:
        return self.cfg.steps_per_day - self.cfg.start_step

    # -------------------------------------------------------------------- step
    def step(self, actions: Optional[List[int]] = None) -> Optional[StepRecord]:
        if self.done:
            return None
        cfg, t, dt = self.cfg, self.t, self.cfg.dt_hours
        grid_p, exp_p, p2p_p = cfg.grid_import_price(t), cfg.grid_export_price, cfg.p2p_price_at(t)
        sim_time = fmt_time(t, cfg)

        # 1. observe & decide
        obs, obs_dicts = build_observations(self)
        if actions is None:
            actions, details = self.policy.act(obs, obs_dicts)
        else:
            details = [{} for _ in actions]

        # 2. pre-market dispatch
        for i, h in enumerate(self.houses):
            pre_market(h, float(self.solar[i, t]), float(self.demand[i, t]),
                       int(actions[i]), dt, cfg.p2p_enabled)

        # 3. offers / requests, capped by wallet affordability
        offers = {h.hid: h.flows.p2p_offer for h in self.houses if h.flows.p2p_offer > 0}
        requests, capped = {}, {}
        for h in self.houses:
            r = h.flows.p2p_request
            if r > 0:
                afford = self.settlement.affordable_kwh(h.hid, p2p_p)
                if afford < r:
                    capped[h.hid] = r - afford
                    r = afford
                requests[h.hid] = r

        # 4. market matching
        market = clear_market(offers, requests, cfg.p2p_line_loss_pct / 100.0,
                              cfg.matching_method, capped) if cfg.p2p_enabled else \
            clear_market({}, {}, 0.0, cfg.matching_method)
        self.last_market = market

        # 5. settlement + validation + blockchain (automatic)
        receipts, txs, rejected = [], [], []
        sold = {k: 0.0 for k in self.ids}
        bought = {k: 0.0 for k in self.ids}
        for tr in market.trades:
            rc = self.settlement.settle_trade(t, sim_time, tr.seller, tr.buyer, tr.delivered_kwh,
                                              tr.sent_kwh, p2p_p, cfg.transaction_fee_pct,
                                              grid_p, exp_p)
            sold[tr.seller] += tr.sent_kwh
            bought[tr.buyer] += tr.delivered_kwh
            if cfg.blockchain_enabled:
                tx = self.ledger.build_transaction(rc)
                errs = self.ledger.validate_transaction(tx, self.settlement.verify_receipt(rc))
                if errs:
                    rc.status = "REJECTED"
                    rejected.append({"tx_id": rc.tx_id, "errors": errs})
                    self.ledger.rejected.append({"tx_id": rc.tx_id, "errors": errs})
                else:
                    txs.append((rc, tx))
            else:
                rc.status = "SETTLED (not recorded: blockchain disabled)"
            receipts.append(rc)
        block_info, ledger_valid = None, None
        if txs:
            blk = self.ledger.add_block([tx for _, tx in txs], sim_time)
            for rc, _ in txs:
                rc.block_index, rc.block_hash = blk.index, blk.hash
                rc.status = "CONFIRMED ON LEDGER"
            ver = self.ledger.verify_chain()
            ledger_valid = ver["valid"]
            block_info = {"index": blk.index, "hash": blk.hash, "previous_hash": blk.previous_hash,
                          "merkle_root": blk.merkle_root, "tx_count": len(blk.transactions)}

        # 6. post-market dispatch (clamp float dust to the house's own offer/request)
        for h in self.houses:
            post_market(h, min(sold[h.hid], h.flows.p2p_offer),
                        min(bought[h.hid], h.flows.p2p_request), dt, cfg.allow_grid_export)

        # 7. grid billing, costs, rewards
        costs, rewards = {}, {}
        rc_by_house = {k: {"p2p_paid": 0.0, "p2p_received": 0.0, "fees": 0.0} for k in self.ids}
        for rc in receipts:
            rc_by_house[rc.buyer]["p2p_paid"] += rc.gross_inr
            rc_by_house[rc.seller]["p2p_received"] += rc.seller_net_inr
            rc_by_house[rc.seller]["fees"] += rc.fee_inr
        last = (t == cfg.steps_per_day - 1)
        for h in self.houses:
            f = h.flows
            bill = self.settlement.bill_grid(h.hid, f.grid_import, grid_p, f.grid_export, exp_p)
            degr = (f.batt_charge + f.batt_discharge) * cfg.battery_degradation_cost
            net_cost = (bill["grid_cost"] - bill["export_revenue"]
                        + rc_by_house[h.hid]["p2p_paid"] - rc_by_house[h.hid]["p2p_received"])
            gridonly = f.demand * grid_p
            r = -(net_cost + degr)
            if last:
                r += (h.battery.stored_kwh - self.initial_stored[h.hid]) * TERMINAL_ENERGY_VALUE
            rewards[h.hid] = r
            costs[h.hid] = {**bill, **rc_by_house[h.hid], "degradation": degr,
                            "net_cost": net_cost, "grid_only_cost": gridonly,
                            "saving_vs_grid_only": gridonly - net_cost}

        # 8. conservation checks
        e_err = max(abs(h.flows.balance_error()) for h in self.houses)
        m_err = self.settlement.money_conservation_error()

        decisions = {}
        for i, h in enumerate(self.houses):
            decisions[h.hid] = {
                "observation": obs_dicts[i],
                "obs_vector": [round(float(x), 4) for x in obs[i]],
                "action": int(actions[i]),
                "policy_detail": details[i] if i < len(details) else {},
                "explanation": explain.explain(h, obs_dicts[i], int(actions[i])),
                "reward": rewards[h.hid],
            }
        rec = StepRecord(
            step=t, sim_time=sim_time, hour=(t % cfg.steps_per_day) * dt,
            tariff_band=cfg.tariff_band(t), grid_price=grid_p, p2p_price=p2p_p, export_price=exp_p,
            flows={h.hid: h.flows.to_dict() for h in self.houses},
            actions={h.hid: int(actions[i]) for i, h in enumerate(self.houses)},
            decisions=decisions, rewards=rewards, costs=costs,
            receipts=[rc.to_dict() | {"calculation": rc.calculation_lines()} for rc in receipts],
            market={
                "method": market.method, "offers": market.offers, "requests": market.requests,
                "sold_sent": market.sold_sent, "bought": market.bought,
                "unmatched_offers": market.unmatched_offers,
                "unmatched_requests": market.unmatched_requests,
                "capped_requests": market.capped_requests,
                "total_traded": market.total_traded, "total_supply": market.total_supply,
                "total_demand": market.total_demand,
                "trades": [tr.to_dict() for tr in market.trades],
            },
            block=block_info, ledger_valid=ledger_valid, rejected=rejected,
            energy_balance_error=e_err, money_balance_error=m_err,
        )
        self.history.append(rec)
        self.t += 1
        return rec

    def run(self, n: Optional[int] = None):
        k = 0
        while not self.done and (n is None or k < n):
            self.step()
            k += 1
        return self

    # ---------------------------------------------------------------- summary
    def summary(self) -> Dict:
        H = self.history
        if not H:
            return {}
        tot = lambda key: sum(r.flows[h][key] for r in H for h in r.flows)
        solar, demand = tot("solar"), tot("demand")
        gi, ge = tot("grid_import"), tot("grid_export")
        p2p = sum(r.market["total_traded"] for r in H)
        net_cost = sum(c["net_cost"] for r in H for c in r.costs.values())
        gridonly = sum(c["grid_only_cost"] for r in H for c in r.costs.values())
        degr = sum(c["degradation"] for r in H for c in r.costs.values())
        stored_change = sum(h.battery.stored_kwh - self.initial_stored[h.hid] for h in self.houses)
        local_supply = demand - sum(r.flows[h]["grid_import_load"] for r in H for h in r.flows)
        return {
            "steps": len(H),
            "solar_kwh": solar, "demand_kwh": demand,
            "grid_import_kwh": gi, "grid_export_kwh": ge, "p2p_traded_kwh": p2p,
            "batt_charge_kwh": tot("batt_charge"), "batt_discharge_kwh": tot("batt_discharge"),
            "batt_loss_kwh": tot("batt_loss"),
            "p2p_loss_kwh": sum(t["loss_kwh"] for r in H for t in r.market["trades"]),
            "curtailed_kwh": tot("curtailed"),
            "self_consumed_kwh": tot("self_consumed"),
            "grid_dependency_pct": 100.0 * sum(r.flows[h]["grid_import_load"] for r in H for h in r.flows) / max(demand, 1e-9),
            "self_sufficiency_pct": 100.0 * local_supply / max(demand, 1e-9),
            "renewable_utilisation_pct": 100.0 * (solar - ge - tot("curtailed")) / max(solar, 1e-9),
            "community_net_cost_inr": net_cost,
            "grid_only_cost_inr": gridonly,
            "community_saving_inr": gridonly - net_cost,
            "degradation_cost_inr": degr,
            "battery_stored_change_kwh": stored_change,
            "cost_adjusted_inr": net_cost + degr - stored_change * TERMINAL_ENERGY_VALUE,
            "operator_fees_inr": self.settlement.operator_fees,
            "trades": sum(len(r.receipts) for r in H),
            "blocks": len(self.ledger.chain),
            "peak_grid_import_kw": max(sum(r.flows[h]["grid_import"] for h in r.flows) for r in H) / self.cfg.dt_hours,
            "total_reward": sum(sum(r.rewards.values()) for r in H),
            "max_energy_balance_error": max(r.energy_balance_error for r in H),
            "max_money_balance_error": max(abs(r.money_balance_error) for r in H),
        }
