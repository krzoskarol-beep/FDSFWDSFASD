"""Strategia v16 — zwrot nocny, SPY (hipoteza nr 15, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v16-zwrot-nocny.yaml.
Cooper, Cliff i Gulen (2008); Kelly i Clark (2011); Lou, Polk i Skouras (2019).

Kupno SPY na zamknięciu sesji t, sprzedaż na otwarciu sesji t+1; w dzień gotówka bez odsetek. Decyzja zależy
tylko od kalendarza (czy jutro jest sesja, ewentualnie czy to noc weekendowa), nie od cen — wynik nocy t zależy
tylko od C[t] i O[t+1].
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from .research import ClosedTrade

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v16-zwrot-nocny.yaml"
KEY = "zwrot_nocny"
SYMBOL = "SPY"
R_VOL = 0.15                       # R = wartość pozycji × 15% / √252


def params_from_spec(spec: dict) -> dict:
    return {"cost_bps_per_side": float(spec["costs"]["cost_bps_per_side"]),
            "skip_weekends": bool(spec["signal"]["skip_weekends"])}


def simulate_usd(o: pd.Series, c: pd.Series, p: dict, start, capital: float):
    """Krzywa kapitału (na zamknięciu każdej sesji) i lista nocy. Noc t: wejście C[t], wyjście O[t+1]."""
    idx = c.index[c.index >= pd.Timestamp(start)]
    cost = p["cost_bps_per_side"] / 10_000
    eq = capital
    values, trades = [], []
    for k in range(len(idx)):
        day = idx[k]
        if k > 0:
            prev = idx[k - 1]
            weekend = (day - prev).days > 1 and prev.weekday() == 4
            if not (p["skip_weekends"] and weekend):
                v0 = eq * (1 - cost)                              # kupno na zamknięciu prev (koszt od obrotu)
                v1 = v0 * float(o[day]) / float(c[prev])           # wartość na otwarciu day
                out = v1 * (1 - cost)                              # sprzedaż na otwarciu
                pnl = out - eq
                r_unit = eq * R_VOL / math.sqrt(252)
                trades.append(ClosedTrade(KEY, SYMBOL, str(prev.date()), str(prev.date()), str(day.date()), 0,
                                          float(c[prev]), float(o[day]), r_unit, pnl, pnl / r_unit,
                                          "noc" + (" (weekend)" if weekend else "")))
                eq = out
        values.append(eq)
    return pd.Series(values, index=idx), trades


def run_variant(o, c, p: dict, spec: dict, fx: pd.Series, start):
    from . import momentum, spy_zmiennosc

    k0 = float(fx.sort_index().asof(pd.Timestamp(start)))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    eq, trades = simulate_usd(o, c, p, start, capital)
    a, b = str(eq.index[0].date()), str(eq.index[-1].date())
    spy_usd = spy_zmiennosc.buy_hold(c, a, b)
    spy_pln = spy_zmiennosc.buy_hold(spy_zmiennosc.to_pln(c, fx), a, b)
    risk = R_VOL / math.sqrt(252)
    run = spy_zmiennosc.dual_run(eq, trades, fx, c, spec, capital, risk,
                                 ew_usd=spy_usd["cagr_pct"] if spy_usd else None,
                                 ew_pln=spy_pln["cagr_pct"] if spy_pln else None)
    run.params = dict(p)
    nights = pd.Series([t.pnl_pln for t in trades])
    gross = pd.Series([t.exit / t.entry - 1 for t in trades])
    run.info = {"noce": len(trades), "sredni_zwrot_nocy_brutto_pb": float(gross.mean() * 10_000) if len(gross) else None,
                "trafnosc_brutto": float((gross > 0).mean()) if len(gross) else None,
                "equity_usd": eq, "zysk_netto_usd": float(nights.sum()) if len(nights) else 0.0}
    run.exposure = None
    run.yearly = momentum.yearly_returns(spy_zmiennosc.to_pln(eq, fx))
    return run


def load_data(cache=None):
    from . import datastore

    own = cache is None
    cache = cache or datastore.connect()
    try:
        d = datastore.load(cache, [SYMBOL], adjusted=True)
        raw = datastore.load(cache, ["PLN=X"], adjusted=False)
    finally:
        if own:
            cache.close()
    if SYMBOL not in d or "PLN=X" not in raw:
        raise RuntimeError("brak notowań SPY albo kursu USD/PLN — badanie nie rusza bez kompletu danych")
    df = d[SYMBOL].dropna(subset=["open", "close"])
    return df["open"], df["close"], raw["PLN=X"]["close"]


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, data=None):
    from . import forward

    spec = forward.load_frozen(spec_path)
    o, c, fx = data if data is not None else load_data(cache)
    start = pd.Timestamp(spec["period"]["test_start"])
    base = params_from_spec(spec)
    progress(f"Wariant główny {base}…")
    main = run_variant(o, c, base, spec, fx, start)
    main.label = "główny (zapisany z góry)"
    rob = []
    for v in spec["robustness"]["variants"]:
        q = dict(base)
        q.update(v)
        progress(f"Odporność {v}…")
        r = run_variant(o, c, q, spec, fx, start)
        r.label = ", ".join(f"{k}={v[k]}" for k in v)
        rob.append(r)
    cc = c[c.index >= start]
    oo = o[o.index >= start]
    night = (oo / cc.shift(1)).dropna()
    day = (cc / oo).dropna()
    cov = {"start": str(cc.index[0].date()), "koniec": str(cc.index[-1].date()),
           "noc_skumulowana_pct": float((night.prod() - 1) * 100), "dzien_skumulowany_pct": float((day.prod() - 1) * 100),
           "spy_pct": float((cc.iloc[-1] / cc.iloc[0] - 1) * 100)}
    return main, rob, cov
