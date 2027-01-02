"""Counterfactual Engine — alternatywne decyzje (rozdz. 26).

Każde wykonanie z dziennika generuje scenariusze hipotetyczne zapisywane w OSOBNEJ bazie eksperymentów
(experiments.sqlite). Baza główna jest otwierana tylko do odczytu, więc przyszłe wyniki nie mogą zmienić
historycznych decyzji. Wynik scenariusza w horyzoncie h jest liczony dopiero, gdy h minął, na
najdokładniejszych dostępnych świecach; zbyt krótki horyzont przy braku świec minutowych jest oznaczany
`resolution_unavailable`, a nie przybliżany.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import db

HORIZONS = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "12h": 43200, "24h": 86400, "3d": 259200,
            "7d": 604800, "30d": 2592000}
BUY_SCENARIOS = {"delay_5m": 300, "delay_15m": 900, "delay_1h": 3600, "limit_-1%": 0.01, "limit_-3%": 0.03,
                 "no_buy": None}
SELL_SCENARIOS = {"hold": 1.0, "sell_25%": 0.75, "sell_50%": 0.5, "trailing_stop_5%": 0.05, "sell_1h_earlier": 3600,
                  "sell_4h_earlier": 14400}
ERROR_TYPES = {
    "delay_5m": "zakup za wcześnie (pośpiech)", "delay_15m": "zakup za wcześnie (pośpiech)",
    "delay_1h": "zakup za wcześnie (pośpiech)", "limit_-1%": "przepłacenie (brak zlecenia z limitem)",
    "limit_-3%": "przepłacenie (brak zlecenia z limitem)", "no_buy": "zbędny zakup",
    "hold": "sprzedaż za wcześnie", "sell_25%": "brak częściowej realizacji", "sell_50%": "brak częściowej realizacji",
    "trailing_stop_5%": "brak trailing stop", "sell_1h_earlier": "sprzedaż za późno",
    "sell_4h_earlier": "sprzedaż za późno",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS cf_base(fill_id TEXT PRIMARY KEY, strategy_id TEXT, symbol TEXT, ts INTEGER, side TEXT,
  qty REAL, price REAL, fee REAL, created_at TEXT);
CREATE TABLE IF NOT EXISTS cf_results(fill_id TEXT, scenario TEXT, horizon TEXT, actual_pnl REAL, scenario_pnl REAL,
  regret REAL, status TEXT, resolution TEXT, computed_at TEXT, PRIMARY KEY(fill_id, scenario, horizon));
CREATE TRIGGER IF NOT EXISTS cf_results_no_update BEFORE UPDATE ON cf_results
  BEGIN SELECT RAISE(ABORT, 'wyniki eksperymentów są tylko do dopisywania'); END;
"""


def connect(path: str | Path) -> sqlite3.Connection:
    c = sqlite3.connect(path, timeout=30)
    c.execute("PRAGMA recursive_triggers = ON")          # V2-K2
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


class PriceSource:
    """Ceny z najdokładniejszego dostępnego interwału."""

    def __init__(self, main, symbol: str, t0: int, t1: int):
        self.frames = {}
        for iv in ("1m", "5m", "15m", "1h"):
            f = pd.read_sql_query("SELECT ts, open, high, low, close FROM bars WHERE symbol=? AND interval=? AND "
                                  "ts BETWEEN ? AND ? ORDER BY ts", main, params=[symbol, iv, t0 - 86400, t1 + 3600])
            if len(f):
                self.frames[iv] = f.set_index("ts")
        self.step = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600}

    def best(self, t_from: int, need_step: int):
        for iv in ("1m", "5m", "15m", "1h"):
            f = self.frames.get(iv)
            if f is not None and self.step[iv] <= need_step and len(f) and f.index[0] <= t_from:
                return iv, f
        return None, None

    def price_at(self, t: int, need_step: int) -> tuple[float | None, str | None]:
        iv, f = self.best(t, need_step)
        if f is None:
            return None, None
        s = self.step[iv]
        prior = f[f.index + s <= t]  # świeca zamknięta przed t
        if not len(prior) or t - (prior.index[-1] + s) > s:
            return None, iv
        return float(prior["close"].iloc[-1]), iv

    def path(self, t0: int, t1: int, need_step: int):
        iv, f = self.best(t0, need_step)
        if f is None:
            return None, None
        return f[(f.index >= t0) & (f.index + self.step[iv] <= t1)], iv


def _trailing(path: pd.DataFrame, entry: float, trail: float) -> float:
    hi = entry
    for o, h, l, c in path[["open", "high", "low", "close"]].itertuples(index=False):
        stop = hi * (1 - trail)
        if l <= stop:
            return min(o, stop)
        hi = max(hi, h)
    return float(path["close"].iloc[-1]) if len(path) else entry


def run(main_db: str | Path, exp_db: str | Path, now: int | None = None, fee_bps: float = 10.0) -> dict:
    now = now or int(time.time())
    main = db.connect(main_db, readonly=True)
    exp = connect(exp_db)
    new = 0
    for r in main.execute("SELECT fill_id, strategy_id, symbol, ts, side, qty, price, fee FROM fills ORDER BY seq"):
        if not exp.execute("SELECT 1 FROM cf_base WHERE fill_id=?", (r["fill_id"],)).fetchone():
            exp.execute("INSERT INTO cf_base VALUES(?,?,?,?,?,?,?,?,?)", (*tuple(r), db.now_iso()))
            new += 1
    exp.commit()
    computed = 0
    for b in exp.execute("SELECT * FROM cf_base").fetchall():
        t0, p, q, side = int(b["ts"]), float(b["price"]), float(b["qty"]), b["side"]
        pending = [(sc, h) for sc in (BUY_SCENARIOS if side == "buy" else SELL_SCENARIOS) for h in HORIZONS
                   if not exp.execute("SELECT 1 FROM cf_results WHERE fill_id=? AND scenario=? AND horizon=?",
                                      (b["fill_id"], sc, h)).fetchone()]
        if not pending:
            continue
        src = PriceSource(main, b["symbol"], t0 - 14400, min(now, t0 + HORIZONS["30d"]))
        fee = fee_bps / 1e4

        def unavailable(fid, sc, h):
            exp.execute("INSERT INTO cf_results VALUES(?,?,?,?,?,?,?,?,?)",
                        (fid, sc, h, None, None, None, "resolution_unavailable", None, db.now_iso()))

        for sc, h in pending:
            sec = HORIZONS[h]
            if t0 + sec > now:
                continue  # horyzont jeszcze nie minął
            # Świeca godzinowa daje dokładną cenę w chwili t0+sec, gdy oba punkty leżą na granicy godziny.
            need = 3600 if sec >= 3600 and t0 % 3600 == 0 else max(60, min(3600, sec // 3))
            p_h, iv = src.price_at(t0 + sec, need)
            if p_h is None:
                if iv is None and sec < 3600:
                    unavailable(b["fill_id"], sc, h)
                continue
            if side == "buy":
                actual = q * (p_h - p) - q * p * fee
                if sc.startswith("delay"):
                    d = BUY_SCENARIOS[sc]
                    if d >= sec:
                        continue
                    p_d, iv_d = src.price_at(t0 + d, min(need, d))
                    if p_d is None:
                        if iv_d is None:  # brak świec dość dokładnych dla opóźnienia d
                            unavailable(b["fill_id"], sc, h)
                        continue
                    alt = q * (p_h - p_d) - q * p_d * fee
                elif sc.startswith("limit"):
                    path, _ = src.path(t0, t0 + sec, need)
                    lim = p * (1 - BUY_SCENARIOS[sc])
                    filled = path is not None and len(path) and float(path["low"].min()) <= lim
                    alt = q * (p_h - lim) - q * lim * fee if filled else 0.0
                else:
                    alt = 0.0
            else:
                actual = 0.0  # pozycja sprzedana: od momentu sprzedaży wynik się nie zmienia
                if sc in ("hold", "sell_25%", "sell_50%"):
                    kept = SELL_SCENARIOS[sc]
                    alt = kept * q * (p_h - p) - (kept * q * p_h * fee if sc == "hold" else 0.0)
                elif sc == "trailing_stop_5%":
                    path, _ = src.path(t0, t0 + sec, need)
                    if path is None or not len(path):
                        continue
                    alt = q * (_trailing(path, p, 0.05) - p)
                else:
                    d = SELL_SCENARIOS[sc]
                    p_e, _ = src.price_at(t0 - d, 3600)
                    if p_e is None:
                        continue
                    alt = q * (p_e - p)
            exp.execute("INSERT INTO cf_results VALUES(?,?,?,?,?,?,?,?,?)",
                        (b["fill_id"], sc, h, actual, alt, alt - actual, "done", iv, db.now_iso()))
            computed += 1
    exp.commit()
    return {"new_base": new, "computed": computed}


def error_costs(exp_db: str | Path, horizon: str = "24h", threshold_usd: float = 0.0) -> pd.DataFrame:
    """Które typy błędów kosztują najwięcej: dla każdego wykonania najlepsza alternatywa (największy żal)
    i suma żalu w USD per typ błędu."""
    exp = connect(exp_db)
    df = pd.read_sql_query("SELECT * FROM cf_results WHERE status='done' AND horizon=?", exp, params=[horizon])
    if df.empty:
        return pd.DataFrame(columns=["error_type", "count", "cost_usd", "avg_cost_usd"])
    best = df.loc[df.groupby("fill_id")["regret"].idxmax()]
    best = best[best["regret"] > threshold_usd].copy()
    best["error_type"] = best["scenario"].map(ERROR_TYPES)
    out = best.groupby("error_type").agg(count=("regret", "size"), cost_usd=("regret", "sum"),
                                         avg_cost_usd=("regret", "mean")).reset_index()
    return out.sort_values("cost_usd", ascending=False)


def scenario_summary(exp_db: str | Path) -> pd.DataFrame:
    exp = connect(exp_db)
    return pd.read_sql_query("SELECT scenario, horizon, COUNT(*) n, AVG(regret) avg_regret, SUM(regret) sum_regret, "
                             "SUM(status='resolution_unavailable') unavailable FROM cf_results GROUP BY 1,2", exp)
