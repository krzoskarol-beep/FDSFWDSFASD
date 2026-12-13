"""Strategia v4 — efekt przełomu miesiąca na SPY (hipoteza nr 2, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v4-przelom-miesiaca.yaml.
Kupno na zamknięciu sesji `entry_offset` od końca miesiąca (−2 = przedostatnia), sprzedaż na zamknięciu
`exit_offset`-tej sesji następnego miesiąca, stop awaryjny `stop_pct` pod wejściem. Jedna pozycja, cały kapitał.

Bez zaglądania w przyszłość: dzień wejścia wynika z kalendarza sesji (NYSE publikuje go z góry), cena wejścia
to zamknięcie dnia wejścia, stop sprawdzany dopiero od następnej sesji. Bieżący, niezakończony miesiąc nie daje
wejścia, bo w danych nie wiadomo jeszcze, która sesja jest przedostatnia.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum, proby
from .research import PortfolioPolicy, benchmark, metrics, simulate_portfolio
from .strategies import Cand

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v4-przelom-miesiaca.yaml"
KEY = "przelom_miesiaca"
SYMBOL = "SPY"


def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    return {"entry_offset": int(s["entry_offset"]), "exit_offset": int(s["exit_offset"]),
            "stop_pct": float(s["stop_pct"]), "key": spec.get("strategy_key", KEY)}


def policy_for(p: dict) -> PortfolioPolicy:
    """Jedna pozycja, cały kapitał: ryzyko na pozycję = stop (5% przy stopie 5%)."""
    return PortfolioPolicy(name=p.get("key", KEY), risk_pct=p["stop_pct"], max_positions=1)


def windows(calendar: pd.DatetimeIndex, p: dict) -> list[tuple[pd.Timestamp, pd.Timestamp | None]]:
    """(dzień wejścia, dzień wyjścia albo None, gdy wyjście jeszcze nie nastąpiło) dla zakończonych miesięcy."""
    cal = pd.DatetimeIndex(calendar).sort_values()
    ends = momentum.month_end_sessions(cal)
    by_month = {per: list(g) for per, g in pd.Series(cal, index=cal).groupby(cal.to_period("M"))}
    out = []
    for end in ends:
        per = end.to_period("M")
        sess = by_month[per]
        if len(sess) < -p["entry_offset"]:
            continue
        entry = sess[p["entry_offset"]]
        nxt = by_month.get(per + 1, [])
        exit_day = nxt[p["exit_offset"] - 1] if len(nxt) >= p["exit_offset"] else None
        out.append((entry, exit_day))
    return out


def candidates(u: dict, p: dict) -> list[Cand]:
    df = u["data"].get(SYMBOL)
    if df is None or df.empty:
        return []
    allowed = pd.Series(u["allowed"][SYMBOL], index=df.index)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    scale = df["scale"].to_numpy(float) if "scale" in df else np.ones(len(df))
    pos = {d: i for i, d in enumerate(df.index)}
    out = []
    for entry_day, exit_day in windows(df.index, p):
        i = pos.get(entry_day)
        if i is None or not bool(allowed.iloc[i]):
            continue
        entry = c[i]
        stop = entry * (1 - p["stop_pct"])
        last = pos[exit_day] if exit_day is not None else len(df) - 1
        ex = None
        for k in range(i + 1, last + 1):
            if o[k] <= stop:
                ex = (k, o[k], True, "stop (luka na otwarciu)")
                break
            if l[k] <= stop:
                ex = (k, stop, False, "stop")
                break
        if ex is None and exit_day is not None:
            ex = (last, c[last], False, f"wyjście: {p['exit_offset']}. sesja miesiąca")
        if ex is None:
            out.append(Cand(p["key"], SYMBOL, entry_day, entry_day, float(entry), float(stop), None, None, False,
                            "otwarta", float(scale[i]), 1.0, dict(p)))
        else:
            k, px, at_open, why = ex
            out.append(Cand(p["key"], SYMBOL, entry_day, entry_day, float(entry), float(stop), df.index[k],
                            float(px), at_open, why, float(scale[i]), 1.0, dict(p)))
    return out


def simulate(u: dict, p: dict, spec: dict, cache=None) -> momentum.MomentumRun:
    cands = candidates(u, p)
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
    run.dsr = proby.dsr_from_equity(res.equity, proby.n_dla(spec.get("id", "")))
    run.status, run.reasons = momentum.apply_aggressive_gate(m, spec["gate"], run.spy_cagr, run.ew_cagr, run.dsr)
    run.exposure = exposure(res, cal, start)
    return run


def exposure(res, calendar: pd.DatetimeIndex, start: pd.Timestamp) -> float | None:
    """Udział sesji z otwartą pozycją (od wejścia do wyjścia włącznie) w całym okresie."""
    days = calendar[calendar >= start]
    if not len(days) or not res.trades:
        return None
    held = pd.Series(False, index=days)
    for t in res.trades:
        held[(days >= pd.Timestamp(t.entry_day)) & (days <= pd.Timestamp(t.exit_day))] = True
    return float(held.mean())


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    from . import datastore, forward

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie SPY…")
        u = momentum.etf_universe(cache, [SYMBOL])
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(u, base, spec, cache)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            q = dict(base)
            q.update(v)
            progress(f"Odporność {v}…")
            r = simulate(u, q, spec, cache)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
    finally:
        if own:
            cache.close()
    return main, rob
