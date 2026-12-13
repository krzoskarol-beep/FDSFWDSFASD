"""Portfel strategii dopuszczonych przez bramkę — te same reguły co w badaniu, na żywych danych.

Przebieg (`run`), wywoływany kilka razy dziennie:
1. zlecenia oczekujące: wejście tylko gdy decyzja zapadła przed startem sesji wejścia i strategia
   (ten sam kod co w badaniu) potwierdza wejście na tej sesji; kontrola ryzyka i próg 0,8 R przed otwarciem;
2. pozycje: wyjście, gdy reguły strategii wskazały wyjście na zakończonej sesji;
3. wycena portfela na ostatnim zamknięciu, limity strat, wyłącznik obsunięcia;
4. nowe sygnały z ostatniej zakończonej sesji → zlecenia na następną sesję (ze znacznikiem czasu decyzji).
Brak danych spółki = brak handlu nią. Strategia bez dopuszczenia nie dostaje żadnego zlecenia.
W trybie live zlecenie wymaga ręcznego potwierdzenia (modes.py); bez niego nic nie trafia do brokera.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

import numpy as np
import pandas as pd

from . import config, db, risk
from .costs import loss_at_stop_pln
from .markets import commission, market_of, slippage
from .research import _size
from .strategies import STRATEGIES, Cand

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS book_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, strategy TEXT NOT NULL, market TEXT NOT NULL, symbol TEXT NOT NULL,
    signal_day TEXT NOT NULL, decided_at TEXT NOT NULL, how TEXT NOT NULL, ref_price REAL, stop_est REAL,
    status TEXT NOT NULL, note TEXT, mode TEXT NOT NULL DEFAULT 'paper', confirmed_at TEXT,
    UNIQUE (strategy, market, symbol, signal_day)
);
CREATE TABLE IF NOT EXISTS book_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, strategy TEXT NOT NULL, market TEXT NOT NULL,
    symbol TEXT NOT NULL, signal_day TEXT NOT NULL, decided_at TEXT NOT NULL, entry_day TEXT NOT NULL,
    entry REAL NOT NULL, entry_ref REAL NOT NULL, scale REAL NOT NULL, qty INTEGER NOT NULL, stop REAL NOT NULL,
    risk_pln REAL NOT NULL, cost_pln REAL NOT NULL, fx_entry REAL NOT NULL,
    exit_day TEXT, exit REAL, pnl_pln REAL, r REAL, reason TEXT,
    rules_followed INTEGER, emotion TEXT, mistake TEXT, mode TEXT NOT NULL DEFAULT 'paper'
);
CREATE TABLE IF NOT EXISTS book_equity (
    strategy TEXT NOT NULL, market TEXT NOT NULL, day TEXT NOT NULL, equity REAL NOT NULL, cash REAL NOT NULL,
    positions INTEGER NOT NULL, PRIMARY KEY (strategy, market, day)
);
"""


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _key(strategy: str, market: str) -> str:
    return f"book:{strategy}:{market}"


def load_state(conn, strategy: str, market: str) -> dict:
    raw = db.get_setting(conn, _key(strategy, market))
    return json.loads(raw) if raw else {"cash": config.CAPITAL, "last_mark": None}


def save_state(conn, strategy: str, market: str, state: dict) -> None:
    db.set_setting(conn, _key(strategy, market), json.dumps(state))


def equity_series(conn, strategy: str, market: str) -> pd.Series:
    rows = conn.execute("SELECT day, equity FROM book_equity WHERE strategy=? AND market=? ORDER BY day",
                        (strategy, market)).fetchall()
    if not rows:
        return pd.Series([config.CAPITAL], index=[pd.Timestamp("1970-01-01")], dtype=float)
    return pd.Series([r["equity"] for r in rows], index=pd.to_datetime([r["day"] for r in rows]), dtype=float)


def open_trades(conn, strategy: str, market: str) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM book_trades WHERE strategy=? AND market=? AND exit_day IS NULL", (strategy, market))]


def _fx_on(fx: pd.Series | None, day: pd.Timestamp, symbol: str) -> float | None:
    if market_of(symbol).currency != "USD":
        return 1.0
    if fx is None or fx.empty:
        return None
    s = fx[fx.index <= day]
    if s.empty or (day - s.index[-1]).days > 5:
        return None
    value = float(s.iloc[-1])
    return value if np.isfinite(value) and value > 0 else None


@dataclass
class BookReport:
    strategy: str
    market: str
    events: list[str] = field(default_factory=list)
    alerts: list[tuple[str, str]] = field(default_factory=list)    # (rodzaj, treść)
    equity: float = config.CAPITAL
    halted: str | None = None


def run(conn, strategy: str, market: str, params: dict, data: dict[str, pd.DataFrame], fx: pd.Series | None,
        now: datetime, session_complete: Callable, next_session_not_started: Callable, in_time: Callable,
        sectors: dict[str, str] | Callable[[str], str | None] | None = None, mode: str = "paper") -> BookReport:
    """Jeden przebieg portfela (strategia, rynek). `data`: świece dzienne skorygowane z kolumną `scale`."""
    ensure_schema(conn)
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        return _run(conn, strategy, market, params, data, fx, now, session_complete,
                    next_session_not_started, in_time, sectors, mode)


def _run(conn, strategy, market, params, data, fx, now, session_complete, next_session_not_started,
         in_time, sectors, mode):
    st = STRATEGIES[strategy]
    rep = BookReport(strategy, market)
    sector_of = sectors if callable(sectors) else (sectors or {}).get
    state = load_state(conn, strategy, market)
    now_s = iso(now)
    # tylko zakończone sesje
    done = {}
    for s, df in data.items():
        if market_of(s).code != market or not len(df):
            continue
        keep = [session_complete(s, ts.date(), now) for ts in df.index]
        if any(keep):
            done[s] = df[keep]
    if not done:
        rep.events.append("brak danych rynku — brak handlu")
        return rep
    last_day = max(df.index[-1] for df in done.values() if len(df))
    if state["last_mark"] and pd.Timestamp(state["last_mark"]) > last_day:
        raise RuntimeError("Dane starsze niż ostatnia wycena portfela")
    if market == "US" and _fx_on(fx, last_day, "SPY") is None:
        raise RuntimeError("Brak aktualnego kursu USD/PLN")
    for trade in open_trades(conn, strategy, market):
        frame = done.get(trade["symbol"])
        if frame is None or frame.index[-1] != last_day:
            raise RuntimeError(f"Brak notowań otwartej pozycji {trade['symbol']}")
    cands: dict[tuple[str, pd.Timestamp], Cand] = {}
    for s, df in done.items():
        if len(df) < 260:
            continue
        for c in st.candidates(s, df, params, np.ones(len(df), bool), pending=True):
            cands[(s, c.signal_day)] = c

    eq = equity_series(conn, strategy, market)
    eq_prev = float(eq.iloc[-1])

    # 1) zlecenia oczekujące
    for o in [dict(r) for r in conn.execute(
            "SELECT * FROM book_orders WHERE strategy=? AND market=? AND status IN ('oczekuje','potwierdzone',"
            "'do potwierdzenia')", (strategy, market))]:
        sym, sig = o["symbol"], pd.Timestamp(o["signal_day"])
        c = cands.get((sym, sig))
        df = done.get(sym)
        if df is None:
            _set_status(conn, o["id"], "wygasło", "brak danych spółki — brak handlu")
            rep.events.append(f"{sym}: zlecenie wygasło (brak danych)")
            continue
        later = df.index[df.index > sig]
        if len(later) == 0:
            continue                                         # sesja wejścia jeszcze się nie zakończyła
        entry_day = later[0]
        if o["status"] == "do potwierdzenia":
            _set_status(conn, o["id"], "wygasło", "brak ręcznego potwierdzenia przed sesją")
            rep.events.append(f"{sym}: zlecenie live wygasło bez potwierdzenia")
            continue
        if not in_time(o["decided_at"], sym, entry_day.date()):
            _set_status(conn, o["id"], "wygasło", "decyzja po starcie sesji wejścia")
            continue
        if c is None or c.entry_day is None or c.entry_day != entry_day:
            _set_status(conn, o["id"], "wygasło", "warunek wejścia niespełniony na sesji")
            rep.events.append(f"{sym}: zlecenie wygasło (warunek wejścia niespełniony)")
            continue
        held = {t["symbol"]: sector_of(t["symbol"]) for t in open_trades(conn, strategy, market)}
        dec = risk.can_open(sym, sector_of(sym), held, eq, entry_day.date())
        rate = _fx_on(fx, entry_day, sym)
        if not dec.ok or rate is None:
            why = dec.reason if not dec.ok else "brak kursu USD/PLN — brak handlu"
            _set_status(conn, o["id"], "odrzucone", why)
            rep.events.append(f"{sym}: wejście odrzucone — {why}")
            if "limit straty" in why or "wyłącznik" in why:
                rep.alerts.append(("limit", f"[{strategy} {market}] {why}"))
            continue
        m = market_of(sym)
        real_entry, real_stop = c.entry * c.scale, c.stop * c.scale
        mult = float(db.get_setting(conn, f"risk_mult:{strategy}:{market}", "1.0"))
        budget = risk.risk_budget_pln(eq_prev, market, mult)
        decision = risk.check_books(conn, market, sym, done, entry_day, budget, sector_of)
        if not decision.ok:
            _set_status(conn, o["id"], "odrzucone", decision.reason)
            rep.alerts.append(("limit", f"{sym}: {decision.reason}"))
            continue
        qty, why = _size(m, real_entry, real_stop, budget, state["cash"], rate)
        if why:
            _set_status(conn, o["id"], "odrzucone", why)
            rep.events.append(f"{sym}: wejście odrzucone — {why}")
            continue
        fill = real_entry + slippage(m)
        cost = (fill * qty + commission(m, fill * qty)) * rate
        state["cash"] -= cost
        risk_pln = loss_at_stop_pln(m, real_entry, real_stop, qty, rate)
        conn.execute(
            "INSERT INTO book_trades (order_id, strategy, market, symbol, signal_day, decided_at, entry_day, entry,"
            " entry_ref, scale, qty, stop, risk_pln, cost_pln, fx_entry, rules_followed, mode)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (o["id"], strategy, market, sym, o["signal_day"], o["decided_at"], str(entry_day.date()), fill, c.entry,
             c.scale, qty, real_stop, risk_pln, cost, rate, 1, o["mode"]))
        _set_status(conn, o["id"], "wykonane", f"{qty} szt. po {fill:.2f}")
        msg = (f"[{strategy} {market}] WEJŚCIE {sym}: {qty} szt. po {fill:.2f}, stop {real_stop:.2f}, "
               f"ryzyko {risk_pln:.0f} zł")
        rep.events.append(msg)
        rep.alerts.append(("wejście", msg))

    # 2) wyjścia
    for t in open_trades(conn, strategy, market):
        c = cands.get((t["symbol"], pd.Timestamp(t["signal_day"])))
        if c is None or c.exit_day is None:
            continue
        m = market_of(t["symbol"])
        rate = _fx_on(fx, c.exit_day, t["symbol"])
        if rate is None:
            raise RuntimeError("Brak kursu USD/PLN do rozliczenia wyjścia")
        real_entry = t["entry_ref"] * t["scale"]
        px = real_entry * (c.exit / t["entry_ref"]) - slippage(m)
        proceeds = (px * t["qty"] - commission(m, max(px, 0.0) * t["qty"])) * rate
        state["cash"] += proceeds
        pnl = proceeds - t["cost_pln"]
        r = pnl / t["risk_pln"] if t["risk_pln"] else None
        conn.execute("UPDATE book_trades SET exit_day=?, exit=?, pnl_pln=?, r=?, reason=? WHERE id=?",
                     (str(c.exit_day.date()), px, pnl, r, c.reason, t["id"]))
        kind = "stop" if c.reason.startswith("stop") else ("cel" if c.reason.startswith("cel") else "wyjście")
        msg = (f"[{strategy} {market}] {kind.upper()} {t['symbol']}: {t['qty']} szt. po {px:.2f} ({c.reason}), "
               f"{pnl:+.2f} zł ({r:+.2f} R)")
        rep.events.append(msg)
        rep.alerts.append((kind, msg))

    # 3) wycena na ostatnim zamknięciu
    value = 0.0
    trades = open_trades(conn, strategy, market)
    for t in trades:
        df = done.get(t["symbol"])
        rel = float(df["close"].iloc[-1]) / t["entry_ref"] if df is not None and len(df) else 1.0
        rate = _fx_on(fx, last_day, t["symbol"])
        value += t["qty"] * t["entry_ref"] * t["scale"] * rel * rate
    equity = state["cash"] + value
    conn.execute("INSERT OR REPLACE INTO book_equity VALUES (?,?,?,?,?,?)",
                 (strategy, market, str(last_day.date()), equity, state["cash"], len(trades)))
    state["last_mark"] = str(last_day.date())
    rep.equity = equity
    eq = equity_series(conn, strategy, market)
    ks = risk.kill_switch(eq)
    if not ks.ok:
        rep.halted = ks.reason
        rep.alerts.append(("limit", f"[{strategy} {market}] {ks.reason}"))

    # 4) nowe sygnały
    if rep.halted is None:
        fresh = sorted((c for (s, sig), c in cands.items() if c.entry_day is None and sig == last_day
                        and next_session_not_started(s, sig.date(), now)), key=lambda c: -c.rank)
        held = {t["symbol"]: sector_of(t["symbol"]) for t in trades}
        for o in conn.execute("SELECT symbol FROM book_orders WHERE strategy=? AND market=? AND status IN "
                              "('oczekuje','potwierdzone','do potwierdzenia')", (strategy, market)):
            held.setdefault(o["symbol"], sector_of(o["symbol"]))
        for c in fresh:
            dec = risk.can_open(c.symbol, sector_of(c.symbol), held, eq, pd.Timestamp(now).tz_localize(None).date()
                                if pd.Timestamp(now).tzinfo else now.date())
            if not dec.ok:
                continue
            status = "do potwierdzenia" if mode == "live" else "oczekuje"
            cur = conn.execute(
                "INSERT OR IGNORE INTO book_orders (strategy, market, symbol, signal_day, decided_at, how, ref_price,"
                " stop_est, status, mode) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (strategy, market, c.symbol, str(c.signal_day.date()), now_s, c.reason, c.entry * c.scale,
                 c.stop * c.scale, status, mode))
            if cur.rowcount:
                held[c.symbol] = sector_of(c.symbol)
                msg = (f"[{strategy} {market}] SYGNAŁ {c.symbol} (sesja {c.signal_day.date()}): {c.reason}; "
                       f"cena odniesienia {c.entry * c.scale:.2f}, stop ok. {c.stop * c.scale:.2f}"
                       f"{' — WYMAGA TWOJEGO POTWIERDZENIA' if mode == 'live' else ''}")
                rep.events.append(msg)
                rep.alerts.append(("sygnał", msg))
    save_state(conn, strategy, market, state)
    conn.commit()
    return rep


def _set_status(conn, oid: int, status: str, note: str) -> None:
    conn.execute("UPDATE book_orders SET status=?, note=? WHERE id=?", (status, note, oid))


# ------------------------------------------------------------------ dziennik psychologiczny

def journal(conn, trade_id: int, rules_followed: bool | None = None, emotion: str | None = None,
            mistake: str | None = None) -> None:
    ensure_schema(conn)
    row = conn.execute("SELECT id FROM book_trades WHERE id=?", (trade_id,)).fetchone()
    if row is None:
        raise ValueError(f"brak transakcji #{trade_id}")
    if rules_followed is not None:
        conn.execute("UPDATE book_trades SET rules_followed=? WHERE id=?", (int(rules_followed), trade_id))
    if emotion is not None:
        conn.execute("UPDATE book_trades SET emotion=? WHERE id=?", (emotion, trade_id))
    if mistake is not None:
        conn.execute("UPDATE book_trades SET mistake=? WHERE id=?", (mistake, trade_id))
    conn.commit()


def rules_stats(conn) -> dict[str, dict]:
    """Statystyki osobno dla transakcji z zasadami przestrzeganymi i złamanymi."""
    ensure_schema(conn)
    out = {}
    for label, flag in (("zasady przestrzegane", 1), ("zasady złamane", 0)):
        rows = conn.execute("SELECT pnl_pln, r FROM book_trades WHERE exit_day IS NOT NULL AND rules_followed=?",
                            (flag,)).fetchall()
        rs = [r["r"] for r in rows if r["r"] is not None]
        out[label] = {"n": len(rows), "win_rate_pct": 100 * sum(x > 0 for x in rs) / len(rs) if rs else None,
                      "expectancy_r": float(np.mean(rs)) if rs else None,
                      "pnl_pln": float(sum(r["pnl_pln"] for r in rows))}
    return out
