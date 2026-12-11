"""Hipoteza 7 (v8): SPY z zarządzaniem zmiennością — testy bez sieci."""
import math

import numpy as np
import pandas as pd
import pytest

from market_monitor import spy_zmiennosc as sz

P = {"target_vol": 0.15, "vol_window": 21, "max_weight": 1.0, "commission": 0.0, "slippage": 0.0, "key": "t"}


def _spy(daily_abs_ret, n=300, start="2020-01-01", gap=0.0):
    idx = pd.bdate_range(start, periods=n)
    r = np.where(np.arange(n) % 2 == 0, daily_abs_ret, -daily_abs_ret)
    c = 100 * np.cumprod(1 + r)
    o = c / (1 + r) * (1 + gap)                       # otwarcie = poprzednie zamknięcie (× luka)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                         "scale": 1.0}, index=idx)


def test_weight_formula_and_cap():
    df = _spy(0.02)                                   # zmienność ok. 32% rocznie
    w = sz.target_weights(df["close"], P)
    ret = df["close"].pct_change()
    d = w.index[3]
    i = df.index.get_loc(d)
    vol = ret.iloc[i - 20:i + 1].std(ddof=1) * math.sqrt(252)
    assert w.loc[d] == pytest.approx(0.15 / vol)
    assert 0.4 < w.loc[d] < 0.5
    low = sz.target_weights(_spy(0.002)["close"], P)  # zmienność ok. 3% → udział obcięty do 1 (bez dźwigni)
    assert (low == 1.0).all()


def test_no_lookahead_future_prices_do_not_change_weight():
    df = _spy(0.01)
    w = sz.target_weights(df["close"], P)
    d = w.index[4]
    i = df.index.get_loc(d)
    df2 = df.copy()
    df2.iloc[i + 1:, df2.columns.get_loc("close")] *= np.linspace(0.5, 3.0, len(df2) - i - 1)
    w2 = sz.target_weights(df2["close"], P)
    assert w2.loc[d] == pytest.approx(w.loc[d])


def test_execution_on_next_open_and_cash_without_interest():
    df = _spy(0.02, gap=0.01)
    start = pd.Timestamp("2020-01-01")
    eq, trades, w = sz.simulate_usd(df, P, start, 1000.0)
    wts = sz.target_weights(df["close"], P)
    first_sig = wts.index[0]
    i = df.index.get_loc(first_sig) + 1
    d = df.index[i]
    assert eq.index[0] == d and w.index[0] == d
    wt = wts.iloc[0]
    # kupno na otwarciu sesji po końcu miesiąca, gotówka bez odsetek
    assert eq.iloc[0] == pytest.approx(1000 * (1 - wt) + 1000 * wt * df["close"].iloc[i] / df["open"].iloc[i])


def test_full_weight_without_costs_equals_buy_and_hold():
    df = _spy(0.002)
    eq, trades, w = sz.simulate_usd(df, P, pd.Timestamp("2020-01-01"), 1000.0)
    d0 = eq.index[0]
    exp = 1000 * df["close"].loc[eq.index] / df["open"].loc[d0]
    assert np.allclose(eq.to_numpy(), exp.to_numpy())
    assert len(trades) == len(w) - 1 and all(t.pnl_pln == pytest.approx(t.r * t.risk_pln) for t in trades)


def test_costs_only_on_weight_change():
    df = _spy(0.002)                                   # udział stale 1 → po pierwszym zakupie brak obrotu
    p = dict(P, commission=0.001, slippage=0.02)
    eq, trades, w = sz.simulate_usd(df, p, pd.Timestamp("2020-01-01"), 1000.0)
    d0 = eq.index[0]
    real = df["open"].loc[d0]
    first_cost = 1000 * 0.001 + 1000 / real * 0.02
    pos0 = (1000 - first_cost) / (1 + 0.001 + 0.02 / real)   # kupno za całą gotówkę po kosztach
    # koszt pobrany tylko raz: kapitał ≈ pozycja po pierwszym zakupie × ruch ceny (bez kolejnych kosztów)
    exp_last = 1000 * df["close"].iloc[-1] / real
    assert eq.iloc[-1] < exp_last
    assert eq.iloc[-1] > exp_last * (1 - 0.0011 - 0.02 / real) - 1e-6
    assert pos0 > 0


def test_dual_gate_requires_usd_and_pln():
    df = _spy(0.002, n=600)
    idx = df.index
    fx = pd.Series(np.linspace(4.0, 3.0, len(idx)), index=idx)     # dolar słabnie: PLN gorzej niż USD
    spec = {"id": "test-v8", "period": {"test_start": "2020-01-01"}, "portfolio": {"capital_pln": 10000.0},
            "gate": {"min_trades": 1, "min_profit_factor": 0.0, "expectancy_r_gt": -1e9, "max_dd_pct": 100.0,
                     "must_beat_spy_pln_cagr": True, "min_deflated_sharpe": None, "also_in_usd": True}}
    run = sz.simulate(df, fx, P, spec)
    # pełny udział bez kosztów = SPY od pierwszego otwarcia: nie bije SPY ani w PLN, ani w USD
    assert run.status == "odrzucona"
    assert any(r.startswith("[USD]") for r in run.reasons) and any("w PLN" in r for r in run.reasons)
    assert run.usd["cagr_pct"] is not None and run.info["miesiecy"] > 20
