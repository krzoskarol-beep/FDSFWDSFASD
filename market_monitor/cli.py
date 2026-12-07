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
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import broker, costs, data, db, earnings, series
from .backtest import clamp_intraday_days, run_backtest, window_for_days
from .markets import market_of
from .report import parse_week, render_journal_section, render_weekly, upsert_marked_section
from .rules import (
    CLOSE_BEFORE_MIN,
    DAILY_LOSS_LIMIT,
    FILTER_PCT,
    FX_FALLBACK,
    INDEX_FILTER,
    MAX_TRADES_PER_DAY,
    ORDER_TTL_MIN,
    RISK_PLN,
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


def entry_fx(symbol: str) -> float:
    """Kurs do wielkości pozycji. GPW zostaje w złotych. Brak USD/PLN → 4,12 i komunikat."""
    if market_of(symbol).currency != "USD":
        return 1.0
    rate = data.fx_rate()
    if rate is None:
        print(f"Brak kursu USD/PLN — wielkość pozycji liczona kursem {FX_FALLBACK}.")
        return FX_FALLBACK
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
    syms = args.symbols or watchlist(conn, args.market)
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
    for market in ("GPW", "US"):
        res = index_filter(conn, market)
        change = "brak danych" if res.change_pct is None else f"{res.change_pct:.2f}%"
        print(f"{market}: {INDEX_FILTER[market]} {change} → {res.message}")


def make_plan(conn, symbol: str, or_minutes: int, risk_pln: float, ignore_earnings: bool = False):
    market = market_of(symbol)
    day = session_day(symbol)
    start, _end = market.session_bounds(day)
    refresh(conn, [symbol], "5m", "1d")
    bars = db.load_bars(conn, symbol, "5m", start=iso(start))
    fx = entry_fx(symbol)
    plan = orb_plan(
        symbol, bars, market, pd.Timestamp(start), prev_close(conn, symbol, day),
        or_minutes, risk_pln, db.balance(conn), fx,
    )
    if not ignore_earnings:
        blocked, message = earnings.decision(day, earnings.fetch_earnings_dates(symbol))
        if blocked:
            plan.ok = False
            plan.reasons.append(message)
    db.add_signal(conn, iso(now_utc()), symbol, f"orb{or_minutes}", plan.ok, plan.to_dict())
    return plan, fx


def cmd_plan(conn, args):
    if args.bez_wynikow:
        print("Filtr wyników wyłączony (--bez-wynikow). Plan nie sprawdza daty wyników.")
    plans = []
    for symbol in args.symbols:
        plan, _fx = make_plan(conn, symbol, args.or_minutes, args.risk, ignore_earnings=args.bez_wynikow)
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
    fx=1.0, risk_pln=None, parent_id=None, note=None, created=None,
) -> int:
    market = market_of(symbol)
    day = session_day(symbol)
    start, end = market.session_bounds(day)
    close_at = close_at or iso(end - timedelta(minutes=CLOSE_BEFORE_MIN[market.code]))
    expires = expires or iso(start + timedelta(minutes=ORDER_TTL_MIN[market.code]))
    cur = conn.execute(
        "INSERT INTO orders (created, symbol, qty, trigger, entry, stop, target1, target2, expires, close_at, fx, risk_pln, parent_id, note)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            created or iso(now_utc()), symbol, qty, trigger, entry, stop, t1, t2,
            expires, close_at, fx, risk_pln, parent_id, note,
        ),
    )
    conn.commit()
    return cur.lastrowid


def cmd_place(conn, args):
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
        if code not in seen:
            seen[code] = index_filter(conn, code)
        res = seen[code]
        if not res.ok:
            print(f"{symbol}: filtr indeksu — {res.message}")
            continue
        allowed.append(symbol)
    if not allowed:
        return
    plans = [
        make_plan(conn, symbol, args.or_minutes, args.risk, ignore_earnings=args.bez_wynikow)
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
        note=args.note or f"ORB{args.or_minutes} siła {plan.strength}%",
    )
    print(
        f"Zlecenie #{oid}: {plan.symbol} {plan.qty} akcji, "
        f"{'wejście po' if immediate else 'kupno stop'} {plan.trigger}, "
        f"stop {plan.stop}, cele {plan.target1}/{plan.target2}, ryzyko {plan.risk_pln} zł"
    )


def cmd_order(conn, args):
    fx = args.fx if args.fx is not None else entry_fx(args.symbol)
    raw = args.entry if args.entry is not None else args.trigger
    risk = None
    if raw is not None:
        risk = round(costs.loss_at_stop_pln(market_of(args.symbol), raw, args.stop, args.qty, fx), 2)
    oid = insert_order(
        conn, args.symbol, args.qty, args.stop, args.t1, args.t2, trigger=args.trigger,
        entry=args.entry, expires=args.expires, close_at=args.close_at, fx=fx, risk_pln=risk,
        parent_id=args.parent, note=args.note, created=args.created,
    )
    print(f"Zlecenie #{oid} zapisane")


def evaluate(conn, order, final_only: bool = False):
    row = dict(order)
    market = market_of(row["symbol"])
    active_from = None
    if row["parent_id"]:
        parent = conn.execute("SELECT * FROM orders WHERE id=?", (row["parent_id"],)).fetchone()
        parent_result = evaluate(conn, parent, False)
        if parent_result is None or parent_result.stopped_at is None:
            if parent_result is not None and parent_result.status == "closed":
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
        done = res.status in ("closed", "expired", "cancelled") or (
            res.status == "pending" and now >= broker.utc(row["close_at"])
        )
        if not done:
            continue
        status = "expired" if res.status == "pending" else res.status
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
            if risk is None:
                buy = next((fill for fill in res.fills if fill.side == "buy"), None)
                if buy is not None:
                    computed = costs.initial_risk_pln(
                        market_of(row["symbol"]), buy.price, buy.fee, row["stop"], row["qty"], row["fx"],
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


def main(argv=None):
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
    parser = sub.add_parser("order")
    parser.add_argument("symbol")
    parser.add_argument("--qty", type=int, required=True)
    parser.add_argument("--trigger", type=float)
    parser.add_argument("--entry", type=float)
    parser.add_argument("--stop", type=float, required=True)
    parser.add_argument("--t1", type=float, required=True)
    parser.add_argument("--t2", type=float, required=True)
    parser.add_argument("--expires")
    parser.add_argument("--close-at")
    parser.add_argument("--fx", type=float)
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
    parser = sub.add_parser("weekly")
    parser.add_argument("--week", help="np. 2026-W50; domyślnie bieżący tydzień w Warszawie")
    parser.add_argument("--output")
    parser = sub.add_parser("ingest-json")
    parser.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    conn = db.connect(args.db)
    {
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
        "weekly": cmd_weekly,
        "ingest-json": cmd_ingest,
    }[args.cmd](conn, args)


if __name__ == "__main__":
    sys.exit(main())
