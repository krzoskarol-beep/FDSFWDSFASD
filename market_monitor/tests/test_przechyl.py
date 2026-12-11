"""Hipoteza 11 (v9): przechył SPY + satelita sygnałów — testy bez sieci."""
import numpy as np
import pandas as pd
import pytest

from market_monitor import przechyl as pz
from market_monitor.strategies import Cand

IDX = pd.bdate_range("2021-01-04", periods=40)
P0 = {"slots": {"pead": 2, "podwyzki": 2}, "slot_weight": 0.02, "only": None, "commission": 0.0,
      "slippage": 0.0, "key": "przechyl"}


def _frame(o, c):
    o, c = np.asarray(o, float), np.asarray(c, float)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                         "scale": 1.0}, index=IDX)


def _flat(v=100.0):
    return _frame(np.full(len(IDX), v), np.full(len(IDX), v))


def _cand(sym, i_in, i_out, entry, exit, rank=1.0, at_open=False):
    return Cand("x", sym, IDX[i_in - 1], IDX[i_in], entry, entry * 0.85, IDX[i_out], exit, at_open, "t", 1.0, rank, {})


def _run(cands, data, spy, p=P0, cap=1000.0):
    return pz.simulate_usd(cands, data, spy, p, IDX[0], IDX[-1] + pd.Timedelta(days=1), cap)


def test_without_signals_equals_spy_buy_and_hold():
    spy = _frame(np.linspace(100, 120, len(IDX)), np.linspace(101, 121, len(IDX)))
    eq, trades, sat, st = _run({}, {}, spy)
    assert np.allclose(eq.to_numpy(), 1000 * spy["close"].to_numpy() / spy["open"].iloc[0])
    assert not trades and (sat == 0).all()


def test_gain_measured_against_spy_and_slot_size():
    spy = _flat()
    stock = _frame(np.r_[np.full(10, 50.0), np.full(30, 55.0)], np.r_[np.full(10, 50.0), np.full(30, 55.0)])
    c = _cand("AAA", 5, 20, 50.0, 55.0)
    eq, trades, sat, st = _run({"pead": [c]}, {"AAA": stock}, spy)
    n = 0.02 * 1000
    assert trades[0].pnl_pln == pytest.approx(n * 0.10)        # SPY płaski: cały wynik spółki ponad SPY
    assert eq.iloc[-1] == pytest.approx(1000 + n * 0.10)
    assert st["brutto"][0] == pytest.approx(0.10) and sat.max() == pytest.approx(n * 1.1 / (1000 + n * 0.1))


def test_same_move_as_spy_gives_zero_relative_result():
    up = np.linspace(100, 140, len(IDX))
    spy = _frame(up, up)
    stock = _frame(up / 2, up / 2)
    c = _cand("AAA", 5, 25, up[5] / 2, up[25] / 2)
    eq, trades, sat, st = _run({"podwyzki": [c]}, {"AAA": stock}, spy)
    assert trades[0].pnl_pln == pytest.approx(0.0, abs=1e-9)
    assert eq.iloc[-1] == pytest.approx(1000 * up[-1] / up[0])


def test_slots_per_source_rank_and_no_duplicate_symbol():
    spy = _flat()
    data = {s: _flat(10.0) for s in ("A", "B", "C", "D")}
    pe = [_cand("A", 3, 10, 10, 10, rank=1), _cand("B", 3, 10, 10, 10, rank=3), _cand("C", 3, 10, 10, 10, rank=2)]
    pw = [_cand("B", 3, 10, 10, 10, rank=9), _cand("D", 3, 10, 10, 10, rank=1)]
    eq, trades, sat, st = _run({"pead": pe, "podwyzki": pw}, data, spy)
    got = sorted((t.strategy, t.symbol) for t in trades)
    # pead: 2 miejsca → B i C (najwyższy ranking); podwyżki: B już w portfelu → pominięta, wchodzi D
    assert got == [("przechyl:pead", "B"), ("przechyl:pead", "C"), ("przechyl:podwyzki", "D")]
    only = dict(P0, only="podwyzki")
    eq2, tr2, *_ = _run({"pead": pe, "podwyzki": pw}, data, spy, only)
    assert sorted(t.symbol for t in tr2) == ["B", "D"]


def test_costs_on_all_four_legs():
    spy = _flat()
    stock = _flat(50.0)
    c = _cand("AAA", 5, 20, 50.0, 50.0)
    p = dict(P0, commission=0.001)
    eq, trades, sat, st = _run({"pead": [c]}, {"AAA": stock}, spy, p)
    n = 0.02 * eq.iloc[0] / 1.0
    # 4 nogi po ok. 0,1% kwoty pozycji (sprzedaż SPY, kupno spółki, sprzedaż spółki, kupno SPY)
    assert trades[0].pnl_pln == pytest.approx(-4 * 0.001 * 0.02 * 1000 * (1 - 0.001), rel=0.01)
    assert st["netto"][0] < st["brutto"][0] == pytest.approx(0.0)
    assert n > 0


def test_exit_at_open_reinvests_at_spy_open():
    o = np.full(len(IDX), 100.0)
    c = np.full(len(IDX), 100.0)
    o[20], c[20] = 110.0, 120.0          # SPY: luka na otwarciu dnia wyjścia, potem dalszy wzrost w sesji
    o[21:], c[21:] = 120.0, 120.0
    spy = _frame(o, c)
    stock = _flat(50.0)
    cand = _cand("AAA", 5, 20, 50.0, 50.0, at_open=True)
    eq, trades, sat, st = _run({"pead": [cand]}, {"AAA": stock}, spy)
    n = 0.02 * 1000
    # spółka stoi, SPY +10% w czasie pozycji: wynik względem SPY −10% kwoty
    assert trades[0].pnl_pln == pytest.approx(-0.10 * n)
    assert eq.iloc[-1] == pytest.approx(((1000 - n) * 1.10 + n) * 120 / 110)
