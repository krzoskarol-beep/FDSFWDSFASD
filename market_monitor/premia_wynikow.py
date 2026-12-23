"""Strategia v15 — premia za ogłoszenie wyników, S&P 500 (hipoteza nr 14, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v15-premia-wynikow.yaml.
Frazzini i Lamont (2007); Barber, De George, Lehavy i Trueman (2013).

Bez zaglądania w przyszłość: przewidywana data raportu = data raportu sprzed roku + 364 dni (raport sprzed roku jest
znany w dniu decyzji). Prawdziwa data i wynik nowego raportu nie wchodzą do decyzji. Wejście na otwarciu 5 sesji
przed sesją przewidywanej daty, wyjście na zamknięciu sesji po niej. Kolejność przy braku miejsca: średni obrót
w dolarach z 20 sesji kończących się na sesji decyzji (dzień przed wejściem).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum, pead, proby
from .research import PortfolioPolicy, benchmark, equal_weight_benchmark, metrics, simulate_portfolio
from .strategies import Cand

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v15-premia-wynikow.yaml"
KEY = "premia_wynikow"
RANK_WINDOW = 20


def params_from_spec(spec: dict) -> dict:
    s, p = spec["signal"], spec["portfolio"]
    return {"predict_days": int(s["predict_days"]), "pre_sessions": int(s["pre_sessions"]),
            "post_sessions": int(s["post_sessions"]), "stop_pct": float(s["stop_pct"]),
            "stop_active": bool(s["stop_active"]), "max_positions": int(p["max_positions"]),
            "risk_pct": float(p["risk_pct"]), "key": spec.get("strategy_key", KEY)}


def policy_for(p: dict) -> PortfolioPolicy:
    return PortfolioPolicy(name=p.get("key", KEY), risk_pct=p["risk_pct"], max_positions=p["max_positions"])


def predicted_dates(events: pd.DataFrame, days: int) -> list[pd.Timestamp]:
    """Przewidywane daty kolejnych raportów: data (NY) każdego znanego raportu + `days` dni."""
    out = []
    for ts in events["ts"]:
        t = pd.Timestamp(ts)
        d = pd.Timestamp(t.tz_convert(pead.NY).date() if t.tzinfo else t.date())
        out.append(d + pd.Timedelta(days=days))
    return sorted(set(out))


def candidates(u: dict, earn: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
    out = []
    for sym, ev in earn.items():
        df = u["data"].get(sym)
        if df is None or len(df) < RANK_WINDOW + p["pre_sessions"] + 2:
            continue
        allowed = u["allowed"][sym]
        o, l, c = (df[k].to_numpy(float) for k in ("open", "low", "close"))
        vol = df["volume"].to_numpy(float) if "volume" in df else np.ones(len(df))
        dv = pd.Series(c * vol).rolling(RANK_WINDOW, min_periods=RANK_WINDOW).mean().to_numpy()
        scale = df["scale"].to_numpy(float) if "scale" in df else np.ones(len(df))
        busy_until = -1                                    # jedna pozycja na spółkę naraz
        for d in predicted_dates(ev, p["predict_days"]):
            j = int(df.index.searchsorted(d, side="left"))  # sesja przewidywanej daty
            i = j - p["pre_sessions"]                        # sesja wejścia
            last = j + p["post_sessions"]                    # sesja wyjścia (zamknięcie)
            if i < RANK_WINDOW or i <= busy_until or i >= len(df) or not allowed[i]:
                continue
            rank = dv[i - 1]                                 # tylko dane do sesji decyzji
            if not np.isfinite(rank):
                continue
            entry = o[i]
            stop = entry * (1 - p["stop_pct"] / 100)
            ex = None
            if p["stop_active"]:
                for k in range(i, min(last, len(df) - 1) + 1):
                    if k > i and o[k] <= stop:
                        ex = (k, o[k], True, "stop (luka na otwarciu)")
                        break
                    if l[k] <= stop:
                        ex = (k, stop, False, "stop")
                        break
            if ex is None and last < len(df):
                ex = (last, c[last], False, "wyjście sesję po przewidywanej dacie raportu")
            busy_until = last
            day = df.index[i]
            sig = df.index[i - 1]
            if ex is None:
                out.append(Cand(p["key"], sym, sig, day, float(entry), float(stop), None, None, False, "otwarta",
                                float(scale[i]), float(rank), dict(p)))
            else:
                k, px, at_open, why = ex
                out.append(Cand(p["key"], sym, sig, day, float(entry), float(stop), df.index[k], float(px), at_open,
                                f"{why}; przewidywana data {d.date()}", float(scale[i]), float(rank), dict(p)))
    return out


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
    if spec["gate"].get("also_in_usd") and m.get("start"):
        momentum._usd_gate(run, res, u, spec)
    n = pead.open_counts(res, cal, start)
    run.exposure = None if n is None else float((n > 0).mean())
    run.avg_positions = None if n is None else float(n.mean())
    run.gross = pead.gross_check(cands, start)
    return run


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    """Daty raportów tylko z pamięci (pobrane do badania PEAD); bez nowych zapytań do Yahoo."""
    from . import datastore, forward, research

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie S&P 500 (skład historyczny)…")
        u = research.load_market("US", cache)
        syms = sorted(u["data"])
        earn = pead.load(cache, syms)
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
