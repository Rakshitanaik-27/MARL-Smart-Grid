"""
Financial settlement engine (virtual INR wallets).

For every matched P2P trade:
    gross payment  = delivered_kWh  x  P2P price (INR/kWh)
    transaction fee = gross x fee% / 100          (paid by the seller to the community operator)
    buyer pays      = gross
    seller receives = gross - fee

For grid energy (after the market):
    grid import cost   = grid_import_kWh x ToU import price  (paid to the utility)
    grid export revenue = grid_export_kWh x export price      (paid by the utility)

Money is conserved: every rupee leaving one account arrives in another
(house <-> house, house -> operator, house <-> utility). tests/test_settlement.py
checks this.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

EPS = 1e-9


def r2(x: float) -> float:
    """Round to paise for display/ledger (internal maths stays exact)."""
    return round(x + 0.0, 2)


@dataclass
class Wallet:
    owner: str
    initial_balance: float
    balance: float
    p2p_received: float = 0.0
    p2p_paid: float = 0.0
    energy_bought_kwh: float = 0.0
    energy_sold_kwh: float = 0.0
    grid_expense: float = 0.0
    grid_import_kwh: float = 0.0
    grid_export_revenue: float = 0.0
    grid_export_kwh: float = 0.0
    fees_paid: float = 0.0
    trades: int = 0

    def expected_balance(self) -> float:
        return (self.initial_balance + self.p2p_received - self.p2p_paid
                - self.grid_expense + self.grid_export_revenue)

    def to_dict(self):
        d = asdict(self)
        d["net_energy_cost"] = self.grid_expense + self.p2p_paid - self.p2p_received - self.grid_export_revenue
        return d


@dataclass
class Receipt:
    tx_id: str
    step: int
    sim_time: str
    seller: str
    buyer: str
    delivered_kwh: float
    sent_kwh: float
    loss_kwh: float
    price_per_kwh: float
    gross_inr: float
    fee_pct: float
    fee_inr: float
    seller_net_inr: float
    buyer_balance_before: float
    buyer_balance_after: float
    seller_balance_before: float
    seller_balance_after: float
    grid_price_at_step: float
    export_price_at_step: float
    buyer_saving_vs_grid: float
    seller_gain_vs_export: float
    status: str = "SETTLED"
    block_index: Optional[int] = None
    block_hash: Optional[str] = None

    def calculation_lines(self) -> List[str]:
        return [
            f"Energy delivered to {self.buyer} = {self.delivered_kwh:.4f} kWh "
            f"(seller injected {self.sent_kwh:.4f} kWh, feeder loss {self.loss_kwh:.4f} kWh)",
            f"Gross payment = {self.delivered_kwh:.4f} kWh x INR {self.price_per_kwh:.2f}/kWh "
            f"= INR {self.gross_inr:.4f}",
            f"Transaction fee = INR {self.gross_inr:.4f} x {self.fee_pct:.2f}% = INR {self.fee_inr:.4f}",
            f"Seller net = INR {self.gross_inr:.4f} - INR {self.fee_inr:.4f} = INR {self.seller_net_inr:.4f}",
            f"{self.buyer} wallet: INR {self.buyer_balance_before:.2f} - {self.gross_inr:.4f} "
            f"= INR {self.buyer_balance_after:.2f}",
            f"{self.seller} wallet: INR {self.seller_balance_before:.2f} + {self.seller_net_inr:.4f} "
            f"= INR {self.seller_balance_after:.2f}",
            f"Buyer saving vs grid = {self.delivered_kwh:.4f} x (INR {self.grid_price_at_step:.2f} - "
            f"INR {self.price_per_kwh:.2f}) = INR {self.buyer_saving_vs_grid:.4f}",
            f"Seller gain vs export = INR {self.seller_net_inr:.4f} - {self.sent_kwh:.4f} x INR "
            f"{self.export_price_at_step:.2f} = INR {self.seller_gain_vs_export:.4f}",
        ]

    def to_dict(self):
        return asdict(self)


class SettlementEngine:
    OPERATOR = "COMMUNITY_OPERATOR"
    UTILITY = "MAIN_GRID_UTILITY"

    def __init__(self, house_ids: List[str], initial_balance: float):
        self.wallets: Dict[str, Wallet] = {
            h: Wallet(h, initial_balance, initial_balance) for h in house_ids
        }
        self.operator_fees = 0.0
        self.utility_revenue = 0.0      # money houses paid to the grid
        self.utility_payouts = 0.0      # money grid paid houses for export
        self.receipts: List[Receipt] = []
        self._seq = 0

    # ---------------------------------------------------------------- helpers
    def affordable_kwh(self, buyer: str, price: float) -> float:
        """Max kWh a buyer's wallet can pay for (P2P requires a positive balance)."""
        bal = self.wallets[buyer].balance
        if price <= 0:
            return float("inf")
        return max(0.0, bal / price)

    def _tx_id(self, step: int, seller: str, buyer: str) -> str:
        self._seq += 1
        raw = f"{step}|{seller}|{buyer}|{self._seq}"
        return "TX-" + hashlib.sha256(raw.encode()).hexdigest()[:12].upper()

    # --------------------------------------------------------------- P2P trade
    def settle_trade(self, step: int, sim_time: str, seller: str, buyer: str,
                     delivered: float, sent: float, price: float, fee_pct: float,
                     grid_price: float, export_price: float) -> Receipt:
        if delivered <= EPS or sent + EPS < delivered:
            raise ValueError("invalid trade quantities")
        if seller == buyer:
            raise ValueError("buyer and seller must differ")
        gross = delivered * price
        fee = gross * fee_pct / 100.0
        net = gross - fee
        bw, sw = self.wallets[buyer], self.wallets[seller]
        if bw.balance + 1e-6 < gross:
            raise ValueError(f"{buyer} has insufficient balance for INR {gross:.2f}")
        b_before, s_before = bw.balance, sw.balance
        bw.balance -= gross
        bw.p2p_paid += gross
        bw.energy_bought_kwh += delivered
        bw.trades += 1
        sw.balance += net
        sw.p2p_received += net
        sw.fees_paid += fee
        sw.energy_sold_kwh += sent
        sw.trades += 1
        self.operator_fees += fee
        rc = Receipt(
            tx_id=self._tx_id(step, seller, buyer), step=step, sim_time=sim_time,
            seller=seller, buyer=buyer, delivered_kwh=delivered, sent_kwh=sent,
            loss_kwh=sent - delivered, price_per_kwh=price, gross_inr=gross, fee_pct=fee_pct,
            fee_inr=fee, seller_net_inr=net, buyer_balance_before=b_before,
            buyer_balance_after=bw.balance, seller_balance_before=s_before,
            seller_balance_after=sw.balance, grid_price_at_step=grid_price,
            export_price_at_step=export_price,
            buyer_saving_vs_grid=delivered * (grid_price - price),
            seller_gain_vs_export=net - sent * export_price,
        )
        self.receipts.append(rc)
        return rc

    # -------------------------------------------------------------- grid bills
    def bill_grid(self, house: str, import_kwh: float, import_price: float,
                  export_kwh: float, export_price: float) -> Dict[str, float]:
        w = self.wallets[house]
        cost = import_kwh * import_price
        revenue = export_kwh * export_price
        w.balance += revenue - cost        # utility is post-paid: balance may go negative
        w.grid_expense += cost
        w.grid_import_kwh += import_kwh
        w.grid_export_revenue += revenue
        w.grid_export_kwh += export_kwh
        self.utility_revenue += cost
        self.utility_payouts += revenue
        return {"grid_cost": cost, "export_revenue": revenue}

    # ------------------------------------------------------------ verification
    def verify_receipt(self, rc: Receipt) -> List[str]:
        """Independent arithmetic re-check used before a tx enters the ledger."""
        errs = []
        if abs(rc.gross_inr - rc.delivered_kwh * rc.price_per_kwh) > 1e-6:
            errs.append("gross != kWh x price")
        if abs(rc.fee_inr - rc.gross_inr * rc.fee_pct / 100) > 1e-6:
            errs.append("fee mismatch")
        if abs(rc.seller_net_inr + rc.fee_inr - rc.gross_inr) > 1e-6:
            errs.append("money not conserved (net + fee != gross)")
        if abs((rc.buyer_balance_before - rc.buyer_balance_after) - rc.gross_inr) > 1e-6:
            errs.append("buyer wallet delta != gross")
        if abs((rc.seller_balance_after - rc.seller_balance_before) - rc.seller_net_inr) > 1e-6:
            errs.append("seller wallet delta != net")
        if rc.delivered_kwh <= 0 or rc.sent_kwh < rc.delivered_kwh:
            errs.append("invalid energy quantity")
        if rc.buyer_balance_before + 1e-6 < rc.gross_inr:
            errs.append("buyer had insufficient funds")
        return errs

    def money_conservation_error(self) -> float:
        """(houses now + operator + utility net) - (houses at start). Must be ~0."""
        start = sum(w.initial_balance for w in self.wallets.values())
        now = sum(w.balance for w in self.wallets.values())
        return (now + self.operator_fees + self.utility_revenue - self.utility_payouts) - start
