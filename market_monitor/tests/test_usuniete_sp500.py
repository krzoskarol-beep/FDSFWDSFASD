"""Usunięte z S&P 500 (strategia v19) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward
from market_monitor import usuniete_sp500 as us

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v19-usuniete-sp500.yaml"
P = {"hold_sessions": 3, "max_positions": 1, "slot_weight": 0.05, "core": "SPY", "commission": 0.001,
     "slippage": 0.02}


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    p = us.params_from_spec(spec)
    assert p["hold_sessions"] == 60 and p["max_positions"] == 20 and p["slot_weight"] == 0.05 and p["core"] == "SPY"
    assert spec["gate"]["min_deflated_sharpe"] == 0.95 and spec["gate"]["also_in_usd"]


def test_deletions_skip_contiguous_reentry_and_entry_is_first_session_on_or_after_end():
    m = pd.DataFrame({"symbol": ["AAA", "AAA", "BBB", "CCC"],
                      "start": pd.to_datetime(["2010-01-01", "2015-03-02", "2010-01-01", "2010-01-01"]),
                      "end": pd.to_datetime(["2015-03-02", None, "2015-03-07", None])})
    d = us.deletions(m)
    assert list(d["symbol"]) == ["BBB"]                          # AAA wraca tego samego dnia, CCC nadal w indeksie
    cal = pd.bdate_range("2015-03-02", periods=10)
    assert us.entries(d, cal, "2015-01-01") == [(pd.Timestamp("2015-03-09"), "BBB")]   # 07.03 to sobota
    assert us.entries(d, cal, "2015-03-10") == []


def _core(n=10):
    idx = pd.bdate_range("2024-01-01", periods=n)
    return pd.DataFrame({"close": 100.0 * 1.01 ** np.arange(n), "scale": 1.0}, index=idx)


def test_simulation_costs_hold_and_relative_result():
    core = _core(8)
    idx = core.index
    stock = pd.DataFrame({"close": 10.0 * 1.02 ** np.arange(8), "scale": 1.0}, index=idx)
    eq, tr, sat, st = us.simulate_usd(core, {"XYZ": stock}, [(idx[1], "XYZ")], P, idx[0], 1000.0)
    c0 = 1000.0 - (1000.0 * 0.001 + 1000.0 / 100.0 * 0.02)
    c1 = c0 * 1.01
    n = 0.05 * c1
    cost_in = (n * 0.001 + n / 101.0 * 0.02) + (n * 0.001 + n / (10 * 1.02) * 0.02)
    assert abs(eq.iloc[1] - (c1 - cost_in)) < 1e-9 and st["wejscia"] == 1      # koszty obu nóg wejścia
    assert len(tr) == 1 and tr[0].exit_day == str(idx[4].date()) and "3 sesji" in tr[0].reason
    v = n * 1.02 ** 3
    cost_out = v * 0.001 + v / (10 * 1.02 ** 4) * 0.02
    cost_core = (v - cost_out) * 0.001 + (v - cost_out) / (100 * 1.01 ** 4) * 0.02
    rel = (v - n) - n * (1.01 ** 3 - 1)
    assert abs(tr[0].pnl_pln - (rel - cost_in - cost_out - cost_core)) < 1e-9
    assert abs(tr[0].risk_pln - n * 0.15 * math.sqrt(3 / 252)) < 1e-12


def test_missing_price_slot_limit_and_end_of_listing():
    core = _core(8)
    idx = core.index
    a = pd.DataFrame({"close": 10.0, "scale": 1.0}, index=idx[:3])           # notowania urywają się po idx[2]
    b = pd.DataFrame({"close": 20.0, "scale": 1.0}, index=idx)
    eq, tr, sat, st = us.simulate_usd(core, {"A": a, "B": b}, [(idx[1], "A"), (idx[1], "B"), (idx[2], "Z")],
                                      {**P, "hold_sessions": 10}, idx[0], 1000.0)
    assert st == {**st, "wejscia": 1, "bez_miejsca": 1, "bez_ceny": 1}
    assert len(tr) == 1 and tr[0].symbol == "A" and tr[0].exit_day == str(idx[3].date())
    assert tr[0].reason == "koniec notowań"


def test_no_look_ahead_future_prices_do_not_change_past():
    n = 120
    idx = pd.bdate_range("2023-01-02", periods=n)
    rng = np.random.default_rng(3)
    core = pd.DataFrame({"close": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n))), "scale": 1.0}, index=idx)
    data = {s: pd.DataFrame({"close": 30 * np.exp(np.cumsum(rng.normal(0, 0.02, n))), "scale": 1.0}, index=idx)
            for s in ("A", "B", "C", "D")}
    ents = [(idx[5], "A"), (idx[20], "B"), (idx[40], "C"), (idx[70], "D")]
    p = {**P, "hold_sessions": 15, "max_positions": 3}
    eq, tr, _, _ = us.simulate_usd(core, data, ents, p, idx[0], 1000.0)
    cut = idx[50]
    core2 = core.copy()
    core2.loc[core2.index > cut, "close"] *= 1.5
    data2 = {s: df.copy() for s, df in data.items()}
    for df in data2.values():
        df.loc[df.index > cut, "close"] *= 0.4
    eq2, tr2, _, _ = us.simulate_usd(core2, data2, ents, p, idx[0], 1000.0)
    pd.testing.assert_series_equal(eq[eq.index <= cut], eq2[eq2.index <= cut])
    done = [(t.symbol, t.exit_day, round(t.pnl_pln, 9)) for t in tr if pd.Timestamp(t.exit_day) <= cut]
    done2 = [(t.symbol, t.exit_day, round(t.pnl_pln, 9)) for t in tr2 if pd.Timestamp(t.exit_day) <= cut]
    assert done == done2 and len(done) == 2


def test_entry_skipped_when_real_price_below_one_dollar():
    core = _core(6)
    idx = core.index
    bad = pd.DataFrame({"close": 50.0, "scale": 0.01}, index=idx)          # notowana 0,50 $ — błędna seria
    eq, tr, sat, st = us.simulate_usd(core, {"BAD": bad}, [(idx[1], "BAD")], P, idx[0], 1000.0)
    assert st["wejscia"] == 0 and st["bez_ceny"] == 1 and not tr
