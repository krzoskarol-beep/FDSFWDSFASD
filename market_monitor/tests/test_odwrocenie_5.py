"""Hipoteza 6 (v13): odwrócenie krótkoterminowe 5 sesji, S&P 500 — testy bez sieci."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from market_monitor import forward, momentum

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v13-odwrocenie-5.yaml"


def _universe(days: int = 320) -> dict:
    """S0..S5 rosną (nad SMA200) z różnymi wahaniami, więc ich zwroty 5-sesyjne się różnią.
    BAD spada stale o 0,6% dziennie: zawsze najgorszy zwrot z 5 sesji, ale pod własną SMA200."""
    idx = pd.bdate_range("2024-01-01", periods=days)
    t = np.arange(days)
    data = {}
    for k in range(6):
        c = 100 * np.exp(0.002 * t + 0.01 * (1 + k / 3) * np.sin(2 * np.pi * t / (7 + k) + k))
        data[f"S{k}"] = c
    data["BAD"] = 300 * np.exp(-0.006 * t)
    frames = {s: pd.DataFrame({"open": c * 0.999, "high": c * 1.005, "low": c * 0.995, "close": c,
                               "volume": 1e6, "scale": 1.0}, index=idx) for s, c in data.items()}
    spy = pd.Series(np.linspace(100, 160, days), index=idx)
    return {"data": frames, "allowed": {s: np.ones(days, bool) for s in frames}, "calendar": idx,
            "closes": {s: df["close"] for s, df in frames.items()}, "fx": pd.Series(4.0, index=idx), "bench": spy}


def _p(**kw) -> dict:
    p = momentum.params_from_spec(forward.load_frozen(SPEC))
    p.update(kw)
    return p


def test_spec_registered_with_plan_parameters():
    spec = forward.load_frozen(SPEC)
    p = momentum.params_from_spec(spec)
    assert p == {"lookback_days": 5, "skip_days": 0, "top_n": 10, "regime_sma": 0, "stop_pct": 0.1,
                 "absolute_momentum": False, "score": "rev_5", "key": "odwrocenie_5",
                 "rebalance": "weekly", "stock_sma": 200, "hold_sessions": 5}
    pol = momentum.policy_for(p)
    assert pol.risk_pct == pytest.approx(spec["portfolio"]["risk_pct"]) and pol.max_positions == 10
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]


def test_old_specs_keep_their_parameters():
    p = momentum.params_from_spec(forward.load_frozen(ROOT / "paper-trading/frozen/strategia-v12-szczyt-52.yaml"))
    assert "rebalance" not in p and "stock_sma" not in p and "hold_sessions" not in p


def test_rev_5_score_is_minus_five_session_return_up_to_signal_day():
    rng = np.random.default_rng(1)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))
    t = 250
    p = _p()
    assert momentum.score_at(c, t, p) == pytest.approx(-(c[t] / c[t - 5] - 1))
    c2 = c.copy()
    c2[t + 1:] *= rng.uniform(0.1, 10, len(c2) - t - 1)
    assert momentum.score_at(c2, t, p) == pytest.approx(-(c[t] / c[t - 5] - 1))
    assert np.isnan(momentum.score_at(c, 4, p))


def test_week_end_sessions_last_session_of_each_complete_week():
    cal = pd.bdate_range("2024-03-18", "2024-04-10").drop(pd.Timestamp("2024-03-29"))   # Wielki Piątek
    ends = momentum.week_end_sessions(cal)
    assert list(ends) == [pd.Timestamp("2024-03-22"), pd.Timestamp("2024-03-28"), pd.Timestamp("2024-04-05")]


def test_picks_worst_five_session_returns_above_own_sma200_and_exits_after_five_sessions():
    u = _universe()
    p = _p(top_n=2)
    cands = momentum.candidates(u, p)
    ends = set(momentum.week_end_sessions(u["calendar"]))
    assert cands and {c.signal_day for c in cands} <= ends
    assert "BAD" not in {c.symbol for c in cands}
    for sig in sorted({c.signal_day for c in cands})[:5]:
        t = u["calendar"].get_loc(sig)
        r5 = {s: u["closes"][s].iloc[t] / u["closes"][s].iloc[t - 5] - 1 for s in u["data"] if s != "BAD"}
        expect = set(sorted(r5, key=lambda s: (r5[s], s))[:2])
        assert {c.symbol for c in cands if c.signal_day == sig} == expect
    for c in cands:
        if c.exit_day is not None:
            i = u["calendar"].get_loc(c.entry_day)
            assert c.entry_day == u["calendar"][u["calendar"].get_loc(c.signal_day) + 1]
            assert c.exit_day == u["calendar"][i + 5] and c.exit_at_open and c.reason == "limit czasu"
    # bez filtra trendu spółki BAD (stały spadek) jest zawsze najgorsza i trafia do koszyka
    assert "BAD" in {c.symbol for c in momentum.candidates(u, _p(top_n=2, stock_sma=0))}


def test_no_look_ahead_future_prices_do_not_change_selection():
    u = _universe()
    p = _p(top_n=2)
    sigs = sorted({c.signal_day for c in momentum.candidates(u, p)})
    sig = sigs[len(sigs) // 2]
    base = {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig}
    for s, df in u["data"].items():                  # po sygnale: połowa spada o połowę, reszta rośnie o 50%
        after = df.index > sig
        df.loc[after, ["open", "high", "low", "close"]] *= (0.5 if s in ("S0", "S2", "S4") else 1.5)
    u["closes"] = {s: df["close"] for s, df in u["data"].items()}
    assert {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig} == base
