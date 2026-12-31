"""Wiersz poleceń monitora rynku.

Przykłady:
  python -m market_monitor init
  python -m market_monitor scan --market US
  python -m market_monitor filter
  python -m market_monitor plan DOCU S --or 15
  python -m market_monitor place DOCU --or 15
  python -m market_monitor status
  python -m market_monitor settle
  python -m market_monitor stats
  python -m market_monitor journal 1 --rules tak --emotion spokoj --note "trzymam plan"
  python -m market_monitor backtest DOCU --days 59
  python -m market_monitor weekly
"""
from __future__ import annotations

import argparse
import logging
import json
import math
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import broker, costs, data, db, earnings, filters, killswitch, series
from .backtest import clamp_intraday_days, run_backtest, window_for_days
from .markets import commission, market_of
from .report import parse_week, render_journal_section, render_weekly, upsert_marked_section
from .rules import (
    ACTIVE_MARKETS,
    CLOSE_BEFORE_MIN,
    DAILY_LOSS_LIMIT,
    FILTER_PCT,
    FX_FALLBACK,
    INDEX_FILTER,
    MAX_TRADES_PER_DAY,
    ORDER_TTL_MIN,
    RISK_PLN,
    ACTIVE_VARIANT,
)
from .scanner import DEFAULT_WATCHLIST, daily_metrics
from .stats import format_report
from .strategy import orb_plan


@dataclass(frozen=True)
class FilterResult:
    ok: bool
    change_pct: float | None
    message: str


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(ts) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def watchlist(conn, market: str | None) -> list[str]:
    q = "SELECT symbol FROM watchlist" + (" WHERE market=?" if market else "")
    return [r[0] for r in conn.execute(q, (market,) if market else ())]


def refresh(conn, symbols: list[str], interval="5m", period="1d", start=None, end=None) -> None:
    if not symbols:
        return
    frame = data.fetch_bars(symbols, interval=interval, period=period, start=start, end=end)
    db.upsert_bars(conn, frame)


def prev_close(conn, symbol: str, session_day) -> float:
    refresh(conn, [symbol], "1d", "10d")
    bars = db.load_bars(conn, symbol, "1d")
    # Świece dzienne z Yahoo mają datę sesji o 00:00 UTC, więc porównujemy samą datę.
    bars = bars[[ts.date() < session_day for ts in bars.index]]
    if bars.empty:                   # np. WIG20.WA: Yahoo trzyma tylko bieżącą sesję
        import yfinance as yf

        return float(yf.Ticker(symbol).fast_info["previousClose"])
    return float(bars["close"].iloc[-1])


def session_day(symbol: str):
    return now_utc().astimezone(ZoneInfo(market_of(symbol).tz)).date()


def entry_fx(symbol: str) -> float | None:
    """Kurs do wielkości pozycji. GPW zostaje w złotych. Brak USD/PLN → None (brak danych = brak handlu)."""
    if market_of(symbol).currency != "USD":
        return 1.0
    rate = data.fx_rate()
    if rate is None:
        print("Brak kursu USD/PLN — nowe pozycje w USA wstrzymane do czasu odzyskania kursu.")
        return None
    return float(rate)


def exit_fx_for(symbol: str, entry_fx_value: float, exit_ts) -> float:
    """Kurs do zrealizowanego wyniku: dzień wyjścia. Gdy go nie ma, kurs z wejścia i komunikat."""
    market = market_of(symbol)
    if market.currency != "USD":
        return 1.0
    if exit_ts is None:
        return entry_fx_value
    stamp = pd.Timestamp(exit_ts)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    local = stamp.tz_convert(market.tz).date()
    rate = data.fx_rate(on=local)
    if rate is None:
        print(
            f"Brak kursu USD/PLN z {local} — wynik liczony kursem z wejścia ({entry_fx_value})."
        )
        return float(entry_fx_value)
    return float(rate)


def mark_fx(symbol: str, entry_fx_value: float) -> float:
    """Kurs do wyniku niezrealizowanego: ostatni dostępny, a gdy go nie ma — z wejścia."""
    if market_of(symbol).currency != "USD":
        return 1.0
    rate = data.fx_rate()
    return float(entry_fx_value) if rate is None else float(rate)


def decide_index_filter(
    change_pct: float | None,
    *,
    no_session: bool = False,
    error: str | None = None,
) -> FilterResult:
    """Brak danych zamyka nowe pozycje na kupno. Brak sesji (święto, weekend) jest neutralny."""
    if error:
        return FilterResult(
            False,
            None,
            f"brak danych filtra indeksu ({error}) — brak nowych pozycji na kupno",
        )
    if no_session:
        return FilterResult(True, 0.0, "brak sesji dzisiaj — filtr neutralny")
    if change_pct is None:
        return FilterResult(False, None, "brak danych filtra indeksu — brak nowych pozycji na kupno")
    change = round(float(change_pct), 2)
    if change > FILTER_PCT:
        return FilterResult(True, change, "handel dozwolony")
    return FilterResult(False, change, "BLOKADA nowych pozycji na kupno")


def index_filter(conn, market: str) -> FilterResult:
    sym = INDEX_FILTER[market]
    try:
        day = session_day(sym)
        previous = prev_close(conn, sym, day)
        bars = db.load_bars(conn, sym, "1d")
        if bars.empty or previous is None or previous <= 0:
            return decide_index_filter(None)
        today = bars[[ts.date() == day for ts in bars.index]]
        if today.empty:
            # Weekend bez dzisiejszej świecy jest normalny. W dzień roboczy brak świecy
            # może być świętem albo dziurą w danych — wtedy nie otwieramy nowej pozycji.
            if day.weekday() >= 5:
                return decide_index_filter(None, no_session=True)
            return decide_index_filter(None)
        change = (float(today["close"].iloc[-1]) / previous - 1) * 100
        return decide_index_filter(change)
    except Exception as exc:
        return decide_index_filter(None, error=type(exc).__name__)


# ---------------------------------------------------------------- komendy

def cmd_init(conn, args):
    for market, syms in DEFAULT_WATCHLIST.items():
        conn.executemany(
            "INSERT OR IGNORE INTO watchlist (symbol, market) VALUES (?,?)",
            [(s, market) for s in syms],
        )
    conn.commit()
    print(f"Baza gotowa: {db.DEFAULT_DB}. Lista obserwowanych: {len(watchlist(conn, None))} spółek. Saldo: {db.balance(conn):.2f} zł")


def cmd_watch(conn, args):
    for symbol in args.symbols:
        conn.execute(
            "INSERT OR REPLACE INTO watchlist (symbol, market, note) VALUES (?,?,?)",
            (symbol, market_of(symbol).code, args.note),
        )
    conn.commit()
    print("Dodano:", ", ".join(args.symbols))


def cmd_fetch(conn, args):
    syms = args.symbols or watchlist(conn, args.market)
    refresh(conn, syms, args.interval, args.period)
    print(f"Pobrano {args.interval}/{args.period} dla {len(syms)} symboli")


def cmd_scan(conn, args):
    if args.symbols or args.market:
        syms = args.symbols or watchlist(conn, args.market)
    else:
        syms = [s for m in ACTIVE_MARKETS for s in watchlist(conn, m)]
    refresh(conn, syms, "1d", "1y")
    ts = iso(now_utc())
    rows = []
    for symbol in syms:
        metrics = daily_metrics(db.load_bars(conn, symbol, "1d"))
        if metrics is None:
            continue
        conn.execute(
            "INSERT OR REPLACE INTO scans VALUES (?,?,?,?)",
            (ts, symbol, json.dumps(metrics), metrics["score"]),
        )
        rows.append({"symbol": symbol, **metrics})
    conn.commit()
    if not rows:
        print("Brak danych")
        return
    frame = pd.DataFrame(rows).sort_values("score", ascending=False)
    cols = [
        "symbol", "last", "chg_1d", "chg_5d", "chg_21d", "rsi14", "relvol", "from_52w_high",
        "trend_template", "turnover_m", "score", "setup",
    ]
    print(frame[cols].head(args.top).to_string(index=False))


def cmd_filter(conn, args):
    for market in ACTIVE_MARKETS:
        res = index_filter(conn, market)
        change = "brak danych" if res.change_pct is None else f"{res.change_pct:.2f}%"
        print(f"{market}: {INDEX_FILTER[market]} {change} → {res.message}")


def _or_volume_history(conn, symbol: str, day, or_minutes: int) -> list[float]:
    """Wolumen zakresu otwarcia z poprzednich sesji (do filtra wolumenu względnego)."""
    market = market_of(symbol)
    refresh(conn, [symbol], "5m", "1mo")
    frame = db.load_bars(conn, symbol, "5m")
    if frame.empty:
        return []
    zone = ZoneInfo(market.tz)
    out = []
    for d in sorted({ts.tz_convert(zone).date() for ts in frame.index}):
        if d >= day:
            continue
        st, _ = market.session_bounds(d)
        st = pd.Timestamp(st)
        win = frame[(frame.index >= st) & (frame.index < st + pd.Timedelta(minutes=or_minutes))]
        if not win.empty:
            out.append(float(win["volume"].sum()))
    return out


def signal_filter(conn, symbol: str, cfg, day, start) -> tuple[bool, list[str]]:
    """Te same filtry co w backteście, liczone na oknie zakresu otwarcia."""
    if not (cfg.regime or cfg.rs_min is not None or cfg.relvol_min is not None):
        return True, []
    market = market_of(symbol)
    st = pd.Timestamp(start)
    or_end = st + pd.Timedelta(minutes=cfg.or_minutes)
    stock = db.load_bars(conn, symbol, "5m", start=iso(st), end=iso(or_end))
    idx_sym = INDEX_FILTER[market.code]
    try:
        refresh(conn, [idx_sym], "5m", "1d")
        idx = db.load_bars(conn, idx_sym, "5m", start=iso(st), end=iso(or_end))
        idx_prev = prev_close(conn, idx_sym, day)
    except Exception:
        idx, idx_prev = None, None
    history = _or_volume_history(conn, symbol, day, cfg.or_minutes) if cfg.relvol_min is not None else []
    return filters.check(
        cfg, stock_bars=stock, stock_prev=prev_close(conn, symbol, day),
        index_bars=idx, index_prev=idx_prev, or_volume_history=history,
    )


def make_plan(conn, symbol: str, or_minutes: int, risk_pln: float, ignore_earnings: bool = False,
              cfg=None):
    market = market_of(symbol)
    day = session_day(symbol)
    start, _end = market.session_bounds(day)
    if cfg is not None:
        or_minutes = cfg.or_minutes
    refresh(conn, [symbol], "5m", "1d")
    bars = db.load_bars(conn, symbol, "5m", start=iso(start))
    fx = entry_fx(symbol)
    plan = orb_plan(
        symbol, bars, market, pd.Timestamp(start), prev_close(conn, symbol, day),
        or_minutes, risk_pln, db.balance(conn), fx or FX_FALLBACK,
    )
    from .datastore import ERROR, check_intraday

    for issue in check_intraday(bars, symbol):
        if issue.severity == ERROR:
            plan.ok = False
            plan.reasons.append(f"błąd danych: {issue.message} — brak handlu")
    if fx is None or fx <= 0:
        plan.ok = False
        plan.reasons.append("błąd danych: brak kursu walutowego — brak handlu")
    if not ignore_earnings:
        blocked, message = earnings.decision(day, earnings.fetch_earnings_dates(symbol))
        if blocked:
            plan.ok = False
            plan.reasons.append(message)
    if cfg is not None:
        passed, why = signal_filter(conn, symbol, cfg, day, start)
        plan.reasons += why
        if not passed:
            plan.ok = False
            plan.reasons.append(f"filtry wariantu „{cfg.name}” niespełnione")
    db.add_signal(conn, iso(now_utc()), symbol, f"orb{or_minutes}", plan.ok, plan.to_dict())
    return plan, fx


def cmd_plan(conn, args):
    if args.bez_wynikow:
        print("Filtr wyników wyłączony (--bez-wynikow). Plan nie sprawdza daty wyników.")
    plans = []
    for symbol in args.symbols:
        plan, _fx = make_plan(conn, symbol, args.or_minutes, args.risk, ignore_earnings=args.bez_wynikow,
                              cfg=_cfg(args, conn))
        plans.append(plan)
    for plan in sorted(plans, key=lambda item: (item.ok, item.strength), reverse=True):
        flag = "✅" if plan.ok else "❌"
        print(f"{flag} {plan.symbol}: kurs {plan.last} VWAP {plan.vwap} zakres {plan.or_low}–{plan.or_high} siła {plan.strength}%")
        print(f"   wejście {plan.trigger} stop {plan.stop} cele {plan.target1}/{plan.target2} akcje {plan.qty} ryzyko {plan.risk_pln} zł")
        print("   " + "; ".join(plan.reasons))


def trades_today(conn) -> int:
    day = now_utc().strftime("%Y-%m-%d")
    return conn.execute(
        "SELECT COUNT(*) FROM orders WHERE created LIKE ? AND status!='cancelled' AND parent_id IS NULL",
        (day + "%",),
    ).fetchone()[0]


def loss_today(conn) -> float:
    day = now_utc().strftime("%Y-%m-%d")
    value = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM ledger WHERE order_id IS NOT NULL AND ts LIKE ?",
        (day + "%",),
    ).fetchone()[0]
    return -min(0.0, float(value))


def insert_order(
    conn, symbol, qty, stop, t1, t2, trigger=None, entry=None, expires=None, close_at=None,
    fx=1.0, risk_pln=None, parent_id=None, note=None, created=None, partial=True, variant=None,
    already_filled=False, volume_share=None, spread=0.0, delay_bars=0,
) -> int:
    filled = int(bool(already_filled))
    broker.fill_mode({"entry": entry, "trigger": trigger, "already_filled": filled})   # odrzuca błędne pola
    market = market_of(symbol)
    if (not math.isfinite(spread) or spread < 0 or delay_bars < 0
            or (volume_share is not None and not 0 < volume_share <= 1)
            or (filled and (delay_bars or volume_share is not None))):
        raise ValueError("sprawdź spread, opóźnienie i udział w wolumenie dla nowego zlecenia")
    price = entry if entry is not None else trigger
    if qty <= 0 or not all(math.isfinite(x) and x > 0 for x in (price, stop, t1, t2, fx)):
        raise ValueError("liczba akcji, ceny i kurs muszą być dodatnie i skończone")
    if not stop < price < t1 <= t2:
        raise ValueError("wymagane stop < wejście < pierwszy cel ≤ drugi cel")
    if parent_id is not None:
        if filled or not conn.execute("SELECT 1 FROM orders WHERE id=?", (parent_id,)).fetchone():
            raise ValueError("zlecenie warunkowe wymaga istniejącego rodzica i nie może być już kupione")
    created_ts = broker.utc(created if created is not None else now_utc())
    if pd.isna(created_ts):
        raise ValueError("nieprawidłowa data utworzenia")
    day = created_ts.tz_convert(market.tz).date()
    start, end = market.session_bounds(day)
    close_ts = broker.utc(close_at or end - timedelta(minutes=CLOSE_BEFORE_MIN[market.code]))
    expiry_ts = broker.utc(expires or start + timedelta(minutes=ORDER_TTL_MIN[market.code]))
    if pd.isna(close_ts) or pd.isna(expiry_ts):
        raise ValueError("nieprawidłowy termin zlecenia")
    created, expires, close_at = iso(created_ts), iso(expiry_ts), iso(close_ts)
    cur = conn.execute(
        "INSERT INTO orders (created, symbol, qty, trigger, entry, stop, target1, target2, expires, close_at,"
        " fx, risk_pln, parent_id, note, partial, variant, already_filled, volume_share, spread, delay_bars)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            created, symbol, qty, trigger, entry, stop, t1, t2,
            expires, close_at, fx, risk_pln, parent_id, note, int(bool(partial)), variant, filled, volume_share, spread, delay_bars,
        ),
    )
    conn.commit()
    return cur.lastrowid


def active_orb_variant(conn) -> str:
    return db.get_setting(conn, "orb_variant", ACTIVE_VARIANT)


def _cfg(args, conn=None):
    name = getattr(args, "wariant", None) or (active_orb_variant(conn) if conn is not None else ACTIVE_VARIANT)
    if name == "brak":
        return None
    return filters.variant(name)


def gate_allows(conn, strategy: str, market: str) -> bool:
    """Zasada nadrzędna: zlecenia tylko dla strategii dopuszczonych przez bramkę badania."""
    from . import research

    return research.is_approved(conn, strategy, market)


def cmd_place(conn, args):
    blocked = sorted({market_of(s).code for s in args.symbols if not gate_allows(conn, "orb", market_of(s).code)})
    if blocked:
        print(f"ORB nie jest dopuszczona przez bramkę badania na rynkach: {', '.join(blocked)} — brak zleceń "
              f"(raport: paper-trading/badanie-strategii.md).")
        args.symbols = [s for s in args.symbols if market_of(s).code not in blocked]
        if not args.symbols:
            return
    if db.get_setting(conn, "orb_enabled", "1") != "1":
        print("Gra jednodniowa wstrzymana przez uczenie: na ostatnich ~59 dniach żaden wariant nie miał dodatniej "
              "oczekiwanej wartości. Wznowi się sama, gdy wynik się poprawi (learn, w piątki).")
        return
    ks = killswitch.state(conn)
    if ks.halted:
        print(ks.message)
        return
    if trades_today(conn) >= MAX_TRADES_PER_DAY:
        print("Limit transakcji na dziś wykorzystany.")
        return
    if loss_today(conn) >= DAILY_LOSS_LIMIT:
        print("Dzienny limit straty osiągnięty.")
        return
    if args.bez_wynikow:
        print("Filtr wyników wyłączony (--bez-wynikow). Nowe pozycje nie są sprawdzane pod datę wyników.")
    allowed = []
    seen: dict[str, FilterResult] = {}
    for symbol in args.symbols:
        code = market_of(symbol).code
        if code not in ACTIVE_MARKETS:
            print(f"{symbol}: rynek {code} wyłączony (aktywne: {', '.join(ACTIVE_MARKETS)}).")
            continue
        if code not in seen:
            seen[code] = index_filter(conn, code)
        res = seen[code]
        if not res.ok:
            print(f"{symbol}: filtr indeksu — {res.message}")
            continue
        allowed.append(symbol)
    if not allowed:
        return
    cfg = _cfg(args, conn)
    if cfg is not None:
        print(f"Wariant sygnału: {cfg.name} (ORB {cfg.or_minutes} min).")
    if args.risk == RISK_PLN:
        mult = float(db.get_setting(conn, "orb_risk_mult", "1.0"))
        if mult != 1.0:
            args.risk = RISK_PLN * mult
            print(f"Ryzyko na transakcję: {args.risk:.0f} zł (mnożnik {mult:.2f} z uczenia na wynikach do przodu).")
    plans = [
        make_plan(conn, symbol, args.or_minutes, args.risk, ignore_earnings=args.bez_wynikow, cfg=cfg)
        for symbol in allowed
    ]
    good = sorted([item for item in plans if item[0].ok], key=lambda item: item[0].strength, reverse=True)
    if not good:
        print("Żaden kandydat nie spełnia warunków:")
        for plan, _fx in plans:
            print(f"  {plan.symbol}: " + "; ".join(plan.reasons))
        return
    plan, fx = good[0]
    immediate = plan.last is not None and plan.trigger is not None and plan.trigger <= plan.last
    oid = insert_order(
        conn, plan.symbol, plan.qty, plan.stop, plan.target1, plan.target2,
        trigger=None if immediate else plan.trigger,
        entry=plan.trigger if immediate else None,
        fx=fx,
        risk_pln=plan.risk_pln,
        note=args.note or f"ORB{cfg.or_minutes if cfg else args.or_minutes} siła {plan.strength}%",
        partial=True if cfg is None else cfg.partial,
        variant=None if cfg is None else cfg.name,
    )
    print(
        f"Zlecenie #{oid}: {plan.symbol} {plan.qty} akcji, "
        f"{'wejście po' if immediate else 'kupno stop'} {plan.trigger}, "
        f"stop {plan.stop}, cele {plan.target1}/{plan.target2}, ryzyko {plan.risk_pln} zł"
    )


def cmd_order(conn, args):
    fx = args.fx if args.fx is not None else entry_fx(args.symbol)
    if fx is None:
        print("Zlecenie odrzucone: brak kursu USD/PLN (podaj --fx ręcznie albo spróbuj później).")
        return 2
    raw = args.entry if args.entry is not None else args.trigger
    market = market_of(args.symbol)
    risk = None
    if getattr(args, "wypelnione", False) and args.entry is not None:
        fee = commission(market, args.entry * args.qty)
        risk = round(costs.initial_risk_pln(market, args.entry, fee, args.stop, args.qty, fx), 2)
    elif raw is not None:
        risk = round(costs.loss_at_stop_pln(market, raw, args.stop, args.qty, fx), 2)
    try:
        oid = insert_order(
            conn, args.symbol, args.qty, args.stop, args.t1, args.t2, trigger=args.trigger,
            entry=args.entry, expires=args.expires, close_at=args.close_at, fx=fx, risk_pln=risk,
            parent_id=args.parent, note=args.note, created=args.created,
            already_filled=getattr(args, "wypelnione", False),
            spread=getattr(args, "spread", 0.0), delay_bars=getattr(args, "delay_bars", 0),
            volume_share=getattr(args, "volume_share", None),
        )
    except ValueError as e:
        print(f"Zlecenie odrzucone: {e}.")
        return 2
    mode = ("już kupione po " + str(args.entry)) if getattr(args, "wypelnione", False) else (
        "po rynku na następnej świecy" if args.entry is not None else f"kupno stop {args.trigger}")
    print(f"Zlecenie #{oid} zapisane ({mode})")


def evaluate(conn, order, final_only: bool = False):
    row = dict(order)
    market = market_of(row["symbol"])
    active_from = None
    if row["parent_id"] is not None:
        parent = conn.execute("SELECT * FROM orders WHERE id=?", (row["parent_id"],)).fetchone()
        if parent is None or parent["id"] >= row["id"] or parent["status"] in ("expired", "cancelled", "rejected"):
            return broker.Result(status="cancelled")
        parent_result = evaluate(conn, parent, False)
        if parent_result is None or parent_result.stopped_at is None:
            if parent_result is not None and parent_result.status in ("closed", "expired", "cancelled", "rejected"):
                return broker.Result(status="cancelled")
            return broker.Result(status="pending")
        if row["expires"] and parent_result.stopped_at >= broker.utc(row["expires"]):
            return broker.Result(status="cancelled")
        active_from = parent_result.stopped_at + pd.Timedelta(minutes=5)
    bars = db.load_bars(conn, row["symbol"], "5m", start=row["created"][:10])
    return broker.simulate(row, bars, market, active_from=active_from)


def open_orders(conn):
    return conn.execute("SELECT * FROM orders WHERE status IN ('open') ORDER BY id").fetchall()


def cmd_status(conn, args):
    print(killswitch.state(conn).message)
    rows = open_orders(conn)
    if not rows:
        print("Brak otwartych zleceń.")
    refresh(conn, sorted({row["symbol"] for row in rows}) or ["QQQ"], "5m", "1d")
    for row in rows:
        res = evaluate(conn, row, False)
        fx_used = mark_fx(row["symbol"], row["fx"])
        pnl = res.unrealized_ccy() * fx_used
        fills = ", ".join(f"{fill.reason} {fill.qty}@{fill.price:.2f}" for fill in res.fills) or "—"
        extra = f", kurs {fx_used:.4f}" if market_of(row["symbol"]).currency == "USD" else ""
        print(f"#{row['id']} {row['symbol']}: {res.status}; kurs {res.last_price}; transakcje: {fills}; wynik {pnl:+.2f} zł{extra}")
    print(f"Saldo zrealizowane: {db.balance(conn):.2f} zł")


def cmd_settle(conn, args):
    rows = open_orders(conn)
    refresh(conn, sorted({row["symbol"] for row in rows}) or ["QQQ"], "5m", "5d")
    now = pd.Timestamp(now_utc())
    for row in rows:
        res = evaluate(conn, row, True)
        done = res.status in ("closed", "expired", "cancelled", "rejected") or (
            res.status == "pending" and now >= broker.utc(row["close_at"])
        )
        if not done:
            continue
        status = "expired" if res.status == "pending" else res.status
        # Tylko jeden proces może zaksięgować to zlecenie.
        if not conn.execute("UPDATE orders SET status=? WHERE id=? AND status='open'",
                            (status, row["id"])).rowcount:
            conn.rollback()
            continue
        for fill in res.fills:
            conn.execute(
                "INSERT INTO fills (order_id, ts, side, qty, price, reason, fee) VALUES (?,?,?,?,?,?,?)",
                (row["id"], iso(fill.ts), fill.side, fill.qty, fill.price, fill.reason, fill.fee),
            )
        pnl = 0.0
        exit_fx = None
        risk = row["risk_pln"]
        r_multiple = None
        if res.fills:
            exit_fx = exit_fx_for(row["symbol"], row["fx"], res.fills[-1].ts)
            pnl = round(res.pnl_ccy() * exit_fx, 2)
            if risk is None or row["volume_share"] is not None or row["spread"]:
                buy = next((fill for fill in res.fills if fill.side == "buy"), None)
                if buy is not None:
                    computed = costs.initial_risk_pln(
                        market_of(row["symbol"]), buy.price, buy.fee, row["stop"] - row["spread"]/2, buy.qty, row["fx"],
                    )
                    risk = round(computed, 2) if computed > 0 else None
            if risk:
                r_multiple = round(pnl / risk, 4)
            conn.execute(
                "INSERT INTO ledger (ts, order_id, amount, note) VALUES (?,?,?,?)",
                (iso(res.fills[-1].ts), row["id"], pnl, f"{row['symbol']} {status}"),
            )
            conn.execute(
                "UPDATE orders SET status=?, exit_fx=?, risk_pln=?, r_multiple=? WHERE id=?",
                (status, exit_fx, risk, r_multiple, row["id"]),
            )
        else:
            conn.execute("UPDATE orders SET status=? WHERE id=?", (status, row["id"]))
        conn.commit()
        print(f"#{row['id']} {row['symbol']} → {status}, wynik netto {pnl:+.2f} zł")
    print(f"Saldo: {db.balance(conn):.2f} zł")


def cmd_report(conn, args):
    print(f"Saldo: {db.balance(conn):.2f} zł")
    frame = pd.read_sql_query(
        """
        SELECT o.id, o.created, o.symbol, o.qty, o.status,
               l.amount AS pnl_pln, o.r_multiple,
               CASE j.rules_followed WHEN 1 THEN 'tak' WHEN 0 THEN 'nie' ELSE '' END AS zasady
        FROM orders o
        LEFT JOIN ledger l ON l.order_id = o.id
        LEFT JOIN journal j ON j.order_id = o.id
        ORDER BY o.id
        """,
        conn,
    )
    print(frame.to_string(index=False) if not frame.empty else "Brak zleceń")


def cmd_stats(conn, args):
    trades = series.trades_from_conn(conn)
    print(f"Saldo: {db.balance(conn):.2f} zł")
    print(format_report(trades, db.START_CAPITAL))


def _journal_fields(args) -> dict:
    fields = {}
    if getattr(args, "rules", None) is not None:
        fields["rules_followed"] = 1 if args.rules == "tak" else 0
    if getattr(args, "emotion", None) is not None:
        fields["emotion"] = args.emotion
    if getattr(args, "mistake", None) is not None:
        fields["mistake"] = args.mistake
    if getattr(args, "note", None) is not None:
        fields["note"] = args.note
    return fields


def _print_journal_row(row) -> None:
    rules = {1: "tak", 0: "nie"}.get(row["rules_followed"], "—")
    print(
        f"#{row['order_id']} {row['symbol']}: zasady {rules}; "
        f"emocja {row['emotion'] or '—'}; błąd {row['mistake'] or '—'}; notatka {row['note'] or '—'}"
    )


def cmd_journal(conn, args):
    export = getattr(args, "export", None)
    if export:
        text = render_journal_section(series.trades_from_conn(conn))
        path = Path(export)
        upsert_marked_section(path, text)
        print(f"Dopisano dziennik do {path}")
        return
    if args.list or args.order_id is None:
        rows = conn.execute(
            """
            SELECT j.order_id, o.symbol, j.rules_followed, j.emotion, j.mistake, j.note
            FROM journal j JOIN orders o ON o.id = j.order_id
            ORDER BY j.order_id
            """
        ).fetchall()
        if not rows:
            print("Brak wpisów w dzienniku.")
            return
        for row in rows:
            _print_journal_row(row)
        return
    order = conn.execute("SELECT id, symbol FROM orders WHERE id=?", (args.order_id,)).fetchone()
    if order is None:
        print(f"Brak zlecenia #{args.order_id}.")
        return
    fields = _journal_fields(args)
    if not fields:
        row = conn.execute(
            """
            SELECT j.order_id, o.symbol, j.rules_followed, j.emotion, j.mistake, j.note
            FROM journal j JOIN orders o ON o.id = j.order_id
            WHERE j.order_id=?
            """,
            (args.order_id,),
        ).fetchone()
        if row is None:
            print(f"#{args.order_id} {order['symbol']}: brak oceny.")
        else:
            _print_journal_row(row)
        return
    db.upsert_journal(conn, args.order_id, **fields)
    print(f"Zapisano ocenę zlecenia #{args.order_id} {order['symbol']}.")


def cmd_backtest(conn, args):
    days, note = clamp_intraday_days(args.days)
    if note:
        print(note)
    if args.bez_wynikow:
        print("Filtr wyników wyłączony (--bez-wynikow).")
    symbols = list(dict.fromkeys(args.symbols))
    markets = sorted({market_of(symbol).code for symbol in symbols})
    index_symbols = [INDEX_FILTER[code] for code in markets]
    start, end = window_for_days(days)
    refresh(conn, symbols + index_symbols, "5m", start=start.isoformat(), end=end.isoformat())
    frames = {symbol: db.load_bars(conn, symbol, "5m") for symbol in symbols}
    index_frames = {code: db.load_bars(conn, INDEX_FILTER[code], "5m") for code in markets}
    earned = {}
    if not args.bez_wynikow:
        for symbol in symbols:
            earned[symbol] = earnings.fetch_earnings_dates(symbol)
    result = run_backtest(
        symbols,
        frames,
        index_frames,
        fx_by_day=data.fx_series(days + 5),
        earnings=earned,
        or_minutes=args.or_minutes,
        risk_pln=args.risk,
        capital_pln=db.START_CAPITAL,
        ignore_earnings=args.bez_wynikow,
    )
    print(
        f"Backtest ORB {args.or_minutes} min, spółki: {', '.join(symbols)}. "
        f"Kapitał startowy {db.START_CAPITAL:.0f} zł. Zlecenia nie są zapisywane."
    )
    for message in result.messages:
        print(message)
    print(format_report(result.trades, db.START_CAPITAL))
    if not result.trades:
        print("Brak zamkniętych transakcji.")
        return
    print("Transakcje:")
    for trade in result.trades:
        r_text = "—" if trade.r_multiple is None else f"{trade.r_multiple:.2f} R"
        print(f"  {trade.closed_at} {trade.symbol} {trade.pnl_pln:+.2f} zł {r_text} {trade.exit_reason or ''}")


def _load_backtest_inputs(conn, symbols: list[str], days: int, ignore_earnings: bool):
    markets = sorted({market_of(symbol).code for symbol in symbols})
    index_symbols = [INDEX_FILTER[code] for code in markets]
    start, end = window_for_days(days)
    refresh(conn, symbols + index_symbols, "5m", start=start.isoformat(), end=end.isoformat())
    frames = {symbol: db.load_bars(conn, symbol, "5m") for symbol in symbols}
    index_frames = {code: db.load_bars(conn, INDEX_FILTER[code], "5m") for code in markets}
    earned = {} if ignore_earnings else {s: earnings.fetch_earnings_dates(s) for s in symbols}
    return frames, index_frames, earned


def _session_days(frames: dict) -> list:
    days = set()
    for symbol, frame in frames.items():
        if frame is None or frame.empty:
            continue
        zone = ZoneInfo(market_of(symbol).tz)
        days.update(ts.tz_convert(zone).date() for ts in frame.index)
    return sorted(d for d in days if d.weekday() < 5)


def compare_variants(conn, symbols, days, risk, bez_wynikow):
    """Warianty filtrów ORB na próbie (pierwsza połowa sesji) i sprawdzianie (druga). None, gdy za mało sesji."""
    from .filters import VARIANTS
    from .stats import series_stats

    frames, index_frames, earned = _load_backtest_inputs(conn, symbols, days, bez_wynikow)
    sessions = _session_days(frames)
    if len(sessions) < 10:
        return None
    mid = sessions[len(sessions) // 2 - 1]
    fx = data.fx_series(days + 5)

    def run(cfg, start_day, end_day):
        res = run_backtest(symbols, frames, index_frames, fx_by_day=fx, earnings=earned,
                           risk_pln=risk, capital_pln=db.START_CAPITAL,
                           ignore_earnings=bez_wynikow, config=cfg,
                           start_day=start_day, end_day=end_day)
        return res.trades

    rows = []
    for cfg in VARIANTS:
        ins_tr = run(cfg, None, mid)
        oos_tr = run(cfg, mid + timedelta(days=1), None)
        rows.append({
            "cfg": cfg,
            "ins": series_stats(ins_tr, db.START_CAPITAL), "ins_tr": ins_tr,
            "oos": series_stats(oos_tr, db.START_CAPITAL), "oos_tr": oos_tr,
            "all": series_stats(ins_tr + oos_tr, db.START_CAPITAL),
        })
    return {"sessions": sessions, "mid": mid, "rows": rows}


def cmd_compare(conn, args):
    """Porównanie wariantów filtrów: wybór na pierwszej połowie dni, sprawdzian na drugiej."""
    days, note = clamp_intraday_days(args.days)
    if note:
        print(note)
    symbols = list(dict.fromkeys(args.symbols))
    out = compare_variants(conn, symbols, days, args.risk, args.bez_wynikow)
    if out is None:
        print("Za mało sesji do podziału na próbę i sprawdzian.")
        return
    sessions, mid = out["sessions"], out["mid"]
    print(f"Spółek: {len(symbols)}. Sesji: {len(sessions)}. "
          f"Próba (wybór): {sessions[0]} – {mid}. Sprawdzian: po {mid} – {sessions[-1]}.")

    def cell(st, trades):
        if st.n == 0:
            return "   0      —       —      —        0"
        pf = "∞" if st.profit_factor is None or st.profit_factor == float("inf") else f"{st.profit_factor:.2f}"
        total = sum(t.pnl_pln for t in trades)
        return f"{st.n:4d} {st.win_rate * 100:5.0f}% {st.expectancy_r:+6.2f}R {pf:>5} {total:+8.0f}"

    header = " n  traf.   EV/R    PF    wynik zł"
    print(f"{'wariant':32s} | PRÓBA {header} | SPRAWDZIAN {header}")
    for r in out["rows"]:
        print(f"{r['cfg'].name:32s} | {cell(r['ins'], r['ins_tr'])} | {cell(r['oos'], r['oos_tr'])}")
    eligible = [r for r in out["rows"] if r["ins"].n >= 8 and r["ins"].expectancy_r is not None]
    if eligible:
        best = max(eligible, key=lambda r: r["ins"].expectancy_r)
        ins, oos = best["ins"], best["oos"]
        print(f"\nNajlepszy na próbie (min. 8 transakcji): {best['cfg'].name}. "
              f"Próba EV {ins.expectancy_r:+.2f}R, sprawdzian EV "
              f"{'—' if oos.expectancy_r is None else f'{oos.expectancy_r:+.2f}R'} ({oos.n} transakcji).")
        if oos.n < 15:
            print("Uwaga: sprawdzian ma mniej niż 15 transakcji — wynik ma dużą niepewność.")

def cmd_swing_backtest(conn, args):
    """Strategia swing na świecach dziennych: lata historii, próba do daty podziału, sprawdzian po niej."""
    from datetime import date as _date

    from . import swing
    from .scanner import DEFAULT_WATCHLIST

    if args.symbols:
        symbols = list(dict.fromkeys(args.symbols))
    else:
        markets = [args.market] if args.market else ["GPW", "US"]
        symbols = [s for m in markets for s in DEFAULT_WATCHLIST[m]]
    bench_syms = ["SPY", "ETFBW20TR.WA"]
    daily = swing.load_daily(list(dict.fromkeys(symbols + bench_syms + ["PLN=X"])), refresh=args.refresh)
    fx = daily.get("PLN=X", pd.DataFrame()).get("close")
    universe = {s: daily[s] for s in symbols if s in daily}
    missing = [s for s in symbols if s not in daily]
    if missing:
        print(f"Brak danych: {', '.join(missing)}")
    start = _date.fromisoformat(args.od)
    split = _date.fromisoformat(args.podzial)
    end = max(df.index[-1] for df in universe.values()).date()
    spy = swing.benchmark_pln(daily["SPY"]["close"], fx) if "SPY" in daily else None
    wig = daily["ETFBW20TR.WA"]["close"] if "ETFBW20TR.WA" in daily else None
    print(f"Spółek: {len(universe)}. Okres: {start} – {end}. Próba do {split}, sprawdzian po {split}.")
    print("Uwaga: lista spółek to dzisiejsza lista obserwowanych, więc wynik historyczny jest zawyżony "
          "(spółki, które wypadły z rynku albo z łask, nie są w teście).\n")

    configs = swing.SWING_VARIANTS if args.wariant in (None, "wszystkie") else [swing.swing_variant(args.wariant)]
    results = []
    ew_cache: dict = {}
    for cfg in configs:
        res = swing.simulate_swing(universe, cfg, fx=fx, start=start, capital=db.START_CAPITAL)
        ins = swing.period_stats(res, start, split, spy)
        oos = swing.period_stats(res, split + timedelta(days=1), end, spy)
        full = swing.period_stats(res, start, end, spy)
        results.append((cfg, res, ins, oos, full))
        print(f"== {cfg.name}  (końcowy kapitał {res.equity.iloc[-1]:,.0f} zł, pominięte sygnały {res.skipped})")
        print(swing.format_period("próba", ins))
        print(swing.format_period("sprawdzian", oos))
        for label, (a, b) in (("próba", (start, split)), ("sprawdzian", (split + timedelta(days=1), end))):
            ew = ew_cache.setdefault(label, swing.equal_weight_pln(universe, fx, a, b))
            if not ew.empty:
                print(f"{'':<11} te same spółki kupione po równo ({label}): CAGR {swing.cagr(ew):+.1f}%, "
                      f"maks. obsunięcie {swing.max_drawdown_pct(ew):.1f}%")
        if wig is not None and any(market_of(s).code == "GPW" for s in universe):
            w = swing.period_stats(res, max(split + timedelta(days=1), wig.index[0].date()), end, wig)
            print(f"{'':<11} WIG20TR (ETF): CAGR {w.bench_cagr_pct:+.1f}%, maks. obsunięcie {w.bench_dd_pct:.1f}% "
                  f"(sprawdzian)")
        print()

    def mar(ps):
        return (ps.cagr_pct or -99) / max(ps.max_dd_pct, 1.0)

    best = max(results, key=lambda r: mar(r[2]))
    cfg, res, ins, oos, full = best
    print(f"Najlepszy na próbie (CAGR / obsunięcie): {cfg.name}. Sprawdzian: CAGR "
          f"{'—' if oos.cagr_pct is None else f'{oos.cagr_pct:+.1f}%'}, obsunięcie {oos.max_dd_pct:.1f}%, "
          f"SPY w PLN {'—' if oos.bench_cagr_pct is None else f'{oos.bench_cagr_pct:+.1f}%'}.")
    if args.zapisz:
        out = Path(args.zapisz)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "generated": iso(now_utc()),
            "start": str(start), "split": str(split), "end": str(end),
            "symbols": list(universe),
            "best": cfg.name,
            "variants": [
                {
                    "config": c.to_dict(),
                    "in_sample": {k: (str(v) if isinstance(v, _date) else v) for k, v in vars(i).items()},
                    "out_of_sample": {k: (str(v) if isinstance(v, _date) else v) for k, v in vars(o).items()},
                    "full": {k: (str(v) if isinstance(v, _date) else v) for k, v in vars(f).items()},
                    "final_equity": round(float(r.equity.iloc[-1]), 2),
                }
                for c, r, i, o, f in results
            ],
            "equity": {d.strftime("%Y-%m-%d"): round(float(v), 2) for d, v in res.equity.resample("W-FRI").last().dropna().items()},
            "benchmark_spy_pln": (
                {d.strftime("%Y-%m-%d"): round(float(v), 2)
                 for d, v in (spy[spy.index >= pd.Timestamp(start)] / float(spy[spy.index >= pd.Timestamp(start)].iloc[0])
                              * db.START_CAPITAL).resample("W-FRI").last().dropna().items()}
                if spy is not None else {}
            ),
            "benchmark_equal_weight_pln": {
                d.strftime("%Y-%m-%d"): round(float(v), 2)
                for d, v in swing.equal_weight_pln(universe, fx, start, end, db.START_CAPITAL)
                .resample("W-FRI").last().dropna().items()
            },
            "trades": [
                {"symbol": t.symbol, "entry_date": str(t.entry_date), "entry": t.entry, "qty": t.qty,
                 "exit_date": str(t.exit_date) if t.exit_date else None, "exit": t.exit, "reason": t.reason,
                 "pnl_pln": t.pnl_pln, "r": None if t.r_multiple is None else round(t.r_multiple, 3)}
                for t in res.trades
            ],
        }
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
        print(f"Zapisano {out}")


def _swing_symbols():
    from .scanner import DEFAULT_WATCHLIST

    return [s for m in ACTIVE_MARKETS for s in DEFAULT_WATCHLIST[m]]


def cmd_swing_run(conn, args):
    """Papierowy handel swing: przetwarza zakończone sesje i zapisuje zlecenia na następne otwarcie."""
    from . import swing_live

    mult = float(db.get_setting(conn, "swing_risk_mult", "1.0"))
    rep = swing_live.run(conn, args.symbols or _swing_symbols(), risk_mult=mult)
    print(f"Swing (papierowo, osobna pula 10 000 zł). Wariant: {rep.variant}. Mnożnik ryzyka: {rep.risk_mult:.2f}.")
    if rep.halted:
        print(swing_live.kill_state(conn).message)
    print(f"Przetworzone sesje: {', '.join(rep.processed_days) or 'brak nowych zakończonych sesji'}.")
    for e in rep.events:
        print(" • " + e)
    print(f"Kapitał {rep.equity:,.2f} zł (gotówka {rep.cash:,.2f} zł). Zamknięte w tym przebiegu: {rep.new_trades}.")
    for sym, p in rep.positions.items():
        flag = " — sprzedaż na następnym otwarciu" if p["exit_next_open"] else ""
        print(f"  {sym}: {p['qty']} szt. od {p['entry_date']} po {p['entry']:.2f}, ostatnio {p['last']}, "
              f"stop {p['stop']:.2f}{flag}")
    if rep.pending:
        print("Zlecenia kupna na następnym otwarciu: " + ", ".join(
            f"{p['symbol']} (sygnał {p['signal_date']})" for p in rep.pending))


def cmd_swing_status(conn, args):
    from . import swing_live
    from .stats import Trade, series_stats

    st = swing_live.status(conn)
    print(f"Swing: kapitał {st['equity']:,.2f} zł (stan na {st['equity_day'] or '—'}), "
          f"gotówka {st['cash']:,.2f} zł, wariant {st['variant']}, mnożnik ryzyka {st['risk_mult']:.2f}.")
    print(st["kill"].message)
    for sym, p in st["positions"].items():
        t = p["trade"]
        print(f"  {sym}: {t['qty']} szt. od {t['entry_date']} po {t['entry']:.2f}, stop {p['stop']:.2f}")
    if st["pending"]:
        print("Czeka na otwarcie: " + ", ".join(p["symbol"] for p in st["pending"]))
    if st["trades"]:
        s = series_stats([Trade(pnl_pln=t["pnl_pln"], r_multiple=t["r_multiple"]) for t in st["trades"]], 10_000.0)
        print(f"Zamknięte: {s.n}, trafność {s.win_rate * 100:.0f}%, EV "
              f"{'—' if s.expectancy_r is None else f'{s.expectancy_r:+.2f} R'}, "
              f"wynik {sum(t['pnl_pln'] for t in st['trades']):+.2f} zł.")


def cmd_learn(conn, args):
    """Cotygodniowe uczenie: wybór wariantów (walk-forward z progiem zmiany) i ryzyko z wyników do przodu."""
    from . import learn, swing, swing_live

    now = now_utc()
    learn.ensure_schema(conn)

    # 1) ryzyko z wyników do przodu
    for strategy, key, rs in (
        ("orb", learn.ORB_RISK_KEY, learn.orb_forward_r(conn)),
        ("swing", learn.SWING_RISK_KEY, [t["r_multiple"] for t in swing_live.closed_trades(conn)]),
    ):
        dec = learn.risk_multiplier(rs)
        old = f"{float(db.get_setting(conn, key, "1.0")):.2f}"
        db.set_setting(conn, key, f"{dec.mult:.2f}")
        learn.log(conn, now, strategy, "risk", old, f"{dec.mult:.2f}", dec.reason,
                  {"n": dec.n, "window_ev_r": dec.window_ev_r})
        print(f"[{strategy}] ryzyko: mnożnik {dec.mult:.2f} — {dec.reason}")

    # 2) swing: wybór wariantu na ostatnich latach (dane skorygowane, jak w backteście)
    if learn.due(conn, "swing", now, args.force):
        syms = _swing_symbols()
        daily = swing.load_daily(syms + ["PLN=X"], refresh=True)
        fx = daily.pop("PLN=X")["close"] if "PLN=X" in daily else None
        end = (now - timedelta(days=1)).date()
        scores = learn.score_swing_variants(daily, fx, end)
        current = db.get_setting(conn, swing_live.VARIANT_KEY, swing_live.DEFAULT_VARIANT)
        new, reason = learn.pick_swing(scores, current)
        db.set_setting(conn, swing_live.VARIANT_KEY, new)
        learn.log(conn, now, "swing", "variant", current, new, reason, {"scores": [vars(x) for x in scores]})
        for x in scores:
            print(f"[swing] {x.name:26s} CAGR {x.cagr_pct if x.cagr_pct is not None else float('nan'):+6.1f}%  "
                  f"obsunięcie {x.max_dd_pct:5.1f}%  CAGR/obs. {x.mar:5.2f}  n {x.trades}")
        print(f"[swing] wariant: {new} — {reason}")
    else:
        print("[swing] wybór wariantu: ostatni był niedawno (raz na tydzień).")

    # 3) prognozy: momentum czy model (walk-forward na ostatnich 3 latach)
    if learn.due(conn, "forecast", now, args.force):
        from . import forecast, predict

        panel = _forecast_panel()
        wf = predict.walk_forward(panel, start=str((now - timedelta(days=3 * 365)).date()))
        ic_m, ic_b = predict.ic_summary(wf.ic), predict.ic_summary(wf.ic_mom)
        current = forecast.active_ranker(conn)
        new, reason = learn.pick_ranker(ic_m, ic_b, current)
        db.set_setting(conn, forecast.RANKER_KEY, new)
        live = forecast.live_scoreboard(conn)
        db.set_setting(conn, "forecast_eval", json.dumps({"ic_model": ic_m, "ic_momentum": ic_b, "reason": reason,
                                                          "live": live}, default=float))
        learn.log(conn, now, "forecast", "variant", current, new, reason,
                  {"ic_model": ic_m, "ic_momentum": ic_b, "live": live})
        print(f"[prognozy] metoda: {new} — {reason}")
    else:
        print("[prognozy] wybór metody: ostatni był niedawno (raz na tydzień).")

    # 4) ORB: wybór wariantu na ostatnich ~59 dniach świec 5-minutowych
    if args.bez_orb:
        return
    if learn.due(conn, "orb", now, args.force):
        days, _ = clamp_intraday_days(59)
        symbols = args.symbols or [r["symbol"] for r in conn.execute("SELECT symbol, market FROM watchlist")
                                   if r["market"] in ACTIVE_MARKETS][:40]
        out = compare_variants(conn, symbols, days, RISK_PLN, True)
        if out is None:
            print("[orb] za mało sesji — bez zmian.")
            return
        scores = [learn.OrbScore(r["cfg"].name, r["all"].n, r["all"].expectancy_r) for r in out["rows"]]
        current = active_orb_variant(conn)
        new, reason = learn.pick_orb(scores, current)
        db.set_setting(conn, learn.ORB_VARIANT_KEY, new)
        learn.log(conn, now, "orb", "variant", current, new, reason, {"scores": [vars(x) for x in scores]})
        for x in scores:
            ev = "—" if x.expectancy_r is None else f"{x.expectancy_r:+.2f} R"
            print(f"[orb] {x.name:32s} n {x.n:3d}  EV {ev}")
        print(f"[orb] wariant: {new} — {reason}")
        was = db.get_setting(conn, learn.ORB_ENABLED_KEY, "1") == "1"
        on, why = learn.orb_enabled_decision(scores, was)
        db.set_setting(conn, learn.ORB_ENABLED_KEY, "1" if on else "0")
        learn.log(conn, now, "orb", "enabled", int(was), int(on), why, {})
        print(f"[orb] {'aktywna' if on else 'WSTRZYMANA'} — {why}")
    else:
        print("[orb] wybór wariantu: ostatni był niedawno (raz na tydzień).")


def _forecast_panel(refresh=True, now=None):
    """Panel cech z danych skorygowanych; tylko świece zakończonych sesji (bez trwającej sesji)."""
    from . import predict, swing, swing_live

    now = now or now_utc()
    syms = _swing_symbols()
    from .datastore import screen

    adj, _issues = screen(swing.load_daily(syms + ["SPY"], refresh=refresh))
    done = {}
    for s, df in adj.items():
        keep = [swing_live.session_complete(s, ts.date(), now) for ts in df.index]
        done[s] = df[keep]
    return predict.build_panel({s: done[s] for s in syms if s in done}, done.get("SPY"))


def cmd_predict(conn, args):
    """Ranking spółek na 20 sesji, zapis prognoz, rozliczenie starszych; opcjonalnie portfel prognoz."""
    from . import forecast, swing, swing_live

    now = now_utc()
    forecast.ensure_schema(conn)
    panel = _forecast_panel(now=now)
    matured = forecast.evaluate_matured(conn, panel, now)
    for m in matured:
        print(f"Rozliczona prognoza z {m['asof']} ({m['ranker']}): IC {m['ic']:+.2f}, "
              f"piątka vs średnia listy {m['top_excess'] * 100:+.1f} pkt proc.")
    active = forecast.active_ranker(conn)
    rankings = {}
    for ranker in ("momentum", "model"):
        try:
            rankings[ranker] = forecast.rank(panel, ranker)
            forecast.record(conn, rankings[ranker], ranker, now)
        except ValueError as exc:
            print(f"{ranker}: {exc}")
    ranked = rankings.get(active)
    if ranked is None:
        print("Brak rankingu aktywnej metody.")
        return
    print(f"Metoda prognozy: {active} (wybiera uczenie). Horyzont: 20 sesji. Prognoza = czy spółka wypadnie "
          f"lepiej niż średnia listy, nie czy rynek wzrośnie.")
    print(f"{'#':>2} {'spółka':10s} {'ocena':>8} {'12-1 mies.':>10} {'1 mies.':>8} {'trend':>5} {'od szczytu':>10}")
    for i, r in enumerate(ranked.head(args.top).itertuples(), start=1):
        print(f"{i:2d} {r.symbol:10s} {r.score:+8.3f} {math.expm1(r.mom_12_1) * 100:+9.1f}% {math.expm1(r.r21) * 100:+7.1f}% "
              f"{int(r.tt):4d}/7 {r.dist_hi52 * 100:+9.1f}%")
    ev = db.get_setting(conn, "forecast_eval")
    if ev:
        e = json.loads(ev)
        print(f"Wiarygodność (walk-forward, ostatnie lata): {e.get('reason', '')}")
    board = forecast.live_scoreboard(conn)
    for ranker, b in board.items():
        print(f"Na żywo {ranker}: {b['n']} rozliczonych prognoz, średni IC {b['ic_mean']:+.3f}, "
              f"piątka vs lista {b['top_excess_mean'] * 100:+.1f} pkt proc.")
    if not board:
        print("Na żywo: jeszcze żadna prognoza nie jest rozliczona (po 20 sesjach).")
    if args.portfel and not gate_allows(conn, "rotacja", "US") and not gate_allows(conn, "rotacja", "GPW"):
        print("Portfel prognoz: metoda nie przeszła bramki badania — ranking zapisany do obserwacji, "
              "bez zleceń kupna/sprzedaży.")
        args.portfel = False
    if args.portfel:
        from . import datastore

        data, issues = datastore.screen(swing.load_daily(_swing_symbols() + ["PLN=X"], refresh=True, adjusted=False))
        for i in issues:
            if i.severity == datastore.ERROR:
                print(f" ! błąd danych {i.symbol}: {i.message} — spółka bez handlu")
        fx = data.pop("PLN=X")["close"] if "PLN=X" in data else None
        events = forecast.run_book(conn, data, fx, ranked, now, swing_live.session_complete,
                                   swing_live.next_session_not_started)
        st = forecast.book_status(conn)
        print(f"Portfel prognoz (osobna pula 10 000 zł): {st['equity']:,.2f} zł, gotówka {st['cash']:,.2f} zł.")
        for e in events:
            print(" • " + e)
        for sym, h in st["holdings"].items():
            print(f"  {sym}: {h['qty']} szt. od {h['entry_date']} po {h['entry']:.2f}")


def cmd_panel(conn, args):
    from . import panel

    out = panel.write(conn, Path(args.output), Path(args.swing))
    print(f"Zapisano {out}")


def cmd_resume(conn, args):
    from . import blokada_live

    print(f"Stan przed wznowieniem: {killswitch.state(conn).message}")
    try:
        killswitch.resume(conn, iso(now_utc()), getattr(args, "straz", None))
    except blokada_live.BlokadaLive as exc:
        print(f"Odmowa wznowienia: {exc}")
        return 2
    print("Wyłącznik zresetowany: liczy się tylko historia od teraz.")


def cmd_weekly(conn, args):
    try:
        start, end, label = parse_week(args.week)
    except ValueError as exc:
        print(str(exc))
        return
    path = Path(args.output) if args.output else Path("paper-trading") / f"raport-{label}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_weekly(conn, start, end, label), encoding="utf-8")
    print(f"Zapisano {path}")


def cmd_ingest(conn, args):
    for path in args.files:
        with open(path) as fh:
            n = db.upsert_bars(conn, data.parse_chart_json(fh.read()))
        print(f"{path}: {n} świec")


REFERENCE_SYMBOLS = ["SPY", "QQQ", "ETFBW20TR.WA", "PLN=X"]


def cmd_data(conn, args):
    """Pobranie/aktualizacja pamięci danych (dzienne + intraday) i raport jakości."""
    from . import datastore

    syms = list(dict.fromkeys((args.symbols or _swing_symbols()) + REFERENCE_SYMBOLS))
    with datastore.connect() as cache:
        rep = datastore.update_daily(cache, syms)
        print(f"Dzienne: zaktualizowane {len(rep.updated)}, od nowa {len(rep.full)}, ze Stooq {len(rep.fallback)}, "
              f"nieudane {len(rep.failed)}.")
        for sym, why in rep.failed.items():
            print(f" ! {sym}: {why} — brak handlu tą spółką")
        if not args.bez_intraday:
            for interval in ("60m", "5m"):
                got = datastore.update_intraday(cache, syms, interval)
                print(f"Intraday {interval}: {len(got)} spółek, {sum(got.values())} świec dopisanych/odświeżonych.")
        data = datastore.load(cache, syms, adjusted=False)
        ok, issues = datastore.screen(data, cache)
        errs = [i for i in issues if i.severity == datastore.ERROR]
        print(f"Kontrola jakości: {len(ok)}/{len(syms)} do handlu, błędów {len(errs)}, "
              f"ostrzeżeń {len(issues) - len(errs)}.")
        for i in errs:
            print(f" ! {i.symbol} [{i.kind}] {i.day or ''} {i.message}")
        if args.sp500:
            from . import research, universe

            members = research.ensure_sp500(cache)
            cov = universe.coverage(members, {c["symbol"] for c in datastore.coverage(cache)},
                                    research.config.RESEARCH_START)
            print(f"S&P 500 od {research.config.RESEARCH_START}: notowania {cov['have']}/{cov['wanted']} spółek "
                  f"({cov['pct']:.0f}%); brakujące to głównie spółki przejęte lub wycofane z obrotu.")
        if args.pokrycie:
            for c in datastore.coverage(cache):
                print(f"  {c['symbol']:14s} {c['first']} → {c['last']}  {c['n']:5d} sesji  ({c['source']})")


def cmd_research_controls(conn, args):
    """Kontrola obsunięcia trendu USA i siatka prowizji GPW. Nie zmienia bramki i nie włącza handlu."""
    from . import research

    us, gpw = research.run_controls()
    text = research.controls_markdown(us, gpw)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    for row in us:
        row.market = "US-kontrola"
    for row in gpw:
        row.market = "GPW-koszty"
    research.save(conn, us + gpw)
    print(f"Raport: {path}")
    passed = [r for r in us if r.status == "dopuszczona"]
    if passed:
        print("Liczbowo bramkę spełnia: " + ", ".join(r.label for r in passed)
              + ". Handel zostaje wyłączony — wariant nie był jedyną regułą zapisaną z góry.")
    else:
        print("Żaden wariant USA nie przeszedł bramki — handel zostaje wyłączony.")
    gpw_hits = [r for r in gpw if r.metrics.get("trades", 0) > 0]
    print(f"GPW: {len(gpw_hits)}/{len(gpw)} komórek z transakcjami (wrażliwość; nie włącza handlu).")


def cmd_research_new_strategies(conn, args):
    """Tarcza DD na trendzie + alternatywne strategie ETF. Nie luzuje bramki, nie włącza handlu."""
    from . import research

    rows = research.run_new_strategies()
    text = research.new_strategies_markdown(rows)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    for row in rows:
        row.market = f"{row.market}-nowe"
    research.save(conn, rows)
    print(f"Raport: {path}")
    passed = [r for r in rows if r.status == "dopuszczona"]
    if passed:
        print("Liczbowo bramkę spełnia: " + ", ".join(r.label for r in passed)
              + ". Handel zostaje wyłączony.")
    else:
        print("Żaden wariant nie przeszedł bramki — handel zostaje wyłączony.")


def _usd_note(r) -> str:
    """Wynik w USD obok SPY w USD (inwestor w USA) — z `run.usd` (hipotezy 7 i 11)."""
    from . import momentum
    u = getattr(r, "usd", None) or {}
    return (f"W USD — {r.label}: CAGR {momentum._f(u.get('cagr_pct'), '+.1f')}% (SPY {momentum._f(u.get('spy_cagr_pct'), '+.1f')}%), "
            f"maks. obsunięcie {momentum._f(u.get('max_dd_pct'), '.1f')}% (SPY {momentum._f(u.get('spy_dd_pct'), '.1f')}%), "
            f"Sharpe {momentum._f(u.get('sharpe'), '.2f')} (SPY {momentum._f(u.get('spy_sharpe'), '.2f')}), "
            f"Deflated Sharpe {momentum._f(u.get('dsr'), '.2f')}.")


def _usd_from_pln(main, extra: dict | None = None) -> str:
    """CAGR w USD przeliczony z PLN kursem z okresu badania (strategia, SPY i porównania informacyjne)."""
    from . import datastore, waluta
    m0 = main.metrics
    try:
        with datastore.connect() as c0:
            fxs = datastore.load(c0, ["PLN=X"], adjusted=True)["PLN=X"]["close"]
        fxc = waluta.fx_cagr(fxs, m0["start"], m0["end"])
        parts = [f"strategia {waluta.pln_to_usd_cagr(m0['cagr_pct'], fxc):+.1f}% rocznie",
                 f"SPY {waluta.pln_to_usd_cagr(main.spy_cagr, fxc):+.1f}% rocznie"]
        parts += [f"{k} {waluta.pln_to_usd_cagr(v, fxc):+.1f}% rocznie" for k, v in (extra or {}).items() if v is not None]
        return f"W USD (inwestor w USA): {', '.join(parts)} (kurs USD/PLN {fxc * 100:+.2f}% rocznie)."
    except Exception as e:                                         # opis informacyjny, nie bramka
        return f"Przeliczenie na USD niedostępne ({e})."


def cmd_research_momentum(conn, args):
    """Strategia v2 (momentum, profil agresywny) według specyfikacji zapisanej przed badaniem. Nie włącza handlu."""
    from . import forward, momentum, research

    spec = forward.load_frozen(args.spec)
    cov = None
    if spec.get("strategy_key") == "przelom_miesiaca":
        from . import przelom
        main, rob = przelom.run_study(args.spec)
    elif spec.get("strategy_key") == "pead":
        from . import pead
        main, rob, cov = pead.run_study(args.spec)
    elif spec.get("strategy_key") == "premia_wynikow":
        from . import premia_wynikow
        main, rob, cov = premia_wynikow.run_study(args.spec)
    elif spec.get("strategy_key") == "zwrot_nocny":
        from . import zwrot_nocny
        main, rob, cov = zwrot_nocny.run_study(args.spec)
    elif spec.get("strategy_key") == "cykl_fomc":
        from . import cykl_fomc
        main, rob, cov = cykl_fomc.run_study(args.spec)
    elif spec.get("strategy_key") == "vix_styl":
        from . import vix_styl
        main, rob, cov = vix_styl.run_study(args.spec)
    elif spec.get("strategy_key") == "usuniete_sp500":
        from . import usuniete_sp500
        main, rob, cov = usuniete_sp500.run_study(args.spec)
    elif spec.get("strategy_key") == "fed_sektory":
        from . import fed_sektory
        main, rob, cov = fed_sektory.run_study(args.spec)
    elif spec.get("strategy_key") == "berkshire_13f":
        from . import kopiowanie13f
        main, rob, cov = kopiowanie13f.run_study(args.spec)
    elif spec.get("strategy_key") == "podwyzki":
        from . import podwyzki
        main, rob, cov = podwyzki.run_study(args.spec)
    elif spec.get("strategy_key") == "spy_zmiennosc":
        from . import spy_zmiennosc
        main, rob = spy_zmiennosc.run_study(args.spec)
    elif spec.get("strategy_key") == "przechyl":
        from . import przechyl
        main, rob, cov = przechyl.run_study(args.spec)
    elif spec.get("strategy_key") == "trend_wieloaktywowy":
        from . import trend_wieloaktywowy
        main, rob, cov = trend_wieloaktywowy.run_study(args.spec)
    elif spec.get("strategy_key") == "halloween":
        from . import halloween
        main, rob, cov = halloween.run_study(args.spec)
    else:
        main, rob = momentum.run_study(args.spec)
    if spec.get("strategy_key") == "pead":
        g = getattr(main, "gross", None) or {}
        notes = [f"Raporty kwartalne z Yahoo: {cov['spolki_z_raportami']}/{cov['spolki']} spółek uniwersum, "
                 f"najstarszy raport {cov['pierwszy_raport']}. Tylko spółki wciąż notowane w Yahoo — skrzywienie "
                 "przetrwania działa na korzyść wyniku; dlatego wymóg pobicia równej wagi uniwersum.",
                 f"Przed kosztami i bez limitu pozycji: {g.get('n')} sygnałów, średnio "
                 f"{momentum._f(g.get('mean_pct'), '+.2f')}% na transakcję, trafność {momentum._f(g.get('win_pct'), '.0f')}%.",
                 f"Zaangażowanie: średnio {momentum._f(getattr(main, 'avg_positions', None), '.1f')} otwartych pozycji (limit 10).",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "podwyzki":
        from . import waluta
        g = getattr(main, "gross", None) or {}
        m0 = main.metrics
        usd = ""
        try:
            from . import datastore
            with datastore.connect() as c0:
                fxs = datastore.load(c0, ["PLN=X"], adjusted=True)["PLN=X"]["close"]
            fxc = waluta.fx_cagr(fxs, m0["start"], m0["end"])
            usd = (f"W USD (inwestor w USA): strategia {waluta.pln_to_usd_cagr(m0['cagr_pct'], fxc):+.1f}% rocznie, "
                   f"SPY {waluta.pln_to_usd_cagr(main.spy_cagr, fxc):+.1f}% rocznie (kurs USD/PLN {fxc * 100:+.2f}% rocznie).")
        except Exception as e:                                     # opis informacyjny, nie bramka
            usd = f"Przeliczenie na USD niedostępne ({e})."
        notes = [f"Rekomendacje z Yahoo: {cov['podwyzek']} podwyżek, wpisy {cov['od']} – {cov['do']}. Członków S&P 500 "
                 f"od startu: {cov['czlonkowie']}, z jakimikolwiek danymi rekomendacji: {cov['z_danymi']} — brakujące to "
                 "głównie spółki przejęte lub wycofane (Yahoo ich nie zwraca), więc skrzywienie przetrwania działa na "
                 "korzyść wyniku; dlatego wymóg pobicia równej wagi uniwersum.",
                 f"Przed kosztami i bez limitu pozycji: {g.get('n')} sygnałów, średnio "
                 f"{momentum._f(g.get('mean_pct'), '+.2f')}% na transakcję, trafność {momentum._f(g.get('win_pct'), '.0f')}%.",
                 f"Zaangażowanie: średnio {momentum._f(getattr(main, 'avg_positions', None), '.1f')} otwartych pozycji (limit 10).",
                 usd,
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "berkshire_13f":
        g = getattr(main, "gross", None) or {}
        inf = getattr(main, "info", None) or {}
        pom = ", ".join(f"{k} ({v})" for k, v in sorted(inf.get("pominiete", {}).items(), key=lambda x: -x[1]))
        brak = ", ".join(f"{k} ({v})" for k, v in sorted(inf.get("brak_notowan", {}).items(), key=lambda x: -x[1]))
        notes = [f"Raporty 13F Berkshire: {cov['raporty']} (kwartały {cov['pierwszy']} – {cov['ostatni']}); "
                 "wejście na otwarciu pierwszej sesji po przyjęciu raportu przez EDGAR.",
                 f"Pominięte w top {main.params['top_n']} (brak tickera; miejsce w gotówce): {pom or 'brak'}.",
                 f"Bez notowań w Yahoo w dniu wejścia: {brak or 'brak'}.",
                 f"Przed kosztami: {g.get('n')} pozycji, średnio {momentum._f(g.get('mean_pct'), '+.2f')}% na pozycję, "
                 f"trafność {momentum._f(g.get('win_pct'), '.0f')}%.",
                 f"Porównanie informacyjne (nie bramka): kupno i trzymanie BRK-B w PLN — CAGR "
                 f"{momentum._f(cov.get('brk_cagr'))}%.",
                 _usd_from_pln(main, {"BRK-B": cov.get("brk_cagr")}),
                 "Migawki 13F zawierają 22 największe pozycje (po CUSIP), więc wariant top 20 może mieć w części "
                 "kwartałów mniej niż 20 emitentów (klasy akcji jednego emitenta są łączone).",
                 "Spółka zostająca w top 10 jest sprzedawana i kupowana ponownie przy każdym raporcie — koszty "
                 "liczone podwójnie. Warianty top 5 / top 20 mają ryzyko na pozycję przeskalowane tak, by inwestować "
                 "cały kapitał (ustalone przed wynikiem).",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "spy_zmiennosc":
        inf = getattr(main, "info", None) or {}
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Średni udział SPY {momentum._f((inf.get('sredni_udzial') or 0) * 100, '.0f')}%, najniższy "
                 f"{momentum._f((inf.get('min_udzial') or 0) * 100, '.0f')}%; miesięcy z udziałem < 50%: "
                 f"{inf.get('miesiecy_pod_50')}/{inf.get('miesiecy')}.",
                 "Jeden instrument (SPY), więc bez skrzywienia przetrwania; równa waga uniwersum = SPY.",
                 "Gotówka bez odsetek — wynik zaniżony o oprocentowanie gotówki (bony skarbowe USA). "
                 "„Transakcja” = miesiąc trzymania; R = wartość pozycji × zmienność docelowa / √12.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "przechyl":
        inf = getattr(main, "info", None) or {}
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Sygnały: PEAD {cov.get('pead')} i podwyżki {cov.get('podwyzki')} kandydatów od startu; "
                 f"transakcji satelity {main.metrics['trades']}. Wynik transakcji liczony względem SPY w tym samym "
                 "okresie, po kosztach wszystkich nóg (spółka i SPY).",
                 f"Średni udział satelity {momentum._f((inf.get('sredni_satelita') or 0) * 100, '.1f')}% portfela; "
                 f"błąd odwzorowania {momentum._f(inf.get('te_pct'), '.1f')}% rocznie, information ratio "
                 f"{momentum._f(inf.get('ir'), '.2f')}.",
                 f"Przed kosztami: średnio {momentum._f(inf.get('brutto_wzgl_pct'), '+.2f')}% na transakcję "
                 f"względem SPY; po kosztach {momentum._f(inf.get('netto_wzgl_pct'), '+.2f')}%.",
                 "Tylko spółki wciąż notowane w Yahoo (skrzywienie przetrwania na korzyść wyniku) — dlatego wymóg "
                 "pobicia także równej wagi uniwersum.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "trend_wieloaktywowy":
        inf = main.info
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: ceny skorygowane o dywidendy (Yahoo), wspólna historia od {cov['start_danych']} do "
                 f"{cov['koniec']}; okres bramki od {spec['period']['test_start']}.",
                 f"Średni udział aktywów ryzykownych {momentum._f(inf['sredni_udzial_ryzykowny'] * 100, '.0f')}%, "
                 f"obrót {momentum._f(inf['obrot_roczny'], '.2f')}× kapitału rocznie (suma obu stron).",
                 "Gotówka w wariancie głównym = SHY (obligacje skarbowe USA 1–3 lata, z odsetkami); warianty: bony "
                 "13-tyg. (^IRX) i gotówka bez odsetek.",
                 "„Transakcja” = miesiąc trzymania jednego aktywa z udziałem > 0 (bez SHY); R = wartość części × 15% / √12.",
                 "Stały koszyk ETF — bez skrzywienia przetrwania spółek.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności, porównań i kryzysów są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "przelom_miesiaca":
        notes = ["Jeden instrument (SPY), więc bez skrzywienia przetrwania; równa waga uniwersum = SPY, "
                 "dlatego jedynym punktem odniesienia jest SPY w PLN kupiony i trzymany.",
                 "Poza oknem kapitał leży w gotówce bez odsetek — wynik nie zawiera oprocentowania gotówki.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif (spec.get("universe") or {}).get("symbols") and spec.get("strategy_key") not in ("zwrot_nocny", "cykl_fomc", "vix_styl", "usuniete_sp500", "fed_sektory"):
        notes = ["Uniwersum: stały koszyk ETF — bez skrzywienia przetrwania spółek; ETF z krótszą historią "
                 "(XLC od 2018, XLRE od 2015) wchodzą do rankingu po roku notowań.",
                 "ETF zostający w czołówce jest sprzedawany i kupowany ponownie przy rebalansie — koszty liczone podwójnie.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "niska_zmiennosc":
        notes = [_usd_note(r) for r in [main] + rob] + [
                 "Uniwersum: historyczny skład S&P 500; tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania "
                 "zawyża wynik, dlatego wymóg pobicia równej wagi tego samego uniwersum.",
                 "Ranking: odchylenie standardowe zwrotów dziennych z okna do dnia sygnału włącznie (najniższe = najlepsze).",
                 "Spółka zostająca w koszyku jest sprzedawana i kupowana ponownie przy rebalansie — koszty liczone podwójnie.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu. "
                 "Krzywa w USD = krzywa w PLN przez dzienny kurs (gotówka symulatora w PLN — przy pełnym "
                 "zaangażowaniu różnica mała).",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "odwrocenie_5":
        notes = [_usd_note(r) for r in [main] + rob] + [
                 "Uniwersum: historyczny skład S&P 500; tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania "
                 "zawyża wynik (szczególnie dla kupowania spadających spółek), dlatego wymóg pobicia równej wagi.",
                 "Ranking: minus zwrot z 5 sesji do zamknięcia ostatniej sesji tygodnia; tylko spółki z zamknięciem "
                 "nad własną SMA200 tego dnia; bez filtra reżimu SPY. Wejście na otwarciu następnej sesji, wyjście "
                 "na otwarciu 5 sesji po wejściu albo na stopie 10%.",
                 "Duża rotacja: każda pozycja ma własne koszty wejścia i wyjścia (jak w badaniu głównym).",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "szczyt_52":
        notes = [_usd_note(r) for r in [main] + rob] + [
                 "Uniwersum: historyczny skład S&P 500; tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania "
                 "zawyża wynik, dlatego wymóg pobicia równej wagi tego samego uniwersum.",
                 "Ranking: zamknięcie w dniu sygnału / maksimum zamknięć z okna do dnia sygnału włącznie "
                 "(1 = nowy szczyt); nowe koszyki tylko gdy SPY > SMA200 na zamknięciu dnia sygnału.",
                 "Spółka zostająca w koszyku jest sprzedawana i kupowana ponownie przy rebalansie — koszty liczone podwójnie.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "premia_wynikow":
        g = getattr(main, "gross", None) or {}
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Daty raportów z Yahoo (pamięć z badania PEAD, bez nowych zapytań): {cov['spolki_z_raportami']}/"
                 f"{cov['spolki']} spółek uniwersum, najstarszy raport {cov['pierwszy_raport']}. Tylko spółki wciąż "
                 "notowane w Yahoo — skrzywienie przetrwania działa na korzyść wyniku; dlatego wymóg pobicia równej "
                 "wagi uniwersum.",
                 "Przewidywana data = raport sprzed roku + 364 dni; prawdziwa data i wynik nowego raportu nie wchodzą "
                 "do decyzji. Kolejność przy braku miejsca: średni obrót w dolarach z 20 sesji (przybliżenie "
                 "kapitalizacji, zapisane z góry).",
                 f"Przed kosztami i bez limitu pozycji: {g.get('n')} sygnałów, średnio "
                 f"{momentum._f(g.get('mean_pct'), '+.2f')}% na transakcję, trafność {momentum._f(g.get('win_pct'), '.0f')}%.",
                 f"Zaangażowanie: średnio {momentum._f(getattr(main, 'avg_positions', None), '.1f')} otwartych pozycji "
                 f"(limit 10), pozycja w {momentum._f((getattr(main, 'exposure', None) or 0) * 100, '.0f')}% sesji.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "zwrot_nocny":
        inf = main.info
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: SPY skorygowany o dywidendy i splity (Yahoo), okres {cov['start']} – {cov['koniec']}. Na tych "
                 f"danych przed kosztami: same noce {cov['noc_skumulowana_pct']:+.0f}%, same sesje (otwarcie → zamknięcie) "
                 f"{cov['dzien_skumulowany_pct']:+.0f}%, SPY trzymany stale {cov['spy_pct']:+.0f}% (skumulowane).",
                 f"Wariant główny: {inf['noce']} nocy, średnio {momentum._f(inf['sredni_zwrot_nocy_brutto_pb'], '+.1f')} pb "
                 f"na noc przed kosztami (trafność {momentum._f((inf['trafnosc_brutto'] or 0) * 100, '.0f')}%) wobec kosztu "
                 f"{2 * main.params['cost_bps_per_side']:.0f} pb za noc (obie strony).",
                 "Zaangażowanie: SPY tylko w nocy (ok. 17,5 h z 24 h), w dzień gotówka bez odsetek.",
                 "„Transakcja” = jedna noc; R = wartość pozycji × 15% / √252. Równa waga uniwersum = SPY trzymany stale.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "cykl_fomc":
        inf = main.info
        wp, pp = cov.get("w_probie") or {}, cov.get("poza_proba") or {}
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: SPY i BIL skorygowane o dywidendy (Yahoo); {cov['posiedzen']} planowanych posiedzeń FOMC "
                 f"({cov['pierwsze']} – {cov['ostatnie']}) z kalendarza federalreserve.gov "
                 "(`paper-trading/dane/fomc-posiedzenia.json`, z sumami SHA-256 stron).",
                 f"W próbie autorów ({wp.get('od')} – {wp.get('do')}): CAGR {momentum._f(wp.get('cagr_pct'), '+.1f')}% vs SPY "
                 f"{momentum._f(wp.get('spy_cagr_pct'), '+.1f')}% (USD). Poza próbą ({pp.get('od')} – {pp.get('do')}): CAGR "
                 f"{momentum._f(pp.get('cagr_pct'), '+.1f')}% vs SPY {momentum._f(pp.get('spy_cagr_pct'), '+.1f')}% (USD).",
                 f"Wariant główny: {inf['pobyty']} pobytów w SPY, średnio "
                 f"{momentum._f(inf['sredni_zwrot_pobytu_brutto_pct'], '+.2f')}% na pobyt przed kosztami (trafność "
                 f"{momentum._f((inf['trafnosc_brutto'] or 0) * 100, '.0f')}%); koszt "
                 f"{2 * main.params['cost_bps_per_side']:.0f} pb za każdą zmianę SPY↔BIL.",
                 f"Zaangażowanie: SPY w {momentum._f((inf['udzial_sesji_w_spy'] or 0) * 100, '.0f')}% sesji, w pozostałych BIL.",
                 "„Transakcja” = nieprzerwany pobyt w SPY; R = wartość pozycji × 15% × √(n/252). Równa waga uniwersum = "
                 "SPY trzymany stale.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "fed_sektory":
        inf = main.info
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: ETF sektorowe SPDR i SPY skorygowane o dywidendy (Yahoo); zmiany docelowej stopy Fed z "
                 f"federalreserve.gov (tabela {cov['pierwsza']} – {cov['ostatnia']}, {cov['zmian_stopy']} zmian od startu; "
                 "plik paper-trading/dane/fed-stopy.json z sha256).",
                 f"Wariant główny: {inf['zmiany_rezimu']} zmian reżimu w okresie testu; zacieśnianie (grupa defensywna) "
                 f"w {inf['udzial_zaciesniania'] * 100:.0f}% sesji. Równa waga 6 ETF (rebalans miesięczny, po kosztach): "
                 f"CAGR {momentum._f(inf['ew_cagr_usd'], '+.1f')}% w USD.",
                 "Zmiana portfela na otwarciu pierwszej sesji PO dacie z tabeli Fed: do 2008 r. tabela podaje dzień "
                 "komunikatu (po otwarciu), później dzień wejścia w życie — „po dacie” wyklucza zaglądanie w przyszłość "
                 "(specyfikacja mówiła „≥ data wejścia w życie”; dla starszych wierszy to byłby dzień komunikatu, "
                 "więc reguła z planu „sesja po komunikacie” ma pierwszeństwo — ustalone przed wynikiem).",
                 "Zaangażowanie: zawsze 100% w akcjach (3 albo 6 ETF sektorowych).",
                 "„Transakcja” = pozycja w jednym ETF w jednym okresie reżimu; R = kwota × 15% × √(n/252). Z góry "
                 "wiadomo, że warunek ≥ 100 transakcji nie będzie spełniony (mało zmian polityki) — badanie "
                 "informacyjne; bramka liczona w PLN i USD bez luzowania.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "usuniete_sp500":
        inf = main.info
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: skład S&P 500 z datami ({cov['zrodlo']}), notowania Yahoo skorygowane o dywidendy (pamięć "
                 f"cache.db). Usunięć od startu: {cov['usuniec']}, z notowaniami pod tickerem z pliku: "
                 f"{cov['z_notowaniami']} ({cov['z_notowaniami'] / max(cov['usuniec'], 1) * 100:.0f}%) — reszta to "
                 "głównie przejęcia i zmiany nazw (U15); pominięte z góry, bo nie da się ich kupić pod tym tickerem.",
                 f"Wariant główny: {inf['wejscia']} wejść, {inf['bez_ceny']} pominiętych bez ceny w dniu wejścia, "
                 f"{inf['bez_miejsca']} bez wolnego miejsca; średni udział satelity "
                 f"{momentum._f((inf['sredni_satelita'] or 0) * 100, '.1f')}% portfela.",
                 f"Wynik pozycji względem tej samej kwoty w SPY: przed kosztami "
                 f"{momentum._f(inf['brutto_wzgl_pct'], '+.2f')}%, po kosztach "
                 f"{momentum._f(inf['netto_wzgl_pct'], '+.2f')}% kwoty pozycji (średnio).",
                 "Zaangażowanie: zawsze 100% w akcjach (rdzeń SPY + satelita); wariant core=BIL trzyma resztę w BIL.",
                 "„Transakcja” = pozycja w usuniętej spółce; wynik = spółka minus SPY w tym samym okresie po kosztach; "
                 "R = kwota × 15% × √(n/252). Bramka liczona w PLN i powtórzona w USD; przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "vix_styl":
        inf = main.info
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: IWD, IWF i SPY skorygowane o dywidendy, ^VIX (Yahoo), okres {cov['start']} – {cov['koniec']}. "
                 f"Na tych danych IWD (wartość) {cov['iwd_pct']:+.0f}%, IWF (wzrost) {cov['iwf_pct']:+.0f}% (skumulowane).",
                 f"Wariant główny: {inf['okresy']} okresów sygnału; 100% IWD w {inf['sesje_iwd'] * 100:.0f}% sesji, "
                 f"100% IWF w {inf['sesje_iwf'] * 100:.0f}%, poza tym 50/50; obrót "
                 f"{momentum._f(inf['obrot_roczny'], '.1f')}× kapitału rocznie; łączna przewaga sygnałów nad 50/50 "
                 f"{inf['przewaga_suma_usd']:+,.0f} $ (po kosztach).",
                 f"Równa waga uniwersum = 50/50 IWD/IWF z rebalansem miesięcznym (po kosztach): CAGR "
                 f"{momentum._f(inf['ew_cagr_usd'], '+.1f')}% w USD.",
                 "Zaangażowanie: zawsze 100% w akcjach dużych spółek USA.",
                 "„Transakcja” = okres sygnału; wynik = różnica wobec 50/50 w tym samym okresie; R = wartość × 15% × "
                 "√(n/252). Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    elif spec.get("strategy_key") == "halloween":
        inf = main.info
        notes = [_usd_note(r) for r in [main] + rob] + [
                 f"Dane: ceny SPY i SHY skorygowane o dywidendy (Yahoo), wspólna historia od {cov['start_danych']} do "
                 f"{cov['koniec']}; okres bramki od {spec['period']['test_start']}.",
                 f"Średni udział SPY {momentum._f(inf['sredni_udzial_ryzykowny'] * 100, '.0f')}%, obrót "
                 f"{momentum._f(inf['obrot_roczny'], '.2f')}× kapitału rocznie (suma obu stron).",
                 "„Transakcja” = miesiąc trzymania SPY; R = wartość części × 15% / √12. Z założenia (plan) ok. 6 "
                 "transakcji rocznie, czyli mniej niż 100 w okresie bramki — warunek liczby transakcji jest z góry "
                 "niespełniony; bramki nie luzujemy, wynik jest informacyjny.",
                 "Równa waga uniwersum = 50% SPY / 50% SHY z rebalansem miesięcznym.",
                 "Stały koszyk ETF — bez skrzywienia przetrwania spółek.",
                 "Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.",
                 "Wyniki odporności, porównań i kryzysów są informacyjne: nie służą do wyboru wariantu."]
    else:
        notes = ["Uniwersum: historyczny skład S&P 500, 665/900 spółek z notowaniami w Yahoo — brakujące to głównie "
                 "spółki przejęte lub wycofane, więc skrzywienie przetrwania zawyża wynik; dlatego wymóg pobicia "
                 "równej wagi tego samego uniwersum.",
                 "Spółka zostająca w czołówce jest sprzedawana i kupowana ponownie przy rebalansie — koszty liczone podwójnie.",
                 "Wyniki odporności są informacyjne: nie służą do wyboru wariantu."]
    text = momentum.report_markdown(main, rob, spec, notes)
    if spec.get("strategy_key") == "trend_wieloaktywowy":
        from . import trend_wieloaktywowy
        text += trend_wieloaktywowy.extra_markdown(main, rob, cov)
    if spec.get("strategy_key") == "halloween":
        from . import halloween
        text += halloween.extra_markdown(main, rob, cov)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    rows = []
    for r in [main] + rob:
        wf = research.WalkForwardResult(spec.get("strategy_key", momentum.KEY), "US-agresywny", [{"params": r.params}],
                                        research.PortfolioResult([], pd.Series(dtype=float)), r.metrics,
                                        status=r.status, reasons=r.reasons or ["spełnia bramkę profilu agresywnego"],
                                        notes=[f"SPY PLN CAGR {r.spy_cagr}", f"równa waga PLN CAGR {r.ew_cagr}"],
                                        label=r.label or "momentum")
        rows.append(wf)
    research.save(conn, rows)                 # z etykietą: nigdy nie trafia na listę dopuszczonych
    from . import proby
    m = main.metrics
    proby.dodaj(spec["id"], spec["name"], 1,
                f"{main.status}: PF {momentum._f(m['profit_factor'], '.2f')}, DD {m['max_dd_pct']:.1f}%, "
                f"CAGR {momentum._f(m['cagr_pct'])}% vs SPY {momentum._f(main.spy_cagr)}% (PLN)",
                str(path.relative_to(proby.ROOT)) if path.is_absolute() else str(path))
    print(f"Raport: {path}")
    print(f"Wariant główny: {main.status}" + ("" if not main.reasons else " — " + "; ".join(main.reasons)))
    print("Handel zostaje wyłączony (decyzja o teście forward należy do użytkownika).")


def cmd_briefing(conn, args):
    """Odprawa rynkowa: reżim, szerokość S&P 500, sektory, liderzy — opis, nie sygnały."""
    from . import odprawa

    b, path = odprawa.run(refresh=not args.bez_aktualizacji)
    print(f"Stan rynku: {b.state} ({'; '.join(b.state_why)})")
    if b.breadth:
        print(f"Szerokość {b.breadth.day}: {b.breadth.above200:.0f}% nad SMA200, {b.breadth.above50:.0f}% nad SMA50, "
              f"szczyty/dołki {b.breadth.new_highs}/{b.breadth.new_lows}")
    if b.sectors:
        print("Sektory najsilniejsze (3 mies. vs SPY): " + ", ".join(f"{n} {r3:+.1f}" for _, n, _, r3 in b.sectors[:3]
                                                                     if r3 is not None))
    print(f"Raport: {path}")


def cmd_broker_report(conn, args):
    """Raport brokerski: wieloryby (13F), liderzy roku, analitycy, jakość, przed wynikami — opis, nie sygnały."""
    from . import raport_brokerski

    rep, path = raport_brokerski.run(refresh=not args.bez_aktualizacji)
    n = lambda df: 0 if df is None else len(df)
    print(f"Wieloryby: {len(rep.whales)} inwestorów; liderzy roku {n(rep.leaders)}, ulubieńcy analityków "
          f"{n(rep.analysts)}, solidne {n(rep.quality)}, przed wynikami {n(rep.earnings)}, zbieg list {n(rep.overlap)}.")
    print("To opis rynku, nie sygnały: żadna lista nie przeszła bramki walidacji, handel bez zmian.")
    print(f"Raport: {path}")


def cmd_sources(conn, args):
    """Nowe źródła: zmiany rekomendacji analityków i zakupy insiderów (S&P 500) — opis, nie sygnały."""
    from . import zrodla

    rep, path = zrodla.run(refresh=not args.bez_aktualizacji)
    if rep:
        print(f"Pobrane: {rep}")
    print(f"Raport: {path}")


def cmd_my_positions(conn, args):
    """Prawdziwe pozycje Karola: wynik w USD i opis ryzyka. Tylko informacja — żadnych zleceń."""
    from . import moje_pozycje as mp

    if args.akcja in ("dodaj", "usun"):
        if not args.symbol:
            raise SystemExit("Podaj symbol, np. moje-pozycje dodaj SNDK --akcje 100 --cena 250")
        d = mp.load()
        if args.akcja == "dodaj":
            if args.akcje is None or args.cena is None:
                raise SystemExit("Podaj --akcje i --cena (średnia cena zakupu w USD).")
            mp.add(d, args.symbol, args.akcje, args.cena, args.data)
        elif not mp.remove(d, args.symbol):
            print(f"Brak pozycji {args.symbol.upper()}.")
        if args.kapital is not None:
            d["kapital_usd"] = args.kapital
        mp.save(d)
        print(f"Zapisano {mp.FILE} (plik lokalny, poza gitem).")
    rows, path = mp.run(kapital=args.kapital, refresh=not args.bez_aktualizacji)
    for r in rows:
        print(f"{r.symbol}: kurs {r.cena if r.cena is not None else '—'} $, wynik "
              f"{'—' if r.wynik is None else f'{r.wynik:+,.0f} $ ({r.wynik_pct:+.1%})'}"
              + ("" if not r.ostrzezenia else " — " + "; ".join(r.ostrzezenia)))
    print(f"Raport: {path} (poza gitem). Tylko informacja: system nie składa zleceń.")


def cmd_training_decide(conn, args):
    """Portfele treningowe (tylko papier): zlecenia kupna na najbliższe otwarcie z list raportu brokerskiego."""
    from . import trening

    made = trening.cmd_decide()
    for book, sym in made:
        print(f"{book}: kupno {sym} na najbliższym otwarciu (papier)")
    if not made:
        print("Brak nowych zleceń treningowych.")
    print("Trening papierowy: nic nie idzie do brokera, bramka i handel bez zmian.")


def cmd_training_settle(conn, args):
    """Portfele treningowe: wykonanie zleceń po cenie otwarcia, stopy, wyjścia czasowe, wynik vs SPY w PLN."""
    from . import trening

    ev, path = trening.cmd_settle()
    for e in ev:
        print(e)
    print(f"Raport portfeli treningowych: {path}")


def cmd_forward_run(conn, args):
    from . import forward
    cfg = forward.load_frozen(args.config)
    return forward.run_command(cfg, refresh=not args.bez_aktualizacji)


def cmd_forward_weekly(conn, args):
    from . import forward
    cfg = forward.load_frozen(args.config)
    text = forward.weekly_report(cfg, out_path=Path(args.output) if args.output else None)
    print(text)


def cmd_forward_status(conn, args):
    from . import forward
    print(forward.status())


def cmd_research(conn, args):
    """Badanie strategii: walk-forward na prawdziwych danych, bramka, zapis w bazie i raport markdown."""
    from . import research

    results = research.run_all(args.strategie or None, args.rynki or None)
    approved = research.save(conn, results)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(research.report_markdown(results), encoding="utf-8")
    print(f"Raport: {out}")
    if approved:
        for strat, mk in approved.items():
            print(f"DOPUSZCZONA: {strat} na rynkach {', '.join(mk)}")
    else:
        print("Żadna strategia nie przeszła bramki — system nie generuje nowych zleceń.")


def cmd_cycle(conn, args):
    """Cykl dnia: dane, portfele strategii dopuszczonych, limity, alerty, raporty (idempotentny)."""
    from . import daily, modes

    modes.load_env()
    modes.install_secret_filter()
    now = now_utc()
    rep = daily.run_cycle(conn, now, update=not args.bez_aktualizacji)
    print(f"Cykl {rep.now} ({rep.phase}).")
    for n in rep.notes:
        print(" • " + n)
    for b in rep.books:
        print(f"[{b.strategy} {b.market}] kapitał {b.equity:,.2f} zł" + (f" — {b.halted}" if b.halted else ""))
        for e in b.events:
            print("   " + e)
    for d in rep.data:
        print(" ! błąd danych: " + d)
    for a in rep.alerts_sent:
        print(" > alert " + a)
    for path in daily.write_reports(conn, now, rep):
        print(f"Zapisano {path}")


def cmd_book_status(conn, args):
    from . import modes, paper, research

    paper.ensure_schema(conn)
    appr = research.approved(conn)
    print("Dopuszczone strategie: " + (", ".join(f"{s} ({', '.join(m)})" for s, m in appr.items()) or "brak"))
    for o in conn.execute("SELECT * FROM book_orders WHERE status IN ('oczekuje','do potwierdzenia','potwierdzone')"):
        print(f"  zlecenie #{o['id']} {o['strategy']} {o['market']} {o['symbol']}: {o['how']} [{o['status']}]")
    for t in conn.execute("SELECT * FROM book_trades ORDER BY id DESC LIMIT 20"):
        res = "otwarta" if t["exit_day"] is None else f"{t['pnl_pln']:+.2f} zł ({t['r']:+.2f} R)"
        print(f"  #{t['id']} {t['strategy']} {t['symbol']} {t['entry_day']} → {t['exit_day'] or '…'}: {res} "
              f"[{modes.get_mode(conn, t['strategy'], t['market'])}]")


def cmd_confirm(conn, args):
    from . import modes

    from . import blokada_live

    try:
        path = modes.confirm(conn, args.id, straz=getattr(args, "straz", None))
    except (ValueError, blokada_live.BlokadaLive) as exc:
        print(f"Nie potwierdzono: {exc}")
        return 2
    print(f"Zlecenie #{args.id} potwierdzone. Bilet do ręcznego wprowadzenia u brokera: {path}")


def cmd_reject(conn, args):
    from . import modes

    modes.reject(conn, args.id)
    print(f"Zlecenie #{args.id} odrzucone.")


def cmd_mode(conn, args):
    from . import modes

    if args.tryb is None:
        el = modes.live_eligibility(conn, args.strategia, args.rynek)
        print(f"Tryb {args.strategia} {args.rynek}: {modes.get_mode(conn, args.strategia, args.rynek)}. "
              f"Warunki live: " + "; ".join(el.reasons))
        return
    from . import blokada_live

    try:
        el = modes.set_mode(conn, args.strategia, args.rynek, args.tryb, straz=getattr(args, "straz", None))
    except blokada_live.BlokadaLive as exc:
        print(f"Odmowa trybu live: {exc}")
        return 2
    print(("Ustawiono: " if el.ok else "Odmowa trybu live: ") + "; ".join(el.reasons))
    return 0 if el.ok else 2


def cmd_book_journal(conn, args):
    from . import paper

    rules = None if args.zasady is None else args.zasady == "tak"
    try:
        paper.journal(conn, args.id, rules, args.emocja, args.blad)
    except ValueError as exc:
        print(str(exc))
        return
    for label, st in paper.rules_stats(conn).items():
        print(f"{label}: {st['n']} transakcji, expectancy "
              f"{'—' if st['expectancy_r'] is None else f'{st['expectancy_r']:+.2f} R'}, wynik {st['pnl_pln']:+.2f} zł")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="market_monitor", description="Monitor rynku i papierowy trading")
    ap.add_argument("--db", help="ścieżka do bazy SQLite")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    parser = sub.add_parser("watch")
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--note")
    parser = sub.add_parser("fetch")
    parser.add_argument("symbols", nargs="*")
    parser.add_argument("--market")
    parser.add_argument("--interval", default="5m")
    parser.add_argument("--period", default="1d")
    parser = sub.add_parser("scan")
    parser.add_argument("symbols", nargs="*")
    parser.add_argument("--market")
    parser.add_argument("--top", type=int, default=15)
    sub.add_parser("filter")
    for name in ("plan", "place"):
        parser = sub.add_parser(name)
        parser.add_argument("symbols", nargs="+")
        parser.add_argument("--or", dest="or_minutes", type=int, default=15)
        parser.add_argument("--risk", type=float, default=RISK_PLN)
        parser.add_argument("--note")
        parser.add_argument("--bez-wynikow", action="store_true", help="nie stosuj filtra dat wyników")
        parser.add_argument("--wariant", help=f"wariant filtrów (domyślnie {ACTIVE_VARIANT}; „brak” wyłącza)")
    sub.add_parser("resume", help="ręczne wznowienie po zadziałaniu wyłącznika")
    parser = sub.add_parser("order")
    parser.add_argument("symbol")
    parser.add_argument("--qty", type=int, required=True)
    parser.add_argument("--trigger", type=float)
    parser.add_argument("--entry", type=float,
                        help="wejście po rynku (wypełnienie na otwarciu następnej świecy + poślizg)")
    parser.add_argument("--wypelnione", action="store_true",
                        help="pozycja już kupiona: --entry to rzeczywista cena wypełnienia (bez dodatkowego poślizgu)")
    parser.add_argument("--stop", type=float, required=True)
    parser.add_argument("--t1", type=float, required=True)
    parser.add_argument("--t2", type=float, required=True)
    parser.add_argument("--expires")
    parser.add_argument("--close-at")
    parser.add_argument("--fx", type=float)
    parser.add_argument("--volume-share", type=float, help="maksymalny udział w poprzednim wolumenie, np. 0.01")
    parser.add_argument("--spread", type=float, default=0.0, help="pełny spread w walucie notowania")
    parser.add_argument("--delay-bars", type=int, default=0, help="opóźnienie wejścia w świecach 5m")
    parser.add_argument("--parent", type=int)
    parser.add_argument("--note")
    parser.add_argument("--created")
    sub.add_parser("status")
    sub.add_parser("settle")
    sub.add_parser("report")
    sub.add_parser("stats")
    parser = sub.add_parser("journal")
    parser.add_argument("order_id", nargs="?", type=int)
    parser.add_argument("--rules", choices=["tak", "nie"])
    parser.add_argument("--emotion")
    parser.add_argument("--mistake")
    parser.add_argument("--note")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--export", nargs="?", const="paper-trading/dziennik.md")
    parser = sub.add_parser("backtest")
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--days", type=int, default=59)
    parser.add_argument("--or", dest="or_minutes", type=int, default=15)
    parser.add_argument("--risk", type=float, default=RISK_PLN)
    parser.add_argument("--bez-wynikow", action="store_true")
    parser = sub.add_parser("compare", help="porównanie wariantów filtrów: próba i sprawdzian")
    parser.add_argument("symbols", nargs="+")
    parser.add_argument("--days", type=int, default=59)
    parser.add_argument("--risk", type=float, default=RISK_PLN)
    parser.add_argument("--bez-wynikow", action="store_true")
    parser = sub.add_parser("swing-backtest", help="swing na świecach dziennych: lata historii, próba i sprawdzian")
    parser.add_argument("symbols", nargs="*")
    parser.add_argument("--market", choices=["GPW", "US"])
    parser.add_argument("--od", default="2016-01-04", help="początek symulacji (dane od 2015 na rozgrzewkę)")
    parser.add_argument("--podzial", default="2022-12-30", help="koniec próby; sprawdzian po tej dacie")
    parser.add_argument("--wariant", help="nazwa wariantu albo „wszystkie” (domyślnie)")
    parser.add_argument("--refresh", action="store_true", help="pobierz świeże dane zamiast pamięci podręcznej")
    parser.add_argument("--zapisz", help="plik JSON z wynikami (np. paper-trading/swing-backtest.json)")
    parser = sub.add_parser("swing-run", help="papierowy handel swing: rozliczenie sesji i nowe zlecenia")
    parser.add_argument("symbols", nargs="*")
    sub.add_parser("swing-status", help="stan papierowego portfela swing")
    parser = sub.add_parser("learn", help="uczenie: wybór wariantów i ryzyko z wyników do przodu")
    parser.add_argument("symbols", nargs="*", help="spółki do wyboru wariantu ORB (domyślnie lista obserwowanych)")
    parser.add_argument("--force", action="store_true", help="wybór wariantów mimo tygodniowego odstępu")
    parser.add_argument("--bez-orb", action="store_true", help="pomiń wybór wariantu ORB (pobiera świece 5m)")
    parser = sub.add_parser("predict", help="prognoza: ranking spółek na 20 sesji, rozliczanie prognoz")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--portfel", action="store_true", help="prowadź też papierowy portfel prognoz (piątka)")
    parser = sub.add_parser("panel", help="panel HTML: konto papierowe i backtest swing")
    parser.add_argument("--output", default="paper-trading/panel.html")
    parser.add_argument("--swing", default="paper-trading/swing-backtest.json")
    parser = sub.add_parser("weekly")
    parser.add_argument("--week", help="np. 2026-W50; domyślnie bieżący tydzień w Warszawie")
    parser.add_argument("--output")
    parser = sub.add_parser("dane", help="pamięć danych: pobranie, aktualizacja i kontrola jakości")
    parser.add_argument("symbols", nargs="*")
    parser.add_argument("--bez-intraday", action="store_true")
    parser.add_argument("--pokrycie", action="store_true", help="wypisz zakres historii każdej spółki")
    parser.add_argument("--sp500", action="store_true", help="historyczny skład S&P 500 i notowania członków")
    parser = sub.add_parser("badanie", help="badanie strategii: walk-forward, bramka, raport")
    parser.add_argument("--strategie", nargs="*", choices=["trend", "meanrev", "pullback", "orb"])
    parser.add_argument("--rynki", nargs="*", choices=["US", "GPW"])
    parser.add_argument("--output", default="paper-trading/badanie-strategii.md")
    parser = sub.add_parser("badanie-kontrole", help="kontrola obsunięcia trendu USA i siatka prowizji GPW")
    parser.add_argument("--output", default="paper-trading/kontrola-obsuniecia.md")
    parser = sub.add_parser("odprawa", help="odprawa rynkowa: reżim, szerokość S&P 500, sektory (opis, nie sygnały)")
    parser.add_argument("--bez-aktualizacji", action="store_true")
    parser = sub.add_parser("raport-brokerski",
                            help="wieloryby (13F), liderzy roku, analitycy, jakość, przed wynikami (opis, nie sygnały)")
    parser.add_argument("--bez-aktualizacji", action="store_true")
    parser = sub.add_parser("zrodla", help="rekomendacje analityków i zakupy insiderów S&P 500 (opis, nie sygnały)")
    parser.add_argument("--bez-aktualizacji", action="store_true")
    parser = sub.add_parser("moje-pozycje", help="prawdziwe pozycje: wynik w USD, stop ATR, wyniki kw. (bez zleceń)")
    parser.add_argument("akcja", nargs="?", choices=["dodaj", "usun", "raport"], default="raport")
    parser.add_argument("symbol", nargs="?")
    parser.add_argument("--akcje", type=float)
    parser.add_argument("--cena", type=float, help="średnia cena zakupu w USD")
    parser.add_argument("--data", help="data zakupu RRRR-MM-DD (opcjonalnie)")
    parser.add_argument("--kapital", type=float, help="cały portfel w USD (do wag)")
    parser.add_argument("--bez-aktualizacji", action="store_true")
    sub.add_parser("trening-decyduj", help="portfele treningowe (papier): zlecenia kupna na najbliższe otwarcie")
    sub.add_parser("trening-rozlicz", help="portfele treningowe (papier): rozliczenie i wynik vs SPY w PLN")
    parser = sub.add_parser("badanie-momentum",
                            help="strategia v2: momentum S&P 500, profil agresywny (specyfikacja zapisana z góry)")
    parser.add_argument("--spec", default="paper-trading/frozen/strategia-v2-momentum.yaml")
    parser.add_argument("--output", default="paper-trading/raport-momentum.md")
    parser = sub.add_parser("badanie-nowe-strategie",
                            help="tarcza DD + strategie ETF (GEM/GTAA/MR/GPW); bez luzowania bramki")
    parser.add_argument("--output", default="paper-trading/raport-nowe-strategie.md")
    parser = sub.add_parser("forward-run", help="test forward zamrożonej strategii v1 (papier)")
    parser.add_argument("--bez-aktualizacji", action="store_true")
    parser.add_argument("--config", default="paper-trading/frozen/strategia-v1.yaml")
    parser = sub.add_parser("forward-weekly", help="raport tygodniowy testu forward (PL)")
    parser.add_argument("--output", default=None)
    parser.add_argument("--config", default="paper-trading/frozen/strategia-v1.yaml")
    sub.add_parser("forward-status", help="stan testu forward")
    parser = sub.add_parser("cykl", help="cykl dnia: dane, portfele dopuszczonych strategii, alerty, raporty")
    parser.add_argument("--bez-aktualizacji", action="store_true")
    sub.add_parser("portfel", help="stan portfeli strategii dopuszczonych i zleceń")
    parser = sub.add_parser("potwierdz", help="ręczne potwierdzenie zlecenia w trybie live")
    parser.add_argument("id", type=int)
    parser = sub.add_parser("odrzuc", help="odrzucenie zlecenia live")
    parser.add_argument("id", type=int)
    parser = sub.add_parser("tryb", help="tryb paper/live dla strategii i rynku (live tylko po spełnieniu warunków)")
    parser.add_argument("strategia")
    parser.add_argument("rynek", choices=["US", "GPW"])
    parser.add_argument("tryb", nargs="?", choices=["paper", "live"])
    parser = sub.add_parser("dziennik", help="dziennik psychologiczny transakcji portfela")
    parser.add_argument("id", type=int)
    parser.add_argument("--zasady", choices=["tak", "nie"])
    parser.add_argument("--emocja")
    parser.add_argument("--blad")
    parser = sub.add_parser("ingest-json")
    parser.add_argument("files", nargs="+")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    from . import modes

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    modes.load_env()
    modes.install_secret_filter()
    conn = db.connect(args.db)
    rc = {
        "init": cmd_init,
        "watch": cmd_watch,
        "fetch": cmd_fetch,
        "scan": cmd_scan,
        "filter": cmd_filter,
        "plan": cmd_plan,
        "place": cmd_place,
        "order": cmd_order,
        "status": cmd_status,
        "settle": cmd_settle,
        "report": cmd_report,
        "stats": cmd_stats,
        "journal": cmd_journal,
        "backtest": cmd_backtest,
        "compare": cmd_compare,
        "resume": cmd_resume,
        "swing-backtest": cmd_swing_backtest,
        "panel": cmd_panel,
        "swing-run": cmd_swing_run,
        "swing-status": cmd_swing_status,
        "learn": cmd_learn,
        "predict": cmd_predict,
        "weekly": cmd_weekly,
        "ingest-json": cmd_ingest,
        "dane": cmd_data,
        "badanie": cmd_research,
        "badanie-kontrole": cmd_research_controls,
        "badanie-nowe-strategie": cmd_research_new_strategies,
        "badanie-momentum": cmd_research_momentum,
        "odprawa": cmd_briefing,
        "raport-brokerski": cmd_broker_report,
        "zrodla": cmd_sources,
        "moje-pozycje": cmd_my_positions,
        "trening-decyduj": cmd_training_decide,
        "trening-rozlicz": cmd_training_settle,
        "forward-run": cmd_forward_run,
        "forward-weekly": cmd_forward_weekly,
        "forward-status": cmd_forward_status,
        "cykl": cmd_cycle,
        "portfel": cmd_book_status,
        "potwierdz": cmd_confirm,
        "odrzuc": cmd_reject,
        "tryb": cmd_mode,
        "dziennik": cmd_book_journal,
    }[args.cmd](conn, args)
    return rc if isinstance(rc, int) else 0     # odmowa (np. blokada live) = kod 2


if __name__ == "__main__":
    sys.exit(main())
