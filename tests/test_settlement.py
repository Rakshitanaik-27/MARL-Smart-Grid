"""Financial settlement: payments, fees, wallets, money conservation."""
import pytest

from core.settlement import SettlementEngine


def test_brief_example_h1_sells_1p5_kwh_at_6():
    s = SettlementEngine(["H1", "H2"], 1000.0)
    rc = s.settle_trade(0, "12:00", "H1", "H2", 1.5, 1.5, 6.0, 0.0, 7.0, 3.0)
    assert rc.gross_inr == pytest.approx(9.0)
    assert s.wallets["H2"].balance == pytest.approx(991.0)
    assert s.wallets["H1"].balance == pytest.approx(1009.0)
    assert s.verify_receipt(rc) == []


def test_fee_deducted_from_seller_and_paid_to_operator():
    s = SettlementEngine(["H1", "H2"], 1000.0)
    rc = s.settle_trade(0, "12:00", "H1", "H2", 1.5, 1.5, 6.0, 1.0, 7.0, 3.0)
    assert rc.fee_inr == pytest.approx(0.09)
    assert rc.seller_net_inr == pytest.approx(8.91)
    assert s.wallets["H1"].balance == pytest.approx(1008.91)
    assert s.operator_fees == pytest.approx(0.09)
    assert s.money_conservation_error() == pytest.approx(0.0, abs=1e-9)


def test_grid_billing_and_wallet_identity():
    s = SettlementEngine(["H1", "H2"], 500.0)
    s.settle_trade(0, "12:00", "H1", "H2", 0.4, 0.41, 6.0, 1.0, 7.0, 3.0)
    s.bill_grid("H2", 2.0, 10.0, 0.0, 3.0)
    s.bill_grid("H1", 0.0, 10.0, 1.0, 3.0)
    for w in s.wallets.values():
        assert w.balance == pytest.approx(w.expected_balance())
    assert s.wallets["H2"].grid_expense == pytest.approx(20.0)
    assert s.wallets["H1"].grid_export_revenue == pytest.approx(3.0)
    assert s.money_conservation_error() == pytest.approx(0.0, abs=1e-9)


def test_insufficient_balance_rejected():
    s = SettlementEngine(["H1", "H2"], 5.0)
    with pytest.raises(ValueError):
        s.settle_trade(0, "12:00", "H1", "H2", 2.0, 2.0, 6.0, 0.0, 7.0, 3.0)
    assert s.wallets["H2"].balance == 5.0


def test_invalid_trades_rejected():
    s = SettlementEngine(["H1", "H2"], 100.0)
    with pytest.raises(ValueError):
        s.settle_trade(0, "t", "H1", "H1", 1.0, 1.0, 6.0, 0.0, 7.0, 3.0)
    with pytest.raises(ValueError):
        s.settle_trade(0, "t", "H1", "H2", -1.0, 1.0, 6.0, 0.0, 7.0, 3.0)


def test_verify_receipt_detects_wrong_total():
    s = SettlementEngine(["H1", "H2"], 100.0)
    rc = s.settle_trade(0, "t", "H1", "H2", 1.0, 1.0, 6.0, 0.0, 7.0, 3.0)
    rc.gross_inr = 7.0
    assert s.verify_receipt(rc)
