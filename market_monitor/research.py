"""Badanie strategii: portfel na kandydatach, metryki, Monte Carlo, walk-forward, bramka, zapis i raport.

Uczciwość:
- kandydaci powstają bez wiedzy o przyszłości (strategies.py); portfel bierze ich w kolejności czasu,
  wielkość pozycji z kapitału na zamknięciu poprzedniej sesji (ryzyko % kapitału);
- koszty: GPW 0,39% (min. 5 zł) w każdą stronę; USA 0,1% + 0,02 USD/akcję w każdą stronę, liczone od ceny
  faktycznie notowanej w tamtym dniu (cofnięta korekta splitów), wynik w PLN po kursie z dnia;
- każde wejście musi przejść próg 0,8 R netto przy 1R i minimalną odległość stopu rynku;
- walk-forward: parametry wybierane tylko na oknie optymalizacji (transakcje zamknięte przed jego końcem),
  sprawdzane na następnym oknie; okno, w którym najlepszy parametr nie ma dodatniego wyniku, nie handluje;
- USA: historyczny skład S&P 500 (spółka kupowana tylko, gdy była w indeksie) — survivorship bias
  ograniczony do spółek, których Yahoo już nie notuje (raportowane jako pokrycie).
"""
from __future__ import annotations

import json
import logging
import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .costs import loss_at_stop_pln, t1_net_ratio
from .markets import commission, market_of, slippage
from .strategies import DAILY, STRATEGIES, Cand

log = logging.getLogger(__name__)

APPROVED_KEY = "approved_strategies"
SCHEMA = """
CREATE TABLE IF NOT EXISTS research_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, strategy TEXT NOT NULL, market TEXT NOT NULL,
    status TEXT NOT NULL, reasons TEXT NOT NULL, metrics TEXT NOT NULL, windows TEXT NOT NULL, notes TEXT
);
"""


# ------------------------------------------------------------------ portfel

@dataclass
class ClosedTrade:
    strategy: str
    symbol: str
    signal_day: str
    entry_day: str
    exit_day: str
    qty: int
    entry: float            # cena notowana z poślizgiem
    exit: float
    risk_pln: float
    pnl_pln: float
    r: float
    reason: str


@dataclass
class PortfolioResult:
    trades: list[ClosedTrade]
    equity: pd.Series
    skipped: Counter = field(default_factory=Counter)
    open_positions: int = 0


def _size(market, entry: float, stop: float, risk_pln: float, cash: float, fx: float) -> tuple[int, str | None]:
    """Największa liczba akcji z ryzykiem (strata na stopie z kosztami) ≤ risk_pln i kosztem ≤ gotówka."""
    per = (entry - stop + 2 * slippage(market)) * fx
    if per <= 0:
        return 0, "stop nad wejściem"
    qty = int(risk_pln / per)
    while qty > 0 and loss_at_stop_pln(market, entry, stop, qty, fx) > risk_pln:
        qty -= max(1, qty // 50)
    fill = entry + slippage(market)
    while qty > 0 and (fill * qty + commission(market, fill * qty)) * fx > cash:
        qty -= max(1, qty // 50)
    if qty < 1:
        return 0, "za mało kapitału na 1 akcję przy tym ryzyku"
    if t1_net_ratio(market, entry, stop, entry + (entry - stop), qty, fx) < config.MIN_NET_R_AT_1R:
        return 0, f"zysk netto przy 1R < {config.MIN_NET_R_AT_1R} R (koszty)"
    return qty, None


def simulate_portfolio(cands: list[Cand], closes: dict[str, pd.Series], calendar: pd.DatetimeIndex,
                       fx: pd.Series | None, start: pd.Timestamp, end: pd.Timestamp,
                       capital: float = config.CAPITAL, risk_pct: float | None = None,
                       max_positions: int = config.MAX_POSITIONS) -> PortfolioResult:
    """Portfel na kandydatach z wejściem w [start, end). Pozycje otwarte na końcu: wycena, bez zamknięcia."""
    days = calendar[(calendar >= start) & (calendar < end)]
    fxd = (fx.reindex(fx.index.union(days)).ffill().reindex(days) if fx is not None else
           pd.Series(config.FX_FALLBACK, index=days)).fillna(config.FX_FALLBACK)
    by_entry: dict[pd.Timestamp, list[Cand]] = defaultdict(list)
    for c in cands:
        if start <= c.entry_day < end:
            by_entry[c.entry_day].append(c)
    cash, eq_prev = capital, capital
    pos: dict[str, dict] = {}
    trades: list[ClosedTrade] = []
    skipped: Counter = Counter()
    equity = {}

    def close(sym: str, d: pd.Timestamp, f: float) -> None:
        nonlocal cash
        p = pos.pop(sym)
        c: Cand = p["c"]
        m = market_of(sym)
        rate = f if m.currency == "USD" else 1.0
        px = p["real_entry"] * (c.exit / c.entry) - slippage(m)
        proceeds = (px * p["qty"] - commission(m, max(px, 0.0) * p["qty"])) * rate
        cash += proceeds
        pnl = proceeds - p["cost"]
        trades.append(ClosedTrade(c.strategy, sym, str(c.signal_day.date()), str(c.entry_day.date()), str(d.date()),
                                  p["qty"], p["fill"], px, p["risk"], pnl, pnl / p["risk"], c.reason))

    for d in days:
        f = float(fxd.loc[d])
        for sym in [s for s, p in pos.items() if p["c"].exit_day == d and p["c"].exit_at_open]:
            close(sym, d, f)
        for c in sorted(by_entry.get(d, ()), key=lambda x: -x.rank):
            if c.symbol in pos:
                skipped["spółka już w portfelu"] += 1
                continue
            if len(pos) >= max_positions:
                skipped["brak wolnego miejsca"] += 1
                continue
            m = market_of(c.symbol)
            rate = f if m.currency == "USD" else 1.0
            real_entry, real_stop = c.entry * c.scale, c.stop * c.scale
            rp = risk_pct if risk_pct is not None else config.RISK_PCT_BY_MARKET[m.code]
            qty, why = _size(m, real_entry, real_stop, eq_prev * rp, cash, rate)
            if why:
                skipped[why] += 1
                continue
            fill = real_entry + slippage(m)
            cost = (fill * qty + commission(m, fill * qty)) * rate
            cash -= cost
            pos[c.symbol] = {"c": c, "qty": qty, "real_entry": real_entry, "fill": fill, "cost": cost,
                             "risk": loss_at_stop_pln(m, real_entry, real_stop, qty, rate), "rel": 1.0}
        for sym in [s for s, p in pos.items() if p["c"].exit_day == d and not p["c"].exit_at_open]:
            close(sym, d, f)
        value = 0.0
        for sym, p in pos.items():
            px = closes[sym].get(d) if sym in closes else None
            if px is not None and np.isfinite(px):
                p["rel"] = float(px) / p["c"].entry
            rate = f if market_of(sym).currency == "USD" else 1.0
            value += p["qty"] * p["real_entry"] * p["rel"] * rate
        equity[d] = cash + value
        eq_prev = equity[d]
    return PortfolioResult(trades, pd.Series(equity, dtype=float), skipped, len(pos))


# ------------------------------------------------------------------ metryki

def max_drawdown_pct(equity: pd.Series) -> float:
    if equity.empty:
        return 0.0
    return float(max(0.0, -(equity / equity.cummax() - 1).min() * 100))


def longest_losing_streak(rs: list[float]) -> int:
    best = cur = 0
    for r in rs:
        cur = cur + 1 if r <= 0 else 0
        best = max(best, cur)
    return best


def monte_carlo_dd(rs: list[float], risk_pct: float = config.RISK_PCT, runs: int = config.MC_RUNS,
                   seed: int = 7) -> dict:
    """Obsunięcie przy losowej kolejności (losowanie ze zwracaniem) — percentyle 5/50/95, w %."""
    if len(rs) < 2:
        return {"p5": None, "p50": None, "p95": None}
    rng = np.random.default_rng(seed)
    sample = rng.choice(np.asarray(rs, float), size=(runs, len(rs)), replace=True)
    curve = np.cumprod(1 + sample * risk_pct, axis=1)
    curve = np.concatenate([np.ones((runs, 1)), curve], axis=1)
    dd = (1 - curve / np.maximum.accumulate(curve, axis=1)).max(axis=1) * 100
    p5, p50, p95 = np.percentile(dd, [5, 50, 95])
    return {"p5": float(p5), "p50": float(p50), "p95": float(p95)}


def _risk_of(res: PortfolioResult) -> float:
    if res.trades and market_of(res.trades[0].symbol).code == "GPW":
        return config.RISK_PCT_BY_MARKET["GPW"]
    return config.RISK_PCT_BY_MARKET["US"]


def metrics(res: PortfolioResult, capital: float = config.CAPITAL, risk_pct: float | None = None) -> dict:
    rs = [t.r for t in res.trades]
    pnl = [t.pnl_pln for t in res.trades]
    n = len(rs)
    gains, losses = sum(p for p in pnl if p > 0), -sum(p for p in pnl if p <= 0)
    eq = res.equity
    rets = eq.pct_change().dropna()
    years = max((eq.index[-1] - eq.index[0]).days / 365.25, 1e-9) if len(eq) > 1 else None
    return {
        "trades": n,
        "win_rate_pct": 100.0 * sum(r > 0 for r in rs) / n if n else None,
        "avg_r": float(np.mean(rs)) if n else None,
        "expectancy_r": float(np.mean(rs)) if n else None,
        "expectancy_pln": float(np.mean(pnl)) if n else None,
        "profit_factor": (gains / losses if losses > 0 else (math.inf if gains > 0 else None)) if n else None,
        "max_dd_pct": max_drawdown_pct(eq),
        "sharpe": float(rets.mean() / rets.std() * math.sqrt(252)) if len(rets) > 2 and rets.std() > 0 else None,
        "longest_losing_streak": longest_losing_streak(rs),
        "net_pln": float(eq.iloc[-1] - capital) if len(eq) else 0.0,
        "closed_net_pln": float(sum(pnl)),
        "cagr_pct": float(((eq.iloc[-1] / capital) ** (1 / years) - 1) * 100) if years and eq.iloc[-1] > 0 else None,
        "mc_dd": monte_carlo_dd(rs, risk_pct if risk_pct is not None else _risk_of(res)),
        "skipped": dict(res.skipped),
        "start": str(eq.index[0].date()) if len(eq) else None,
        "end": str(eq.index[-1].date()) if len(eq) else None,
    }


# ------------------------------------------------------------------ walk-forward

def windows(first: pd.Timestamp, last: pd.Timestamp, is_months: int, oos_months: int):
    out = []
    is_start = first
    while True:
        oos_start = is_start + pd.DateOffset(months=is_months)
        oos_end = oos_start + pd.DateOffset(months=oos_months)
        if oos_start > last:
            break
        out.append((is_start, oos_start, min(oos_end, last + pd.Timedelta(days=1))))
        is_start = is_start + pd.DateOffset(months=oos_months)
    return out


@dataclass
class WalkForwardResult:
    strategy: str
    market: str
    windows: list[dict]
    oos: PortfolioResult
    metrics: dict
    status: str = ""
    reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    raw_metrics: dict | None = None        # informacyjnie: zawsze najlepszy parametr z optymalizacji
    benchmark: dict | None = None          # kup i trzymaj indeks w tym samym okresie (PLN)
    universe_benchmark: dict | None = None  # kup i trzymaj po równo całe uniwersum (waluta rynku)
    label: str = ""                        # np. analiza wrażliwości


def is_score(m: dict) -> float:
    if m["trades"] < config.WF_MIN_IS_TRADES or m["expectancy_r"] is None:
        return -math.inf
    return m["expectancy_r"] * math.sqrt(m["trades"])


def walk_forward(strategy: str, market: str, cands_by_params: dict[str, list[Cand]], params_list: list[dict],
                 closes, calendar: pd.DatetimeIndex, fx, first: pd.Timestamp, is_months: int,
                 oos_months: int, capital: float = config.CAPITAL) -> WalkForwardResult:
    last = calendar[-1]
    oos_cands: list[Cand] = []
    raw_cands: list[Cand] = []
    wins = []
    for is_start, oos_start, oos_end in windows(first, last, is_months, oos_months):
        best, best_score, best_m = None, -math.inf, None
        for p in params_list:
            key = json.dumps(p, sort_keys=True)
            is_c = [c for c in cands_by_params[key]
                    if is_start <= c.entry_day < oos_start and c.exit_day is not None and c.exit_day < oos_start]
            m = metrics(simulate_portfolio(is_c, closes, calendar, fx, is_start, oos_start, capital=capital), capital)
            sc = is_score(m)
            if sc > best_score:
                best, best_score, best_m = p, sc, m
        trade = best is not None and best_m["expectancy_r"] is not None and best_m["expectancy_r"] > 0
        if best is not None:
            raw_cands += [c for c in cands_by_params[json.dumps(best, sort_keys=True)] if oos_start <= c.entry_day < oos_end]
        if trade:
            key = json.dumps(best, sort_keys=True)
            oos_cands += [c for c in cands_by_params[key] if oos_start <= c.entry_day < oos_end]
        wins.append({"is": f"{is_start.date()}→{oos_start.date()}", "oos": f"{oos_start.date()}→{oos_end.date()}",
                     "params": best, "is_trades": best_m["trades"] if best_m else 0,
                     "is_expectancy_r": best_m["expectancy_r"] if best_m else None,
                     "traded": trade})
    first_oos = windows(first, last, is_months, oos_months)[0][1] if wins else first
    res = simulate_portfolio(oos_cands, closes, calendar, fx, first_oos, last + pd.Timedelta(days=1), capital=capital)
    raw = simulate_portfolio(raw_cands, closes, calendar, fx, first_oos, last + pd.Timedelta(days=1), capital=capital)
    return WalkForwardResult(strategy, market, wins, res, metrics(res, capital), raw_metrics=metrics(raw, capital))


def apply_gate(wf: WalkForwardResult) -> WalkForwardResult:
    m = wf.metrics
    reasons = []
    if m["trades"] < config.GATE_MIN_TRADES:
        reasons.append(f"za mało transakcji na sprawdzianie: {m['trades']} (wymagane ≥ {config.GATE_MIN_TRADES})")
    pf = m["profit_factor"]
    if pf is None or pf < config.GATE_MIN_PF:
        reasons.append(f"profit factor {'—' if pf is None else f'{pf:.2f}'} (wymagane ≥ {config.GATE_MIN_PF})")
    if m["expectancy_r"] is None or m["expectancy_r"] <= 0 or (m["expectancy_pln"] or 0) <= 0:
        e = m["expectancy_r"]
        reasons.append(f"expectancy po kosztach {'—' if e is None else f'{e:+.3f} R'} (wymagane > 0)")
    if m["max_dd_pct"] > config.GATE_MAX_DD_PCT:
        reasons.append(f"maks. obsunięcie {m['max_dd_pct']:.1f}% (limit {config.GATE_MAX_DD_PCT:.0f}%)")
    wf.status = "dopuszczona" if not reasons else "odrzucona"
    wf.reasons = reasons or ["spełnia wszystkie warunki bramki"]
    return wf


# ------------------------------------------------------------------ dane do badania

BENCHMARK = {"US": "SPY", "GPW": "ETFBW20TR.WA"}


def benchmark(market: str, start: str, end: str, cache=None) -> dict | None:
    """Kup i trzymaj (SPY w PLN / ETF na WIG20TR) w okresie sprawdzianu: CAGR i maks. obsunięcie."""
    from . import datastore

    conn = cache or datastore.connect()
    sym = BENCHMARK[market]
    d = datastore.load(conn, [sym, "PLN=X"], adjusted=True)
    if cache is None:
        conn.close()
    if sym not in d:
        return None
    px = d[sym]["close"]
    if market == "US" and "PLN=X" in d:
        fx = d["PLN=X"]["close"].reindex(px.index).ffill()
        px = (px * fx).dropna()
    px = px[(px.index >= pd.Timestamp(start)) & (px.index <= pd.Timestamp(end))]
    if len(px) < 20:
        return None
    years = (px.index[-1] - px.index[0]).days / 365.25
    return {"symbol": sym, "start": str(px.index[0].date()), "end": str(px.index[-1].date()),
            "cagr_pct": float(((px.iloc[-1] / px.iloc[0]) ** (1 / years) - 1) * 100) if years > 0 else None,
            "max_dd_pct": max_drawdown_pct(px)}


def equal_weight_benchmark(u: dict, start: str, end: str) -> dict | None:
    """Kup i trzymaj po równo całe uniwersum badania (rebalans raz w roku, skład z początku roku).

    Uczciwe tło dla strategii: to samo skrzywienie przetrwania co w badaniu. Strategia, która nie bije
    tego koszyka przy porównywalnym ryzyku, nie dowodzi przewagi — może tylko odzwierciedlać dobór spółek.
    """
    closes = pd.DataFrame(u["closes"])
    closes = closes[(closes.index >= pd.Timestamp(start)) & (closes.index <= pd.Timestamp(end))]
    if closes.empty:
        return None
    allowed = {s: pd.Series(u["allowed"][s], index=u["data"][s].index) for s in u["data"]}
    val, parts = 1.0, []
    for y in sorted(set(closes.index.year)):
        blk = closes[closes.index.year == y]
        first_day = blk.index[0]
        members = [s for s in blk.columns if s in allowed and bool(allowed[s].asof(first_day))
                   and pd.notna(blk[s].iloc[0])]
        if not members:
            continue
        rel = (blk[members].ffill() / blk[members].iloc[0]).mean(axis=1)
        parts.append(val * rel)
        val *= float(rel.iloc[-1])
    if not parts:
        return None
    curve = pd.concat(parts)
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    return {"symbol": "równa waga uniwersum", "start": str(curve.index[0].date()), "end": str(curve.index[-1].date()),
            "cagr_pct": float((curve.iloc[-1] ** (1 / years) - 1) * 100) if years > 0 else None,
            "max_dd_pct": max_drawdown_pct(curve)}


def clean_daily(df: pd.DataFrame) -> pd.DataFrame:
    from .datastore import bad_bar_mask

    return df[~bad_bar_mask(df)]


def ensure_sp500(conn, progress=print) -> pd.DataFrame:
    """Skład S&P 500 i notowania jego członków od RESEARCH_START; brakujące pobierane (raz, potem z pamięci)."""
    from . import datastore, universe

    members = universe.load_membership(conn, universe.SP500)
    if members.empty:
        members = universe.fetch_sp500()
        universe.store(conn, universe.SP500, members)
    have = {c["symbol"] for c in datastore.coverage(conn)}
    tried = {r["symbol"] for r in conn.execute("SELECT DISTINCT symbol FROM fetch_log WHERE kind='daily'")}
    todo = [s for s in universe.members_since(members, config.RESEARCH_START) if s not in have and s not in tried]
    if todo:
        progress(f"Pobieranie notowań {len(todo)} spółek S&P 500 (raz, potem z pamięci)…")
        start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=4)).strftime("%Y-%m-%d")
        for i in range(0, len(todo), 100):
            datastore.update_daily(conn, todo[i:i + 100], start=start, stooq=None)
    return universe.load_membership(conn, universe.SP500)


def load_market(market: str, cache=None) -> dict:
    """Dane dzienne rynku do badania + maska „wolno kupić” (skład indeksu) + kurs + notatki o pokryciu."""
    from . import datastore, universe
    from .scanner import DEFAULT_WATCHLIST

    conn = cache or datastore.connect()
    notes = []
    start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
    have = {c["symbol"] for c in datastore.coverage(conn)}
    if market == "US":
        members = ensure_sp500(conn)
        have = {c["symbol"] for c in datastore.coverage(conn)}
        syms = [s for s in universe.members_since(members, config.RESEARCH_START) if s in have]
        cov = universe.coverage(members, have, config.RESEARCH_START)
        notes.append(f"Uniwersum: historyczny skład S&P 500 od {config.RESEARCH_START}: {cov['have']}/{cov['wanted']} "
                     f"spółek z notowaniami w Yahoo ({cov['pct']:.0f}%). Brakujące to głównie spółki przejęte lub "
                     f"wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.")
    else:
        members = None
        syms = [s for s in DEFAULT_WATCHLIST["GPW"] if s in have]
        notes.append(f"Uniwersum GPW: bieżąca lista {len(syms)} spółek (brak publicznego historycznego składu "
                     f"WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.")
    data = datastore.load(conn, syms, adjusted=True, start=start, with_scale=True)
    data = {s: clean_daily(df) for s, df in data.items() if len(df) > 260}
    allowed = {}
    first = pd.Timestamp(config.RESEARCH_START)
    for s, df in data.items():
        mask = (df.index >= first)
        if members is not None:
            mask &= universe.membership_mask(members, s, df.index).to_numpy()
        allowed[s] = np.asarray(mask, bool)
    fx = datastore.load(conn, ["PLN=X"], adjusted=False).get("PLN=X")
    cal = datastore.market_calendar(data, market)
    if cache is None:
        conn.close()
    return {"data": data, "allowed": allowed, "fx": None if fx is None else fx["close"], "calendar": cal,
            "notes": notes, "closes": {s: df["close"] for s, df in data.items()}}


def daily_candidates(strategy: str, u: dict) -> dict[str, list[Cand]]:
    st = STRATEGIES[strategy]
    out = {}
    for p in st.grid:
        key = json.dumps(p, sort_keys=True)
        cands = []
        for s, df in u["data"].items():
            cands += st.candidates(s, df, p, u["allowed"][s])
        out[key] = cands
    return out


def run_daily(strategy: str, market: str, u: dict, capital: float = config.CAPITAL,
              cands: dict[str, list[Cand]] | None = None) -> WalkForwardResult:
    cbp = cands if cands is not None else daily_candidates(strategy, u)
    wf = walk_forward(strategy, market, cbp, STRATEGIES[strategy].grid, u["closes"], u["calendar"], u["fx"],
                      pd.Timestamp(config.RESEARCH_START), config.WF_IS_MONTHS, config.WF_OOS_MONTHS, capital)
    wf.notes = list(u["notes"])
    return apply_gate(wf)


def load_intraday_market(market: str, cache=None) -> dict:
    from . import datastore
    from .scanner import DEFAULT_WATCHLIST

    conn = cache or datastore.connect()
    syms = DEFAULT_WATCHLIST[market]
    bars = {s: datastore.load_intraday(conn, s, "60m") for s in syms}
    bars = {s: b for s, b in bars.items() if len(b)}
    daily = datastore.load(conn, list(bars), adjusted=False)
    fx = datastore.load(conn, ["PLN=X"], adjusted=False).get("PLN=X")
    if cache is None:
        conn.close()
    days = sorted({ts.normalize() for b in bars.values() for ts in b.tz_convert(market_of(next(iter(bars))).tz)
                   .index.tz_localize(None)}) if bars else []
    return {"bars": bars, "daily": daily, "fx": None if fx is None else fx["close"],
            "calendar": pd.DatetimeIndex(days),
            "notes": [f"ORB na świecach 60 min (Yahoo: ok. 2 lata), {len(bars)} spółek z bieżącej listy {market}; "
                      f"kolejność w świecy nieznana — stop liczony przed celem."]}


def run_orb(market: str, u: dict, capital: float = config.CAPITAL) -> WalkForwardResult:
    st = STRATEGIES["orb"]
    cbp = {}
    for p in st.grid:
        cands = []
        for s, b in u["bars"].items():
            d = u["daily"].get(s, pd.DataFrame())
            days = set(d.index) if len(d) else set()
            cands += st.candidates_intraday(s, b, d, p, days)
        cbp[json.dumps(p, sort_keys=True)] = cands
    cal = u["calendar"]
    if len(cal) == 0:
        res = PortfolioResult([], pd.Series(dtype=float))
        wf = WalkForwardResult("orb", market, [], res, metrics_empty())
    else:
        wf = walk_forward("orb", market, cbp, st.grid, {}, cal, u["fx"], cal[0],
                          config.WF_IS_MONTHS_INTRADAY, config.WF_OOS_MONTHS_INTRADAY, capital)
    wf.notes = list(u["notes"])
    return apply_gate(wf)


def metrics_empty() -> dict:
    return metrics(PortfolioResult([], pd.Series([config.CAPITAL], index=[pd.Timestamp("2000-01-01")])))


# ------------------------------------------------------------------ zapis, raport, dopuszczenie

def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def save(conn, results: list[WalkForwardResult], now: datetime | None = None) -> dict:
    """Zapis do bazy i aktualizacja listy dopuszczonych strategii (tylko te mogą generować zlecenia)."""
    from . import db

    ensure_schema(conn)
    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    approved: dict[str, dict] = {}
    for r in results:
        conn.execute("INSERT INTO research_results (ts, strategy, market, status, reasons, metrics, windows, notes)"
                     " VALUES (?,?,?,?,?,?,?,?)",
                     (ts, r.strategy, r.market, r.status, json.dumps(r.reasons, ensure_ascii=False),
                      json.dumps(r.metrics, ensure_ascii=False, default=float),
                      json.dumps(r.windows, ensure_ascii=False, default=float), json.dumps(r.notes, ensure_ascii=False)))
        if r.status == "dopuszczona" and not r.label:
            last = next((w["params"] for w in reversed(r.windows) if w["params"]), None)
            approved.setdefault(r.strategy, {})[r.market] = {"params": last, "ts": ts,
                                                              "oos_expectancy_r": r.metrics["expectancy_r"]}
    db.set_setting(conn, APPROVED_KEY, json.dumps(approved, ensure_ascii=False))
    conn.commit()
    return approved


def approved(conn) -> dict:
    from . import db

    raw = db.get_setting(conn, APPROVED_KEY)
    return json.loads(raw) if raw else {}


def is_approved(conn, strategy: str, market: str) -> bool:
    return market in approved(conn).get(strategy, {})


def _f(v, fmt, dash="—"):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "∞" if isinstance(v, float) and math.isinf(v) else dash
    return format(v, fmt)


def report_markdown(results: list[WalkForwardResult], now: datetime | None = None) -> str:
    ts = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Badanie strategii — walk-forward z bramką",
        "",
        f"Wygenerowano: {ts}. Wszystkie liczby to **sprawdzian (out-of-sample)**: parametry wybierane na "
        f"poprzednim oknie, wynik liczony na następnym. Koszty: GPW 0,39% (min. 5 zł), USA 0,1% + 0,02 USD/akcję, "
        f"w każdą stronę. Kapitał {config.CAPITAL:,.0f} zł na strategię i rynek, ryzyko na transakcję: USA "
        f"{config.RISK_PCT_BY_MARKET['US'] * 100:.2f}%, GPW {config.RISK_PCT_BY_MARKET['GPW'] * 100:.2f}% "
        f"(minimalna prowizja), maks. {config.MAX_POSITIONS} pozycji. Każde wejście musi dać ≥ {config.MIN_NET_R_AT_1R} R "
        f"netto przy 1R.",
        "",
        f"Bramka: ≥ {config.GATE_MIN_TRADES} transakcji, PF ≥ {config.GATE_MIN_PF}, expectancy > 0 po kosztach, "
        f"maks. obsunięcie ≤ {config.GATE_MAX_DD_PCT:.0f}%.",
        "",
        "| Strategia | Rynek | Status | Transakcje | Trafność | Śr. R | Expectancy | PF | Maks. DD | Sharpe | "
        "Seria strat | Wynik netto | CAGR | MC DD 5/50/95% |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in results:
        m = r.metrics
        mc = m["mc_dd"]
        lines.append(
            f"| {STRATEGIES[r.strategy].name}{' (' + r.label + ')' if r.label else ''} | {r.market} | **{r.status}** | {m['trades']} | "
            f"{_f(m['win_rate_pct'], '.0f')}% | {_f(m['avg_r'], '+.3f')} | {_f(m['expectancy_r'], '+.3f')} R / "
            f"{_f(m['expectancy_pln'], '+.1f')} zł | {_f(m['profit_factor'], '.2f')} | {m['max_dd_pct']:.1f}% | "
            f"{_f(m['sharpe'], '.2f')} | {m['longest_losing_streak']} | {m['net_pln']:+,.0f} zł | "
            f"{_f(m['cagr_pct'], '+.1f')}% | "
            f"{_f(mc['p5'], '.1f')}/{_f(mc['p50'], '.1f')}/{_f(mc['p95'], '.1f')} |")
    for r in results:
        m = r.metrics
        lines += ["", f"## {STRATEGIES[r.strategy].name} — {r.market}{' — ' + r.label if r.label else ''}: "
                      f"{r.status}", ""]
        lines += [f"- {x}" for x in r.reasons]
        if r.raw_metrics:
            q = r.raw_metrics
            lines.append(f"- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): "
                         f"{q['trades']} transakcji, expectancy {_f(q['expectancy_r'], '+.3f')} R, PF "
                         f"{_f(q['profit_factor'], '.2f')}, maks. DD {q['max_dd_pct']:.1f}%, wynik {q['net_pln']:+,.0f} zł.")
        if r.benchmark:
            b = r.benchmark
            lines.append(f"- Dla porównania kup i trzymaj {b['symbol']} ({b['start']} → {b['end']}"
                         f"{', w PLN' if r.market == 'US' else ''}): CAGR {_f(b['cagr_pct'], '+.1f')}%, maks. "
                         f"obsunięcie {b['max_dd_pct']:.1f}%.")
        if r.universe_benchmark:
            b = r.universe_benchmark
            lines.append(f"- Kup i trzymaj po równo całe uniwersum badania ({b['start']} → {b['end']}, rebalans roczny, "
                         f"waluta rynku): CAGR {_f(b['cagr_pct'], '+.1f')}%, maks. obsunięcie {b['max_dd_pct']:.1f}% — "
                         f"to samo skrzywienie przetrwania co w strategii.")
        lines.append(f"- Okres sprawdzianu: {m['start']} → {m['end']}, CAGR {_f(m['cagr_pct'], '+.1f')}%, "
                     f"wynik zamkniętych transakcji {m['closed_net_pln']:+,.0f} zł.")
        if m["skipped"]:
            lines.append("- Pominięte sygnały: " + ", ".join(f"{k}: {v}" for k, v in
                                                             sorted(m["skipped"].items(), key=lambda kv: -kv[1])))
        lines += [f"- {n}" for n in r.notes]
        lines += ["", "| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |",
                  "|---|---|---|---:|---:|---|"]
        for w in r.windows:
            lines.append(f"| {w['is']} | {w['oos']} | {json.dumps(w['params'], ensure_ascii=False) if w['params'] else '—'} | "
                         f"{w['is_trades']} | {_f(w['is_expectancy_r'], '+.3f')} | {'tak' if w['traded'] else 'nie'} |")
    return "\n".join(lines) + "\n"


SENSITIVITY_CAPITAL_GPW = 30_000.0


def run_all(strategies: list[str] | None = None, markets: list[str] | None = None,
            progress=print, sensitivity: bool = True) -> list[WalkForwardResult]:
    from . import datastore

    strategies = strategies or list(STRATEGIES)
    markets = markets or ["US", "GPW"]
    out = []
    with datastore.connect() as cache:
        for market in markets:
            daily = [s for s in strategies if s in DAILY]
            if daily:
                u = load_market(market, cache)
                for s in daily:
                    progress(f"[{market}] {STRATEGIES[s].name}…")
                    cbp = daily_candidates(s, u)
                    r = run_daily(s, market, u, cands=cbp)
                    if r.metrics["start"]:
                        r.benchmark = benchmark(market, r.metrics["start"], r.metrics["end"], cache)
                        r.universe_benchmark = equal_weight_benchmark(u, r.metrics["start"], r.metrics["end"])
                    out.append(r)
                    progress(f"  → {r.status}: {r.metrics['trades']} transakcji, "
                             f"expectancy {_f(r.metrics['expectancy_r'], '+.3f')} R")
                    if sensitivity and market == "GPW":
                        sr = run_daily(s, market, u, capital=SENSITIVITY_CAPITAL_GPW, cands=cbp)
                        sr.label = f"wrażliwość: kapitał {SENSITIVITY_CAPITAL_GPW:,.0f} zł — nie jest decyzją bramki"
                        sr.status = "tylko informacyjnie (" + sr.status + ")"
                        if sr.metrics["start"]:
                            sr.benchmark = benchmark(market, sr.metrics["start"], sr.metrics["end"], cache)
                            sr.universe_benchmark = equal_weight_benchmark(u, sr.metrics["start"], sr.metrics["end"])
                        out.append(sr)
                        progress(f"  → wrażliwość {SENSITIVITY_CAPITAL_GPW:,.0f} zł: {sr.metrics['trades']} transakcji, "
                                 f"expectancy {_f(sr.metrics['expectancy_r'], '+.3f')} R, {sr.status}")
            if "orb" in strategies:
                progress(f"[{market}] ORB 60 min…")
                out.append(run_orb(market, load_intraday_market(market, cache)))
                progress(f"  → {out[-1].status}: {out[-1].metrics['trades']} transakcji")
    return out
