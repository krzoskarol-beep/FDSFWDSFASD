"""Strategia v14 — efekt Halloween („sprzedaj w maju”), profil agresywny (tylko papier, bez zleceń).

Specyfikacja zapisana przed badaniem: paper-trading/frozen/strategia-v14-halloween.yaml. Hipoteza 13 z planu:
SPY od otwarcia pierwszej sesji listopada do otwarcia pierwszej sesji maja, poza sezonem SHY.
Źródła: Bouman i Jacobsen (2002); Jacobsen i Zhang (2014). Wykonanie silnikiem v10 (`trend_wieloaktywowy.simulate`):
udział z zamknięcia ostatniej sesji miesiąca, zmiana na otwarciu pierwszej sesji następnego miesiąca.
Reguła zależy tylko od kalendarza (miesiąc następnej sesji), nie od cen — test sprawdza, że zmiana cen po dniu D
nie zmienia wyceny do dnia D.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import trend_wieloaktywowy as tw

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v14-halloween.yaml"
KEY = "halloween"
RISKY = "SPY"


def params_from_spec(spec: dict) -> dict:
    return {"spy_months": [int(m) for m in spec["signal"]["spy_months"]],
            "cost_bps_per_side": float(spec["costs"]["cost_bps_per_side"]),
            "cash": spec["universe"]["cash"]}


def targets(closes: pd.DataFrame, spy_months, cash: str) -> pd.DataFrame:
    """Udział SPY = 1, gdy miesiąc NASTĘPUJĄCY po miesiącu sesji należy do sezonu (wiersz ostatniej sesji
    października → listopad w SPY). Silnik bierze wiersz sesji poprzedzającej rebalans."""
    idx = closes.index
    nxt = (np.asarray(idx.month) % 12) + 1
    w = np.isin(nxt, list(spy_months)).astype(float)
    return pd.DataFrame({RISKY: w, cash: 1 - w}, index=idx)


def load_data(cache=None, progress=print):
    from . import datastore

    syms = [RISKY, "SHY"]
    own = cache is None
    cache = cache or datastore.connect()
    try:
        d = datastore.load(cache, syms, adjusted=True)
        raw = datastore.load(cache, ["PLN=X", "^IRX"], adjusted=False)
        need = [s for s in syms if s not in d] + [s for s in ("PLN=X", "^IRX") if s not in raw]
        if need:
            progress(f"Pobieranie brakujących notowań: {', '.join(need)}…")
            datastore.update_daily(cache, need, stooq=None)
            d = datastore.load(cache, syms, adjusted=True)
            raw = datastore.load(cache, ["PLN=X", "^IRX"], adjusted=False)
    finally:
        if own:
            cache.close()
    missing = [s for s in syms if s not in d]
    if missing:
        raise RuntimeError(f"brak notowań: {', '.join(missing)} — badanie nie rusza bez kompletu danych")
    if "PLN=X" not in raw:
        raise RuntimeError("brak kursu USD/PLN (PLN=X)")
    o, c = tw.frames(d, syms)
    return o, c, raw["PLN=X"]["close"], (raw["^IRX"]["close"] if "^IRX" in raw else None)


def equal_weight(o: pd.DataFrame, c: pd.DataFrame, cost: float, start) -> pd.Series:
    """Równa waga uniwersum: 50% SPY / 50% SHY, rebalans miesięczny tym samym silnikiem i kosztem."""
    tg = tw.constant_targets(o.index, {RISKY: 0.5, "SHY": 0.5})
    return tw.simulate(o[[RISKY, "SHY"]], c[[RISKY, "SHY"]], tg, cost, start, cash="SHY")[0]


def run_variant(o, c, p: dict, spec: dict, fx: pd.Series, irx: pd.Series | None, start, ew_usd_eq: pd.Series | None):
    from . import momentum, spy_zmiennosc

    oo, cc, cash = tw.with_cash(o, c, p["cash"], irx)
    names = [RISKY, cash]
    tg = targets(cc[names], p["spy_months"], cash)[names]
    k0 = float(fx.sort_index().asof(pd.Timestamp(start)))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    eq, eq_open, trades, turn, risky = tw.simulate(oo[names], cc[names], tg, p["cost_bps_per_side"], start,
                                                   capital, cash, key=KEY)
    ew_pln = ew_usd = None
    if ew_usd_eq is not None:
        a, b = str(eq.index[0].date()), str(eq.index[-1].date())
        ew_pln = spy_zmiennosc.buy_hold(spy_zmiennosc.to_pln(ew_usd_eq, fx), a, b)
        ew_usd = spy_zmiennosc.buy_hold(ew_usd_eq, a, b)
    risk = tw.R_VOL / math.sqrt(12) * float(risky.mean())
    run = spy_zmiennosc.dual_run(eq, trades, fx, c[RISKY], spec, capital, risk,
                                 ew_usd=ew_usd["cagr_pct"] if ew_usd else None,
                                 ew_pln=ew_pln["cagr_pct"] if ew_pln else None)
    run.params = dict(p)
    lata = (eq.index[-1] - eq.index[0]).days / 365.25
    run.info = {"sredni_udzial_ryzykowny": float(risky.mean()),
                "obrot_roczny": float(turn.sum()) / lata if lata else None,
                "equity_usd": eq, "stats_usd": tw.stats(eq)}
    run.exposure = None
    run.yearly = momentum.yearly_returns(spy_zmiennosc.to_pln(eq, fx))
    return run


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, data=None):
    from . import forward, momentum

    spec = forward.load_frozen(spec_path)
    o, c, fx, irx = data if data is not None else load_data(cache, progress)
    o, c = o[[RISKY, "SHY"]], c[[RISKY, "SHY"]]
    base = params_from_spec(spec)
    cost = base["cost_bps_per_side"]
    start = pd.Timestamp(spec["period"]["test_start"])
    ew_usd_eq = equal_weight(o, c, cost, start)
    progress(f"Wariant główny {base}…")
    main = run_variant(o, c, base, spec, fx, irx, start, ew_usd_eq)
    main.label = "główny (zapisany z góry)"
    rob = []
    for v in spec["robustness"]["variants"]:
        q = dict(base)
        q.update(v)
        if q["cash"] == "IRX" and irx is None:
            raise RuntimeError("brak notowań ^IRX — wariant gotówki IRX zapisany w specyfikacji nie może być pominięty")
        progress(f"Odporność {v}…")
        r = run_variant(o, c, q, spec, fx, irx, start, ew_usd_eq)
        r.label = tw._label(v)
        rob.append(r)
    spy = c[RISKY][c.index >= start]
    bench = {"SPY": spy / float(spy.iloc[0]), "50/50 SPY/SHY (równa waga uniwersum)": ew_usd_eq}
    full = pd.Timestamp(spec["period"]["full_start"])
    tg = targets(c, base["spy_months"], "SHY")[[RISKY, "SHY"]]
    eq_full = tw.simulate(o, c, tg, cost, full, 1.0, "SHY", key=KEY)[0]
    spy_full = c[RISKY][c.index >= eq_full.index[0]]
    curves_full = {"strategia": eq_full, "SPY": spy_full / float(spy_full.iloc[0]),
                   "50/50 SPY/SHY": equal_weight(o, c, cost, full)}
    crises = [{"nazwa": k["nazwa"], "od": k["od"], "do": k["do"],
               **{n: tw.window(e, k["od"], k["do"]) for n, e in curves_full.items()}} for k in spec["crises"]]
    eq = main.info["equity_usd"]
    years = sorted(set(eq.index.year))
    def yr(e, y):
        s = e[e.index.year == y]
        prev = e[e.index.year < y]
        base_v = float(prev.iloc[-1]) if len(prev) else float(s.iloc[0])
        return (float(s.iloc[-1]) / base_v - 1) * 100 if len(s) else None
    spy_eq = bench["SPY"]
    rocznie = [{"rok": y, "strategia": yr(eq, y), "SPY": yr(spy_eq, y)} for y in years]
    cov = {"start_danych": str(o.index[0].date()), "pelny_od": str(eq_full.index[0].date()),
           "koniec": str(o.index[-1].date()), "benchmarki": {n: tw.stats(e) for n, e in bench.items()},
           "pelny": {n: tw.stats(e) for n, e in curves_full.items()}, "kryzysy": crises, "rocznie": rocznie,
           "irx": irx is not None}
    return main, rob, cov


def extra_markdown(main, rob, cov: dict) -> str:
    from .momentum import _f

    s = main.info["stats_usd"]
    L = ["", "## Porównania w USD — okres bramki", "",
         "| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe (bez stopy wolnej) |", "|---|---:|---:|---:|---:|",
         f"| Strategia (wariant główny) | {_f(s['cagr_pct'], '+.1f')}% | {_f(s['max_dd_pct'])}% | {_f(s['vol_pct'])}% | {_f(s['sharpe'], '.2f')} |"]
    for n, b in cov["benchmarki"].items():
        L.append(f"| {n} | {_f(b['cagr_pct'], '+.1f')}% | {_f(b['max_dd_pct'])}% | {_f(b['vol_pct'])}% | {_f(b['sharpe'], '.2f')} |")
    L += ["", "## Rok po roku SPY i strategia (USD, %)", "", "| Rok | Strategia | SPY |", "|---|---:|---:|"]
    for r in cov["rocznie"]:
        L.append(f"| {r['rok']} | {_f(r['strategia'], '+.1f')} | {_f(r['SPY'], '+.1f')} |")
    L += ["", f"## Okres pełny od {cov['pelny_od']} (informacyjnie, USD)", "",
          "| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe |", "|---|---:|---:|---:|---:|"]
    for n, b in cov["pelny"].items():
        L.append(f"| {n} | {_f(b['cagr_pct'], '+.1f')}% | {_f(b['max_dd_pct'])}% | {_f(b['vol_pct'])}% | {_f(b['sharpe'], '.2f')} |")
    L += ["", "## Kryzysy (szczyt → dołek SPY, USD, ceny z dywidendami)", "",
          "| Okno | Strategia: zwrot / obsunięcie | SPY | 50/50 SPY/SHY |", "|---|---:|---:|---:|"]
    for k in cov["kryzysy"]:
        def cell(v):
            return "—" if not v else f"{v['zwrot_pct']:+.1f}% / {v['dd_pct']:.1f}%"
        L.append(f"| {k['nazwa']} ({k['od']} – {k['do']}) | {cell(k.get('strategia'))} | {cell(k.get('SPY'))} | "
                 f"{cell(k.get('50/50 SPY/SHY'))} |")
    L += ["", "## Odporność w USD", "", "| Wariant | CAGR USD | DD USD | Sharpe USD | DSR USD | Obrót roczny |",
          "|---|---:|---:|---:|---:|---:|"]
    for r in [main] + rob:
        u = r.usd
        L.append(f"| {r.label} | {_f(u['cagr_pct'], '+.1f')}% | {_f(u['max_dd_pct'])}% | {_f(u['sharpe'], '.2f')} | "
                 f"{_f(u['dsr'], '.2f')} | {_f(r.info['obrot_roczny'], '.2f')}× |")
    return "\n".join(L) + "\n"
