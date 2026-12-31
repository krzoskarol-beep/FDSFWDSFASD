"""Zwrot nocny (strategia v16) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward
from market_monitor import zwrot_nocny as zn

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v16-zwrot-nocny.yaml"
P = {"cost_bps_per_side": 10.0, "skip_weekends": False}


def _px(days: int = 10, start: str = "2024-01-01"):
    idx = pd.bdate_range(start, periods=days)                  # 2024-01-01 = poniedziałek
    c = pd.Series(100.0 + np.arange(days), index=idx)          # zamknięcia 100, 101, ...
    o = c.shift(1).fillna(100.0) * 1.01                       # otwarcie = wczorajsze zamknięcie +1%
    return o, c


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert zn.params_from_spec(spec) == P
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]


def test_night_return_close_to_next_open_with_costs_both_sides():
    o, c = _px(3)
    eq, tr = zn.simulate_usd(o, c, P, c.index[0], 1000.0)
    assert len(tr) == 2 and tr[0].entry_day == "2024-01-01" and tr[0].exit_day == "2024-01-02"
    exp = 1000.0 * (1 - 0.001) * 1.01 * (1 - 0.001)
    assert abs(eq.iloc[1] - exp) < 1e-9
    assert abs(tr[0].pnl_pln - (exp - 1000.0)) < 1e-9


def test_intraday_move_does_not_count():
    o, c = _px(3)
    c2 = c.copy()
    c2.iloc[1] = o.iloc[1] * 1.5                               # duży wzrost w dzień 2
    o2 = o.copy()
    o2.iloc[2] = c2.iloc[1] * 1.01
    eq, _ = zn.simulate_usd(o2, c2, dict(P, cost_bps_per_side=0.0), c.index[0], 1.0)
    assert abs(eq.iloc[-1] - 1.01 ** 2) < 1e-9                  # tylko dwie noce po +1%


def test_skip_weekends_drops_friday_to_monday_night():
    o, c = _px(10)
    _, a = zn.simulate_usd(o, c, P, c.index[0], 1.0)
    _, b = zn.simulate_usd(o, c, dict(P, skip_weekends=True), c.index[0], 1.0)
    assert len(a) == 9 and len(b) == 8 and all("weekend" not in t.reason for t in b)


def test_no_lookahead_future_prices_do_not_change_past_equity():
    o, c = _px(10)
    eq_a, _ = zn.simulate_usd(o, c, P, c.index[0], 1.0)
    o2, c2 = o.copy(), c.copy()
    o2.iloc[6:] *= 0.5                                          # zmiana od otwarcia 7. sesji
    c2.iloc[6:] *= 0.5
    eq_b, _ = zn.simulate_usd(o2, c2, P, c.index[0], 1.0)
    pd.testing.assert_series_equal(eq_a.iloc[:6], eq_b.iloc[:6])


def test_run_variant_rejects_when_not_beating_buy_and_hold():
    o, c = _px(300, "2023-01-02")
    o = c.shift(1).fillna(100.0)                               # noc płaska — cały wzrost w dzień
    fx = pd.Series(4.0, index=c.index)
    spec = dict(forward.load_frozen(SPEC), period={"test_start": "2023-01-02"})
    run = zn.run_variant(o, c, P, spec, fx, pd.Timestamp("2023-01-02"))
    assert run.status == "odrzucona" and run.metrics["trades"] == 299
