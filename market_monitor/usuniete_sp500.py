"""Strategia v19 — odbicie po usunięciu z S&P 500: rdzeń SPY + spółki usunięte (hipoteza nr 20, papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v19-usuniete-sp500.yaml.
Chen, Noronha i Singal (2004), JF 59(4); Harris i Gurel (1986).

Wszystkie operacje na zamknięciu. Dzień wejścia = pierwsza sesja rdzenia ≥ data końca przynależności (koniec
wyłącznie, data publiczna). Kupno spółki za `slot_weight` wartości portfela ze sprzedaży rdzenia, trzymanie
`hold_sessions` sesji, potem sprzedaż i kupno rdzenia. Gdy notowania spółki się urywają — zamknięcie po ostatniej
znanej cenie na pierwszej sesji bez notowania. Wynik transakcji = wynik spółki minus ta sama kwota w rdzeniu.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .research import ClosedTrade

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v19-usuniete-sp500.yaml"
KEY = "usuniete_sp500"
R_VOL = 0.15
MIN_REAL_PX = 1.0     # poprawka 30.12 po 1. przebiegu: cena notowana < 1 $ = błędna seria (ticker innej spółki)


def params_from_spec(spec: dict) -> dict:
    c = spec["costs"]
    return {"hold_sessions": int(spec["signal"]["hold_sessions"]), "max_positions": int(spec["signal"]["max_positions"]),
            "slot_weight": float(spec["portfolio"]["slot_weight"]), "core": spec["universe"]["core"],
            "commission": float(c["us_commission_pct"]), "slippage": float(c["us_slippage_usd"])}


def deletions(members: pd.DataFrame) -> pd.DataFrame:
    """Końce okresów przynależności, po których ta sama nazwa nie wraca do indeksu tego samego dnia."""
    m = members.dropna(subset=["end"])
    starts = set(zip(members["symbol"], members["start"]))
    rows = [(r.symbol, r.end) for r in m.itertuples() if (r.symbol, r.end) not in starts]
    return pd.DataFrame(rows, columns=["symbol", "end"]).sort_values(["end", "symbol"]).reset_index(drop=True)


def entries(dels: pd.DataFrame, calendar: pd.DatetimeIndex, start) -> list[tuple[pd.Timestamp, str]]:
    """(dzień wejścia, spółka): pierwsza sesja kalendarza ≥ data końca, nie wcześniej niż start."""
    out = []
    for r in dels.itertuples():
        k = calendar.searchsorted(r.end)
        if k < len(calendar) and calendar[k] >= pd.Timestamp(start):
            out.append((calendar[k], r.symbol))
    return sorted(out)


@dataclass
class Pos:
    symbol: str
    k_in: int
    notional: float
    value: float
    last_px: float
    core_in: float
    cost_in: float


def _leg(value: float, real_px: float, p: dict) -> float:
    return abs(value) * p["commission"] + (abs(value) / real_px * p["slippage"] if real_px > 0 else 0.0)


def simulate_usd(core: pd.DataFrame, data: dict[str, pd.DataFrame], ents: list, p: dict, start, capital: float):
    """Zwraca (krzywa USD, transakcje, udział satelity, statystyki: wejścia, pominięte bez ceny / bez miejsca)."""
    core = core[core.index >= pd.Timestamp(start)]
    cal = core.index
    cc = core["close"].to_numpy(float)
    cscale = core["scale"].to_numpy(float) if "scale" in core else np.ones(len(core))
    by_day: dict[pd.Timestamp, list[str]] = {}
    for d, s in ents:
        by_day.setdefault(d, []).append(s)
    C = capital - _leg(capital, cc[0] * cscale[0], p) if len(cal) else capital
    pos: dict[str, Pos] = {}
    trades, eq, sat = [], {}, {}
    st = {"wejscia": 0, "bez_ceny": 0, "bez_miejsca": 0, "brutto": [], "netto": []}
    r_mult = R_VOL * math.sqrt(p["hold_sessions"] / 252)

    def close_pos(sym: str, i: int, reason: str) -> None:
        nonlocal C
        q = pos.pop(sym)
        df = data[sym]
        real = q.last_px * float(df["scale"].asof(cal[i]) if "scale" in df else 1.0)
        cost_out = _leg(q.value, real, p)
        cost_core = _leg(q.value - cost_out, cc[i] * cscale[i], p)
        C += q.value - cost_out - cost_core
        rel = (q.value - q.notional) - q.notional * (cc[i] / q.core_in - 1)
        net = rel - q.cost_in - cost_out - cost_core
        risk = q.notional * r_mult
        st["brutto"].append(rel / q.notional)
        st["netto"].append(net / q.notional)
        trades.append(ClosedTrade(KEY, sym, str(cal[q.k_in].date()), str(cal[q.k_in].date()), str(cal[i].date()), 0,
                                  0.0, q.last_px, risk, net, net / risk, reason))

    for i, d in enumerate(cal):
        if i > 0:
            C *= cc[i] / cc[i - 1]
        for sym in list(pos):
            q = pos[sym]
            df = data[sym]
            if d > df.index[-1]:
                close_pos(sym, i, "koniec notowań")
                continue
            v = df["close"].get(d)
            if v is not None and np.isfinite(v):
                q.value *= float(v) / q.last_px
                q.last_px = float(v)
            if i - q.k_in >= p["hold_sessions"]:
                close_pos(sym, i, f"{p['hold_sessions']} sesji")
        for sym in sorted(by_day.get(d, [])):
            df = data.get(sym)
            v = None if df is None else df["close"].get(d)
            real = None if v is None or not np.isfinite(v) else \
                float(v) * float(df["scale"].get(d, 1.0) if "scale" in df else 1.0)
            if real is None or not np.isfinite(real) or real < MIN_REAL_PX:
                st["bez_ceny"] += 1                   # brak notowania albo błędna seria (inna spółka pod tickerem)
                continue
            if sym in pos or len(pos) >= p["max_positions"]:
                st["bez_miejsca"] += 1
                continue
            total = C + sum(q.value for q in pos.values())
            n = p["slot_weight"] * total
            cost = _leg(n, cc[i] * cscale[i], p) + _leg(n, real, p)
            if C < n + cost:
                st["bez_miejsca"] += 1
                continue
            C -= n + cost
            pos[sym] = Pos(sym, i, n, n, float(v), cc[i], cost)
            st["wejscia"] += 1
        vals = sum(q.value for q in pos.values())
        eq[d] = C + vals
        sat[d] = vals / eq[d] if eq[d] > 0 else 0.0
    return pd.Series(eq, dtype=float), trades, pd.Series(sat, dtype=float), st


def simulate(u: dict, cores: dict[str, pd.DataFrame], ents: list, fx: pd.Series, p: dict, spec: dict):
    from . import momentum
    from .research import equal_weight_benchmark
    from .spy_zmiennosc import dual_run

    start = pd.Timestamp(spec["period"]["test_start"])
    k0 = float(fx.sort_index().asof(start))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    eq, trades, sat, st = simulate_usd(cores[p["core"]], u["data"], ents, p, start, capital)
    s, e = str(eq.index[0].date()), str(eq.index[-1].date())
    ew = equal_weight_benchmark(u, s, e)
    run = dual_run(eq, trades, fx, cores["SPY"]["close"], spec, capital, p["slot_weight"] * R_VOL,
                   ew_usd=ew["cagr_pct"] if ew else None, ew_pln=momentum.to_pln_cagr(ew, fx))
    run.params = dict(p)
    run.info = {"sredni_satelita": float(sat.mean()) if len(sat) else None,
                **{k: st[k] for k in ("wejscia", "bez_ceny", "bez_miejsca")},
                "brutto_wzgl_pct": float(np.mean(st["brutto"]) * 100) if st["brutto"] else None,
                "netto_wzgl_pct": float(np.mean(st["netto"]) * 100) if st["netto"] else None}
    run.exposure = run.info["sredni_satelita"]
    return run


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    from . import datastore, forward, research, universe

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie S&P 500 (skład historyczny)…")
        u = research.load_market("US", cache, offline=True)
        members = universe.load_membership(cache, universe.SP500)
        cores = {s: research.clean_daily(df) for s, df in
                 datastore.load(cache, ["SPY", "BIL"], adjusted=True, with_scale=True).items()}
        fx = datastore.load(cache, ["PLN=X"], adjusted=False)["PLN=X"]["close"]
    finally:
        if own:
            cache.close()
    start = pd.Timestamp(spec["period"]["test_start"])
    dels = deletions(members)
    ents = entries(dels, cores["SPY"].index, start)
    cov = {"usuniec": len(ents), "z_notowaniami": sum(1 for _, s in ents if s in u["data"]),
           "zrodlo": spec["universe"]["source"]}
    base = params_from_spec(spec)
    progress(f"Wariant główny {base}…")
    main = simulate(u, cores, ents, fx, base, spec)
    main.label = "główny (zapisany z góry)"
    rob = []
    for v in spec["robustness"]["variants"]:
        q = dict(base)
        q.update(v)
        progress(f"Odporność {v}…")
        r = simulate(u, cores, ents, fx, q, spec)
        r.label = ", ".join(f"{k}={v[k]}" for k in v)
        rob.append(r)
    return main, rob, cov
