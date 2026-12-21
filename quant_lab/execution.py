"""Papierowe wykonanie i księgowość portfela (jeden kod dla backtestu i testu forward).

Kolejność w każdej świecy t (bez zaglądania w przyszłość):
1. wykonanie zleceń z decyzji na zamknięciu t-1 po otwarciu t (koszt: prowizja + połowa spreadu + wpływ na rynek).
   Dostępna płynność i zmienność do kosztu wpływu szacowane WYŁĄCZNIE z zamkniętych świec < t (mediana wolumenu,
   średni zakres); HIGH, LOW i wolumen świecy t nie wpływają na realizację na jej otwarciu. Zerowa, ujemna lub
   nieznana płynność blokuje wykonanie (zlecenie czeka do wygaśnięcia TTL). Limit udziału → częściowe realizacje.
2. stop i trailing stop w trakcie świecy t: zlecenie stop „leży” w rynku i jest wyzwalane, gdy cena (LOW świecy t)
   go dotknie — to jedyne użycie danych świecy t, zgodne z działaniem prawdziwego zlecenia stop. Wykonanie po
   min(otwarcie, stop) i z tym samym limitem płynności co zwykłe zlecenia; niewykonana reszta czeka jako pilna
   sprzedaż.
3. aktualizacja trailing stopu z maksimum świecy t (działa od t+1),
4. wycena na zamknięciu t (statusy COMPLETE / STALE / INCOMPLETE, nigdy po cenie zakupu), ochrona zysku,
   nowe decyzje (wagi docelowe) → zlecenia na t+1. Każde wykonanie zakupu przechodzi przez weto Risk Managera.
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
    avg: float = 0.0                 # średnia cena zakupu (bez prowizji; podstawa stopów)
    stop: float | None = None
    trail_high: float | None = None
    opened: int | None = None
    entry_fees: float = 0.0          # nierozliczona część prowizji wejścia (rozliczana proporcjonalnie przy sprzedaży)


COMPLETE, STALE, INCOMPLETE = "COMPLETE", "STALE", "INCOMPLETE"


@dataclass
class Valuation:
    value: float                     # NaN, gdy INCOMPLETE
    status: str
    prices: dict                     # ceny użyte do wyceny pozycji (bieżące lub ostatnie znane)
    missing: list                    # pozycje bez żadnej użytecznej ceny
    stale: list                      # pozycje wycenione ostatnią znaną ceną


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
    blocks: dict[str, int] = field(default_factory=dict)         # aktywne blokady zakupów: powód → od kiedy
    marks: dict[str, list] = field(default_factory=dict)         # ostatnia znana cena: symbol → [cena, ts]
    val_status: str = "COMPLETE"
    last_complete_equity: float | None = None
    last_complete_ts: int | None = None
    cancelled_buys: int = 0

    def __post_init__(self):
        self.peak_equity = self.peak_equity or self.initial
        self.equity = self.equity or self.initial

    def qty(self, s: str) -> float:
        p = self.positions.get(s)
        return p.qty if p else 0.0

    # --------------------------------------------------------------------------------------- wycena
    def mark(self, prices: dict[str, float], ts: int) -> None:
        """Zapamiętuje ostatnią znaną cenę każdego instrumentu ze znacznikiem czasu."""
        for s, px in prices.items():
            if px is not None and math.isfinite(px) and px > 0:
                self.marks[s] = [float(px), int(ts)]

    def valuation(self, prices: dict[str, float], ts: int | None = None, max_age: int | None = None) -> Valuation:
        """Wycena bez podstawiania ceny zakupu. COMPLETE: wszystkie pozycje mają bieżącą cenę. STALE: część
        wyceniona ostatnią znaną ceną nie starszą niż max_age. INCOMPLETE: dla którejś pozycji brak użytecznej
        ceny — wartość nieznana (NaN)."""
        v, used, missing, stale = self.cash, {}, [], []
        for s, p in self.positions.items():
            if not p.qty:
                continue
            px = prices.get(s)
            if px is not None and math.isfinite(px) and px > 0:
                used[s] = px
            elif s in self.marks and (max_age is None or ts is None or ts - self.marks[s][1] <= max_age):
                used[s] = self.marks[s][0]
                stale.append(s)
            else:
                missing.append(s)
                continue
            v += p.qty * used[s]
        status = INCOMPLETE if missing else (STALE if stale else COMPLETE)
        return Valuation(float("nan") if missing else v, status, used, missing, stale)

    def value(self, prices: dict[str, float]) -> float:
        """Wartość portfela (NaN, gdy którejś pozycji nie da się wycenić)."""
        return self.valuation(prices).value

    def exposure(self, prices: dict[str, float]) -> float:
        val = self.valuation(prices)
        if not math.isfinite(val.value) or val.value <= 0:
            return float("nan")
        gross = sum(abs(p.qty) * val.prices[s] for s, p in self.positions.items() if p.qty)
        return gross / val.value

    # --------------------------------------------------------------------------------------- księgowanie
    def apply(self, f: FillEvent) -> None:
        """Księguje wykonanie. Zrealizowany wynik sprzedaży = (cena − średnia) × ilość − prowizja wyjścia
        − proporcjonalna część prowizji wejścia, więc po zamknięciu pozycji suma realized = zmiana salda."""
        if not (f.qty > 0 and math.isfinite(f.qty) and f.price > 0 and math.isfinite(f.price)):
            raise ValueError(f"niepoprawne wykonanie: {f}")
        notional = f.qty * f.price
        if f.side == "buy":
            self.cash -= notional + f.fee
            p = self.positions.setdefault(f.symbol, Position())
            new_qty = p.qty + f.qty
            p.avg = (p.avg * p.qty + notional) / new_qty
            if p.qty <= 0:
                p.opened = f.ts
            p.qty = new_qty
            p.entry_fees += f.fee
        else:
            p = self.positions.get(f.symbol)
            if p is None or f.qty > p.qty * (1 + 1e-9) + 1e-12:
                raise ValueError(f"sprzedaż {f.qty} {f.symbol} większa niż posiadane {p.qty if p else 0.0}")
            q = min(f.qty, p.qty)
            alloc = p.entry_fees * (q / p.qty) if p.qty > 0 else 0.0
            self.cash += notional - f.fee
            pnl = (f.price - p.avg) * q - f.fee - alloc
            self.realized.append(pnl)
            self.realized_ts.append(int(f.ts))
            basis = p.avg * q + alloc
            if basis > 0:
                self.trade_returns.append(pnl / basis)
            p.entry_fees -= alloc
            p.qty -= q
            if p.qty <= 1e-12:
                del self.positions[f.symbol]
        self.fees += f.fee
        self.slippage += f.slippage_cost
        self.n_fills += 1

    def unrealized(self, prices: dict[str, float]) -> float:
        """Niezrealizowany wynik po kosztach wejścia (NaN, gdy brak ceny)."""
        u = 0.0
        for s, p in self.positions.items():
            px = prices.get(s)
            if px is None or not math.isfinite(px):
                return float("nan")
            u += (px - p.avg) * p.qty - p.entry_fees
        return u

    # --------------------------------------------------------------------------------------- blokady
    def buy_blocked(self) -> str | None:
        if self.halted:
            return "drawdown_halt"
        return next(iter(self.blocks), None)

    def cancel_pending_buys(self) -> list[str]:
        out = [s for s, q in self.pending.items() if q > 0]
        for s in out:
            self.pending.pop(s, None)
            self.pending_age.pop(s, None)
            self.pending_reason.pop(s, None)
        self.cancelled_buys += len(out)
        return out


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
    price_max_age: int = 6 * 3600  # ostatnia znana cena starsza niż to → wycena INCOMPLETE
    reentry_cooldown: int = 24     # świece bez zakupów po wyjściu ochronnym (warunek powrotu)


def risk_veto(book: Book, side: str, sym: str, ts: int) -> str | None:
    """Centralne weto Risk Managera, sprawdzane bezpośrednio przed każdym wykonaniem. Zakupy są blokowane
    przy przekroczonym limicie obsunięcia, aktywnej blokadzie (Crash Risk, wyjście ochronne, niekompletna
    wycena) i w okresie karencji po wyjściu. Sprzedaże (redukcja ryzyka) nie są blokowane."""
    if side != "buy":
        return None
    return book.buy_blocked()


def block_buys(book: Book, reason: str, ts: int) -> list[str]:
    """Aktywuje blokadę zakupów i od razu anuluje oczekujące zakupy (nie wykonają się na kolejnym otwarciu)."""
    book.blocks.setdefault(reason, int(ts))
    return book.cancel_pending_buys()


def release_buys(book: Book, reason: str) -> bool:
    return book.blocks.pop(reason, None) is not None


def liquidity_ok(liq_units: float | None) -> bool:
    return liq_units is not None and math.isfinite(liq_units) and liq_units > 0


def execute_market(book: Book, sym: str, qty_signed: float, o: float, liq_units: float, range_frac: float,
                   costs: CostModel, risk: Risk, ts: int, reason: str) -> FillEvent | None:
    """Zlecenie rynkowe po otwarciu świecy. `liq_units` i `range_frac` pochodzą wyłącznie z zamkniętych
    świec sprzed wykonania. Zwraca None, gdy wykonanie jest niemożliwe (brak ceny, brak płynności, weto)."""
    if not (o > 0 and math.isfinite(o)) or qty_signed == 0 or not liquidity_ok(liq_units):
        return None
    side = "buy" if qty_signed > 0 else "sell"
    if risk_veto(book, side, sym, ts):
        return None
    want = abs(qty_signed)
    if side == "sell":
        want = min(want, book.qty(sym))         # nigdy więcej niż posiadane
    q = min(want, risk.max_participation * liq_units)
    if q <= 0:
        return None
    rf = range_frac if range_frac is not None and math.isfinite(range_frac) else 0.0
    slip = costs.slip_frac(q / liq_units, rf)
    px = o * (1 + slip) if side == "buy" else o * (1 - slip)
    if side == "buy":
        max_q = book.cash / (px * (1 + costs.fee_bps * costs.multiplier / 1e4))   # gotówka z prowizją
        q = min(q, max(0.0, max_q))
        if q * px < risk.min_notional:
            return None
    notional = q * px
    fee = costs.fee(notional)
    f = FillEvent(ts, sym, side, q, px, o, fee, abs(px - o) * q, q + 1e-12 < abs(qty_signed), reason)
    book.apply(f)
    return f


def stop_triggered(book: Book, sym: str, low: float) -> bool:
    p = book.positions.get(sym)
    return bool(p and p.stop is not None and low > 0 and math.isfinite(low) and low <= p.stop)


def check_stop(book: Book, sym: str, o: float, low: float, liq_units: float, range_frac: float, costs: CostModel,
               risk: Risk, ts: int) -> FillEvent | None:
    """Stop wyzwolony w świecy (LOW ≤ stop). Wykonanie po min(otwarcie, stop) z limitem płynności; bez
    płynności lub przy częściowym wykonaniu reszta zostaje jako pilna sprzedaż w `pending`."""
    p = book.positions.get(sym)
    if not stop_triggered(book, sym, low):
        return None
    reason = "trailing_stop" if p.trail_high is not None else "stop"
    ref = min(o, p.stop) if o > 0 and math.isfinite(o) else p.stop
    if not liquidity_ok(liq_units):
        book.pending[sym] = -p.qty
        book.pending_reason[sym] = reason
        book.pending_age.setdefault(sym, 0)
        return None
    q = min(p.qty, risk.max_participation * liq_units)
    rf = range_frac if range_frac is not None and math.isfinite(range_frac) else 0.0
    px = ref * (1 - costs.slip_frac(q / liq_units, rf))
    fee = costs.fee(px * q)
    f = FillEvent(ts, sym, "sell", q, px, ref, fee, abs(ref - px) * q, q + 1e-12 < p.qty, reason)
    book.apply(f)
    rest = book.qty(sym)
    if rest > 1e-12:
        book.pending[sym] = -rest
        book.pending_reason[sym] = reason
        book.pending_age[sym] = 0
    else:
        book.pending.pop(sym, None)
        book.pending_age.pop(sym, None)
    return f


def update_trailing(book: Book, sym: str, high: float, risk: Risk) -> None:
    p = book.positions.get(sym)
    if not p or not risk.trail_pct or not (high > 0):
        return
    p.trail_high = max(p.trail_high or p.avg, high)
    p.stop = max(p.stop or 0.0, p.trail_high * (1 - risk.trail_pct))


def orders_for_targets(book: Book, targets: dict[str, float], prices: dict[str, float], risk: Risk,
                       allow_buys: bool = True, blocked: set[str] | None = None,
                       equity: float | None = None) -> dict[str, float]:
    """Zamienia wagi docelowe na ilości (ze znakiem). Pasmo rebalansu ogranicza handel o koszt bez przewagi.
    `equity` podaje się przy niekompletnej wycenie (ostatnia pełna wycena): wtedy dozwolone są wyłącznie
    sprzedaże instrumentów z bieżącą ceną."""
    eq = book.value(prices) if equity is None else equity
    complete = equity is None and math.isfinite(eq)
    if not (eq is not None and math.isfinite(eq)) or eq <= 0:
        return {}
    out = {}
    gross = sum(max(0.0, w) for w in targets.values())
    scale = min(1.0, risk.max_gross / gross) if gross > 0 else 1.0
    syms = set(targets) | {s for s, p in book.positions.items() if p.qty > 0}
    buys_ok = allow_buys and complete and not book.buy_blocked()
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
            if dw > 0 and not buys_ok:
                continue
            out[s] = max(dw * eq / px, -book.qty(s))
    return out


def drawdown(equity: np.ndarray) -> np.ndarray:
    peak = np.maximum.accumulate(equity)
    return 1 - equity / peak
