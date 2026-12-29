"""End-to-end simulation tests on every scenario and policy."""
import pytest

from agents.registry import POLICIES
from config.settings import SimConfig
from core.scenarios import SCENARIOS, apply_scenario
from core.simulation import SmartGridSimulation


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_full_day_invariants(scenario):
    sim = SmartGridSimulation(apply_scenario(SimConfig(), scenario)).run()
    S = sim.summary()
    assert S["max_energy_balance_error"] < 1e-9
    assert S["max_money_balance_error"] < 1e-6
    assert sim.ledger.verify_chain()["valid"]
    for w in sim.settlement.wallets.values():
        assert w.balance == pytest.approx(w.expected_balance(), abs=1e-6)
    for r in sim.history:
        for f in r.flows.values():
            for k, v in f.items():
                if isinstance(v, float):
                    assert v >= -1e-12, (k, v)
        for h in sim.houses:
            assert sim.cfg.soc_min - 1e-9 <= h.battery.soc <= sim.cfg.soc_max + 1e-9
    # every settled trade is on the ledger exactly once
    ids = [t["tx_id"] for b in sim.ledger.chain for t in b.transactions]
    assert len(ids) == len(set(ids)) == len(sim.settlement.receipts)
    # receipts total = wallet totals
    paid = sum(w.p2p_paid for w in sim.settlement.wallets.values())
    assert paid == pytest.approx(sum(rc.gross_inr for rc in sim.settlement.receipts))


def test_community_energy_conservation():
    sim = SmartGridSimulation(apply_scenario(SimConfig(), "sunny")).run()
    S = sim.summary()
    stored_delta = S["battery_stored_change_kwh"]
    supply = S["solar_kwh"] + S["grid_import_kwh"]
    use = (S["demand_kwh"] + S["grid_export_kwh"] + S["curtailed_kwh"] + S["batt_loss_kwh"]
           + S["p2p_loss_kwh"] + stored_delta)
    assert supply == pytest.approx(use, abs=1e-6)


def test_p2p_disabled_has_no_trades_and_costs_more():
    on = SmartGridSimulation(apply_scenario(SimConfig(), "p2p_enabled")).run().summary()
    off = SmartGridSimulation(apply_scenario(SimConfig(), "p2p_disabled")).run().summary()
    assert off["trades"] == 0 and off["p2p_traded_kwh"] == 0
    assert on["p2p_traded_kwh"] > 0
    assert on["solar_kwh"] == pytest.approx(off["solar_kwh"])          # same weather
    assert on["community_net_cost_inr"] < off["community_net_cost_inr"]


def test_blockchain_disabled_records_nothing():
    sim = SmartGridSimulation(apply_scenario(SimConfig(), "sunny").copy(blockchain_enabled=False)).run()
    assert len(sim.ledger.chain) == 1
    assert all("not recorded" in rc.status for rc in sim.settlement.receipts)


def test_demo_story_h1_sells_to_h2_on_sunny_day():
    sim = SmartGridSimulation(apply_scenario(SimConfig(), "sunny")).run()
    pairs = {(rc.seller, rc.buyer) for rc in sim.settlement.receipts}
    assert ("H1", "H2") in pairs


@pytest.mark.parametrize("policy", list(POLICIES))
def test_every_policy_runs(policy):
    sim = SmartGridSimulation(apply_scenario(SimConfig(policy=policy), "evening_peak")).run()
    assert sim.summary()["max_energy_balance_error"] < 1e-9


@pytest.mark.parametrize("n", [2, 3, 9, 12])
def test_variable_household_count(n):
    sim = SmartGridSimulation(SimConfig(n_houses=n)).run()
    assert len(sim.houses) == n
    assert sim.summary()["max_energy_balance_error"] < 1e-9
