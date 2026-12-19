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

from . import config, proby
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
            "absolute_momentum": bool(s.get("absolute_momentum", True)), "score": str(s.get("score", "ret_12_1")),
            "key": str(spec.get("strategy_key", KEY)),
            # Klucze dodane dla hipotezy 6 (v13) — tylko gdy specyfikacja je ma, więc starsze specyfikacje bez zmian.
            **({"rebalance": str(s["rebalance"])} if s.get("rebalance", "monthly") != "monthly" else {}),
            **({"stock_sma": int(s["stock_sma"])} if "stock_sma" in s else {}),
            **({"hold_sessions": int(s["hold_sessions"])} if "hold_sessions" in s else {})}


def score_at(c: np.ndarray, t: int, p: dict) -> float:
    """Siła trendu na zamknięciu świecy t (tylko dane do t włącznie).
    ret_12_1: zwrot z `lookback_days` z pominięciem ostatnich `skip_days`;
    mean_3_6_12: średnia zwrotów z 63, 126 i 252 sesji."""
    if p.get("score") == "low_vol":
        # Niska zmienność (hipoteza 4): minus odchylenie standardowe `lookback_days` zwrotów dziennych do t włącznie.
        lb = p["lookback_days"]
        if t < lb:
            return math.nan
        w = c[t - lb:t + 1]
        if not np.all(w > 0):
            return math.nan
        return -float(np.std(w[1:] / w[:-1] - 1, ddof=1))
    if p.get("score") == "rev_5":
        # Odwrócenie krótkoterminowe (hipoteza 6, Jegadeesh 1990, Lehmann 1990): minus zwrot z `lookback_days`
        # sesji do t włącznie — najgorsze spółki mają najwyższy wynik.
        lb = p["lookback_days"]
        if t < lb or not c[t - lb] > 0 or not c[t] > 0:
            return math.nan
        return -float(c[t] / c[t - lb] - 1)
    if p.get("score") == "high52":
        # Bliskość szczytu (hipoteza 5, George i Hwang 2004): zamknięcie / maksimum zamknięć z `lookback_days`
        # sesji do t włącznie (1 = nowy szczyt).
        lb = p["lookback_days"]
        if t < lb - 1:
            return math.nan
        hi = float(np.max(c[t - lb + 1:t + 1]))
        return float(c[t] / hi) if hi > 0 and c[t] > 0 else math.nan
    if p.get("score", "ret_12_1") == "mean_3_6_12":
        if t < 252:
            return math.nan
        rets = [c[t] / c[t - n] - 1 for n in (63, 126, 252) if c[t - n] > 0]
        return float(np.mean(rets)) if len(rets) == 3 else math.nan
    lb, skip = p["lookback_days"], p["skip_days"]
    if t < lb or not c[t - lb] > 0:
        return math.nan
    return float(c[t - skip] / c[t - lb] - 1)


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


def week_end_sessions(calendar: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Ostatnia sesja każdego tygodnia (ISO) w kalendarzu rynku. Bieżący tydzień jest pomijany, jeśli w danych
    może jeszcze przybyć sesja (następny dzień roboczy w tym samym tygodniu)."""
    if not len(calendar):
        return pd.DatetimeIndex([])
    iso = calendar.isocalendar()
    key = iso["year"].astype(int) * 100 + iso["week"].astype(int)
    ends = pd.DatetimeIndex(pd.Series(calendar, index=calendar).groupby(key.values).max().values).sort_values()
    last = calendar[-1]
    nxt = last + pd.offsets.BDay(1)
    if nxt.isocalendar()[:2] == last.isocalendar()[:2]:      # tydzień jeszcze trwa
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
    ends = (week_end_sessions(u["calendar"]) if p.get("rebalance") == "weekly"
            else month_end_sessions(u["calendar"]))
    reg = regime_ok(u.get("bench"), p["regime_sma"])
    ssma, hold = int(p.get("stock_sma") or 0), p.get("hold_sessions")
    arrays = {s: _Arrays(df) for s, df in u["data"].items()}
    out: list[Cand] = []
    lb = p["lookback_days"]
    key = p.get("key", KEY)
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
            if ssma:
                # Filtr trendu spółki: zamknięcie nad własną SMA(n) w dniu sygnału (dane do t włącznie).
                if t < ssma - 1 or not a.c[t] > float(np.mean(a.c[t - ssma + 1:t + 1])):
                    continue
            m = score_at(a.c, t, p)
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
            if hold:
                # Stały czas trzymania: wyjście na otwarciu `hold` sesji po wejściu (albo na stopie).
                res = _walk(a, i, stop, max_hold=int(hold))
                out.append(_cand(key, s, a, t, i, entry, stop, res, float(m), p))
                continue
            xi = int(a.idx.searchsorted(nxt, side="right"))   # pierwsza sesja po następnym sygnale
            if xi < a.n and xi > i:
                res = _walk(a, i, stop, max_hold=xi - i)
                if res is not None and res[3] == "limit czasu":
                    res = (res[0], res[1], res[2], "rebalans miesięczny")
            elif xi >= a.n:
                res = _walk(a, i, stop)                  # pozycja trwa (koniec danych)
            else:
                continue
            out.append(_cand(key, s, a, t, i, entry, stop, res, float(m), p))
    return out


# ------------------------------------------------------------------ bramka profilu agresywnego

def apply_aggressive_gate(m: dict, gate: dict, spy_cagr: float | None, ew_cagr: float | None,
                          dsr: dict | None = None) -> tuple[str, list[str]]:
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
            reasons.append(f"CAGR {_f(cagr)}% nie bije równej wagi tego samego uniwersum w PLN ({_f(ew_cagr)}%) — "
                           "wybór nie dodaje wartości ponad samo trzymanie koszyka")
    need = gate.get("min_deflated_sharpe")           # tylko gdy zapisany w specyfikacji przed badaniem
    if need is not None:
        if dsr is None:
            reasons.append("Deflated Sharpe nie do policzenia (za krótka albo płaska krzywa kapitału)")
        elif dsr["dsr"] < need:
            reasons.append(f"Deflated Sharpe {dsr['dsr']:.2f} < {need} przy {dsr['n_trials']} próbach — "
                           f"Sharpe {dsr['sr_annual']:.2f} rocznie nie odróżnia się od najlepszego wyniku z przypadku "
                           f"({dsr['sr0_annual']:.2f})")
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
    dsr: dict | None = None
    exposure: float | None = None       # udział sesji z otwartą pozycją (gdy liczony)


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


def policy_for(p: dict) -> PortfolioPolicy:
    """Kapitał po równo na `top_n` pozycji: ryzyko na pozycję = stop / top_n (przy stopie 20% i 10 spółkach — 2%).
    Dzięki temu wariant odporności z inną liczbą spółek zmienia też wielkość pozycji i limit, a nie tylko listę."""
    return PortfolioPolicy(name=p.get("key", KEY), risk_pct=p["stop_pct"] / p["top_n"], max_positions=p["top_n"])


def simulate(u: dict, p: dict, spec: dict, cache=None) -> MomentumRun:
    cands = candidates(u, p)
    cal = u["calendar"]
    start = pd.Timestamp(spec["period"]["test_start"])
    end = cal[-1] + pd.Timedelta(days=1)
    capital = float(spec["portfolio"]["capital_pln"])
    pol = policy_for(p)
    res = simulate_portfolio(cands, u["closes"], cal, u["fx"], start, end, capital=capital, policy=pol)
    m = metrics(res, capital)
    run = MomentumRun("", p, m, yearly=yearly_returns(res.equity))
    if m.get("start"):
        b = benchmark("US", m["start"], m["end"], cache)
        run.spy_cagr = b["cagr_pct"] if b else None
        run.spy_dd = b["max_dd_pct"] if b else None
        run.ew_cagr = to_pln_cagr(equal_weight_benchmark(u, m["start"], m["end"]), u["fx"])
    run.dsr = proby.dsr_from_equity(res.equity, proby.n_dla(spec.get("id", "")))
    run.status, run.reasons = apply_aggressive_gate(m, spec["gate"], run.spy_cagr, run.ew_cagr, run.dsr)
    if spec["gate"].get("also_in_usd") and m.get("start"):
        _usd_gate(run, res, u, spec)
    return run


def to_usd(equity_pln: pd.Series, fx: pd.Series) -> pd.Series:
    """Krzywa kapitału w PLN przeliczona na USD po kursie z każdego dnia (ostatni znany kurs)."""
    f = fx.sort_index().reindex(fx.index.union(equity_pln.index)).ffill().reindex(equity_pln.index).bfill()
    return equity_pln / f


def _usd_gate(run: "MomentumRun", res, u: dict, spec: dict) -> None:
    """Ta sama bramka w USD (inwestor w USA): CAGR, obsunięcie i Deflated Sharpe z krzywej w USD, porównanie
    z SPY i równą wagą uniwersum w USD. PF i expectancy w R nie zależą od waluty. Przejście wymaga obu walut.
    Uwaga: symulator trzyma gotówkę w PLN — przy pełnym zaangażowaniu różnica jest mała."""
    from .spy_zmiennosc import buy_hold

    m = run.metrics
    fx, bench = u.get("fx"), u.get("bench")
    if fx is None or not len(fx) or bench is None or not len(bench):
        run.reasons.append("[USD] brak kursu USD/PLN albo notowań SPY — bramki w USD nie da się policzyć")
        run.status = "odrzucona"
        return
    eq = to_usd(res.equity, fx)
    s = buy_hold(eq, m["start"], m["end"]) or {}
    b = buy_hold(bench, m["start"], m["end"]) or {}
    ew = equal_weight_benchmark(u, m["start"], m["end"])
    m_usd = dict(m, cagr_pct=s.get("cagr_pct"), max_dd_pct=s.get("max_dd_pct", m["max_dd_pct"]))
    dsr = proby.dsr_from_equity(eq, proby.n_dla(spec.get("id", "")))
    _, r_u = apply_aggressive_gate(m_usd, spec["gate"], b.get("cagr_pct"), ew["cagr_pct"] if ew else None, dsr)
    run.reasons += [f"[USD] {x}".replace("w PLN", "w USD") for x in r_u]
    run.status = "przechodzi bramkę profilu agresywnego" if not run.reasons else "odrzucona"
    run.usd = {"cagr_pct": s.get("cagr_pct"), "max_dd_pct": s.get("max_dd_pct"), "sharpe": s.get("sharpe"),
               "spy_cagr_pct": b.get("cagr_pct"), "spy_dd_pct": b.get("max_dd_pct"), "spy_sharpe": b.get("sharpe"),
               "ew_cagr_pct": ew["cagr_pct"] if ew else None, "dsr": dsr["dsr"] if dsr else None}


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None) -> tuple[MomentumRun, list[MomentumRun]]:
    from . import datastore, forward, research

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        etfs = (spec.get("universe") or {}).get("symbols")
        if etfs:
            progress(f"Ładowanie koszyka ETF ({len(etfs)})…")
            u = etf_universe(cache, list(etfs))
        else:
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


def etf_universe(cache, symbols: list[str]) -> dict:
    """Koszyk ETF w formacie `research.load_market`: kalendarz SPY, wszystkie dozwolone od RESEARCH_START."""
    from . import datastore, research

    missing = [s for s in symbols + ["SPY", "PLN=X"] if not datastore.load(cache, [s], adjusted=False)]
    if missing:
        datastore.update_daily(cache, missing, stooq=None)
    start = (pd.Timestamp(config.RESEARCH_START) - pd.DateOffset(years=2)).strftime("%Y-%m-%d")
    data = datastore.load(cache, symbols, adjusted=True, start=start, with_scale=True)
    data = {s: research.clean_daily(df) for s, df in data.items() if len(df) > 260}
    spy = datastore.load(cache, ["SPY"], adjusted=True, start=start).get("SPY")
    fx = datastore.load(cache, ["PLN=X"], adjusted=False).get("PLN=X")
    first = pd.Timestamp(config.RESEARCH_START)
    return {"data": data, "allowed": {s: np.asarray(df.index >= first) for s, df in data.items()},
            "calendar": pd.DatetimeIndex(spy.index) if spy is not None else pd.DatetimeIndex([]),
            "closes": {s: df["close"] for s, df in data.items()},
            "fx": None if fx is None else fx["close"], "bench": None if spy is None else spy["close"]}


def report_markdown(main: MomentumRun, rob: list[MomentumRun], spec: dict, notes: list[str] | None = None) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    g = spec["gate"]
    L = [f"# {spec['name']}", "",
         f"Wygenerowano: {ts}. Specyfikacja zapisana przed badaniem: "
         f"`{Path(spec['_path']).relative_to(ROOT) if Path(spec['_path']).is_absolute() else spec['_path']}` "
         f"(hash {spec['_digest'][:12]}…).", "",
         f"Bramka profilu agresywnego: ≥ {g['min_trades']} transakcji, PF ≥ {g['min_profit_factor']}, "
         f"expectancy > 0, obsunięcie ≤ {g['max_dd_pct']:.0f}%, CAGR wyższy niż SPY w PLN"
         + (" i niż równa waga uniwersum" if g.get("must_beat_equal_weight_universe") else "")
         + (f", Deflated Sharpe ≥ {g['min_deflated_sharpe']}" if g.get("min_deflated_sharpe") is not None else "")
         + f". Główna bramka (obsunięcie ≤ {config.GATE_MAX_DD_PCT:.0f}%) bez zmian.", "",
         "## Wynik", "",
         "| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in [main] + rob:
        m = r.metrics
        mc = (m.get("mc_dd") or {}).get("p95")
        L.append(f"| {r.label} | {m['trades']} | {_f(m['profit_factor'], '.2f')} | {_f(m['expectancy_r'], '+.3f')} | "
                 f"{_f(m['win_rate_pct'], '.0f')}% | {m['max_dd_pct']:.1f}% | {_f(mc)}% | {_f(m['cagr_pct'])}% | "
                 f"{_f(r.spy_cagr)}% | {_f(r.ew_cagr)}% | {r.status} |")
    d = main.dsr
    if d:
        L += ["", f"Wielokrotne testowanie: to próba nr {d['n_trials']} w rejestrze (`paper-trading/rejestr-prob.json`). "
              f"Sharpe {d['sr_annual']:.2f} rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach "
              f"{d['sr0_annual']:.2f}; Deflated Sharpe {d['dsr']:.2f} (prawdopodobieństwo prawdziwej przewagi > 0)."]
    if main.exposure is not None:
        L += ["", f"Zaangażowanie kapitału: pozycja otwarta w {main.exposure * 100:.0f}% sesji okresu testu."]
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
