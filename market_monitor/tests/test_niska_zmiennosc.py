"""Hipoteza 4 (v11): niska zmienność S&P 500 — testy bez sieci."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from market_monitor import forward, momentum

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v11-niska-zmiennosc.yaml"


def _universe(n_sym: int = 8, days: int = 420, seed: int = 1) -> dict:
    """Spółki S0..S{n-1}: im wyższy numer, tym większa zmienność dzienna (dryf ten sam)."""
    idx = pd.bdate_range("2024-01-01", periods=days)
    rng = np.random.default_rng(seed)
    data = {}
    for k in range(n_sym):
        c = 50 * np.exp(np.cumsum(0.0003 + rng.normal(0, 0.004 * (k + 1), days)))
        data[f"S{k}"] = pd.DataFrame({"open": c * 0.999, "high": c * 1.01, "low": c * 0.99, "close": c,
                                      "volume": 1e6, "scale": 1.0}, index=idx)
    spy = pd.Series(np.linspace(100, 160, days), index=idx)
    return {"data": data, "allowed": {s: np.ones(days, bool) for s in data}, "calendar": idx,
            "closes": {s: df["close"] for s, df in data.items()}, "fx": pd.Series(4.0, index=idx), "bench": spy}


def _p(**kw) -> dict:
    p = momentum.params_from_spec(forward.load_frozen(SPEC))
    p.update(kw)
    return p


def test_spec_registered_with_literature_parameters():
    spec = forward.load_frozen(SPEC)
    p = momentum.params_from_spec(spec)
    assert p == {"lookback_days": 252, "skip_days": 0, "top_n": 20, "regime_sma": 0, "stop_pct": 0.2,
                 "absolute_momentum": False, "score": "low_vol", "key": "niska_zmiennosc"}
    pol = momentum.policy_for(p)
    assert pol.risk_pct == pytest.approx(spec["portfolio"]["risk_pct"]) and pol.max_positions == 20
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]


def test_low_vol_score_is_minus_std_of_daily_returns_up_to_signal_day():
    rng = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 400)))
    t = 300
    expect = -float(np.std(c[t - 252 + 1:t + 1] / c[t - 252:t] - 1, ddof=1))
    p = _p()
    assert momentum.score_at(c, t, p) == pytest.approx(expect)
    c2 = c.copy()
    c2[t + 1:] *= rng.uniform(0.1, 10, len(c2) - t - 1)     # przyszłość nie zmienia wyniku
    assert momentum.score_at(c2, t, p) == pytest.approx(expect)
    assert np.isnan(momentum.score_at(c, 251, p))


def test_picks_least_volatile_without_regime_or_positive_return_filter():
    u = _universe()
    p = _p(top_n=3)
    cands = momentum.candidates(u, p)
    sig = min(c.signal_day for c in cands)
    assert {c.symbol for c in cands if c.signal_day == sig} == {"S0", "S1", "S2"}
    u["bench"] = pd.Series(np.linspace(160, 60, len(u["calendar"])), index=u["calendar"])   # rynek spada
    assert {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig} == {"S0", "S1", "S2"}


def test_no_look_ahead_future_volatility_does_not_change_selection():
    u = _universe()
    p = _p(top_n=3)
    sig = min(c.signal_day for c in momentum.candidates(u, p))
    base = {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig}
    rng = np.random.default_rng(5)
    for s, df in u["data"].items():                  # po sygnale spokojne spółki stają się bardzo zmienne
        k = int(s[1:])
        after = df.index > sig
        shock = np.exp(rng.normal(0, 0.2 / (k + 1), int(after.sum())))
        df.loc[after, ["open", "high", "low", "close"]] = df.loc[after, ["open", "high", "low", "close"]].mul(
            shock, axis=0)
    u["closes"] = {s: df["close"] for s, df in u["data"].items()}
    assert {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig} == base


def test_usd_equity_divides_by_daily_fx():
    idx = pd.bdate_range("2025-01-01", periods=4)
    eq = pd.Series([400.0, 420.0, 410.0, 440.0], index=idx)
    fx = pd.Series([4.0, 4.2], index=idx[[0, 2]])
    assert list(momentum.to_usd(eq, fx)) == pytest.approx([100.0, 105.0, 410 / 4.2, 440 / 4.2])


def test_gate_repeated_in_usd_when_registered():
    u = _universe(days=700)
    spec = forward.load_frozen(SPEC)
    spec = dict(spec, period={"test_start": "2025-03-01"})
    run = momentum.simulate(u, _p(top_n=3), spec, cache=_NoBench())
    assert run.metrics["trades"] > 0
    assert run.status == "odrzucona"
    assert any(r.startswith("[USD]") for r in run.reasons)
    assert run.usd["cagr_pct"] is not None and run.usd["spy_cagr_pct"] is not None


class _NoBench:
    """Pamięć bez notowań: benchmark SPY w PLN niedostępny."""

    def execute(self, *a, **k):
        class _R:
            def fetchall(self):
                return []

            def fetchone(self):
                return None
        return _R()
