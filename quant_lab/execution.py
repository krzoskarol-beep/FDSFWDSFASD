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
    size0: float = 0.0               # największa wielkość pozycji w cyklu (podstawa częściowej realizacji zysku)
    tp_done: int = 0                 # liczba zrealizowanych poziomów take-profit w cyklu pozycji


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
    sym_blocks: dict[str, list] = field(default_factory=dict)   # symbol → [do kiedy (ts), powód]
    day_key: int | None = None
    day_eq: float | None = None
    week_key: int | None = None
    week_eq: float | None = None
    defensive_since: int | None = None
    defensive_calm: int = 0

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
            p.size0 = max(p.size0, new_qty)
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
    # --- etap 3 (None/0/False = wyłączone; wartości obowiązujące w laboratorium: risk_limits.json i
    #     research_config.json → Spec.risk_obj)
    trail_atr_k: float | None = None          # trailing stop = najwyższe HIGH − k × ATR(14) × √horyzont
    trail_atr_horizon: int = 1                # horyzont ATR w świecach (24 = dzienny ATR z świec 1h)
    breakeven_at: float | None = None         # przy zysku ≥ x: stop ≥ cena wejścia + koszty obu stron
    take_profit: tuple = ()                   # ((zysk, część wielkości), …) — każdy poziom raz w cyklu pozycji
    flash_drop: float | None = None           # spadek instrumentu w jednej świecy ≥ x → krach błyskawiczny
    flash_cooldown: int = 24                  # świece bez zakupów instrumentu po krachu błyskawicznym
    daily_loss: float | None = None           # strata od początku doby UTC ≥ x → bez zakupów do końca doby
    weekly_loss: float | None = None          # strata od początku tygodnia (pn UTC) ≥ x → do końca tygodnia
    close_cooldown: int = 0                   # świece bez ponownego zakupu instrumentu po zamknięciu pozycji
    defensive_auto: bool = False              # automatyczny tryb defensywny
    defensive_scale: float = 0.5              # w trybie defensywnym wagi docelowe × x (redukcja ekspozycji)
    defensive_calm_bars: int = 24             # wyjście z trybu po tylu świecach bez wyzwalacza
    data_fail_frac: float | None = None       # część instrumentów bez nowej świecy ≥ x → awaria źródła danych
    bar_seconds: int = 3600


def risk_veto(book: Book, side: str, sym: str, ts: int) -> str | None:
    """Centralne weto Risk Managera, sprawdzane bezpośrednio przed każdym wykonaniem. Zakupy są blokowane
    przy przekroczonym limicie obsunięcia, aktywnej blokadzie (Crash Risk, wyjście ochronne, niekompletna
    wycena) i w okresie karencji po wyjściu. Sprzedaże (redukcja ryzyka) nie są blokowane."""
    if side != "buy":
        return None
    b = book.buy_blocked()
    if b:
        return b
    sb = book.sym_blocks.get(sym)
    if sb and ts < sb[0]:
        return sb[1]
    return None


def block_symbol(book: Book, sym: str, until_ts: int, reason: str) -> None:
    """Blokada zakupów jednego instrumentu do `until_ts` (krach błyskawiczny, karencja po zamknięciu);
    oczekujący zakup tego instrumentu jest anulowany od razu."""
    cur = book.sym_blocks.get(sym)
    if not cur or cur[0] < until_ts:
        book.sym_blocks[sym] = [int(until_ts), reason]
    if book.pending.get(sym, 0) > 0:
        for d in (book.pending, book.pending_age, book.pending_reason):
            d.pop(sym, None)
        book.cancelled_buys += 1


def on_position_closed(book: Book, sym: str, ts: int, risk: Risk) -> None:
    if risk.close_cooldown and book.qty(sym) <= 1e-12:
        block_symbol(book, sym, ts + risk.close_cooldown * risk.bar_seconds, "close_cooldown")


def round_trip_cost(costs: CostModel) -> float:
    """Koszt wejścia i wyjścia jako ułamek ceny: 2 × (prowizja + połowa spreadu) × mnożnik."""
    return 2 * costs.multiplier * (costs.fee_bps + costs.half_spread_bps) / 1e4


def breakeven_stop(book: Book, sym: str, close: float, risk: Risk, costs: CostModel) -> bool:
    """Po zysku ≥ breakeven_at przesuwa stop na poziom, przy którym wyjście pokrywa koszty obu stron
    (z zapasem na poślizg przy wyjściu). Działa od następnej świecy. Stop tylko w górę."""
    p = book.positions.get(sym)
    if not p or not risk.breakeven_at or not (close > 0) or close < p.avg * (1 + risk.breakeven_at):
        return False
    lvl = p.avg * (1 + round_trip_cost(costs) + costs.multiplier * costs.half_spread_bps / 1e4)
    if p.stop is None or p.stop < lvl:
        p.stop = lvl
        return True
    return False


def take_profit_orders(book: Book, prices: dict, risk: Risk) -> dict[str, float]:
    """Częściowa realizacja zysku: dla każdego nowo osiągniętego poziomu sprzedaż ułamka największej
    wielkości pozycji w cyklu. Poziom jest zaliczony w chwili wystawienia zlecenia (bez powtórzeń)."""
    out = {}
    if not risk.take_profit:
        return out
    for s, p in book.positions.items():
        px = prices.get(s)
        if not px or not math.isfinite(px) or p.qty <= 0:
            continue
        q = 0.0
        while p.tp_done < len(risk.take_profit) and px >= p.avg * (1 + risk.take_profit[p.tp_done][0]):
            q += risk.take_profit[p.tp_done][1] * (p.size0 or p.qty)
            p.tp_done += 1
        if q > 0:
            out[s] = -min(q, p.qty)
    return out


def loss_limit_triggers(book: Book, eq: float, ts: int, risk: Risk) -> list[str]:
    """Dzienny i tygodniowy limit straty (UTC; tydzień od poniedziałku). Punktem odniesienia jest pierwsza
    pełna wycena okresu. Przekroczenie blokuje zakupy do końca okresu; sprzedaże są dozwolone."""
    out = []
    day = int(ts) // 86400
    week = (day + 3) // 7                         # 1970-01-01 to czwartek → tygodnie od poniedziałku
    if book.day_key != day:
        book.day_key, book.day_eq = day, eq
        release_buys(book, "daily_loss")
    if book.week_key != week:
        book.week_key, book.week_eq = week, eq
        release_buys(book, "weekly_loss")
    if risk.daily_loss and book.day_eq and 1 - eq / book.day_eq >= risk.daily_loss:
        if "daily_loss" not in book.blocks:
            out.append("daily_loss")
        block_buys(book, "daily_loss", ts)
    if risk.weekly_loss and book.week_eq and 1 - eq / book.week_eq >= risk.weekly_loss:
        if "weekly_loss" not in book.blocks:
            out.append("weekly_loss")
        block_buys(book, "weekly_loss", ts)
    return out


def block_buys(book: Book, reason: str, ts: int) -> list[str]:
    """Aktywuje blokadę zakupów i od razu anuluje oczekujące zakupy (nie wykonają się na kolejnym otwarciu)."""
    book.blocks.setdefault(reason, int(ts))
    return book.cancel_pending_buys()


def release_buys(book: Book, reason: str) -> bool:
    return book.blocks.pop(reason, None) is not None


def liquidity_ok(liq_units: float | None) -> bool:
    return liq_units is not None and math.isfinite(liq_units) and liq_units > 0


def exposure_cap(book: Book, sym: str, o: float, px: float, costs: CostModel, risk: Risk) -> float:
    """AUDIT V2 P0-1: największa ilość zakupu, przy której PO wykonaniu (cena otwarcia `o`, cena z poślizgiem `px`,
    prowizja) pozycja nie przekracza `max_position`, a ekspozycja brutto `max_gross` kapitału. Liczone przy cenie
    wykonania, nie decyzji. Pozostałe pozycje wyceniane ostatnią znaną ceną; brak takiej ceny → 0 (bez zakupu).

    Kapitał po zakupie q: E − q·(px − o) − q·px·f; warunek (qty + q)·o ≤ L·(kapitał po zakupie) daje
    q ≤ (L·E − qty·o) / (o + L·((px − o) + px·f))."""
    f = costs.fee_bps * costs.multiplier / 1e4
    others = 0.0
    for s, p in book.positions.items():
        if s == sym or p.qty <= 0:
            continue
        m = book.marks.get(s)
        if not m or not (m[0] > 0 and math.isfinite(m[0])):
            return 0.0                                              # nieznana wartość portfela: bez zakupu
        others += p.qty * m[0]
    held = book.qty(sym)
    eq = book.cash + others + held * o
    if not (eq > 0 and math.isfinite(eq)):
        return 0.0
    denom = lambda lim: o + lim * ((px - o) + px * f)                # noqa: E731
    q_pos = (risk.max_position * eq - held * o) / denom(risk.max_position)
    q_gross = (risk.max_gross * eq - others - held * o) / denom(risk.max_gross)
    return max(0.0, min(q_pos, q_gross))


def execute_market(book: Book, sym: str, qty_signed: float, o: float, liq_units: float, range_frac: float,
                   costs: CostModel, risk: Risk, ts: int, reason: str, used: float = 0.0) -> FillEvent | None:
    """Zlecenie rynkowe po otwarciu świecy. `liq_units` i `range_frac` pochodzą wyłącznie z zamkniętych
    świec sprzed wykonania. Zwraca None, gdy wykonanie jest niemożliwe (brak ceny, brak płynności, weto).
    `used` (V2-E3): ilość tego instrumentu wykonana już w tej świecy — limit udziału jest wspólny, a poślizg
    liczony od łącznego udziału."""
    if not (o > 0 and math.isfinite(o)) or qty_signed == 0 or not liquidity_ok(liq_units):
        return None
    side = "buy" if qty_signed > 0 else "sell"
    if risk_veto(book, side, sym, ts):
        return None
    want = abs(qty_signed)
    if side == "sell":
        want = min(want, book.qty(sym))         # nigdy więcej niż posiadane
    q = min(want, risk.max_participation * liq_units - used)
    if q <= 1e-15:
        return None
    rf = range_frac if range_frac is not None and math.isfinite(range_frac) else 0.0
    slip = costs.slip_frac((used + q) / liq_units, rf)
    px = o * (1 + slip) if side == "buy" else o * (1 - slip)
    if side == "buy":
        max_q = book.cash / (px * (1 + costs.fee_bps * costs.multiplier / 1e4))   # gotówka z prowizją
        q = min(q, max(0.0, max_q), exposure_cap(book, sym, o, px, costs, risk))
        if q <= 0 or q * px < risk.min_notional:          # limit wyczerpany: brak zakupu (także gdy min_notional=0)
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
               risk: Risk, ts: int, used: float = 0.0) -> FillEvent | None:
    """Stop wyzwolony w świecy (LOW ≤ stop). Wykonanie po min(otwarcie, stop) z limitem płynności; bez
    płynności lub przy częściowym wykonaniu reszta zostaje jako pilna sprzedaż w `pending`. `used` (V2-E3):
    ilość wykonana już w tej świecy — wspólny limit udziału w wolumenie."""
    p = book.positions.get(sym)
    if not stop_triggered(book, sym, low):
        return None
    reason = "trailing_stop" if p.trail_high is not None else "stop"
    ref = min(o, p.stop) if o > 0 and math.isfinite(o) else p.stop
    room = risk.max_participation * liq_units - used if liquidity_ok(liq_units) else 0.0
    if room <= 1e-15:                                   # brak płynności albo limit świecy wyczerpany
        book.pending[sym] = -p.qty
        book.pending_reason[sym] = reason
        book.pending_age.setdefault(sym, 0)
        return None
    q = min(p.qty, room)
    rf = range_frac if range_frac is not None and math.isfinite(range_frac) else 0.0
    px = ref * (1 - costs.slip_frac((used + q) / liq_units, rf))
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


def update_trailing(book: Book, sym: str, high: float, risk: Risk, atr: float | None = None) -> None:
    """Trailing stop z najwyższego HIGH (zamknięta świeca, działa od następnej): procentowy i/lub
    dynamiczny k × ATR. Stop tylko w górę."""
    p = book.positions.get(sym)
    if not p or not (high > 0) or not math.isfinite(high):
        return
    use_atr = bool(risk.trail_atr_k) and atr is not None and math.isfinite(atr) and atr > 0
    if not risk.trail_pct and not use_atr:
        return
    p.trail_high = max(p.trail_high or p.avg, high)
    if risk.trail_pct:
        p.stop = max(p.stop or 0.0, p.trail_high * (1 - risk.trail_pct))
    if use_atr:
        p.stop = max(p.stop or 0.0, p.trail_high - risk.trail_atr_k * atr * math.sqrt(max(risk.trail_atr_horizon, 1)))


def orders_for_targets(book: Book, targets: dict[str, float], prices: dict[str, float], risk: Risk,
                       allow_buys: bool = True, blocked: set[str] | None = None,
                       equity: float | None = None, force_reduce: bool = False) -> dict[str, float]:
    """Zamienia wagi docelowe na ilości (ze znakiem). Pasmo rebalansu ogranicza handel o koszt bez przewagi;
    przy `force_reduce` (tryb defensywny) redukcje pozycji są wykonywane także poniżej pasma.
    `equity` podaje się przy niekompletnej wycenie (ostatnia pełna wycena): wtedy dozwolone są wyłącznie
    sprzedaże instrumentów z bieżącą ceną."""
    eq = book.value(prices) if equity is None else equity
    complete = equity is None and math.isfinite(eq)
    if not (eq is not None and math.isfinite(eq)) or eq <= 0:
        return {}
    out = {}
    gross = sum(max(0.0, w) for w in targets.values())
    scale = min(1.0, risk.max_gross / gross) if gross > 0 else 1.0
    # kolejność deterministyczna (B11): iteracja po zbiorze zależy od PYTHONHASHSEED, a od kolejności zależy
    # przydział gotówki między zlecenia kupna
    syms = sorted(set(targets) | {s for s, p in book.positions.items() if p.qty > 0})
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
        elif abs(dw) >= risk.rebalance_band or (force_reduce and dw < 0 and -dw * eq >= risk.min_notional):
            if dw > 0 and not buys_ok:
                continue
            out[s] = max(dw * eq / px, -book.qty(s))
    return out


def drawdown(equity: np.ndarray) -> np.ndarray:
    peak = np.maximum.accumulate(equity)
    return 1 - equity / peak
