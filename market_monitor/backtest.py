"""Backtest strategii ORB na świecach 5-minutowych, tym samym symulatorem co handel papierowy.

Jedno najlepsze zlecenie na sesję rynku (GPW rano, USA po południu). Wspólny limit
dzienny liczony datą UTC, tak jak księga. Zlecenia nie są zapisywane.
Brak danych indeksu albo dat wyników zamyka nowe pozycje na ten dzień.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from . import broker
from .costs import loss_at_stop_pln
from .data import fx_on_series
from .earnings import decision as earnings_decision
from .filters import SignalConfig, check as signal_check
from .markets import MARKETS, Market, market_of
from .rules import (
    CLOSE_BEFORE_MIN,
    DAILY_LOSS_LIMIT,
    FILTER_PCT,
    FX_FALLBACK,
    MAX_INTRADAY_DAYS,
    MAX_TRADES_PER_DAY,
    ORDER_TTL_MIN,
    RISK_PLN,
)
from .stats import Trade
from .strategy import orb_plan


@dataclass
class BacktestResult:
    trades: list[Trade] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    placed: int = 0
    unfilled: int = 0


def clamp_intraday_days(days: int) -> tuple[int, str | None]:
    """Yahoo trzyma świece 5-minutowe około 60 dni. Bierzemy najwyżej 59, żeby nie wyjść za okno."""
    try:
        requested = int(days)
    except (TypeError, ValueError):
        requested = MAX_INTRADAY_DAYS
    if requested > MAX_INTRADAY_DAYS:
        return MAX_INTRADAY_DAYS, (
            f"Yahoo udostępnia świece 5-minutowe za około 60 dni — "
            f"pobieram ostatnie {MAX_INTRADAY_DAYS}, nie {requested}."
        )
    return max(requested, 1), None


def _iso(ts) -> str:
    stamp = pd.Timestamp(ts)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    else:
        stamp = stamp.tz_convert("UTC")
    return stamp.strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_utc(frame: pd.DataFrame | None) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    out = frame.sort_index()
    if out.index.tz is None:
        out = out.copy()
        out.index = out.index.tz_localize("UTC")
    else:
        out = out.copy()
        out.index = out.index.tz_convert("UTC")
    return out


def _group_days(frame: pd.DataFrame, tz: str) -> dict[date, pd.DataFrame]:
    frame = _ensure_utc(frame)
    if frame.empty:
        return {}
    zone = ZoneInfo(tz)
    keys = [ts.tz_convert(zone).date() for ts in frame.index]
    grouped: dict[date, pd.DataFrame] = {}
    for day, part in frame.groupby(keys, sort=True):
        grouped[day] = part
    return grouped


def _prev_closes(grouped: dict[date, pd.DataFrame]) -> dict[date, float | None]:
    previous: dict[date, float | None] = {}
    last: float | None = None
    for day in sorted(grouped):
        previous[day] = last
        last = float(grouped[day]["close"].iloc[-1])
    return previous


def _index_change(today: pd.DataFrame | None, prev: float | None, decision: pd.Timestamp) -> float | None:
    if today is None or today.empty or prev is None or prev <= 0:
        return None
    upto = today[today.index + pd.Timedelta(minutes=5) <= decision]
    if upto.empty:
        return None
    last = float(upto["close"].iloc[-1])
    return (last / prev - 1) * 100


@dataclass
class _Candidate:
    symbol: str
    plan_bars: pd.DataFrame
    sim_bars: pd.DataFrame
    prev_close: float
    start: pd.Timestamp
    or_history: list[float] = field(default_factory=list)


@dataclass
class _Slot:
    decision: pd.Timestamp
    market: Market
    local_day: date
    index_today: pd.DataFrame | None
    index_prev: float | None
    candidates: list[_Candidate] = field(default_factory=list)


def run_backtest(
    symbols: list[str],
    bars: dict[str, pd.DataFrame],
    index_bars: dict[str, pd.DataFrame],
    fx_by_day: dict[date, float] | None,
    earnings: dict[str, dict[date, str] | set[date] | None],
    *,
    or_minutes: int = 15,
    risk_pln: float = RISK_PLN,
    capital_pln: float = 10_000.0,
    daily_loss_limit: float = DAILY_LOSS_LIMIT,
    max_trades_per_day: int = MAX_TRADES_PER_DAY,
    ignore_earnings: bool = False,
    fx_fallback: float = FX_FALLBACK,
    config: SignalConfig | None = None,
    start_day: date | None = None,
    end_day: date | None = None,
) -> BacktestResult:
    """Symuluje ORB. `earnings[symbol] is None` albo brak klucza zamyka tę spółkę (brak danych)."""
    result = BacktestResult()
    warned: set[str] = set()
    if config is not None:
        or_minutes = config.or_minutes

    def warn(key: str, message: str) -> None:
        if key not in warned:
            warned.add(key)
            result.messages.append(message)

    def fx_on(day: date) -> float:
        if fx_by_day is None:
            warn("fx-brak", f"Brak serii USD/PLN — wielkość i wynik liczone kursem {fx_fallback}.")
            return fx_fallback
        rate = fx_on_series(fx_by_day, day)
        if rate is None:
            warn("fx-brak", f"Brak kursu USD/PLN z okolicy {day} — używam {fx_fallback}.")
            return fx_fallback
        return rate

    index_cache: dict[str, tuple[dict[date, pd.DataFrame], dict[date, float | None]]] = {}
    for code, frame in index_bars.items():
        tz = MARKETS[code].tz if code in MARKETS else market_of(code).tz
        grouped = _group_days(frame, tz)
        index_cache[code] = (grouped, _prev_closes(grouped))

    slots: dict[tuple[str, date], _Slot] = {}
    for symbol in symbols:
        frame = bars.get(symbol)
        if frame is None or frame.empty:
            warn(f"nodata-{symbol}", f"{symbol}: brak świec — pominięty.")
            continue
        market = market_of(symbol)
        grouped = _group_days(frame, market.tz)
        prevs = _prev_closes(grouped)
        idx_grouped, idx_prevs = index_cache.get(market.code, ({}, {}))
        or_volumes: list[float] = []
        for local_day in sorted(grouped):
            history = list(or_volumes)
            if prevs.get(local_day) is None:
                continue
            start_dt, end_dt = market.session_bounds(local_day)
            start = pd.Timestamp(start_dt).tz_convert("UTC")
            end = pd.Timestamp(end_dt).tz_convert("UTC")
            decision = start + pd.Timedelta(minutes=or_minutes)
            session = grouped[local_day]
            session = session[(session.index >= start) & (session.index < end)]
            plan_bars = session[session.index < decision]
            sim_bars = session[session.index >= decision]
            if plan_bars.empty:
                continue
            or_volumes.append(float(plan_bars["volume"].sum()))
            if (start_day and local_day < start_day) or (end_day and local_day > end_day):
                continue
            key = (market.code, local_day)
            slot = slots.get(key)
            if slot is None:
                slot = _Slot(
                    decision=decision,
                    market=market,
                    local_day=local_day,
                    index_today=idx_grouped.get(local_day),
                    index_prev=idx_prevs.get(local_day),
                )
                slots[key] = slot
            slot.candidates.append(
                _Candidate(symbol, plan_bars, sim_bars, float(prevs[local_day]), start, history)
            )

    placed_days: list[date] = []
    closed: list[tuple[pd.Timestamp, float]] = []
    for slot in sorted(slots.values(), key=lambda item: item.decision):
        decision = slot.decision.tz_convert("UTC")
        utc_day = decision.date()
        n_placed = sum(1 for placed_day in placed_days if placed_day == utc_day)
        realized = sum(pnl for ts, pnl in closed if ts <= decision and ts.date() == utc_day)
        loss = -min(0.0, realized)
        if n_placed >= max_trades_per_day:
            warn(
                f"limit-{utc_day}",
                f"{utc_day}: limit {max_trades_per_day} transakcji — brak kolejnych pozycji.",
            )
            continue
        if loss >= daily_loss_limit - 1e-9:
            warn(
                f"strata-{utc_day}",
                f"{utc_day}: dzienny limit straty ({loss:.2f} zł) — brak nowych pozycji.",
            )
            continue
        change = _index_change(slot.index_today, slot.index_prev, decision)
        if change is None:
            warn(
                f"idx-{slot.market.code}-{slot.local_day}",
                f"{slot.market.code} {slot.local_day}: brak danych indeksu — brak nowych pozycji na kupno.",
            )
            continue
        if not (change > FILTER_PCT):
            warn(
                f"idxblok-{slot.market.code}-{slot.local_day}",
                f"{slot.market.code} {slot.local_day}: indeks {change:.2f}% — BLOKADA nowych pozycji na kupno.",
            )
            continue

        capital_now = capital_pln + sum(pnl for ts, pnl in closed if ts <= decision)
        ready = []
        for cand in slot.candidates:
            if not ignore_earnings:
                dates = earnings.get(cand.symbol, None)
                blocked, message = earnings_decision(slot.local_day, dates)
                if blocked:
                    warn(f"earn-{cand.symbol}-{slot.local_day}", f"{cand.symbol} {slot.local_day}: {message}")
                    continue
            if config is not None:
                idx_today = slot.index_today
                idx_plan = None if idx_today is None else idx_today[idx_today.index < decision]
                passed, _why = signal_check(
                    config,
                    stock_bars=cand.plan_bars,
                    stock_prev=cand.prev_close,
                    index_bars=idx_plan,
                    index_prev=slot.index_prev,
                    or_volume_history=cand.or_history,
                )
                if not passed:
                    continue
            fx = 1.0 if slot.market.currency != "USD" else fx_on(slot.local_day)
            plan = orb_plan(
                cand.symbol,
                cand.plan_bars,
                slot.market,
                cand.start,
                cand.prev_close,
                or_minutes,
                risk_pln,
                capital_now,
                fx,
            )
            if plan.ok:
                ready.append((plan, fx, cand))
        if not ready:
            continue
        plan, fx, cand = sorted(ready, key=lambda item: (-item[0].strength, item[2].symbol))[0]
        end = pd.Timestamp(slot.market.session_bounds(slot.local_day)[1]).tz_convert("UTC")
        close_at = end - pd.Timedelta(minutes=CLOSE_BEFORE_MIN[slot.market.code])
        expires = cand.start + pd.Timedelta(minutes=ORDER_TTL_MIN[slot.market.code])
        immediate = plan.last is not None and plan.trigger is not None and plan.trigger <= plan.last
        order = {
            "qty": plan.qty,
            "trigger": None if immediate else plan.trigger,
            "entry": plan.trigger if immediate else None,
            "stop": plan.stop,
            "target1": plan.target1,
            "target2": plan.target2,
            "created": _iso(decision),
            "expires": _iso(expires),
            "close_at": _iso(close_at),
            "partial": True if config is None else config.partial,
        }
        # Strażnik: plan.risk_pln już mieści koszty. Powtórka tylko przy rozjechaniu.
        if plan.risk_pln <= 0 or loss_at_stop_pln(slot.market, plan.trigger, plan.stop, plan.qty, fx) <= 0:
            continue
        res = broker.simulate(order, cand.sim_bars, slot.market)
        placed_days.append(utc_day)
        result.placed += 1
        if res.status != "closed" or not res.fills:
            result.unfilled += 1
            result.messages.append(
                f"{plan.symbol} {slot.local_day}: zlecenie {res.status}, bez zamknięcia — poza serią."
            )
            continue
        exit_ts = pd.Timestamp(res.fills[-1].ts)
        if exit_ts.tzinfo is None:
            exit_ts = exit_ts.tz_localize("UTC")
        else:
            exit_ts = exit_ts.tz_convert("UTC")
        exit_fx = 1.0 if slot.market.currency != "USD" else fx_on(exit_ts.tz_convert(slot.market.tz).date())
        pnl = round(res.pnl_ccy() * exit_fx, 2)
        r_multiple = round(pnl / plan.risk_pln, 4) if plan.risk_pln else None
        closed.append((exit_ts, pnl))
        sell = next((fill for fill in reversed(res.fills) if fill.side == "sell"), None)
        result.trades.append(
            Trade(
                pnl_pln=pnl,
                r_multiple=r_multiple,
                symbol=plan.symbol,
                closed_at=_iso(exit_ts),
                exit_reason=None if sell is None else sell.reason,
                note=f"backtest {slot.local_day.isoformat()}",
            )
        )
    return result


def window_for_days(days: int, today: date | None = None) -> tuple[date, date]:
    """Początek włącznie i koniec wyłączny dla pobrania świec."""
    today = today or date.today()
    end = today + timedelta(days=1)
    start = end - timedelta(days=days)
    return start, end
