"""Papierowe wykonanie i księgowość portfela (jeden kod dla backtestu i testu forward).

Kolejność w każdej świecy t (bez zaglądania w przyszłość):
1. wykonanie zleceń z decyzji na zamknięciu t-1 po otwarciu t (koszt: prowizja + połowa spreadu + wpływ na rynek),
   z limitem udziału w wolumenie świecy (częściowe realizacje; reszta czeka do kolejnej świecy),
2. stop i trailing stop w trakcie świecy t: przy luce przez stop wykonanie po otwarciu (poniżej progu),
3. aktualizacja trailing stopu z maksimum świecy t (działa od t+1),
4. wycena na zamknięciu t, ochrona zysku, nowe decyzje (wagi docelowe) → zlecenia na t+1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class CostModel:
    fee_bps: float = 10.0
    half_spread_bps: float = 2.0
    impact_k: float = 0.1          # wpływ ~ k * zmienność świecy * sqrt(udział w wolumenie)
    multiplier: float = 1.0        # 2.0 = test odporności na podwojone koszty

    def slip_frac(self, participation: float, bar_range_frac: float) -> float:
        impact = self.impact_k * max(bar_range_frac, 0.0) * math.sqrt(max(participation, 0.0))
        return self.multiplier * (self.half_spread_bps / 1e4 + impact)

    def fee(self, notional: float) -> float:
        return self.multiplier * self.fee_bps / 1e4 * abs(notional)


@dataclass
class Position:
    qty: float = 0.0
    avg: float = 0.0
    stop: float | None = None
    trail_high: float | None = None
    opened: int | None = None


@dataclass
class FillEvent:
    ts: int
    symbol: str
    side: str
    qty: float
    price: float
    ref_price: float
    fee: float
    slippage_cost: float
    partial: bool
    reason: str
    decision_key: str | None = None


@dataclass
class Book:
    cash: float
    initial: float
    positions: dict[str, Position] = field(default_factory=dict)
    pending: dict[str, float] = field(default_factory=dict)       # symbol -> qty ze znakiem (kupno > 0)
    pending_reason: dict[str, str] = field(default_factory=dict)
    pending_age: dict[str, int] = field(default_factory=dict)
    fees: float = 0.0
    slippage: float = 0.0
    peak_equity: float = 0.0
    equity: float = 0.0
    realized: list[float] = field(default_factory=list)          # wyniki zamkniętych transakcji (USD)
    realized_ts: list[int] = field(default_factory=list)
    trade_returns: list[float] = field(default_factory=list)
    n_fills: int = 0
    halted: bool = False
    halted_ts: int | None = None                                 # pierwsza świeca po przekroczeniu limitu DD

    def __post_init__(self):
        self.peak_equity = self.peak_equity or self.initial
        self.equity = self.equity or self.initial

    def qty(self, s: str) -> float:
        p = self.positions.get(s)
        return p.qty if p else 0.0

    def value(self, prices: dict[str, float]) -> float:
        v = self.cash
        for s, p in self.positions.items():
            px = prices.get(s)
            if p.qty and px is not None and math.isfinite(px):
                v += p.qty * px
            elif p.qty:
                v += p.qty * p.avg  # brak ceny: wycena po koszcie (zaznaczane przez audyt jako luka danych)
        return v

    def exposure(self, prices: dict[str, float]) -> float:
        eq = self.value(prices)
        gross = sum(abs(p.qty) * prices.get(s, p.avg) for s, p in self.positions.items() if p.qty)
        return gross / eq if eq > 0 else 0.0

    def apply(self, f: FillEvent) -> None:
        notional = f.qty * f.price
        if f.side == "buy":
            self.cash -= notional + f.fee
            p = self.positions.setdefault(f.symbol, Position())
            new_qty = p.qty + f.qty
            p.avg = (p.avg * p.qty + notional) / new_qty if new_qty > 0 else 0.0
            if p.qty <= 0:
                p.opened = f.ts
            p.qty = new_qty
        else:
            p = self.positions[f.symbol]
            self.cash += notional - f.fee
            pnl = (f.price - p.avg) * f.qty - f.fee
            self.realized.append(pnl)
            self.realized_ts.append(int(f.ts))
            if p.avg > 0:
                self.trade_returns.append(f.price / p.avg - 1 - 2 * f.fee / max(notional, 1e-9))
            p.qty -= f.qty
            if p.qty <= 1e-12:
                del self.positions[f.symbol]
        self.fees += f.fee
        self.slippage += f.slippage_cost
        self.n_fills += 1


@dataclass
class Risk:
    max_position: float = 0.35
    stop_pct: float | None = 0.12
    trail_pct: float | None = None
    max_gross: float = 1.0
    rebalance_band: float = 0.05
    dd_halt: float = 0.35
    max_participation: float = 0.1
    pending_ttl: int = 6           # po tylu świecach niezrealizowana reszta zlecenia jest anulowana
    defensive: bool = False
    min_notional: float = 10.0


def execute_market(book: Book, sym: str, qty_signed: float, o: float, h: float, low: float, vol_units: float,
                   costs: CostModel, risk: Risk, ts: int, reason: str) -> FillEvent | None:
    """Zlecenie rynkowe po otwarciu świecy z limitem udziału w wolumenie (częściowa realizacja)."""
    if not (o > 0 and math.isfinite(o)) or qty_signed == 0:
        return None
    side = "buy" if qty_signed > 0 else "sell"
    want = abs(qty_signed)
    if side == "sell":
        want = min(want, book.qty(sym))
    cap = risk.max_participation * vol_units if vol_units and vol_units > 0 else want
    q = min(want, cap)
    if q <= 0:
        return None
    part = q / vol_units if vol_units and vol_units > 0 else 0.0
    slip = costs.slip_frac(part, (h - low) / o if o > 0 else 0.0)
    px = o * (1 + slip) if side == "buy" else o * (1 - slip)
    if side == "buy":
        # nie wydajemy więcej gotówki niż mamy (z prowizją)
        max_q = book.cash / (px * (1 + costs.fee_bps * costs.multiplier / 1e4))
        q = min(q, max(0.0, max_q))
        if q * px < risk.min_notional:
            return None
    notional = q * px
    fee = costs.fee(notional)
    f = FillEvent(ts, sym, side, q, px, o, fee, abs(px - o) * q, q + 1e-12 < abs(qty_signed), reason)
    book.apply(f)
    return f


def check_stop(book: Book, sym: str, o: float, h: float, low: float, costs: CostModel, ts: int) -> FillEvent | None:
    p = book.positions.get(sym)
    if not p or p.stop is None or not (low > 0):
        return None
    if low <= p.stop:
        ref = min(o, p.stop)              # luka przez stop: wykonanie po otwarciu, poniżej progu
        slip = costs.slip_frac(0.0, (h - low) / o if o > 0 else 0.0)
        px = ref * (1 - slip)
        fee = costs.fee(px * p.qty)
        f = FillEvent(ts, sym, "sell", p.qty, px, ref, fee, abs(ref - px) * p.qty, False,
                      "trailing_stop" if p.trail_high is not None else "stop")
        book.apply(f)
        book.pending.pop(sym, None)
        return f
    return None


def update_trailing(book: Book, sym: str, high: float, risk: Risk) -> None:
    p = book.positions.get(sym)
    if not p or not risk.trail_pct or not (high > 0):
        return
    p.trail_high = max(p.trail_high or p.avg, high)
    p.stop = max(p.stop or 0.0, p.trail_high * (1 - risk.trail_pct))


def orders_for_targets(book: Book, targets: dict[str, float], prices: dict[str, float], risk: Risk,
                       allow_buys: bool = True, blocked: set[str] | None = None) -> dict[str, float]:
    """Zamienia wagi docelowe na ilości (ze znakiem). Pasmo rebalansu ogranicza handel o koszt bez przewagi."""
    eq = book.value(prices)
    if eq <= 0:
        return {}
    out = {}
    gross = sum(max(0.0, w) for w in targets.values())
    scale = min(1.0, risk.max_gross / gross) if gross > 0 else 1.0
    syms = set(targets) | {s for s, p in book.positions.items() if p.qty > 0}
    for s in syms:
        px = prices.get(s)
        if px is None or not math.isfinite(px) or px <= 0:
            continue
        w = min(max(0.0, targets.get(s, 0.0)) * scale, risk.max_position)
        if blocked and s in blocked:
            w = min(w, book.qty(s) * px / eq)  # odrzucony instrument: bez dokupowania
        cur = book.qty(s) * px / eq
        dw = w - cur
        if w == 0 and cur > 0:
            out[s] = -book.qty(s)
        elif abs(dw) >= risk.rebalance_band:
            if dw > 0 and (not allow_buys or book.halted):
                continue
            out[s] = dw * eq / px
    return out


def drawdown(equity: np.ndarray) -> np.ndarray:
    peak = np.maximum.accumulate(equity)
    return 1 - equity / peak
