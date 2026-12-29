"""
Peer-to-peer (P2P) energy marketplace.

Inputs per step:
    offers   : {seller_id: kWh the seller can INJECT into the feeder}
    requests : {buyer_id:  kWh the buyer needs DELIVERED}
    loss     : fraction of energy lost on the community feeder (e.g. 0.01)

Because of the line loss, a buyer that receives q kWh requires the seller to
inject q / (1 - loss) kWh. Matching is done in *delivered* kWh; the seller's
capacity in delivered units is offer * (1 - loss).

Guarantees (unit-tested in tests/test_p2p_market.py):
    * sum of a seller's injected energy  <= its offer      (no overselling)
    * sum of a buyer's received energy   <= its request    (no over-buying)
    * every kWh is allocated at most once (no double allocation)
    * all quantities >= 0
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List

EPS = 1e-9
SLICE_KWH = 0.1  # round-robin slice size


@dataclass
class MatchedTrade:
    seller: str
    buyer: str
    delivered_kwh: float
    sent_kwh: float
    loss_kwh: float

    def to_dict(self):
        return asdict(self)


@dataclass
class MarketResult:
    trades: List[MatchedTrade]
    offers: Dict[str, float]
    requests: Dict[str, float]
    sold_sent: Dict[str, float]
    bought: Dict[str, float]
    unmatched_offers: Dict[str, float]     # surplus left after market (sent-side kWh)
    unmatched_requests: Dict[str, float]   # deficit left after market (delivered kWh)
    method: str
    loss: float
    capped_requests: Dict[str, float]      # requests reduced because wallet balance was too low

    @property
    def total_traded(self) -> float:
        return sum(t.delivered_kwh for t in self.trades)

    @property
    def total_supply(self) -> float:
        return sum(self.offers.values())

    @property
    def total_demand(self) -> float:
        return sum(self.requests.values())


def _add(trades: Dict, s: str, b: str, q: float):
    if q > EPS:
        trades[(s, b)] = trades.get((s, b), 0.0) + q


def _pro_rata(cap: Dict[str, float], req: Dict[str, float]) -> Dict:
    supply, demand = sum(cap.values()), sum(req.values())
    traded = min(supply, demand)
    out: Dict = {}
    if traded <= EPS:
        return out
    for s, c in cap.items():
        seller_share = c / supply * traded          # what this seller delivers in total
        for b, r in req.items():
            _add(out, s, b, seller_share * (r / demand))
    return out


def _greedy_largest_first(cap: Dict[str, float], req: Dict[str, float]) -> Dict:
    cap, req = dict(cap), dict(req)
    out: Dict = {}
    while True:
        sellers = [s for s in cap if cap[s] > EPS]
        buyers = [b for b in req if req[b] > EPS]
        if not sellers or not buyers:
            break
        s = max(sellers, key=lambda k: (cap[k], k))
        b = max(buyers, key=lambda k: (req[k], k))
        q = min(cap[s], req[b])
        _add(out, s, b, q)
        cap[s] -= q
        req[b] -= q
    return out


def _round_robin(cap: Dict[str, float], req: Dict[str, float]) -> Dict:
    cap, req = dict(cap), dict(req)
    out: Dict = {}
    order = sorted(req)
    while True:
        progressed = False
        for b in order:
            if req[b] <= EPS:
                continue
            sellers = [s for s in cap if cap[s] > EPS]
            if not sellers:
                return out
            s = max(sellers, key=lambda k: (cap[k], k))
            q = min(SLICE_KWH, req[b], cap[s])
            _add(out, s, b, q)
            cap[s] -= q
            req[b] -= q
            progressed = True
        if not progressed:
            return out


METHODS = {
    "pro_rata": _pro_rata,
    "greedy_largest_first": _greedy_largest_first,
    "round_robin": _round_robin,
}


def clear_market(offers: Dict[str, float], requests: Dict[str, float], loss: float,
                 method: str = "pro_rata", capped: Dict[str, float] | None = None) -> MarketResult:
    if method not in METHODS:
        raise ValueError(f"Unknown matching method '{method}'. Options: {list(METHODS)}")
    if not (0 <= loss < 1):
        raise ValueError("loss must be in [0, 1)")
    offers = {k: max(0.0, v) for k, v in offers.items() if v > EPS}
    requests = {k: max(0.0, v) for k, v in requests.items() if v > EPS}
    overlap = set(offers) & set(requests)
    if overlap:
        raise ValueError(f"Houses cannot be buyer and seller in the same step: {overlap}")

    cap = {s: o * (1 - loss) for s, o in offers.items()}   # deliverable capacity
    pairs = METHODS[method](cap, requests)

    trades: List[MatchedTrade] = []
    sold = {s: 0.0 for s in offers}
    bought = {b: 0.0 for b in requests}
    for (s, b), q in sorted(pairs.items()):
        sent = q / (1 - loss)
        trades.append(MatchedTrade(s, b, q, sent, sent - q))
        sold[s] += sent
        bought[b] += q

    # clamp tiny floating point overshoot so invariants hold exactly
    for s in sold:
        if sold[s] > offers[s]:
            assert sold[s] - offers[s] < 1e-7, "seller oversold"
            sold[s] = offers[s]
    for b in bought:
        if bought[b] > requests[b]:
            assert bought[b] - requests[b] < 1e-7, "buyer overbought"
            bought[b] = requests[b]

    return MarketResult(
        trades=trades, offers=offers, requests=requests, sold_sent=sold, bought=bought,
        unmatched_offers={s: max(0.0, offers[s] - sold[s]) for s in offers},
        unmatched_requests={b: max(0.0, requests[b] - bought[b]) for b in requests},
        method=method, loss=loss, capped_requests=capped or {},
    )
