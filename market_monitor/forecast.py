"""Prognozy na żywo, ich rozliczanie i papierowy portfel prognoz (trzecia pula 10 000 zł).

- `predict`: ranking spółek z listy na 20 sesji (aktywną metodą: momentum 12-1 albo model), zapis do `predictions`,
  rozliczenie prognoz starszych niż 20 sesji w `prediction_scores` (IC i przewaga 5 najwyżej ocenionych);
- `predict-book`: co 20 sesji kupno po równo 5 najwyżej ocenionych spółek na następnym otwarciu
  (decyzja ze znacznikiem czasu, bez wpisywania wstecz), sprzedaż tych, które wypadły z piątki.
Metodę wybiera uczenie (`learn`): model zastępuje momentum tylko przy wyraźnie lepszym IC w walk-forward.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import db
from .markets import commission, market_of, slippage
from .swing import _fx_on, in_time, load_daily

RANKER_KEY = "forecast_ranker"          # "momentum" albo "model"
DEFAULT_RANKER = "momentum"
BOOK_KEY = "forecast_book"
BOOK_CAPITAL = 10_000.0
REBALANCE_SESSIONS = 20

SCHEMA = """
CREATE TABLE IF NOT EXISTS predictions (
    made_at TEXT NOT NULL, asof TEXT NOT NULL, ranker TEXT NOT NULL, symbol TEXT NOT NULL,
    score REAL NOT NULL, rank INTEGER NOT NULL,
    PRIMARY KEY (asof, ranker, symbol)
);
CREATE TABLE IF NOT EXISTS prediction_scores (
    asof TEXT NOT NULL, ranker TEXT NOT NULL, n INTEGER NOT NULL, ic REAL, top_excess REAL,
    evaluated TEXT NOT NULL, PRIMARY KEY (asof, ranker)
);
CREATE TABLE IF NOT EXISTS forecast_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, symbol TEXT NOT NULL, side TEXT NOT NULL,
    qty INTEGER NOT NULL, price REAL NOT NULL, value_pln REAL NOT NULL, pnl_pln REAL, decided_at TEXT
);
CREATE TABLE IF NOT EXISTS forecast_equity (
    day TEXT PRIMARY KEY, equity REAL NOT NULL, cash REAL NOT NULL, positions INTEGER NOT NULL
);
"""


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def active_ranker(conn) -> str:
    return db.get_setting(conn, RANKER_KEY, DEFAULT_RANKER)


# ---------------------------------------------------------------- rankingi

def momentum_scores(panel: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    latest = panel[panel["date"] <= asof].sort_values("date").groupby("symbol").tail(1)
    latest = latest[latest["date"] >= asof - pd.Timedelta(days=5)].copy()
    latest["score"] = latest["mom_12_1"]
    return latest.sort_values("score", ascending=False)


def model_scores(panel: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    from .predict import predict_today

    out = predict_today(panel, asof)
    out["score"] = out["pred"]
    return out


def rank(panel: pd.DataFrame, ranker: str, asof: pd.Timestamp | None = None) -> pd.DataFrame:
    asof = asof or panel["date"].max()
    return (model_scores if ranker == "model" else momentum_scores)(panel, asof)


def record(conn, ranked: pd.DataFrame, ranker: str, now: datetime) -> str:
    ensure_schema(conn)
    asof = str(ranked["date"].max().date())
    for i, row in enumerate(ranked.itertuples(), start=1):
        conn.execute("INSERT OR REPLACE INTO predictions VALUES (?,?,?,?,?,?)",
                     (iso(now), asof, ranker, row.symbol, float(row.score), i))
    conn.commit()
    return asof


def evaluate_matured(conn, panel: pd.DataFrame, now: datetime) -> list[dict]:
    """Rozlicza prognozy, dla których minęło 20 sesji: IC rang i przewaga piątki nad średnią listy."""
    ensure_schema(conn)
    fwd = panel.set_index(["date", "symbol"])["fwd"]
    done = {(r["asof"], r["ranker"]) for r in conn.execute("SELECT asof, ranker FROM prediction_scores")}
    out = []
    for (asof, ranker), grp in pd.read_sql_query("SELECT * FROM predictions", conn).groupby(["asof", "ranker"]):
        if (asof, ranker) in done:
            continue
        realized = []
        for r in grp.itertuples():
            key = (pd.Timestamp(asof), r.symbol)
            val = fwd.get(key, np.nan) if key in fwd.index else np.nan
            realized.append(val)
        g = grp.assign(fwd=realized).dropna(subset=["fwd"])
        if len(g) < max(3, int(0.6 * len(grp))):
            continue                     # wynik jeszcze nieznany (mniej niż 20 sesji)
        ic = float(g["score"].corr(g["fwd"], method="spearman"))
        top = float(g.nsmallest(5, "rank")["fwd"].mean() - g["fwd"].mean())
        conn.execute("INSERT INTO prediction_scores VALUES (?,?,?,?,?,?)", (asof, ranker, len(g), ic, top, iso(now)))
        out.append({"asof": asof, "ranker": ranker, "n": len(g), "ic": ic, "top_excess": top})
    conn.commit()
    return out


def live_scoreboard(conn) -> dict:
    ensure_schema(conn)
    res = {}
    for ranker in ("momentum", "model"):
        rows = conn.execute("SELECT ic, top_excess FROM prediction_scores WHERE ranker=?", (ranker,)).fetchall()
        if rows:
            ics = [r["ic"] for r in rows if r["ic"] is not None]
            res[ranker] = {"n": len(rows), "ic_mean": float(np.mean(ics)) if ics else None,
                           "top_excess_mean": float(np.mean([r["top_excess"] for r in rows]))}
    return res


# ---------------------------------------------------------------- portfel prognoz

def _load_book(conn) -> dict:
    raw = db.get_setting(conn, BOOK_KEY)
    return json.loads(raw) if raw else {"cash": BOOK_CAPITAL, "holdings": {}, "pending": None,
                                        "sessions_since": None, "last_done": None, "last_close": {}}


def _save_book(conn, book: dict) -> None:
    db.set_setting(conn, BOOK_KEY, json.dumps(book, ensure_ascii=False, default=str))


def book_equity(book: dict, day, fx) -> float:
    return book["cash"] + sum(h["qty"] * book["last_close"].get(s, h["entry"]) * _fx_on(fx, day, s)
                              for s, h in book["holdings"].items())


def run_book(conn, raw: dict[str, pd.DataFrame], fx: pd.Series | None, ranked: pd.DataFrame | None,
             now: datetime, session_complete, next_session_not_started) -> list[str]:
    """Jeden przebieg portfela prognoz. `ranked`: bieżący ranking (decyzja o wymianie, gdy przyszła pora)."""
    ensure_schema(conn)
    book, now_s, events = _load_book(conn), iso(now), []
    days = sorted({ts for s, df in raw.items() for ts in df.index
                   if session_complete(s, ts.date(), now) and (book["last_done"] is None or str(ts.date()) > book["last_done"])})
    if book["last_done"] is None and days:
        days = days[-1:]                  # pierwszy przebieg: bez historii
    for ts in days:
        day = ts.date()
        today = {s: df.loc[ts] for s, df in raw.items() if ts in df.index and session_complete(s, day, now)}
        pend = book["pending"]
        if pend and all(in_time(pend["made"], s, day) for s in today):
            target = set(pend["target"])
            # najpierw sprzedaż tych, które wypadły z piątki, potem kupno brakujących
            for sym in [s for s in list(book["holdings"]) if s not in target and s in today]:
                h = book["holdings"].pop(sym)
                m = market_of(sym)
                fill = float(today[sym]["open"]) - slippage(m)
                val = (fill * h["qty"] - commission(m, fill * h["qty"])) * _fx_on(fx, day, sym)
                book["cash"] += val
                pnl = val - h["cost"]
                conn.execute("INSERT INTO forecast_trades (day, symbol, side, qty, price, value_pln, pnl_pln, decided_at)"
                             " VALUES (?,?,?,?,?,?,?,?)", (str(day), sym, "sell", h["qty"], fill, val, pnl, pend["made"]))
                events.append(f"{day} {sym}: sprzedaż {h['qty']} szt. po {fill:.2f}, {pnl:+.2f} zł")
            attempted = set(pend.setdefault("attempted", []))
            for sym in [s for s in pend["target"] if s not in book["holdings"] and s in today and s not in attempted]:
                pend["attempted"].append(sym)
                m = market_of(sym)
                fxe = _fx_on(fx, day, sym)
                fill = float(today[sym]["open"]) + slippage(m)
                per = pend["slot_pln"]
                qty = int(per / (fill * fxe * (1 + (0.0039 if m.code == "GPW" else 0.001))))
                while qty > 0 and (fill * qty + commission(m, fill * qty)) * fxe > book["cash"]:
                    qty -= 1
                if qty < 1:
                    events.append(f"{day} {sym}: kupno pominięte (za mało gotówki na 1 akcję)")
                    continue
                cost = (fill * qty + commission(m, fill * qty)) * fxe
                book["cash"] -= cost
                book["holdings"][sym] = {"qty": qty, "entry": fill, "entry_date": str(day), "cost": cost}
                conn.execute("INSERT INTO forecast_trades (day, symbol, side, qty, price, value_pln, pnl_pln, decided_at)"
                             " VALUES (?,?,?,?,?,?,?,?)", (str(day), sym, "buy", qty, fill, cost, None, pend["made"]))
                events.append(f"{day} {sym}: kupno {qty} szt. po {fill:.2f}")
            bought_or_tried = all(s in book["holdings"] or s in pend["attempted"] or s not in raw for s in target)
            sold = all(s in target for s in book["holdings"])
            if bought_or_tried and sold:
                book["pending"] = None
                book["sessions_since"] = 0
        for sym, row in today.items():
            book["last_close"][sym] = float(row["close"])
        if book["sessions_since"] is not None:
            book["sessions_since"] += 1
        book["last_done"] = str(day)
        eq = book_equity(book, day, fx)
        conn.execute("INSERT OR REPLACE INTO forecast_equity VALUES (?,?,?,?)",
                     (str(day), eq, book["cash"], len(book["holdings"])))

    # decyzja o wymianie: pierwszy raz albo po 20 sesjach, tylko gdy następna sesja jeszcze się nie zaczęła
    due = book["pending"] is None and (book["sessions_since"] is None or book["sessions_since"] >= REBALANCE_SESSIONS)
    if due and ranked is not None and len(ranked) and days:
        asof = ranked["date"].max()
        fresh = all(next_session_not_started(s, asof.date(), now) for s in ranked.head(5)["symbol"])
        if fresh:
            target = list(ranked.head(5)["symbol"])
            eq = book_equity(book, days[-1].date(), fx)
            book["pending"] = {"made": now_s, "target": target, "slot_pln": eq / 5, "asof": str(asof.date())}
            events.append(f"Nowa piątka na następne otwarcie: {', '.join(target)} (po ok. {eq / 5:,.0f} zł)")
    _save_book(conn, book)
    conn.commit()
    return events


def book_status(conn) -> dict:
    ensure_schema(conn)
    book = _load_book(conn)
    eq = conn.execute("SELECT day, equity FROM forecast_equity ORDER BY day DESC LIMIT 1").fetchone()
    return {"equity": eq["equity"] if eq else BOOK_CAPITAL, "day": eq["day"] if eq else None,
            "holdings": book["holdings"], "pending": book["pending"], "cash": book["cash"],
            "sessions_since": book["sessions_since"]}
