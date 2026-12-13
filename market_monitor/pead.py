"""Strategia v5 — dryf po wynikach (PEAD), S&P 500 (hipoteza nr 3, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v5-pead.yaml.
Zaskoczenie EPS (Surprise %) i godzina raportu z Yahoo (`get_earnings_dates`), zapisywane w pamięci cache.db.

Bez zaglądania w przyszłość: sesja reakcji to pierwsza sesja, której otwarcie jest po publikacji (raport przed 9:30
czasu Nowego Jorku → ta sama sesja, inaczej następna; nieznana godzina 00:00 → następna). Luka i cena wejścia to
otwarcie sesji reakcji, ATR liczony do poprzedniej sesji, stop sprawdzany od minimum dnia wejścia.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum, proby
from .indicators import atr
from .research import PortfolioPolicy, benchmark, equal_weight_benchmark, metrics, simulate_portfolio
from .strategies import Cand, _min_stop

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v5-pead.yaml"
KEY = "pead"
NY = "America/New_York"

SCHEMA = """
CREATE TABLE IF NOT EXISTS earnings (
    symbol TEXT NOT NULL, ts TEXT NOT NULL, eps_est REAL, eps_rep REAL, surprise_pct REAL,
    PRIMARY KEY (symbol, ts)
);
CREATE TABLE IF NOT EXISTS earnings_fetch (symbol TEXT PRIMARY KEY, fetched_at TEXT NOT NULL, rows INTEGER NOT NULL);
"""


def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    return {"min_surprise_pct": float(s["min_surprise_pct"]), "min_gap_pct": float(s["min_gap_pct"]),
            "hold_sessions": int(s["hold_sessions"]), "stop_atr": float(s["stop_atr"]),
            "atr_period": int(s["atr_period"]), "max_positions": int(spec["portfolio"]["max_positions"]),
            "risk_pct": float(spec["portfolio"]["risk_pct"]), "key": spec.get("strategy_key", KEY)}


def policy_for(p: dict) -> PortfolioPolicy:
    return PortfolioPolicy(name=p.get("key", KEY), risk_pct=p["risk_pct"], max_positions=p["max_positions"])


# ------------------------------------------------------------------ dane: zaskoczenia EPS

def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)


def store(conn, symbol: str, df: pd.DataFrame) -> int:
    """Zapisuje raporty z wynikiem (Reported EPS nie puste). Indeks: czas publikacji ze strefą."""
    ensure_schema(conn)
    rows = []
    for ts, r in df.iterrows():
        rep = r.get("Reported EPS")
        if rep is None or pd.isna(rep):
            continue
        t = pd.Timestamp(ts)
        t = t.tz_localize(NY) if t.tzinfo is None else t.tz_convert(NY)
        sur = r.get("Surprise(%)")
        est = r.get("EPS Estimate")
        rows.append((symbol, t.isoformat(), None if pd.isna(est) else float(est), float(rep),
                     None if sur is None or pd.isna(sur) else float(sur)))
    conn.executemany("INSERT OR REPLACE INTO earnings VALUES (?,?,?,?,?)", rows)
    conn.execute("INSERT OR REPLACE INTO earnings_fetch VALUES (?,?,?)",
                 (symbol, datetime.now(timezone.utc).isoformat(timespec="seconds"), len(rows)))
    conn.commit()
    return len(rows)


def fetch(conn, symbols: list[str], progress=print, max_age_days: int = 7, pause: float = 0.4) -> dict:
    """Pobiera historię raportów z Yahoo (do 100 na spółkę). Pomija spółki pobrane w ostatnich `max_age_days`."""
    import yfinance as yf

    ensure_schema(conn)
    fresh = {r[0] for r in conn.execute("SELECT symbol FROM earnings_fetch WHERE fetched_at >= ?",
                                        ((pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=max_age_days)).isoformat(),))}
    todo = [s for s in symbols if s not in fresh]
    ok = fail = 0
    for k, s in enumerate(todo, 1):
        for attempt in range(3):
            try:
                df = yf.Ticker(s).get_earnings_dates(limit=100)
                store(conn, s, df if df is not None else pd.DataFrame())
                ok += 1
                break
            except Exception as e:                       # limit zapytań / brak danych — ponów z przerwą
                if attempt == 2:
                    fail += 1
                    progress(f"  {s}: brak raportów ({str(e)[:80]})")
                time.sleep(2 * (attempt + 1))
        if k % 50 == 0:
            progress(f"  raporty: {k}/{len(todo)}")
        time.sleep(pause)
    return {"pobrane": ok, "nieudane": fail, "z_pamieci": len(symbols) - len(todo)}


def load(conn, symbols: list[str]) -> dict[str, pd.DataFrame]:
    ensure_schema(conn)
    out = {}
    q = "SELECT ts, eps_est, eps_rep, surprise_pct FROM earnings WHERE symbol = ? ORDER BY ts"
    for s in symbols:
        rows = conn.execute(q, (s,)).fetchall()
        if rows:
            df = pd.DataFrame([tuple(r) for r in rows], columns=["ts", "eps_est", "eps_rep", "surprise_pct"])
            df["ts"] = pd.to_datetime(df["ts"], utc=True).dt.tz_convert(NY)
            out[s] = df
    return out


# ------------------------------------------------------------------ sygnały

def reaction_index(sessions: pd.DatetimeIndex, ts: pd.Timestamp) -> int | None:
    """Indeks pierwszej sesji, której otwarcie (9:30 NY) jest po publikacji raportu."""
    t = ts.tz_convert(NY) if ts.tzinfo else ts.tz_localize(NY)
    d = pd.Timestamp(t.date())
    known_premarket = (t.hour, t.minute) != (0, 0) and (t.hour, t.minute) < (9, 30)
    i = sessions.searchsorted(d, side="left" if known_premarket else "right")
    return int(i) if i < len(sessions) else None


def candidates(u: dict, earn: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
    out = []
    for sym, ev in earn.items():
        df = u["data"].get(sym)
        if df is None or len(df) < p["atr_period"] + 2:
            continue
        allowed = u["allowed"][sym]
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        scale = df["scale"].to_numpy(float) if "scale" in df else np.ones(len(df))
        a = atr(df, p["atr_period"]).to_numpy()
        for _, e in ev.iterrows():
            sur = e["surprise_pct"]
            if sur is None or pd.isna(sur) or sur <= p["min_surprise_pct"]:
                continue
            i = reaction_index(df.index, e["ts"])
            if i is None or i < 1 or not allowed[i] or not np.isfinite(a[i - 1]):
                continue
            gap = (o[i] / c[i - 1] - 1) * 100
            if gap <= p["min_gap_pct"]:
                continue
            entry = o[i]
            stop = _min_stop(entry, entry - p["stop_atr"] * a[i - 1], sym)
            last = i + p["hold_sessions"] - 1
            ex = None
            for k in range(i, min(last, len(df) - 1) + 1):
                if k > i and o[k] <= stop:
                    ex = (k, o[k], True, "stop (luka na otwarciu)")
                    break
                if l[k] <= stop:
                    ex = (k, stop, False, "stop")
                    break
            if ex is None and last < len(df):
                ex = (last, c[last], False, f"wyjście po {p['hold_sessions']} sesjach")
            day = df.index[i]
            if ex is None:
                out.append(Cand(p["key"], sym, day, day, float(entry), float(stop), None, None, False, "otwarta",
                                float(scale[i]), float(sur), dict(p)))
            else:
                k, px, at_open, why = ex
                out.append(Cand(p["key"], sym, day, day, float(entry), float(stop), df.index[k], float(px), at_open,
                                f"{why}; zaskoczenie {sur:+.1f}%, luka {gap:+.1f}%", float(scale[i]), float(sur),
                                dict(p)))
    return out


def gross_check(cands: list[Cand], start: pd.Timestamp) -> dict:
    """Średni zwrot transakcji przed kosztami (cena wejścia → wyjścia), bez ograniczeń portfela."""
    r = np.array([x.exit / x.entry - 1 for x in cands if x.exit is not None and x.entry_day >= start])
    return {"n": int(len(r)), "mean_pct": float(r.mean() * 100) if len(r) else None,
            "win_pct": float((r > 0).mean() * 100) if len(r) else None}


def open_counts(res, calendar: pd.DatetimeIndex, start: pd.Timestamp) -> pd.Series | None:
    """Liczba otwartych pozycji w każdej sesji (od wejścia do wyjścia włącznie)."""
    days = calendar[calendar >= start]
    if not len(days) or not res.trades:
        return None
    n = pd.Series(0, index=days)
    for t in res.trades:
        n[(days >= pd.Timestamp(t.entry_day)) & (days <= pd.Timestamp(t.exit_day))] += 1
    return n


def simulate(u: dict, earn: dict, p: dict, spec: dict, cache=None) -> momentum.MomentumRun:
    cands = candidates(u, earn, p)
    cal = u["calendar"]
    start = pd.Timestamp(spec["period"]["test_start"])
    end = cal[-1] + pd.Timedelta(days=1)
    capital = float(spec["portfolio"]["capital_pln"])
    res = simulate_portfolio(cands, u["closes"], cal, u["fx"], start, end, capital=capital, policy=policy_for(p))
    m = metrics(res, capital)
    run = momentum.MomentumRun("", p, m, yearly=momentum.yearly_returns(res.equity))
    if m.get("start"):
        b = benchmark("US", m["start"], m["end"], cache)
        run.spy_cagr = b["cagr_pct"] if b else None
        run.spy_dd = b["max_dd_pct"] if b else None
        run.ew_cagr = momentum.to_pln_cagr(equal_weight_benchmark(u, m["start"], m["end"]), u["fx"])
    run.dsr = proby.dsr_from_equity(res.equity, proby.n_dla(spec.get("id", "")))
    run.status, run.reasons = momentum.apply_aggressive_gate(m, spec["gate"], run.spy_cagr, run.ew_cagr, run.dsr)
    n = open_counts(res, cal, start)
    run.exposure = None if n is None else float((n > 0).mean())      # udział sesji z jakąkolwiek pozycją
    run.avg_positions = None if n is None else float(n.mean())
    run.gross = gross_check(cands, start)
    return run


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, fetch_missing: bool = True):
    from . import datastore, forward, research

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie S&P 500 (skład historyczny)…")
        u = research.load_market("US", cache)
        syms = sorted(u["data"])
        if fetch_missing:
            progress(f"Raporty kwartalne z Yahoo dla {len(syms)} spółek (pamięć 7 dni)…")
            progress(f"  {fetch(cache, syms, progress)}")
        earn = load(cache, syms)
        cov = {"spolki_z_raportami": len(earn), "spolki": len(syms),
               "pierwszy_raport": str(min(df["ts"].min() for df in earn.values()).date()) if earn else None}
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(u, earn, base, spec, cache)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            q = dict(base)
            q.update(v)
            progress(f"Odporność {v}…")
            r = simulate(u, earn, q, spec, cache)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
    finally:
        if own:
            cache.close()
    return main, rob, cov
