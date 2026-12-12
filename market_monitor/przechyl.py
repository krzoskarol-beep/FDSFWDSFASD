"""Strategia v9 — przechył: SPY jako rdzeń + satelita z sygnałów PEAD (v5) i podwyżek (v7), zawsze w pełni
zainwestowany (hipoteza nr 11, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v9-przechyl.yaml.

Mechanika dnia (jak w `research.simulate_portfolio`): wyjścia na otwarciu → wejścia (wg rankingu źródła) → wyjścia
na zamknięciu. Wejście: sprzedaż SPY za `slot_weight` wartości portfela na otwarciu i kupno spółki na tym samym
otwarciu; wyjście: sprzedaż spółki i kupno SPY za całą kwotę w tej samej chwili. Koszty każdej nogi: prowizja
od wartości + poślizg na akcję notowaną.

Kandydaci (wejścia, stopy, wyjścia) pochodzą BEZ ZMIAN z `pead.candidates` i `podwyzki.candidates` z parametrami
zamrożonych v5 i v7 — tam są testy braku zaglądania w przyszłość. Wynik transakcji do bramki = wynik spółki minus
wynik tej samej kwoty w SPY w tym samym okresie, po kosztach wszystkich nóg.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum
from .research import ClosedTrade, equal_weight_benchmark
from .strategies import Cand

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v9-przechyl.yaml"
KEY = "przechyl"


def params_from_spec(spec: dict) -> dict:
    c = spec["costs"]
    return {"slots": {k: int(v["slots"]) for k, v in spec["signals"].items()},
            "slot_weight": float(spec["portfolio"]["slot_weight"]), "only": None,
            "commission": float(c["us_commission_pct"]), "slippage": float(c["us_slippage_usd"]), "key": KEY}


def slots_for(p: dict) -> dict[str, int]:
    """Wariant `only`: wszystkie miejsca dla jednego źródła."""
    if p.get("only"):
        return {p["only"]: sum(p["slots"].values())}
    return dict(p["slots"])


@dataclass
class Pos:
    c: Cand
    src: str
    notional: float          # USD wydane na spółkę (bez kosztów)
    shares: float            # akcje notowane
    spy_in: float            # cena SPY (skorygowana) w chwili wejścia
    cost_in: float           # koszty wejścia: sprzedaż SPY + kupno spółki
    eq_in: float             # wartość portfela na otwarciu dnia wejścia
    rel: float = 1.0         # ostatnia znana cena / cena wejścia


def _leg_cost(value: float, real_px: float, p: dict) -> float:
    return abs(value) * p["commission"] + (abs(value) / real_px * p["slippage"] if real_px > 0 else 0.0)


def simulate_usd(cands: dict[str, list[Cand]], data: dict[str, pd.DataFrame], spy: pd.DataFrame,
                 p: dict, start: pd.Timestamp, end: pd.Timestamp, capital: float):
    """Zwraca (krzywa USD, transakcje [wynik względem SPY], udział satelity w sesjach, statystyki transakcji:
    brutto i netto względem SPY w % kwoty pozycji, ryzyko R jako ułamek portfela)."""
    slots = slots_for(p)
    by_day: dict[pd.Timestamp, list[tuple[str, Cand]]] = {}
    for src, lst in cands.items():
        if src not in slots:
            continue
        for c in lst:
            if start <= c.entry_day < end:
                by_day.setdefault(c.entry_day, []).append((src, c))
    spy = spy[(spy.index >= start) & (spy.index < end)]
    so, sc = spy["open"].to_numpy(float), spy["close"].to_numpy(float)
    sscale = spy["scale"].to_numpy(float) if "scale" in spy else np.ones(len(spy))
    S = capital                               # wartość SPY (na starcie całość kupiona na pierwszym otwarciu)
    S -= _leg_cost(S, so[0] * sscale[0], p) if len(spy) else 0.0
    pos: dict[str, Pos] = {}
    trades: list[ClosedTrade] = []
    stats: dict[str, list[float]] = {"brutto": [], "netto": [], "ryzyko": []}
    equity, sat = {}, {}

    def px(sym: str, d: pd.Timestamp, col: str) -> float | None:
        df = data.get(sym)
        if df is None:
            return None
        v = df[col].get(d)
        return float(v) if v is not None and np.isfinite(v) else None

    def close_pos(sym: str, d: pd.Timestamp, spy_px: float, spy_real: float) -> float:
        nonlocal S
        q = pos.pop(sym)
        c = q.c
        value = q.notional * c.exit / c.entry
        real = c.exit * c.scale
        cost_out = _leg_cost(value, real, p)
        cost_spy = _leg_cost(value - cost_out, spy_real, p)
        S += value - cost_out - cost_spy
        spy_equiv = q.notional * (spy_px / q.spy_in - 1)
        rel = (value - q.notional) - spy_equiv
        net = rel - q.cost_in - cost_out - cost_spy
        risk = q.notional * (c.entry - c.stop) / c.entry
        stats["brutto"].append(rel / q.notional)
        stats["netto"].append(net / q.notional)
        stats["ryzyko"].append(risk / q.eq_in)
        trades.append(ClosedTrade(f"{KEY}:{q.src}", sym, str(c.signal_day.date()), str(c.entry_day.date()),
                                  str(d.date()), int(round(q.shares)), c.entry * c.scale, real, risk, net,
                                  net / risk if risk > 0 else 0.0, c.reason))
        return net

    for i, d in enumerate(spy.index):
        if i > 0:
            S *= so[i] / sc[i - 1]
        spy_open_real = so[i] * sscale[i]
        # 1. wyjścia na otwarciu
        for sym in [s for s, q in pos.items() if q.c.exit_day is not None and
                    (q.c.exit_day < d or (q.c.exit_day == d and q.c.exit_at_open))]:
            close_pos(sym, d, so[i], spy_open_real)          # wyjście po dniu bez sesji SPY: najbliższe otwarcie
        # 2. wejścia (osobne miejsca dla każdego źródła, kolejność wg rankingu źródła)
        todays = by_day.get(d, [])
        if todays:
            vals = 0.0
            for sym, q in pos.items():
                o = px(sym, d, "open")
                if o is not None:
                    q.rel = o / q.c.entry
                vals += q.notional * q.rel
            eq_open = S + vals
            for src in slots:
                for _, c in sorted([x for x in todays if x[0] == src], key=lambda x: -x[1].rank):
                    if c.symbol in pos:
                        continue
                    if sum(1 for q in pos.values() if q.src == src) >= slots[src]:
                        break
                    n = p["slot_weight"] * eq_open
                    real = c.entry * c.scale
                    cost = _leg_cost(n, spy_open_real, p) + _leg_cost(n, real, p)
                    if S < n + cost:
                        continue
                    S -= n + cost
                    pos[c.symbol] = Pos(c, src, n, n / real if real > 0 else 0.0, so[i], cost, eq_open)
        # 3. sesja: SPY otwarcie → zamknięcie, wyjścia na zamknięciu
        S *= sc[i] / so[i]
        spy_close_real = sc[i] * sscale[i]
        for sym in [s for s, q in pos.items() if q.c.exit_day == d and not q.c.exit_at_open]:
            close_pos(sym, d, sc[i], spy_close_real)
        vals = 0.0
        for sym, q in pos.items():
            cl = px(sym, d, "close")
            if cl is not None:
                q.rel = cl / q.c.entry
            vals += q.notional * q.rel
        equity[d] = S + vals
        sat[d] = vals / equity[d] if equity[d] > 0 else 0.0
    return pd.Series(equity, dtype=float), trades, pd.Series(sat, dtype=float), stats


# ------------------------------------------------------------------ badanie

def tracking(eq: pd.Series, spy_close: pd.Series) -> tuple[float | None, float | None]:
    r = eq.pct_change().dropna()
    s = spy_close.reindex(eq.index).pct_change().dropna()
    x = (r - s).dropna()
    if len(x) < 60 or x.std() == 0:
        return None, None
    te = float(x.std() * math.sqrt(252))
    return te * 100, float(x.mean() * 252 / te)


def simulate(u: dict, cands: dict[str, list[Cand]], spy: pd.DataFrame, fx: pd.Series, p: dict,
             spec: dict) -> momentum.MomentumRun:
    from .spy_zmiennosc import dual_run

    start = pd.Timestamp(spec["period"]["test_start"])
    end = spy.index[-1] + pd.Timedelta(days=1)
    k0 = float(fx.sort_index().asof(start))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    eq, trades, sat, st = simulate_usd(cands, u["data"], spy, p, start, end, capital)
    s, e = str(eq.index[0].date()), str(eq.index[-1].date())
    ew = equal_weight_benchmark(u, s, e)
    ew_usd = ew["cagr_pct"] if ew else None
    ew_pln = momentum.to_pln_cagr(ew, fx)
    risk = float(np.mean(st["ryzyko"])) if st["ryzyko"] else p["slot_weight"] * 0.15
    run = dual_run(eq, trades, fx, spy["close"], spec, capital, risk, ew_usd=ew_usd, ew_pln=ew_pln)
    run.params = dict(p)
    te, ir = tracking(eq, spy["close"])
    run.info = {"sredni_satelita": float(sat.mean()) if len(sat) else None, "te_pct": te, "ir": ir,
                "brutto_wzgl_pct": float(np.mean(st["brutto"]) * 100) if st["brutto"] else None,
                "netto_wzgl_pct": float(np.mean(st["netto"]) * 100) if st["netto"] else None}
    run.exposure = run.info["sredni_satelita"]
    return run


def load_candidates(u: dict, cache, spec: dict, progress=print) -> dict[str, list[Cand]]:
    from . import forward, pead, podwyzki, zrodla

    s5 = forward.load_frozen(ROOT / spec["signals"]["pead"]["spec"])
    s7 = forward.load_frozen(ROOT / spec["signals"]["podwyzki"]["spec"])
    syms = sorted(u["data"])
    progress("Raporty kwartalne (pamięć cache.db)…")
    earn = pead.load(cache, syms)
    progress("Rekomendacje analityków (pamięć cache.db)…")
    rec = zrodla.load_upgrades(cache, syms)
    p5, p7 = pead.params_from_spec(s5), podwyzki.params_from_spec(s7)
    return {"pead": pead.candidates(u, earn, p5),
            "podwyzki": podwyzki.candidates(u, podwyzki.events(rec, p7["only_to_buy"]), p7)}


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    from . import datastore, forward, research

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie S&P 500 (skład historyczny)…")
        u = research.load_market("US", cache)
        spy = datastore.load(cache, ["SPY"], adjusted=True, with_scale=True)["SPY"]
        spy = research.clean_daily(spy)
        fx = datastore.load(cache, ["PLN=X"], adjusted=False)["PLN=X"]["close"]
        cands = load_candidates(u, cache, spec, progress)
        start = pd.Timestamp(spec["period"]["test_start"])
        cov = {k: sum(1 for c in v if c.entry_day >= start) for k, v in cands.items()}
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(u, cands, spy, fx, base, spec)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            q = dict(base)
            q.update(v)
            progress(f"Odporność {v}…")
            r = simulate(u, cands, spy, fx, q, spec)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
    finally:
        if own:
            cache.close()
    return main, rob, cov
