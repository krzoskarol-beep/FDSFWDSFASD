"""Symulator brokera dla papierowego tradingu: wejście kupno stop, stop-loss, dwa cele, wyjście czasowe.

Zasady pesymistyczne: gdy w jednej świecy dotknięty jest stop i cel, liczymy stop.
Luka poniżej stopu: wyjście po cenie otwarcia świecy minus poślizg.
Cele też dostają poślizg (sprzedaż po gorszej cenie). Po pierwszym celu stop wędruje
na próg rentowności, który pokrywa prowizję obu stron, a nie na samą cenę wejścia.
Gdy ten próg wypadłby nad ceną sprzedaży połowy (koszty większe niż ruch do celu),
stop zostaje na cenie wejścia. Stop nigdy nie jest przesuwany w dół.

Tryby wejścia (pole `already_filled`, kolumna o tej samej nazwie w tabeli `orders`):
- 0 / brak — zlecenie po rynku (`entry`) albo kupno stop (`trigger`): wypełnienie dopiero na otwarciu pierwszej
  świecy zaczynającej się w chwili zlecenia lub później, plus poślizg (bez zaglądania w niedokończoną świecę);
- 1 — pozycja już kupiona: `entry` to rzeczywista cena wypełnienia (poślizg już w niej jest), wypełnienie w chwili
  `created`;
- 2 — zapis sprzed migracji (stare zlecenia z `entry`): dokładnie dawne zasady — `entry` + poślizg w chwili
  `created`, świece liczone jak wcześniej — żeby rozliczone wyniki historyczne się nie zmieniły.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import math

import pandas as pd

from .costs import breakeven_stop
from .markets import Market, commission, slippage


@dataclass
class Fill:
    ts: pd.Timestamp
    side: str
    qty: int
    price: float
    reason: str
    fee: float


@dataclass
class Result:
    status: str                       # pending / expired / open / closed
    fills: list[Fill] = field(default_factory=list)
    stopped_at: pd.Timestamp | None = None   # chwila wyjścia stopem (dla zleceń warunkowych)
    last_price: float | None = None

    def pnl_ccy(self) -> float:
        cash = 0.0
        for f in self.fills:
            amt = f.price * f.qty
            cash += (-amt if f.side == "buy" else amt) - f.fee
        return cash

    def unrealized_ccy(self) -> float:
        held = sum(f.qty if f.side == "buy" else -f.qty for f in self.fills)
        if held and self.last_price is not None:
            return self.pnl_ccy() + held * self.last_price
        return self.pnl_ccy()


MARKET, FILLED, LEGACY = 0, 1, 2


def fill_mode(order: dict) -> int:
    """Tryb wejścia zlecenia; błędne połączenia pól są odrzucane, a nie zgadywane."""
    raw = order.get("already_filled")
    mode = MARKET if raw is None else int(raw)
    if mode not in (MARKET, FILLED, LEGACY):
        raise ValueError(f"nieznany tryb already_filled: {raw!r}")
    if mode in (FILLED, LEGACY) and order.get("entry") is None:
        raise ValueError("already_filled wymaga ceny entry")
    if mode == MARKET and order.get("entry") is not None and order.get("trigger") is not None:
        raise ValueError("podaj tylko jedną cenę: entry albo trigger")
    if mode == FILLED and order.get("trigger") is not None:
        raise ValueError("zlecenie kupione (already_filled) nie może mieć ceny trigger")
    # LEGACY: stary kod przy entry i trigger naraz brał entry, a trigger pomijał — zgodność zachowana
    if order.get("entry") is None and order.get("trigger") is None:
        raise ValueError("zlecenie wymaga entry albo trigger")
    return mode


def utc(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")


def simulate(order: dict, bars: pd.DataFrame, market: Market, interval_min: int = 5,
             active_from: pd.Timestamp | None = None) -> Result:
    """order: qty, trigger|entry, stop, target1, target2, created, expires, close_at (UTC ISO)."""
    created = utc(order["created"])
    if active_from is not None:
        created = max(created, utc(active_from))
    expires = utc(order["expires"]) if order.get("expires") else None
    close_at = utc(order["close_at"])
    step = pd.Timedelta(minutes=interval_min)
    mode = fill_mode(order)
    spread = float(order.get("spread", 0))
    delay = order.get("delay_bars", 0)
    share = order.get("volume_share")
    if (not math.isfinite(spread) or spread < 0 or not isinstance(delay, int) or delay < 0
            or (share is not None and not 0 < share <= 1)):
        raise ValueError("Nieprawidłowy spread, udział w wolumenie lub opóźnienie")
    if mode == MARKET:
        created += delay * step
    # Limit wykonania wejścia szacowany tylko z ostatniej ZAKOŃCZONEJ świecy.
    # Pozostała część zlecenia wygasa. Brak obserwacji oznacza odmowę.
    def available(ts, requested):
        if share is None:
            return requested
        prev = ts - step
        if prev not in history.index or "volume" not in history.columns:
            return 0
        volume = float(history.at[prev, "volume"])
        return min(requested, int(share * volume)) if math.isfinite(volume) and volume > 0 else 0

    history = bars
    if bars.empty:
        # Pusta ramka z SQLite nie ma indeksu czasowego.
        bars = bars.iloc[:0]
    elif mode == LEGACY:
        bars = bars[bars.index + step > created]      # dawna reguła, tylko dla zapisów sprzed migracji
    else:
        bars = bars[bars.index >= created]
    slip = slippage(market) + spread / 2
    qty = int(order["qty"])
    res = Result(status="pending")
    stop = float(order["stop"])
    t1, t2 = float(order["target1"]), float(order["target2"])
    held = 0
    entry_price = None

    def add(ts, side, n, price, reason):
        res.fills.append(Fill(ts, side, n, round(price, 4), reason, round(commission(market, price * n), 4)))

    if mode in (FILLED, LEGACY):
        entry_price = float(order["entry"]) + (slip if mode == LEGACY else 0.0)
        add(created, "buy", qty, entry_price, "entry")
        held = qty
        # Do pierwszego notowania wycena po cenie zakupu, z uwzględnieniem prowizji.
        res.last_price = entry_price
        res.status = "open"
    elif order.get("entry") is not None and not bars.empty:
        ts = bars.index[0]
        if ts >= close_at or (expires is not None and ts >= expires):
            res.status = "expired"
            return res
        qty = available(ts, qty)
        if not qty:
            return Result(status="rejected")
        entry_price = float(bars.iloc[0]["open"]) + slip
        add(ts, "buy", qty, entry_price, "entry")
        held = qty
        res.status = "open"

    for ts, bar in bars.iterrows():
        res.last_price = float(bar["close"])
        if held == 0 and res.status == "pending":
            if expires is not None and ts >= expires:
                res.status = "expired"
                return res
            if ts >= close_at:
                res.status = "expired"
                return res
            if order.get("trigger") is not None and bar["high"] >= order["trigger"]:
                qty = available(ts, qty)
                if not qty:
                    return Result(status="rejected")
                entry_price = max(float(order["trigger"]), float(bar["open"])) + slip
                add(ts, "buy", qty, entry_price, "entry")
                held = qty
                res.status = "open"
                if bar["low"] <= stop:                 # pesymistycznie: stop w świecy wejścia
                    add(ts, "sell", held, min(stop, float(bar["close"])) - slip, "stop")
                    held, res.status, res.stopped_at = 0, "closed", ts
                    return res
            continue
        if held == 0:
            break
        if ts >= close_at:
            add(ts, "sell", held, float(bar["open"]) - slip, "time")
            held, res.status = 0, "closed"
            return res
        if bar["low"] <= stop:
            reason = "breakeven" if held < qty else "stop"
            add(ts, "sell", held, min(stop, float(bar["open"])) - slip, reason)
            held, res.status = 0, "closed"
            if reason == "stop":
                res.stopped_at = ts
            return res
        if order.get("partial", True) and held == qty and bar["high"] >= t1:
            half = qty // 2 if qty > 1 else qty
            add(ts, "sell", half, max(t1, float(bar["open"])) - slip, "target1")
            held -= half
            if held == 0:
                res.status = "closed"
                return res
            entry_fill = next(f for f in res.fills if f.reason == "entry")
            t1_fill = res.fills[-1].price
            # Stop wyżej o koszty, bo wypełnienie stopu i tak odejmuje poślizg.
            be = breakeven_stop(market, entry_fill.price, entry_fill.fee, qty, held)
            if be > t1_fill:
                # Stop po pierwszym celu nigdy powyżej ceny sprzedaży połowy (to byłoby natychmiastowe
                # wyjście ze stratą). Wtedy stop zostaje na cenie wejścia.
                be = entry_fill.price
            stop = max(stop, be)                 # stop nigdy nie idzie w dół
        if held and bar["high"] >= t2:
            add(ts, "sell", held, max(t2, float(bar["open"])) - slip, "target2")
            held, res.status = 0, "closed"
            return res
    return res
