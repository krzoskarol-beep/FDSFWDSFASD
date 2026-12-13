"""Strategia v10 — zdywersyfikowany trend wielohoryzontowy (profil agresywny, tylko papier, bez zleceń).

Specyfikacja zapisana przed badaniem: paper-trading/frozen/strategia-v10-trend-wieloaktywowy.yaml. Reguła z kodu
Karola (`diversified_trend.py`): 6 aktywów po 1/6, udział aktywa = 1/6 × odsetek horyzontów z dodatnim trendem,
reszta w gotówce (SHY). Sygnał z zamknięcia ostatniej sesji miesiąca, wykonanie na otwarciu pierwszej sesji
następnego miesiąca; w środku miesiąca udziały dryfują z cenami.

Ta sama pętla co `diversified_trend.simulate` (test sprawdza zgodność co do sesji), rozszerzona o: start okresu,
kapitał, wycenę na zamknięciu, transakcje do bramki (miesiąc trzymania jednego aktywa), warianty gotówki i porównania
(SPY, 60/40, równa waga, mieszanka SPY/SHY o podobnym ryzyku, okna kryzysów). Bramka w PLN i w USD z
`spy_zmiennosc.dual_run`.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import diversified_trend as dt
from .research import ClosedTrade, max_drawdown_pct

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v10-trend-wieloaktywowy.yaml"
KEY = "trend_wieloaktywowy"
R_VOL = 0.15                      # R = wartość części × 15% / √12 (jak v8; zapisane w specyfikacji)


def params_from_spec(spec: dict) -> dict:
    return {"lookbacks": list(spec["signal"]["lookbacks"]),
            "cost_bps_per_side": float(spec["costs"]["cost_bps_per_side"]),
            "cash": spec["universe"]["cash"]}


def targets(closes: pd.DataFrame, lookbacks, assets, cash: str) -> pd.DataFrame:
    """Udziały docelowe z zamknięć: 1/len(assets) × odsetek horyzontów z zamknięciem wyższym niż n sesji temu."""
    if closes.isna().any().any() or (closes <= 0).any().any():
        raise ValueError("brak albo niedodatnie ceny")
    prices = closes.loc[:, list(assets)]
    votes = sum((prices > prices.shift(n)).astype(float) for n in lookbacks) / len(lookbacks)
    w = votes / len(assets)
    w[cash] = 1 - w.sum(axis=1)
    w.iloc[:max(lookbacks)] = np.nan               # bez pełnej historii najdłuższego horyzontu nie ma sygnału
    return w


def constant_targets(index: pd.Index, weights: dict[str, float]) -> pd.DataFrame:
    if abs(sum(weights.values()) - 1) > 1e-9 or min(weights.values()) < 0:
        raise ValueError("wagi stałe muszą być nieujemne i sumować się do 1")
    return pd.DataFrame({k: float(v) for k, v in weights.items()}, index=index)


def simulate(opens: pd.DataFrame, closes: pd.DataFrame, tg: pd.DataFrame, cost_bps: float,
             start: pd.Timestamp | None, capital: float = 1.0, cash: str | None = None, key: str = KEY):
    """Zwraca (wycena na zamknięciach, wycena na otwarciach po rebalansie, transakcje, obrót, udział ryzykowny).

    Rebalans na pierwszej sesji okresu (`start`) i na pierwszej sesji każdego kolejnego miesiąca, do udziałów
    z wiersza sesji POPRZEDNIEJ (znane tylko jej zamknięcie). `cash`: kolumna gotówki (nie daje transakcji)."""
    names = list(tg.columns)
    if not opens.index.equals(closes.index) or not opens.index.is_unique or not opens.index.is_monotonic_increasing:
        raise ValueError("ceny muszą mieć wspólny, rosnący kalendarz")
    if not tg.index.equals(opens.index):
        raise ValueError("udziały docelowe muszą mieć kalendarz cen")
    if not np.isfinite(cost_bps) or not 0 <= cost_bps <= 1000:
        raise ValueError("nieprawidłowy koszt")
    o = opens.loc[:, names].to_numpy(float)
    c = closes.loc[:, names].to_numpy(float)
    if not np.isfinite(o).all() or not np.isfinite(c).all() or (o <= 0).any() or (c <= 0).any():
        raise ValueError("ceny muszą być kompletne i dodatnie")
    t = tg.to_numpy(float)
    idx = opens.index
    i0 = 0 if start is None else int(idx.searchsorted(pd.Timestamp(start)))
    if i0 < 1 or i0 >= len(idx):
        raise ValueError("start musi mieć przed sobą co najmniej jedną sesję (sygnał) i leżeć w danych")
    if np.isnan(t[i0 - 1]).any():
        raise ValueError("za krótka rozgrzewka: brak sygnału przed startem")
    periods = idx.to_period("M")
    ci = names.index(cash) if cash in names else None
    w = np.zeros(len(names))
    if ci is not None:
        w[ci] = 1.0
    else:
        w[:] = t[i0 - 1]
    eq = float(capital)
    eq_close, eq_open, turn, risky = {}, {}, {}, {}
    trades: list[ClosedTrade] = []
    sleeves: dict[int, tuple] = {}
    for i in range(i0, len(idx)):
        if i > i0:
            rel = o[i] / o[i - 1]
            g = float(w @ rel)
            eq *= g
            w = w * rel / g
        if i == i0 or periods[i] != periods[i - 1]:
            for a, (day0, v0, cost0) in sleeves.items():
                v1 = w[a] * eq
                pnl = v1 - v0 - cost0
                r_unit = v0 * R_VOL / math.sqrt(12)
                trades.append(ClosedTrade(key, names[a], str(day0.date()), str(day0.date()), str(idx[i].date()), 0, 0.0, 0.0, r_unit, pnl,
                                          pnl / r_unit if r_unit > 0 else 0.0, f"udział {v0 / (eq_open[day0]):.1%}"))
            new = t[i - 1].copy()
            if np.isnan(new).any():
                raise ValueError(f"brak sygnału dla {idx[i].date()}")
            dw = np.abs(new - w)
            costs = eq * dw * cost_bps / 10000
            turn[idx[i]] = float(dw.sum())
            eq -= float(costs.sum())
            w = new
            eq_open[idx[i]] = eq
            sleeves = {a: (idx[i], w[a] * eq, float(costs[a])) for a in range(len(names))
                       if a != ci and w[a] > 0}
        eq_close[idx[i]] = eq * float(w @ (c[i] / o[i]))
        risky[idx[i]] = float(1 - w[ci]) if ci is not None else 1.0
    return (pd.Series(eq_close, dtype=float), pd.Series(eq_open, dtype=float), trades,
            pd.Series(turn, dtype=float), pd.Series(risky, dtype=float))


# ------------------------------------------------------------------ dane

def cash_prices(index: pd.Index, mode: str, irx: pd.Series | None = None) -> pd.Series:
    """Syntetyczna „cena” gotówki: ZERO = stała; IRX = narastanie wg stopy bonów 13-tyg. z poprzedniej sesji / 252."""
    if mode == "ZERO":
        return pd.Series(1.0, index=index)
    if mode == "IRX":
        if irx is None or not len(irx):
            raise ValueError("wariant IRX wymaga notowań ^IRX")
        y = irx.sort_index().reindex(irx.index.union(index)).ffill().reindex(index)
        daily = (y.shift(1).fillna(0.0).clip(lower=0) / 100 / 252)
        return (1 + daily).cumprod()
    raise ValueError(f"nieznany tryb gotówki {mode}")


def frames(data: dict[str, pd.DataFrame], symbols: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    o = pd.concat({s: data[s]["open"] for s in symbols}, axis=1).dropna()
    c = pd.concat({s: data[s]["close"] for s in symbols}, axis=1).reindex(o.index)
    keep = c.notna().all(axis=1) & (o > 0).all(axis=1) & (c > 0).all(axis=1)
    return o[keep], c[keep]


def with_cash(o: pd.DataFrame, c: pd.DataFrame, mode: str, irx: pd.Series | None) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    if mode in ("ZERO", "IRX"):
        px = cash_prices(o.index, mode, irx)
        o2, c2 = o.drop(columns=["SHY"], errors="ignore").copy(), c.drop(columns=["SHY"], errors="ignore").copy()
        o2[mode], c2[mode] = px, px
        return o2, c2, mode
    return o, c, mode


# ------------------------------------------------------------------ statystyki i porównania

def stats(eq: pd.Series) -> dict:
    eq = eq.dropna()
    r = eq.pct_change().dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    vol = float(r.std())
    return {"cagr_pct": float(((eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1) * 100) if years > 0 else None,
            "max_dd_pct": max_drawdown_pct(eq), "vol_pct": vol * math.sqrt(252) * 100,
            "sharpe": float(r.mean() / vol * math.sqrt(252)) if vol > 0 else None}


def window(eq: pd.Series, od: str, do: str) -> dict | None:
    blk = eq[(eq.index >= pd.Timestamp(od)) & (eq.index <= pd.Timestamp(do))].dropna()
    if len(blk) < 2:
        return None
    base = float(eq[eq.index < pd.Timestamp(od)].iloc[-1]) if (eq.index < pd.Timestamp(od)).any() else float(blk.iloc[0])
    return {"zwrot_pct": (float(blk.iloc[-1]) / base - 1) * 100,
            "dd_pct": max_drawdown_pct(pd.concat([pd.Series([base], index=[blk.index[0] - pd.Timedelta(days=1)]), blk]))}


def risk_matched_weight(o: pd.DataFrame, c: pd.DataFrame, start, target_vol: float, cost_bps: float) -> float:
    """Udział SPY w stałej mieszance SPY/SHY (rebalans miesięczny) o zmienności dziennej równej docelowej. Ex post."""
    def vol(x):
        tg = constant_targets(o.index, {"SPY": x, "SHY": 1 - x})
        eq = simulate(o[["SPY", "SHY"]], c[["SPY", "SHY"]], tg, cost_bps, start, cash="SHY")[0]
        return stats(eq)["vol_pct"]
    lo, hi = 0.0, 1.0
    if vol(hi) <= target_vol:
        return 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if vol(mid) < target_vol else (lo, mid)
    return (lo + hi) / 2


def benchmarks(o: pd.DataFrame, c: pd.DataFrame, start, cost_bps: float, assets, target_vol: float | None = None):
    """Krzywe kapitału (USD, start = 1) porównań zapisanych w specyfikacji."""
    out = {"SPY": c["SPY"][c.index >= pd.Timestamp(start)] / float(c["SPY"][c.index >= pd.Timestamp(start)].iloc[0])}
    sixty = constant_targets(o.index, {"SPY": 0.6, "IEF": 0.4})
    out["60/40 SPY/IEF"] = simulate(o[["SPY", "IEF"]], c[["SPY", "IEF"]], sixty, cost_bps, start)[0]
    ew = constant_targets(o.index, {a: 1 / len(assets) for a in assets})
    out["równa waga 6 aktywów"] = simulate(o[list(assets)], c[list(assets)], ew, cost_bps, start)[0]
    x = None
    if target_vol is not None:
        x = risk_matched_weight(o, c, start, target_vol, cost_bps)
        mix = constant_targets(o.index, {"SPY": x, "SHY": 1 - x})
        out[f"SPY/SHY {x:.0%}/{1 - x:.0%} (podobne ryzyko, ex post)"] = simulate(o[["SPY", "SHY"]], c[["SPY", "SHY"]],
                                                                                mix, cost_bps, start, cash="SHY")[0]
    return out, x


# ------------------------------------------------------------------ badanie

def run_variant(o, c, p: dict, spec: dict, fx: pd.Series, irx: pd.Series | None, start, ew_usd_eq: pd.Series):
    from . import momentum, spy_zmiennosc

    oo, cc, cash = with_cash(o, c, p["cash"], irx)
    assets = list(spec["universe"]["symbols"])
    tg = targets(cc[assets + [cash]], p["lookbacks"], assets, cash)[assets + [cash]]
    k0 = float(fx.sort_index().asof(pd.Timestamp(start)))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    eq, eq_open, trades, turn, risky = simulate(oo[assets + [cash]], cc[assets + [cash]], tg,
                                                p["cost_bps_per_side"], start, capital, cash)
    ew_pln = spy_zmiennosc.buy_hold(spy_zmiennosc.to_pln(ew_usd_eq, fx), str(eq.index[0].date()),
                                    str(eq.index[-1].date()))
    ew_usd = spy_zmiennosc.buy_hold(ew_usd_eq, str(eq.index[0].date()), str(eq.index[-1].date()))
    risk = R_VOL / math.sqrt(12) * float(risky.mean())
    run = spy_zmiennosc.dual_run(eq, trades, fx, c["SPY"], spec, capital, risk,
                                 ew_usd=ew_usd["cagr_pct"] if ew_usd else None,
                                 ew_pln=ew_pln["cagr_pct"] if ew_pln else None)
    run.params = dict(p)
    lata = (eq.index[-1] - eq.index[0]).days / 365.25
    run.info = {"sredni_udzial_ryzykowny": float(risky.mean()), "obrot_roczny": float(turn.sum()) / lata if lata else None,
                "equity_usd": eq, "stats_usd": stats(eq)}
    run.exposure = None
    run.yearly = momentum.yearly_returns(spy_zmiennosc.to_pln(eq, fx))
    return run


def _label(v: dict) -> str:
    parts = []
    for k, x in v.items():
        if k == "lookbacks":
            parts.append("horyzonty " + "/".join(str(n) for n in x))
        elif k == "cost_bps_per_side":
            parts.append(f"koszt {x:g} pb")
        elif k == "cash":
            parts.append({"IRX": "gotówka = bony 13-tyg. (^IRX)", "ZERO": "gotówka bez odsetek"}.get(x, f"gotówka {x}"))
        else:
            parts.append(f"{k}={x}")
    return ", ".join(parts)


def load_data(cache=None, progress=print):
    from . import datastore

    syms = ["SPY", "EFA", "EEM", "IEF", "GLD", "VNQ", "SHY"]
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
    o, c = frames(d, syms)
    return o, c, raw["PLN=X"]["close"], (raw["^IRX"]["close"] if "^IRX" in raw else None)


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, data=None):
    from . import forward

    spec = forward.load_frozen(spec_path)
    o, c, fx, irx = data if data is not None else load_data(cache, progress)
    assets = list(spec["universe"]["symbols"])
    base = params_from_spec(spec)
    cost = base["cost_bps_per_side"]
    start = pd.Timestamp(spec["period"]["test_start"])
    ew_eq = constant_targets(o.index, {a: 1 / len(assets) for a in assets})
    ew_usd_eq = simulate(o[assets], c[assets], ew_eq, cost, start)[0]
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
        r.label = _label(v)
        rob.append(r)
    # porównania w okresie bramki (USD)
    vol = main.info["stats_usd"]["vol_pct"]
    bench, x = benchmarks(o, c, start, cost, assets, target_vol=vol)
    # okres pełny (informacyjnie): strategia i porównania od full_start
    full = pd.Timestamp(spec["period"]["full_start"])
    tg = targets(c[assets + ["SHY"]], base["lookbacks"], assets, "SHY")[assets + ["SHY"]]
    eq_full = simulate(o[assets + ["SHY"]], c[assets + ["SHY"]], tg, cost, full, 1.0, "SHY")[0]
    bench_full, _ = benchmarks(o, c, full, cost, assets)
    curves_full = {"strategia": eq_full, **bench_full}
    crises = []
    for k in spec["crises"]:
        crises.append({"nazwa": k["nazwa"], "od": k["od"], "do": k["do"],
                       **{n: window(eq, k["od"], k["do"]) for n, eq in curves_full.items()
                          if n in ("strategia", "SPY", "60/40 SPY/IEF")}})
    cov = {"start_danych": str(o.index[0].date()), "pelny_od": str(eq_full.index[0].date()), "koniec": str(o.index[-1].date()),
           "benchmarki": {n: stats(e) for n, e in bench.items()}, "mieszanka_spy": x,
           "pelny": {n: stats(e) for n, e in curves_full.items()}, "kryzysy": crises,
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
    L += ["", "Mieszanka o podobnym ryzyku jest dobrana po fakcie (ta sama zmienność dzienna co strategia w tym "
          "samym okresie) — to porównanie informacyjne, nie część bramki.", "",
          f"## Okres pełny od {cov['pelny_od']} (informacyjnie, USD)", "",
          "| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe |", "|---|---:|---:|---:|---:|"]
    for n, b in cov["pelny"].items():
        L.append(f"| {n} | {_f(b['cagr_pct'], '+.1f')}% | {_f(b['max_dd_pct'])}% | {_f(b['vol_pct'])}% | {_f(b['sharpe'], '.2f')} |")
    L += ["", "## Kryzysy (szczyt → dołek SPY, USD, ceny z dywidendami)", "",
          "| Okno | Strategia: zwrot / obsunięcie | SPY | 60/40 |", "|---|---:|---:|---:|"]
    for k in cov["kryzysy"]:
        def cell(v):
            return "—" if not v else f"{v['zwrot_pct']:+.1f}% / {v['dd_pct']:.1f}%"
        L.append(f"| {k['nazwa']} ({k['od']} – {k['do']}) | {cell(k.get('strategia'))} | {cell(k.get('SPY'))} | "
                 f"{cell(k.get('60/40 SPY/IEF'))} |")
    L += ["", "## Odporność w USD", "", "| Wariant | CAGR USD | DD USD | Sharpe USD | DSR USD | Obrót roczny |",
          "|---|---:|---:|---:|---:|---:|"]
    for r in [main] + rob:
        u = r.usd
        L.append(f"| {r.label} | {_f(u['cagr_pct'], '+.1f')}% | {_f(u['max_dd_pct'])}% | {_f(u['sharpe'], '.2f')} | "
                 f"{_f(u['dsr'], '.2f')} | {_f(r.info['obrot_roczny'], '.2f')}× |")
    return "\n".join(L) + "\n"
