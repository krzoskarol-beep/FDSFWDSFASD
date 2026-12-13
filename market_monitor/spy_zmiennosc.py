"""Strategia v8 — SPY z zarządzaniem zmiennością (hipoteza nr 7, profil agresywny, tylko papier).

Specyfikacja zapisana przed kodem i wynikiem: paper-trading/frozen/strategia-v8-spy-zmiennosc.yaml.
Udział SPY = min(1; zmienność docelowa / zmienność zrealizowana z `vol_window` sesji w skali roku), reszta gotówka
(bez odsetek), rebalans raz w miesiącu tylko o różnicę do udziału docelowego.

Bez zaglądania w przyszłość: zmienność liczona z zamknięć do ostatniej sesji miesiąca włącznie, wykonanie na otwarciu
pierwszej sesji następnego miesiąca (decyzja po zamknięciu). Bieżący, niezakończony miesiąc nie daje rebalansu.

Wspólne dla hipotez 7 i 11: bramka liczona w PLN (jak dotąd) ORAZ w USD — przejście wymaga obu (tylko zaostrzenie).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import momentum, proby
from .research import ClosedTrade, PortfolioResult, max_drawdown_pct, metrics

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v8-spy-zmiennosc.yaml"
KEY = "spy_zmiennosc"
SYMBOL = "SPY"


def params_from_spec(spec: dict) -> dict:
    s = spec["signal"]
    c = spec["costs"]
    return {"target_vol": float(s["target_vol"]), "vol_window": int(s["vol_window"]),
            "max_weight": float(s["max_weight"]), "commission": float(c["us_commission_pct"]),
            "slippage": float(c["us_slippage_usd"]), "key": spec.get("strategy_key", KEY)}


# ------------------------------------------------------------------ sygnał

def target_weights(close: pd.Series, p: dict) -> pd.Series:
    """Udział docelowy na ostatniej sesji każdego zakończonego miesiąca (z danych do tej sesji włącznie)."""
    close = close.dropna()
    ret = close.pct_change()
    ends = momentum.month_end_sessions(close.index)
    pos = {d: i for i, d in enumerate(close.index)}
    out = {}
    for d in ends:
        i = pos[d]
        if i < p["vol_window"]:
            continue
        vol = float(ret.iloc[i - p["vol_window"] + 1:i + 1].std(ddof=1) * math.sqrt(252))
        if not np.isfinite(vol) or vol <= 0:
            continue
        out[d] = min(p["max_weight"], p["target_vol"] / vol)
    return pd.Series(out, dtype=float)


# ------------------------------------------------------------------ symulacja (USD)

def simulate_usd(df: pd.DataFrame, p: dict, start: pd.Timestamp, capital: float):
    """Zwraca (krzywa kapitału USD, transakcje-miesiące, udział SPY po każdym rebalansie).
    `df`: SPY skorygowany (open/close) z kolumną `scale` (cena notowana / skorygowana) do poślizgu na akcję."""
    df = df.dropna(subset=["open", "close"])
    w = target_weights(df["close"], p)
    idx = df.index
    o, c = df["open"].to_numpy(float), df["close"].to_numpy(float)
    scale = df["scale"].to_numpy(float) if "scale" in df else np.ones(len(df))
    # rebalans: pierwsza sesja po sesji końca miesiąca
    rebal = {}
    for d, wt in w.items():
        i = idx.get_loc(d) + 1
        if i < len(idx) and idx[i] >= start:
            rebal[i] = (d, wt)
    if not rebal:
        return pd.Series(dtype=float), [], pd.Series(dtype=float)
    first = min(rebal)
    cash, pos = capital, 0.0
    equity, trades, weights = {}, [], {}
    cur = None                                   # otwarty „miesiąc”: (dzień sygnału, dzień wejścia, wartość, koszt, udział, R)
    for i in range(first, len(idx)):
        if i > first:
            pos *= o[i] / c[i - 1]               # noc: zamknięcie → otwarcie
        if i in rebal:
            sig, wt = rebal[i]
            if cur is not None and cur[2] > 0:
                s_day, e_day, val0, cost0, w0, r_unit = cur
                pnl = pos - val0 - cost0
                trades.append(ClosedTrade(KEY, SYMBOL, str(s_day.date()), str(e_day.date()), str(idx[i].date()),
                                          0, 0.0, 0.0, r_unit, pnl, pnl / r_unit, f"udział {w0:.0%}"))
            eq = cash + pos
            target = wt * eq
            trade = target - pos
            real = o[i] * scale[i]
            # poślizg 0,02 $ na akcję notowaną: liczba akcji = obrót / cena notowana
            cost = abs(trade) * p["commission"] + (abs(trade) / real) * p["slippage"] if real > 0 else 0.0
            cash -= trade + cost
            pos = target
            weights[idx[i]] = wt
            r_unit = target * p["target_vol"] / math.sqrt(12)
            cur = (sig, idx[i], pos, cost, wt, r_unit) if target > 0 else None
        pos *= c[i] / o[i]                       # sesja: otwarcie → zamknięcie
        equity[idx[i]] = cash + pos
    return pd.Series(equity, dtype=float), trades, pd.Series(weights, dtype=float)


# ------------------------------------------------------------------ bramka w PLN i USD (wspólna z hipotezą 11)

def to_pln(equity_usd: pd.Series, fx: pd.Series | None) -> pd.Series:
    if fx is None or not len(fx):
        raise ValueError("brak kursu USD/PLN — bramka w PLN wymaga kursu")
    f = fx.sort_index().reindex(fx.index.union(equity_usd.index)).ffill().reindex(equity_usd.index).bfill()
    return equity_usd * f


def trades_to_pln(trades: list[ClosedTrade], fx: pd.Series) -> list[ClosedTrade]:
    f = fx.sort_index()
    out = []
    for t in trades:
        k = float(f.asof(pd.Timestamp(t.exit_day)))
        out.append(ClosedTrade(t.strategy, t.symbol, t.signal_day, t.entry_day, t.exit_day, t.qty, t.entry, t.exit,
                               t.risk_pln * k, t.pnl_pln * k, t.r, t.reason))
    return out


def buy_hold(close: pd.Series, start: str, end: str) -> dict | None:
    px = close[(close.index >= pd.Timestamp(start)) & (close.index <= pd.Timestamp(end))].dropna()
    if len(px) < 20:
        return None
    years = (px.index[-1] - px.index[0]).days / 365.25
    return {"cagr_pct": float(((px.iloc[-1] / px.iloc[0]) ** (1 / years) - 1) * 100) if years > 0 else None,
            "max_dd_pct": max_drawdown_pct(px),
            "sharpe": float(px.pct_change().mean() / px.pct_change().std() * math.sqrt(252))}


def dual_run(equity_usd: pd.Series, trades_usd: list[ClosedTrade], fx: pd.Series, spy_close_usd: pd.Series,
             spec: dict, capital_usd: float, risk_pct: float, ew_usd: float | None = None,
             ew_pln: float | None = None) -> momentum.MomentumRun:
    """Wynik w PLN (jak wszystkie badania) + bramka powtórzona w USD; przejście wymaga obu walut."""
    eq_pln = to_pln(equity_usd, fx)
    cap_pln = float(eq_pln.iloc[0])
    res_pln = PortfolioResult(trades_to_pln(trades_usd, fx), eq_pln)
    m = metrics(res_pln, cap_pln, risk_pct=risk_pct)
    m_usd = metrics(PortfolioResult(trades_usd, equity_usd), capital_usd, risk_pct=risk_pct)
    run = momentum.MomentumRun("", {}, m, yearly=momentum.yearly_returns(eq_pln))
    spy_pln = to_pln(spy_close_usd, fx)
    b_pln = buy_hold(spy_pln, m["start"], m["end"])
    b_usd = buy_hold(spy_close_usd, m["start"], m["end"])
    run.spy_cagr = b_pln["cagr_pct"] if b_pln else None
    run.spy_dd = b_pln["max_dd_pct"] if b_pln else None
    run.ew_cagr = ew_pln
    n = proby.n_dla(spec.get("id", ""))
    run.dsr = proby.dsr_from_equity(eq_pln, n)
    dsr_usd = proby.dsr_from_equity(equity_usd, n)
    st, reasons = momentum.apply_aggressive_gate(m, spec["gate"], run.spy_cagr, ew_pln, run.dsr)
    if spec["gate"].get("also_in_usd"):
        gu = dict(spec["gate"])
        st_u, r_u = momentum.apply_aggressive_gate(m_usd, gu, b_usd["cagr_pct"] if b_usd else None, ew_usd, dsr_usd)
        reasons += [f"[USD] {x}".replace("w PLN", "w USD") for x in r_u]
    run.status = "przechodzi bramkę profilu agresywnego" if not reasons else "odrzucona"
    run.reasons = reasons
    run.usd = {"cagr_pct": m_usd["cagr_pct"], "max_dd_pct": m_usd["max_dd_pct"], "sharpe": m_usd["sharpe"],
               "spy_cagr_pct": b_usd["cagr_pct"] if b_usd else None, "spy_dd_pct": b_usd["max_dd_pct"] if b_usd else None,
               "spy_sharpe": b_usd["sharpe"] if b_usd else None, "ew_cagr_pct": ew_usd,
               "dsr": dsr_usd["dsr"] if dsr_usd else None}
    return run


# ------------------------------------------------------------------ badanie

def simulate(df: pd.DataFrame, fx: pd.Series, p: dict, spec: dict) -> momentum.MomentumRun:
    start = pd.Timestamp(spec["period"]["test_start"])
    cap_pln = float(spec["portfolio"]["capital_pln"])
    k0 = float(fx.sort_index().asof(start)) if fx is not None else 1.0
    capital = cap_pln / k0                                      # ten sam kapitał co w innych badaniach, w USD
    eq, trades, w = simulate_usd(df, p, start, capital)
    risk = p["target_vol"] / math.sqrt(12) * (float(w.mean()) if len(w) else 1.0)
    run = dual_run(eq, trades, fx, df["close"], spec, capital, risk)
    run.params = dict(p)
    run.exposure = float(w.mean()) if len(w) else None       # tu: średni udział SPY
    run.info = {"sredni_udzial": float(w.mean()) if len(w) else None,
                "miesiecy_pod_50": int((w < 0.5).sum()), "miesiecy": int(len(w)),
                "min_udzial": float(w.min()) if len(w) else None}
    return run


def run_study(spec_path: Path | str = SPEC, progress=print, cache=None):
    from . import datastore, forward

    spec = forward.load_frozen(spec_path)
    own = cache is None
    cache = cache or datastore.connect()
    try:
        progress("Ładowanie SPY i kursu USD/PLN…")
        d = datastore.load(cache, [SYMBOL], adjusted=True, with_scale=True)
        if SYMBOL not in d:
            datastore.update_daily(cache, [SYMBOL, "PLN=X"], stooq=None)
            d = datastore.load(cache, [SYMBOL], adjusted=True, with_scale=True)
        df = d[SYMBOL]
        fx = datastore.load(cache, ["PLN=X"], adjusted=False)["PLN=X"]["close"]
        base = params_from_spec(spec)
        progress(f"Wariant główny {base}…")
        main = simulate(df, fx, base, spec)
        main.label = "główny (zapisany z góry)"
        rob = []
        for v in spec["robustness"]["variants"]:
            q = dict(base)
            q.update(v)
            progress(f"Odporność {v}…")
            r = simulate(df, fx, q, spec)
            r.label = ", ".join(f"{k}={v[k]}" for k in v)
            rob.append(r)
    finally:
        if own:
            cache.close()
    return main, rob
