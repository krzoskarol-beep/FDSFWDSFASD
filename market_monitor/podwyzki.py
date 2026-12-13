"""Strategia v7 — podwyżki rekomendacji analityków, S&P 500 (hipoteza nr 9, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v7-podwyzki.yaml.
Dane: tabela `rekomendacje` w cache.db (Yahoo `upgrades_downgrades`, moduł zrodla.py).

Bez zaglądania w przyszłość: dzień publikacji = data kalendarzowa znacznika; wejście na otwarciu pierwszej sesji
o dacie ściśle późniejszej; stop 15% od wejścia sprawdzany od minimum dnia wejścia; skład indeksu z dnia publikacji.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum, proby
from .pead import gross_check, open_counts
from .research import PortfolioPolicy, benchmark, equal_weight_benchmark, metrics, simulate_portfolio
from .strategies import Cand

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v7-podwyzki.yaml"
KEY = "podwyzki"
BUY_GRADES = {"buy", "outperform", "overweight", "strong buy"}     # wariant only_to_buy (z planu)


def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    return {"hold_sessions": int(s["hold_sessions"]), "stop_pct": float(s["stop_pct"]),
            "only_to_buy": bool(s.get("only_to_buy", False)), "max_positions": int(spec["portfolio"]["max_positions"]),
            "risk_pct": float(spec["portfolio"]["risk_pct"]), "key": spec.get("strategy_key", KEY)}


def policy_for(p: dict) -> PortfolioPolicy:
    return PortfolioPolicy(name=p.get("key", KEY), risk_pct=p["risk_pct"], max_positions=p["max_positions"])


# ------------------------------------------------------------------ sygnały

def events(rec: pd.DataFrame, only_to_buy: bool = False) -> dict[str, pd.DataFrame]:
    """Podwyżki zgrupowane na (spółka, dzień publikacji): liczba podwyżek i średni wzrost ceny docelowej."""
    if rec is None or rec.empty:
        return {}
    w = rec[rec["akcja"] == "up"].copy()
    if only_to_buy:
        w = w[w["na"].fillna("").str.strip().str.lower().isin(BUY_GRADES)]
    if w.empty:
        return {}
    w["dzien"] = pd.to_datetime(w["ts"]).dt.normalize()
    ok = (w["cel"] > 0) & (w["cel_przed"] > 0)
    w["wzrost"] = np.where(ok, w["cel"] / w["cel_przed"].where(ok, 1.0) - 1, np.nan)
    g = w.groupby(["symbol", "dzien"]).agg(n=("akcja", "size"), wzrost=("wzrost", "mean")).reset_index()
    return {s: df.drop(columns="symbol").reset_index(drop=True) for s, df in g.groupby("symbol")}


def rank_value(n: int, wzrost: float) -> float:
    """Kolejność: więcej podwyżek tego dnia, potem większy wzrost ceny docelowej; brak wzrostu = najniżej."""
    if wzrost is None or not np.isfinite(wzrost):
        return n - 0.5
    return n + min(max(float(wzrost), -0.99), 10.0) / 100.0


def entry_index(sessions: pd.DatetimeIndex, day: pd.Timestamp) -> int | None:
    """Pierwsza sesja o dacie ściśle późniejszej niż dzień publikacji."""
    i = sessions.searchsorted(pd.Timestamp(day).normalize(), side="right")
    return int(i) if i < len(sessions) else None


def candidates(u: dict, ev: dict[str, pd.DataFrame], p: dict) -> list[Cand]:
    out = []
    for sym, e in ev.items():
        df = u["data"].get(sym)
        if df is None or len(df) < 2:
            continue
        allowed = u["allowed"][sym]
        o, l, c = (df[k].to_numpy(float) for k in ("open", "low", "close"))
        scale = df["scale"].to_numpy(float) if "scale" in df else np.ones(len(df))
        for r in e.itertuples():
            i = entry_index(df.index, r.dzien)
            j = df.index.searchsorted(r.dzien, side="right") - 1          # ostatnia sesja ≤ dzień publikacji
            if i is None or j < 0 or not allowed[j]:
                continue
            entry = o[i]
            if not np.isfinite(entry) or entry <= 0:
                continue
            stop = entry * (1 - p["stop_pct"])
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
            rank = rank_value(int(r.n), r.wzrost)
            if ex is None:
                out.append(Cand(p["key"], sym, r.dzien, day, float(entry), float(stop), None, None, False, "otwarta",
                                float(scale[i]), rank, dict(p)))
            else:
                k, px, at_open, why = ex
                out.append(Cand(p["key"], sym, r.dzien, day, float(entry), float(stop), df.index[k], float(px),
                                at_open, f"{why}; podwyżek {int(r.n)}", float(scale[i]), rank, dict(p)))
    return out


def simulate(u: dict, rec: pd.DataFrame, p: dict, spec: dict, cache=None) -> momentum.MomentumRun:
    cands = candidates(u, events(rec, p["only_to_buy"]), p)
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
    run.exposure = None if n is None else float((n > 0).mean())
    run.avg_positions = None if n is None else float(n.mean())
    run.gross = gross_check(cands, start)
    return run


def coverage(u: dict, rec: pd.DataFrame, start: pd.Timestamp) -> dict:
    """Ilu członków indeksu (od startu) ma jakiekolwiek wpisy rekomendacji — miara skrzywienia przetrwania."""
    members = [s for s, a in u["allowed"].items()
               if np.asarray(a)[u["data"][s].index >= start].any()] if u["allowed"] else []
    have = set(rec["symbol"]) if rec is not None and len(rec) else set()
    ups = rec[rec["akcja"] == "up"] if len(have) else rec
    return {"czlonkowie": len(members), "z_danymi": sum(1 for s in members if s in have),
            "podwyzek": int(len(ups)) if ups is not None else 0,
            "od": str(pd.to_datetime(rec["ts"]).min().date()) if len(have) else None,
            "do": str(pd.to_datetime(rec["ts"]).max().date()) if len(have) else None}


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    from . import datastore, forward, research, zrodla

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie S&P 500 (skład historyczny)…")
        u = research.load_market("US", cache)
        rec = zrodla.load_upgrades(cache, sorted(u["data"]))
        cov = coverage(u, rec, pd.Timestamp(spec["period"]["test_start"]))
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(u, rec, base, spec, cache)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            q = dict(base)
            q.update(v)
            progress(f"Odporność {v}…")
            r = simulate(u, rec, q, spec, cache)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
    finally:
        if own:
            cache.close()
    return main, rob, cov
