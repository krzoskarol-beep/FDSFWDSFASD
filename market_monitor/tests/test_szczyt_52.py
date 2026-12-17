"""Hipoteza 5 (v12): bliskość szczytu 52 tygodni, S&P 500 — testy bez sieci."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from market_monitor import forward, momentum

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v12-szczyt-52.yaml"


def _universe(days: int = 420) -> dict:
    """S0..S5: każda rośnie do szczytu w połowie próby, potem spada o k%. S0 zostaje najbliżej szczytu, ale
    wyższe numery startują niżej, więc mają WYŻSZY zwrot z 12 miesięcy — momentum 12-1 wybrałoby S5, S4."""
    idx = pd.bdate_range("2024-01-01", periods=days)
    data = {}
    for k in range(6):
        up = np.linspace(50 / (1 + k), 100, days // 2)
        down = np.linspace(100, 100 * (1 - 0.01 * k) - 1e-9 * k, days - days // 2)
        c = np.concatenate([up, down]) + 0.01 * np.sin(np.arange(days) + k)
        data[f"S{k}"] = pd.DataFrame({"open": c * 0.999, "high": c * 1.01, "low": c * 0.99, "close": c,
                                      "volume": 1e6, "scale": 1.0}, index=idx)
    spy = pd.Series(np.linspace(100, 160, days), index=idx)
    return {"data": data, "allowed": {s: np.ones(days, bool) for s in data}, "calendar": idx,
            "closes": {s: df["close"] for s, df in data.items()}, "fx": pd.Series(4.0, index=idx), "bench": spy}


def _p(**kw) -> dict:
    p = momentum.params_from_spec(forward.load_frozen(SPEC))
    p.update(kw)
    return p


def test_spec_registered_with_plan_parameters():
    spec = forward.load_frozen(SPEC)
    p = momentum.params_from_spec(spec)
    assert p == {"lookback_days": 252, "skip_days": 0, "top_n": 10, "regime_sma": 200, "stop_pct": 0.2,
                 "absolute_momentum": False, "score": "high52", "key": "szczyt_52"}
    pol = momentum.policy_for(p)
    assert pol.risk_pct == pytest.approx(spec["portfolio"]["risk_pct"]) and pol.max_positions == 10
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]


def test_high52_score_is_close_over_max_close_of_window_up_to_signal_day():
    rng = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 400)))
    t = 300
    expect = float(c[t] / c[t - 251:t + 1].max())
    p = _p()
    assert momentum.score_at(c, t, p) == pytest.approx(expect)
    assert 0 < expect <= 1
    c2 = c.copy()
    c2[t + 1:] *= rng.uniform(0.1, 10, len(c2) - t - 1)     # przyszłość nie zmienia wyniku
    assert momentum.score_at(c2, t, p) == pytest.approx(expect)
    assert np.isnan(momentum.score_at(c, 250, p))
    c3 = c.copy()
    c3[t - 252] = 1e6                                         # szczyt sprzed okna 252 sesji się nie liczy
    assert momentum.score_at(c3, t, p) == pytest.approx(expect)


def test_picks_closest_to_high_and_respects_regime():
    u = _universe()
    p = _p(top_n=2)
    cands = momentum.candidates(u, p)
    late = max(c.signal_day for c in cands)
    assert {c.symbol for c in cands if c.signal_day == late} == {"S0", "S1"}
    u["bench"] = pd.Series(np.linspace(160, 60, len(u["calendar"])), index=u["calendar"])   # SPY pod SMA200
    assert not [c for c in momentum.candidates(u, p) if c.signal_day == late]


def test_no_look_ahead_future_prices_do_not_change_selection():
    u = _universe()
    p = _p(top_n=2)
    sigs = sorted({c.signal_day for c in momentum.candidates(u, p)})
    sig = sigs[len(sigs) // 2]
    base = {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig}
    for s, df in u["data"].items():                  # po sygnale ranking się odwraca: czołówka spada o połowę,
        k = int(s[1:])                               # reszta rośnie o 50% i bije stary szczyt
        after = df.index > sig
        df.loc[after, ["open", "high", "low", "close"]] *= (0.5 if k < 3 else 1.5)
    u["closes"] = {s: df["close"] for s, df in u["data"].items()}
    assert {c.symbol for c in momentum.candidates(u, p) if c.signal_day == sig} == base
