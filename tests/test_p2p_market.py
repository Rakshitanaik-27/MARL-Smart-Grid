"""P2P market: correct allocation, no double allocation, no overselling."""
import numpy as np
import pytest

from core.p2p_market import METHODS, clear_market


@pytest.mark.parametrize("method", list(METHODS))
def test_brief_example_h1_supplies_h2_and_h3(method):
    r = clear_market({"H1": 3.0}, {"H2": 2.0, "H3": 1.0}, loss=0.0, method=method)
    assert r.bought["H2"] == pytest.approx(2.0)
    assert r.bought["H3"] == pytest.approx(1.0)
    assert r.sold_sent["H1"] == pytest.approx(3.0)
    assert r.unmatched_requests == {"H2": pytest.approx(0), "H3": pytest.approx(0)}


@pytest.mark.parametrize("method", list(METHODS))
def test_scarce_supply_never_oversold(method):
    r = clear_market({"H1": 1.0}, {"H2": 2.0, "H3": 1.0}, loss=0.0, method=method)
    assert r.sold_sent["H1"] <= 1.0 + 1e-9
    assert r.total_traded == pytest.approx(1.0)
    assert sum(r.unmatched_requests.values()) == pytest.approx(2.0)   # goes to grid fallback


def test_pro_rata_shares():
    r = clear_market({"H1": 1.5}, {"H2": 2.0, "H3": 1.0}, loss=0.0, method="pro_rata")
    assert r.bought["H2"] == pytest.approx(1.0)
    assert r.bought["H3"] == pytest.approx(0.5)


def test_line_loss_accounting():
    r = clear_market({"H1": 1.0}, {"H2": 0.5}, loss=0.02, method="greedy_largest_first")
    t = r.trades[0]
    assert t.delivered_kwh == pytest.approx(0.5)
    assert t.sent_kwh == pytest.approx(0.5 / 0.98)
    assert t.loss_kwh == pytest.approx(t.sent_kwh - t.delivered_kwh)


def test_house_cannot_be_buyer_and_seller():
    with pytest.raises(ValueError):
        clear_market({"H1": 1.0}, {"H1": 1.0}, 0.0)


def test_unknown_method_rejected():
    with pytest.raises(ValueError):
        clear_market({"H1": 1.0}, {"H2": 1.0}, 0.0, method="magic")


@pytest.mark.parametrize("method", list(METHODS))
def test_random_markets_invariants(method):
    rng = np.random.default_rng(1)
    for _ in range(300):
        ids = [f"H{i}" for i in range(8)]
        rng.shuffle(ids)
        k = int(rng.integers(0, 9))
        offers = {h: float(rng.uniform(0, 2)) for h in ids[:k]}
        reqs = {h: float(rng.uniform(0, 2)) for h in ids[k:]}
        loss = float(rng.uniform(0, 0.05))
        r = clear_market(offers, reqs, loss, method)
        for s, o in r.offers.items():
            assert r.sold_sent[s] <= o + 1e-9                       # no overselling
        for b, q in r.requests.items():
            assert r.bought[b] <= q + 1e-9                          # no over-buying
        for t in r.trades:
            assert t.delivered_kwh > 0 and t.sent_kwh >= t.delivered_kwh
        # no double allocation: per-seller sum of trades equals what the seller is debited
        for s in r.offers:
            assert sum(t.sent_kwh for t in r.trades if t.seller == s) == pytest.approx(r.sold_sent[s], abs=1e-7)
        traded = min(sum(o * (1 - loss) for o in r.offers.values()), sum(r.requests.values()))
        assert r.total_traded == pytest.approx(traded, abs=1e-6)  # market clears fully
