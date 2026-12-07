"""Wiersz poleceń monitora rynku.

Przykłady:
  python -m market_monitor init
  python -m market_monitor scan --market US
  python -m market_monitor filter
  python -m market_monitor plan DOCU S --or 15
  python -m market_monitor place DOCU --or 15          # plan + zlecenie, gdy warunki spełnione
  python -m market_monitor status
  python -m market_monitor settle
  python -m market_monitor report
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from . import broker, data, db
from .markets import market_of
from .scanner import DEFAULT_WATCHLIST, daily_metrics
from .strategy import orb_plan

RISK_PLN = 100.0
DAILY_LOSS_LIMIT = 200.0
MAX_TRADES_PER_DAY = 2
INDEX_FILTER = {"US": "QQQ", "GPW": "WIG20.WA"}
FILTER_PCT = -1.5
ORDER_TTL_MIN = {"US": 90, "GPW": 120}     # zlecenie wygasa po tylu minutach od otwarcia
CLOSE_BEFORE_MIN = {"US": 15, "GPW": 15}  # wymuszone zamknięcie tyle minut przed końcem sesji


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(ts) -> str:
    return pd.Timestamp(ts).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def watchlist(conn, market: str | None) -> list[str]:
    q = "SELECT symbol FROM watchlist" + (" WHERE market=?" if market else "")
    return [r[0] for r in conn.execute(q, (market,) if market else ())]


def refresh(conn, symbols: list[str], interval="5m", period="1d") -> None:
    df = data.fetch_bars(symbols, interval=interval, period=period)
    db.upsert_bars(conn, df)


def prev_close(conn, symbol: str, session_day) -> float:
    refresh(conn, [symbol], "1d", "10d")
    d = db.load_bars(conn, symbol, "1d")
    # Świece dzienne z Yahoo mają datę sesji o 00:00 UTC, więc porównujemy samą datę.
    d = d[[ts.date() < session_day for ts in d.index]]
    if d.empty:                      # np. WIG20.WA: Yahoo trzyma tylko bieżącą sesję
        import yfinance as yf

        return float(yf.Ticker(symbol).fast_info["previousClose"])
    return float(d["close"].iloc[-1])


def session_day(symbol: str):
    return now_utc().astimezone(ZoneInfo(market_of(symbol).tz)).date()


# ---------------------------------------------------------------- komendy

def cmd_init(conn, args):
    for market, syms in DEFAULT_WATCHLIST.items():
        conn.executemany("INSERT OR IGNORE INTO watchlist (symbol, market) VALUES (?,?)", [(s, market) for s in syms])
    conn.commit()
    print(f"Baza gotowa: {db.DEFAULT_DB}. Lista obserwowanych: {len(watchlist(conn, None))} spółek. Saldo: {db.balance(conn):.2f} zł")


def cmd_watch(conn, args):
    for s in args.symbols:
        conn.execute("INSERT OR REPLACE INTO watchlist (symbol, market, note) VALUES (?,?,?)",
                     (s, market_of(s).code, args.note))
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
    for s in syms:
        m = daily_metrics(db.load_bars(conn, s, "1d"))
        if m is None:
            continue
        conn.execute("INSERT OR REPLACE INTO scans VALUES (?,?,?,?)", (ts, s, json.dumps(m), m["score"]))
        rows.append({"symbol": s, **m})
    conn.commit()
    if not rows:
        print("Brak danych")
        return
    df = pd.DataFrame(rows).sort_values("score", ascending=False)
    cols = ["symbol", "last", "chg_1d", "chg_5d", "chg_21d", "rsi14", "relvol", "from_52w_high",
            "trend_template", "turnover_m", "score", "setup"]
    print(df[cols].head(args.top).to_string(index=False))


def index_filter(conn, market: str) -> tuple[bool, float | None]:
    sym = INDEX_FILTER[market]
    try:
        day = session_day(sym)
        pc = prev_close(conn, sym, day)          # odświeża też świece dzienne
        d = db.load_bars(conn, sym, "1d")
        today = d[[ts.date() == day for ts in d.index]]
        if today.empty:                          # brak sesji dzisiaj (święto, weekend)
            return True, 0.0
        chg = (float(today["close"].iloc[-1]) / pc - 1) * 100
        return chg > FILTER_PCT, round(chg, 2)
    except Exception:
        return True, None


def cmd_filter(conn, args):
    for market in ("GPW", "US"):
        ok, chg = index_filter(conn, market)
        print(f"{market}: {INDEX_FILTER[market]} {chg if chg is not None else '?'}% → "
              f"{'handel dozwolony' if ok else 'BLOKADA nowych pozycji na kupno'}")


def make_plan(conn, symbol: str, or_minutes: int, risk_pln: float):
    mkt = market_of(symbol)
    day = session_day(symbol)
    start, _ = mkt.session_bounds(day)
    refresh(conn, [symbol], "5m", "1d")
    bars = db.load_bars(conn, symbol, "5m", start=iso(start))
    fx = data.fx_rate() if mkt.currency == "USD" else 1.0
    cap = db.balance(conn)
    plan = orb_plan(symbol, bars, mkt, pd.Timestamp(start), prev_close(conn, symbol, day),
                    or_minutes, risk_pln, cap, fx)
    db.add_signal(conn, iso(now_utc()), symbol, f"orb{or_minutes}", plan.ok, plan.to_dict())
    return plan, fx


def cmd_plan(conn, args):
    plans = []
    for s in args.symbols:
        plan, _ = make_plan(conn, s, args.or_minutes, args.risk)
        plans.append(plan)
    for p in sorted(plans, key=lambda p: (p.ok, p.strength), reverse=True):
        flag = "✅" if p.ok else "❌"
        print(f"{flag} {p.symbol}: kurs {p.last} VWAP {p.vwap} zakres {p.or_low}–{p.or_high} siła {p.strength}%")
        print(f"   wejście {p.trigger} stop {p.stop} cele {p.target1}/{p.target2} akcje {p.qty} ryzyko {p.risk_pln} zł")
        print("   " + "; ".join(p.reasons))


def trades_today(conn) -> int:
    day = now_utc().strftime("%Y-%m-%d")
    return conn.execute("SELECT COUNT(*) FROM orders WHERE created LIKE ? AND status!='cancelled' AND parent_id IS NULL",
                        (day + "%",)).fetchone()[0]


def loss_today(conn) -> float:
    day = now_utc().strftime("%Y-%m-%d")
    v = conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger WHERE order_id IS NOT NULL AND ts LIKE ?",
                     (day + "%",)).fetchone()[0]
    return -min(0.0, float(v))


def insert_order(conn, symbol, qty, stop, t1, t2, trigger=None, entry=None, expires=None, close_at=None,
                 fx=1.0, parent_id=None, note=None, created=None) -> int:
    mkt = market_of(symbol)
    day = session_day(symbol)
    start, end = mkt.session_bounds(day)
    close_at = close_at or iso(end - timedelta(minutes=CLOSE_BEFORE_MIN[mkt.code]))
    expires = expires or iso(start + timedelta(minutes=ORDER_TTL_MIN[mkt.code]))
    cur = conn.execute(
        "INSERT INTO orders (created, symbol, qty, trigger, entry, stop, target1, target2, expires, close_at, fx, parent_id, note)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (created or iso(now_utc()), symbol, qty, trigger, entry, stop, t1, t2, expires, close_at, fx, parent_id, note),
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
    ok_idx, chg = index_filter(conn, market_of(args.symbols[0]).code)
    if not ok_idx:
        print(f"Filtr indeksu: {chg}% → brak nowych pozycji.")
        return
    plans = [make_plan(conn, s, args.or_minutes, args.risk) for s in args.symbols]
    good = sorted([pf for pf in plans if pf[0].ok], key=lambda pf: pf[0].strength, reverse=True)
    if not good:
        print("Żaden kandydat nie spełnia warunków:")
        for p, _ in plans:
            print(f"  {p.symbol}: " + "; ".join(p.reasons))
        return
    p, fx = good[0]
    immediate = p.last is not None and p.trigger is not None and p.trigger <= p.last
    oid = insert_order(conn, p.symbol, p.qty, p.stop, p.target1, p.target2,
                       trigger=None if immediate else p.trigger, entry=p.trigger if immediate else None,
                       fx=fx, note=args.note or f"ORB{args.or_minutes} siła {p.strength}%")
    print(f"Zlecenie #{oid}: {p.symbol} {p.qty} akcji, {'wejście po' if immediate else 'kupno stop'} {p.trigger}, "
          f"stop {p.stop}, cele {p.target1}/{p.target2}, ryzyko {p.risk_pln} zł")


def cmd_order(conn, args):
    fx = args.fx or (data.fx_rate() if market_of(args.symbol).currency == "USD" else 1.0)
    oid = insert_order(conn, args.symbol, args.qty, args.stop, args.t1, args.t2, trigger=args.trigger,
                       entry=args.entry, expires=args.expires, close_at=args.close_at, fx=fx,
                       parent_id=args.parent, note=args.note, created=args.created)
    print(f"Zlecenie #{oid} zapisane")


def evaluate(conn, order, final_only: bool = False):
    o = dict(order)
    mkt = market_of(o["symbol"])
    active_from = None
    if o["parent_id"]:
        parent = conn.execute("SELECT * FROM orders WHERE id=?", (o["parent_id"],)).fetchone()
        pres = evaluate(conn, parent, False)
        if pres is None or pres.stopped_at is None:
            if pres is not None and pres.status == "closed":
                return broker.Result(status="cancelled")
            return broker.Result(status="pending")
        if o["expires"] and pres.stopped_at >= broker.utc(o["expires"]):
            return broker.Result(status="cancelled")
        active_from = pres.stopped_at + pd.Timedelta(minutes=5)
    bars = db.load_bars(conn, o["symbol"], "5m", start=o["created"][:10])
    return broker.simulate(o, bars, mkt, active_from=active_from)


def open_orders(conn):
    return conn.execute("SELECT * FROM orders WHERE status IN ('open') ORDER BY id").fetchall()


def cmd_status(conn, args):
    rows = open_orders(conn)
    if not rows:
        print("Brak otwartych zleceń.")
    refresh(conn, sorted({r["symbol"] for r in rows}) or ["QQQ"], "5m", "1d")
    for r in rows:
        res = evaluate(conn, r, False)
        pnl = res.unrealized_ccy() * r["fx"]
        fills = ", ".join(f"{f.reason} {f.qty}@{f.price:.2f}" for f in res.fills) or "—"
        print(f"#{r['id']} {r['symbol']}: {res.status}; kurs {res.last_price}; transakcje: {fills}; wynik {pnl:+.2f} zł")
    print(f"Saldo zrealizowane: {db.balance(conn):.2f} zł")


def cmd_settle(conn, args):
    rows = open_orders(conn)
    refresh(conn, sorted({r["symbol"] for r in rows}) or ["QQQ"], "5m", "5d")
    now = pd.Timestamp(now_utc())
    for r in rows:
        res = evaluate(conn, r, True)
        done = res.status in ("closed", "expired", "cancelled") or (
            res.status == "pending" and now >= broker.utc(r["close_at"]))
        if not done:
            continue
        status = "expired" if res.status == "pending" else res.status
        for f in res.fills:
            conn.execute("INSERT INTO fills (order_id, ts, side, qty, price, reason, fee) VALUES (?,?,?,?,?,?,?)",
                         (r["id"], iso(f.ts), f.side, f.qty, f.price, f.reason, f.fee))
        pnl = round(res.pnl_ccy() * r["fx"], 2)
        if res.fills:
            conn.execute("INSERT INTO ledger (ts, order_id, amount, note) VALUES (?,?,?,?)",
                         (iso(res.fills[-1].ts), r["id"], pnl, f"{r['symbol']} {status}"))
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, r["id"]))
        conn.commit()
        print(f"#{r['id']} {r['symbol']} → {status}, wynik netto {pnl:+.2f} zł")
    print(f"Saldo: {db.balance(conn):.2f} zł")


def cmd_report(conn, args):
    print(f"Saldo: {db.balance(conn):.2f} zł")
    df = pd.read_sql_query(
        "SELECT o.id, o.created, o.symbol, o.qty, o.status, l.amount AS pnl_pln FROM orders o "
        "LEFT JOIN ledger l ON l.order_id=o.id ORDER BY o.id", conn)
    print(df.to_string(index=False) if not df.empty else "Brak zleceń")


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
    p = sub.add_parser("watch"); p.add_argument("symbols", nargs="+"); p.add_argument("--note")
    p = sub.add_parser("fetch"); p.add_argument("symbols", nargs="*"); p.add_argument("--market")
    p.add_argument("--interval", default="5m"); p.add_argument("--period", default="1d")
    p = sub.add_parser("scan"); p.add_argument("symbols", nargs="*"); p.add_argument("--market"); p.add_argument("--top", type=int, default=15)
    sub.add_parser("filter")
    for name in ("plan", "place"):
        p = sub.add_parser(name); p.add_argument("symbols", nargs="+")
        p.add_argument("--or", dest="or_minutes", type=int, default=15)
        p.add_argument("--risk", type=float, default=RISK_PLN); p.add_argument("--note")
    p = sub.add_parser("order"); p.add_argument("symbol"); p.add_argument("--qty", type=int, required=True)
    p.add_argument("--trigger", type=float); p.add_argument("--entry", type=float)
    p.add_argument("--stop", type=float, required=True); p.add_argument("--t1", type=float, required=True)
    p.add_argument("--t2", type=float, required=True); p.add_argument("--expires"); p.add_argument("--close-at")
    p.add_argument("--fx", type=float); p.add_argument("--parent", type=int); p.add_argument("--note")
    p.add_argument("--created")
    sub.add_parser("status"); sub.add_parser("settle"); sub.add_parser("report")
    p = sub.add_parser("ingest-json"); p.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    conn = db.connect(args.db)
    {
        "init": cmd_init, "watch": cmd_watch, "fetch": cmd_fetch, "scan": cmd_scan, "filter": cmd_filter,
        "plan": cmd_plan, "place": cmd_place, "order": cmd_order, "status": cmd_status,
        "settle": cmd_settle, "report": cmd_report, "ingest-json": cmd_ingest,
    }[args.cmd](conn, args)


if __name__ == "__main__":
    sys.exit(main())
