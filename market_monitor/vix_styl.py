"""Strategia v18 — rotacja wartość/wzrost sygnałem VIX, ETF IWD/IWF (hipoteza nr 19, profil agresywny, papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v18-vix-styl.yaml.
Copeland i Copeland (1999), „Market Timing: Style and Size Rotation Using the VIX”, FAJ 55(2).

Na zamknięciu sesji t: odchylenie VIX od SMA75 (ze świecą t). ≥ +próg → 100% IWD, ≤ −próg → 100% IWF, trzymanie
N sesji (nowy sygnał liczy od nowa), poza sygnałem 50/50 z rebalansem na pierwszej sesji miesiąca. Zmiana na
zamknięciu t działa od zwrotu t→t+1, więc decyzja używa tylko danych do zamknięcia t.
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from .research import ClosedTrade

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v18-vix-styl.yaml"
KEY = "vix_styl"
VALUE, GROWTH, VIX = "IWD", "IWF", "^VIX"
R_VOL = 0.15                       # R = wartość × 15% × √(n/252)


def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    return {"sma": int(s["sma"]), "threshold": float(s["threshold"]), "hold_sessions": int(s["hold_sessions"]),
            "cost_bps_per_side": float(spec["costs"]["cost_bps_per_side"])}


def deviation(vix: pd.Series, sma: int) -> pd.Series:
    """(VIX − SMA) / SMA na zamknięciu, ze świecą bieżącą (jak u autorów)."""
    m = vix.rolling(sma, min_periods=sma).mean()
    return (vix - m) / m


def states(dev: pd.Series, sessions: pd.DatetimeIndex, p: dict) -> pd.Series:
    """Stan po zamknięciu każdej sesji: "V" (100% IWD), "G" (100% IWF) albo "N" (50/50)."""
    d = dev.reindex(sessions)
    out, state, left = [], "N", 0
    for x in d.values:
        if pd.notna(x) and x >= p["threshold"]:
            state, left = "V", p["hold_sessions"]
        elif pd.notna(x) and x <= -p["threshold"]:
            state, left = "G", p["hold_sessions"]
        elif left > 0:
            left -= 1
            if left == 0:
                state = "N"
        out.append(state)
    return pd.Series(out, index=sessions)


WEIGHTS = {"V": (1.0, 0.0), "G": (0.0, 1.0), "N": (0.5, 0.5)}


def simulate_usd(iwd: pd.Series, iwf: pd.Series, st: pd.Series, p: dict, start, capital: float):
    idx = iwd.index[(iwd.index >= pd.Timestamp(start)) & iwd.index.isin(iwf.index)]
    cost = p["cost_bps_per_side"] / 10_000
    h = [0.0, 0.0]
    eq = capital
    values, trades = [], []
    prev_state, open_tr = None, None
    turnover = 0.0
    for k, day in enumerate(idx):
        if k > 0:
            prev = idx[k - 1]
            h[0] *= float(iwd[day]) / float(iwd[prev])
            h[1] *= float(iwf[day]) / float(iwf[prev])
            eq = h[0] + h[1]
            if open_tr is not None:
                open_tr["n"] += 1                         # sesja, której zwrot należy do okresu sygnału
        s = st.get(day, "N")
        new_month = k > 0 and day.month != idx[k - 1].month
        if k == 0 or s != prev_state or (s == "N" and new_month):
            pre = eq
            w = WEIGHTS[s]
            traded = abs(w[0] * pre - h[0]) + abs(w[1] * pre - h[1])
            post = pre - traded * cost
            h = [w[0] * post, w[1] * post]
            eq = post
            turnover += traded / pre if pre > 0 else 0.0      # obrót jako krotność bieżącej wartości
            if k > 0 and s != prev_state:
                if open_tr is not None:               # koniec okresu sygnału
                    _close(trades, open_tr, day, iwd, iwf, post if s == "N" else pre)
                    open_tr = None
                if s != "N":
                    open_tr = {"start": day, "v0": pre, "dir": s, "n": 0}
            prev_state = s
        values.append(eq)
    if open_tr is not None and open_tr["n"] > 0:
        _close(trades, open_tr, idx[-1], iwd, iwf, eq)
    eqs = pd.Series(values, index=idx)
    return eqs, trades, turnover


def _close(trades: list, tr: dict, day, iwd: pd.Series, iwf: pd.Series, v1: float) -> None:
    a = tr["start"]
    bench = tr["v0"] * (0.5 * float(iwd[day]) / float(iwd[a]) + 0.5 * float(iwf[day]) / float(iwf[a]))
    pnl = v1 - bench                                      # przewaga sygnału nad 50/50 w tym samym okresie
    n = max(tr["n"], 1)
    r_unit = tr["v0"] * R_VOL * math.sqrt(n / 252)
    sym = VALUE if tr["dir"] == "V" else GROWTH
    px = iwd if tr["dir"] == "V" else iwf
    trades.append(ClosedTrade(KEY, sym, str(a.date()), str(a.date()), str(day.date()), 0, float(px[a]),
                              float(px[day]), r_unit, pnl, pnl / r_unit, f"sygnał VIX ({n} sesji)"))


def run_variant(data, p: dict, spec: dict, start):
    from . import momentum, spy_zmiennosc

    iwd, iwf, vix, spy, fx = data
    k0 = float(fx.sort_index().asof(pd.Timestamp(start)))
    capital = float(spec["portfolio"]["capital_pln"]) / k0
    sessions = iwd.index[iwd.index.isin(iwf.index)]
    st = states(deviation(vix, p["sma"]), sessions, p)
    eq, trades, turnover = simulate_usd(iwd, iwf, st, p, start, capital)
    ew_eq, _, _ = simulate_usd(iwd, iwf, pd.Series("N", index=sessions), p, start, capital)
    a, b = str(eq.index[0].date()), str(eq.index[-1].date())
    ew_usd = spy_zmiennosc.buy_hold(ew_eq, a, b)
    ew_pln = spy_zmiennosc.buy_hold(spy_zmiennosc.to_pln(ew_eq, fx), a, b)
    risk = R_VOL * math.sqrt(10 / 252)
    run = spy_zmiennosc.dual_run(eq, trades, fx, spy, spec, capital, risk,
                                 ew_usd=ew_usd["cagr_pct"] if ew_usd else None,
                                 ew_pln=ew_pln["cagr_pct"] if ew_pln else None)
    run.params = dict(p)
    s = st[st.index >= pd.Timestamp(start)]
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    run.info = {"okresy": len(trades), "sesje_iwd": float((s == "V").mean()), "sesje_iwf": float((s == "G").mean()),
                "obrot_roczny": turnover / yrs if yrs > 0 else None,
                "przewaga_suma_usd": float(sum(t.pnl_pln for t in trades)),
                "ew_cagr_usd": ew_usd["cagr_pct"] if ew_usd else None, "equity_usd": eq}
    run.exposure = 1.0
    run.yearly = momentum.yearly_returns(spy_zmiennosc.to_pln(eq, fx))
    return run


def load_data(cache=None):
    from . import datastore

    own = cache is None
    cache = cache or datastore.connect()
    try:
        d = datastore.load(cache, [VALUE, GROWTH, VIX, "SPY"], adjusted=True)
        raw = datastore.load(cache, ["PLN=X"], adjusted=False)
    finally:
        if own:
            cache.close()
    missing = [s for s in (VALUE, GROWTH, VIX, "SPY") if s not in d] + ([] if "PLN=X" in raw else ["PLN=X"])
    if missing:
        raise RuntimeError(f"brak notowań {missing} — badanie nie rusza bez kompletu danych")
    return (d[VALUE]["close"].dropna(), d[GROWTH]["close"].dropna(), d[VIX]["close"].dropna(),
            d["SPY"]["close"].dropna(), raw["PLN=X"]["close"])


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None, data=None):
    from . import forward

    spec = forward.load_frozen(spec_path)
    data = data if data is not None else load_data(cache)
    start = pd.Timestamp(spec["period"]["test_start"])
    base = params_from_spec(spec)
    progress(f"Wariant główny {base}…")
    main = run_variant(data, base, spec, start)
    main.label = "główny (zapisany z góry)"
    rob = []
    for v in spec["robustness"]["variants"]:
        q = dict(base)
        q.update(v)
        progress(f"Odporność {v}…")
        r = run_variant(data, q, spec, start)
        r.label = ", ".join(f"{k}={v[k]}" for k in v)
        rob.append(r)
    iwd, iwf = data[0], data[1]
    a = iwd.index[iwd.index >= start][0]
    cov = {"start": str(a.date()), "koniec": str(iwd.index[-1].date()),
           "iwd_pct": float((iwd.iloc[-1] / iwd[a] - 1) * 100), "iwf_pct": float((iwf.iloc[-1] / iwf[a] - 1) * 100)}
    return main, rob, cov
