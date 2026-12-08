"""Momentum przekrojowe na S&P 500 — strategia v2, profil agresywny (tylko papier).

Specyfikacja zapisana przed badaniem: paper-trading/frozen/strategia-v2-momentum.yaml.
Źródła koncepcji: Jegadeesh i Titman (1993) — momentum 12-1; Asness, Moskowitz i Pedersen (2013);
filtr reżimu jak Faber (2007). Własna implementacja.

Zasady bez zaglądania w przyszłość:
- decyzja na zamknięciu ostatniej sesji miesiąca (kalendarz rynku), z danych do tego dnia włącznie;
- wejście na otwarciu następnej sesji spółki;
- wyjście na otwarciu pierwszej sesji po następnym sygnale miesięcznym (rebalans) albo na stopie;
- skład indeksu na dzień sygnału (maska „wolno kupić” z badania).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .indicators import sma
from .research import (PortfolioPolicy, WalkForwardResult, benchmark, equal_weight_benchmark, metrics,
                       simulate_portfolio)
from .strategies import Cand, _Arrays, _cand, _min_stop, _walk

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v2-momentum.yaml"
KEY = "momentum"


def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    return {"lookback_days": int(s["lookback_days"]), "skip_days": int(s["skip_days"]), "top_n": int(s["top_n"]),
            "regime_sma": int(s["regime_sma"]), "stop_pct": float(s["stop_pct"]),
            "absolute_momentum": bool(s.get("absolute_momentum", True))}


def month_end_sessions(calendar: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Ostatnia sesja każdego miesiąca w kalendarzu rynku. Bieżący (niezakończony) miesiąc jest pomijany,
    bo jego ostatnia sesja w danych nie musi być ostatnią sesją miesiąca."""
    if not len(calendar):
        return pd.DatetimeIndex([])
    s = pd.Series(calendar, index=calendar)
    ends = pd.DatetimeIndex(s.groupby(calendar.to_period("M")).max().values).sort_values()
    last = calendar[-1]
    if (last + pd.offsets.BDay(1)).month == last.month:     # miesiąc jeszcze trwa
        ends = ends[:-1]
    return ends


def regime_ok(bench: pd.Series | None, n: int) -> pd.Series | None:
    """SPY > SMA(n) na zamknięciu — znane na koniec dnia sygnału. n = 0: brak filtra."""
    if not n:
        return None
    if bench is None or not len(bench):
        return pd.Series(dtype=bool)
    b = bench.sort_index()
    return (b > sma(b, n)).fillna(False)


def candidates(u: dict, p: dict) -> list[Cand]:
    """Kandydaci (wejście/wyjście) dla momentum przekrojowego na danych z `research.load_market`."""
    ends = month_end_sessions(u["calendar"])
    reg = regime_ok(u.get("bench"), p["regime_sma"])
    arrays = {s: _Arrays(df) for s, df in u["data"].items()}
    out: list[Cand] = []
    lb, skip = p["lookback_days"], p["skip_days"]
    for k in range(len(ends) - 1):
        sig, nxt = ends[k], ends[k + 1]
        if reg is not None:
            r = reg[reg.index <= sig]
            if not len(r) or not bool(r.iloc[-1]):
                continue
        scored = []
        for s, a in arrays.items():
            t = a.idx.get_indexer([sig])[0]
            if t < lb or t + 1 >= a.n or not bool(u["allowed"][s][t]):
                continue
            past, recent = a.c[t - lb], a.c[t - skip]
            if not (past > 0 and np.isfinite(recent)):
                continue
            m = recent / past - 1
            if not np.isfinite(m) or (p["absolute_momentum"] and m <= 0):
                continue
            if a.idx[t + 1] > nxt:                      # brak sesji spółki w następnym miesiącu
                continue
            scored.append((m, s, t))
        scored.sort(key=lambda x: (-x[0], x[1]))
        for m, s, t in scored[:p["top_n"]]:
            a = arrays[s]
            i = t + 1
            entry = float(a.o[i])
            if not (entry > 0 and np.isfinite(entry)):
                continue
            stop = _min_stop(entry, entry * (1 - p["stop_pct"]), s)
            xi = int(a.idx.searchsorted(nxt, side="right"))   # pierwsza sesja po następnym sygnale
            if xi < a.n and xi > i:
                res = _walk(a, i, stop, max_hold=xi - i)
                if res is not None and res[3] == "limit czasu":
                    res = (res[0], res[1], res[2], "rebalans miesięczny")
            elif xi >= a.n:
                res = _walk(a, i, stop)                  # pozycja trwa (koniec danych)
            else:
                continue
            out.append(_cand(KEY, s, a, t, i, entry, stop, res, float(m), p))
    return out


# ------------------------------------------------------------------ bramka profilu agresywnego

def apply_aggressive_gate(m: dict, gate: dict, spy_cagr: float | None, ew_cagr: float | None) -> tuple[str, list[str]]:
    reasons = []
    if m["trades"] < gate["min_trades"]:
        reasons.append(f"za mało transakcji: {m['trades']} (wymagane ≥ {gate['min_trades']})")
    pf = m["profit_factor"]
    if pf is None or pf < gate["min_profit_factor"]:
        reasons.append(f"profit factor {'—' if pf is None else f'{pf:.2f}'} (wymagane ≥ {gate['min_profit_factor']})")
    e = m["expectancy_r"]
    if e is None or e <= gate["expectancy_r_gt"]:
        reasons.append(f"expectancy {'—' if e is None else f'{e:+.3f} R'} (wymagane > 0)")
    if m["max_dd_pct"] > gate["max_dd_pct"]:
        reasons.append(f"maks. obsunięcie {m['max_dd_pct']:.1f}% (limit {gate['max_dd_pct']:.0f}%)")
    cagr = m.get("cagr_pct")
    if gate.get("must_beat_spy_pln_cagr"):
        if spy_cagr is None or cagr is None or cagr <= spy_cagr:
            reasons.append(f"CAGR {_f(cagr)}% nie bije SPY w PLN ({_f(spy_cagr)}%)")
    if gate.get("must_beat_equal_weight_universe"):
        if ew_cagr is None or cagr is None or cagr <= ew_cagr:
            reasons.append(f"CAGR {_f(cagr)}% nie bije równej wagi uniwersum w PLN ({_f(ew_cagr)}%) — "
                           "wynik może być tylko skrzywieniem przetrwania")
    return ("przechodzi bramkę profilu agresywnego" if not reasons else "odrzucona"), reasons


def _f(v, fmt=".1f"):
    return "—" if v is None or (isinstance(v, float) and not math.isfinite(v)) else format(v, fmt)


def to_pln_cagr(bench: dict | None, fx: pd.Series | None) -> float | None:
    """CAGR koszyka liczonego w USD przeliczony na PLN (zmiana kursu w tym samym okresie)."""
    if not bench or bench.get("cagr_pct") is None or fx is None or not len(fx):
        return None
    f = fx.sort_index()
    s, e = pd.Timestamp(bench["start"]), pd.Timestamp(bench["end"])
    f0, f1 = f[f.index <= s], f[f.index <= e]
    if not len(f0) or not len(f1):
        return None
    years = (e - s).days / 365.25
    if years <= 0:
        return None
    fx_cagr = (float(f1.iloc[-1]) / float(f0.iloc[-1])) ** (1 / years) - 1
    return ((1 + bench["cagr_pct"] / 100) * (1 + fx_cagr) - 1) * 100


# ------------------------------------------------------------------ badanie

@dataclass
class MomentumRun:
    label: str
    params: dict
    metrics: dict
    status: str = ""
    reasons: list[str] = field(default_factory=list)
    spy_cagr: float | None = None
    ew_cagr: float | None = None
    spy_dd: float | None = None
    yearly: dict = field(default_factory=dict)


def yearly_returns(equity: pd.Series) -> dict[int, float]:
    out = {}
    if not len(equity):
        return out
    prev = None
    for y, blk in equity.groupby(equity.index.year):
        base = prev if prev is not None else float(blk.iloc[0])
        out[int(y)] = (float(blk.iloc[-1]) / base - 1) * 100
        prev = float(blk.iloc[-1])
    return out


def simulate(u: dict, p: dict, spec: dict, cache=None) -> MomentumRun:
    cands = candidates(u, p)
    cal = u["calendar"]
    start = pd.Timestamp(spec["period"]["test_start"])
    end = cal[-1] + pd.Timedelta(days=1)
    pf = spec["portfolio"]
    capital = float(pf["capital_pln"])
    pol = PortfolioPolicy(name="momentum", risk_pct=float(pf["risk_pct"]), max_positions=int(pf["max_positions"]))
    res = simulate_portfolio(cands, u["closes"], cal, u["fx"], start, end, capital=capital, policy=pol)
    m = metrics(res, capital)
    run = MomentumRun("", p, m, yearly=yearly_returns(res.equity))
    if m.get("start"):
        b = benchmark("US", m["start"], m["end"], cache)
        run.spy_cagr = b["cagr_pct"] if b else None
        run.spy_dd = b["max_dd_pct"] if b else None
        run.ew_cagr = to_pln_cagr(equal_weight_benchmark(u, m["start"], m["end"]), u["fx"])
    run.status, run.reasons = apply_aggressive_gate(m, spec["gate"], run.spy_cagr, run.ew_cagr)
    return run


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None) -> tuple[MomentumRun, list[MomentumRun]]:
    from . import datastore, forward, research

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie S&P 500 (skład historyczny)…")
        u = research.load_market("US", cache)
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(u, base, spec, cache)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            p = dict(base)
            p.update(v)
            progress(f"Odporność {v}…")
            r = simulate(u, p, spec, cache)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
    finally:
        if own:
            cache.close()
    return main, rob


def report_markdown(main: MomentumRun, rob: list[MomentumRun], spec: dict, notes: list[str] | None = None) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    g = spec["gate"]
    L = [f"# Strategia v2: momentum przekrojowe S&P 500 (profil agresywny)", "",
         f"Wygenerowano: {ts}. Specyfikacja zapisana przed badaniem: "
         f"`paper-trading/frozen/strategia-v2-momentum.yaml` (hash {spec['_digest'][:12]}…).", "",
         f"Bramka profilu agresywnego: ≥ {g['min_trades']} transakcji, PF ≥ {g['min_profit_factor']}, "
         f"expectancy > 0, obsunięcie ≤ {g['max_dd_pct']:.0f}%, CAGR wyższy niż SPY w PLN i niż równa waga "
         f"uniwersum. Główna bramka (obsunięcie ≤ {config.GATE_MAX_DD_PCT:.0f}%) bez zmian.", "",
         "## Wynik", "",
         "| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in [main] + rob:
        m = r.metrics
        mc = (m.get("mc_dd") or {}).get("p95")
        L.append(f"| {r.label} | {m['trades']} | {_f(m['profit_factor'], '.2f')} | {_f(m['expectancy_r'], '+.3f')} | "
                 f"{_f(m['win_rate_pct'], '.0f')}% | {m['max_dd_pct']:.1f}% | {_f(mc)}% | {_f(m['cagr_pct'])}% | "
                 f"{_f(r.spy_cagr)}% | {_f(r.ew_cagr)}% | {r.status} |")
    L += ["", f"### Werdykt wariantu głównego: **{main.status}**", ""]
    L += [f"- {x}" for x in (main.reasons or ["spełnia wszystkie warunki bramki profilu agresywnego"])]
    beats = sum(1 for r in rob if r.metrics.get("cagr_pct") is not None and r.spy_cagr is not None
                and r.metrics["cagr_pct"] > r.spy_cagr)
    L += ["", f"Odporność: {beats}/{len(rob)} wariantów bije SPY w PLN."]
    if not main.reasons and beats * 2 < len(rob):
        L.append("**Wynik kruchy** — większość sąsiednich wariantów nie bije SPY.")
    L += ["", "## Rok po roku (wariant główny, % w PLN)", "", "| Rok | Wynik |", "|---|---:|"]
    L += [f"| {y} | {v:+.1f}% |" for y, v in main.yearly.items()]
    if notes:
        L += ["", "## Uwagi", ""] + [f"- {n}" for n in notes]
    L += ["", "Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.", ""]
    return "\n".join(L)
