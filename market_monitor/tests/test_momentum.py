"""Momentum przekrojowe (strategia v2) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from market_monitor import forward, momentum

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v2-momentum.yaml"
P = {"lookback_days": 252, "skip_days": 21, "top_n": 3, "regime_sma": 200, "stop_pct": 0.20,
     "absolute_momentum": True}


def _universe(n_sym: int = 8, days: int = 420, bench_up: bool = True, seed: int = 0) -> dict:
    """Spółki S0..S{n-1}: im wyższy numer, tym silniejszy trend wzrostowy. SPY rośnie (albo spada)."""
    idx = pd.bdate_range("2024-01-01", periods=days)
    rng = np.random.default_rng(seed)
    data = {}
    for k in range(n_sym):
        drift = 0.0002 * k - 0.0003
        c = 50 * np.exp(np.cumsum(drift + rng.normal(0, 0.002, days)))
        df = pd.DataFrame({"open": c * 0.999, "high": c * 1.01, "low": c * 0.99, "close": c,
                           "volume": 1e6, "scale": 1.0}, index=idx)
        data[f"S{k}"] = df
    spy = pd.Series(np.linspace(100, 160 if bench_up else 60, days), index=idx)
    return {"data": data, "allowed": {s: np.ones(days, bool) for s in data}, "calendar": idx,
            "closes": {s: df["close"] for s, df in data.items()}, "fx": pd.Series(4.0, index=idx), "bench": spy}


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    p = momentum.params_from_spec(spec)
    assert p == {"lookback_days": 252, "skip_days": 21, "top_n": 10, "regime_sma": 200, "stop_pct": 0.2,
                 "absolute_momentum": True, "score": "ret_12_1", "key": "momentum"}
    assert spec["portfolio"]["risk_pct"] == 0.02 and spec["gate"]["max_dd_pct"] == 30.0


def test_month_end_sessions_skip_unfinished_month():
    cal = pd.bdate_range("2026-10-01", "2026-12-08")
    ends = momentum.month_end_sessions(cal)
    assert list(ends) == [pd.Timestamp("2026-10-30"), pd.Timestamp("2026-11-30")]
    full = pd.bdate_range("2026-10-01", "2026-11-30")
    assert momentum.month_end_sessions(full)[-1] == pd.Timestamp("2026-11-30")


def test_picks_strongest_momentum_enters_next_open_exits_on_rebalance():
    u = _universe()
    cands = momentum.candidates(u, P)
    assert cands
    ends = momentum.month_end_sessions(u["calendar"])
    first_sig = min(c.signal_day for c in cands)
    picked = {c.symbol for c in cands if c.signal_day == first_sig}
    assert picked == {"S7", "S6", "S5"}                  # najsilniejszy trend
    for c in cands:
        assert c.signal_day in ends
        assert c.entry_day > c.signal_day
        df = u["data"][c.symbol]
        assert c.entry_day == df.index[df.index.get_loc(c.signal_day) + 1]
        assert c.entry == pytest.approx(df.loc[c.entry_day, "open"])
        if c.reason == "rebalans miesięczny":
            nxt = ends[ends.get_loc(c.signal_day) + 1]
            assert c.exit_day == df.index[df.index.searchsorted(nxt, side="right")]
            assert c.exit_at_open


def test_no_look_ahead_future_prices_do_not_change_selection():
    u = _universe()
    sig = min(c.signal_day for c in momentum.candidates(u, P))
    base = {(c.symbol, c.signal_day) for c in momentum.candidates(u, P) if c.signal_day == sig}
    assert base == {("S7", sig), ("S6", sig), ("S5", sig)}
    for s, df in u["data"].items():                      # po sygnale słabe spółki gwałtownie rosną
        k = int(s[1:])
        after = df.index > sig
        df.loc[after, ["open", "high", "low", "close"]] *= (10 - k)
    u["closes"] = {s: df["close"] for s, df in u["data"].items()}
    again = {(c.symbol, c.signal_day) for c in momentum.candidates(u, P) if c.signal_day == sig}
    assert again == base


def test_regime_filter_blocks_entries_when_spy_below_sma():
    assert momentum.candidates(_universe(bench_up=False), P) == []
    no_filter = dict(P, regime_sma=0)
    assert momentum.candidates(_universe(bench_up=False), no_filter)


def test_only_index_members_on_signal_day():
    u = _universe()
    u["allowed"]["S7"][:] = False
    assert all(c.symbol != "S7" for c in momentum.candidates(u, P))


def test_absolute_momentum_excludes_falling_stocks():
    u = _universe()
    cands = momentum.candidates(u, dict(P, top_n=8))
    for c in cands:
        df = u["data"][c.symbol]
        t = df.index.get_loc(c.signal_day)
        assert df["close"].iloc[t - 21] > df["close"].iloc[t - 252]


def test_aggressive_gate():
    gate = forward.load_frozen(SPEC)["gate"]
    good = {"trades": 300, "profit_factor": 1.6, "expectancy_r": 0.2, "max_dd_pct": 25.0, "cagr_pct": 18.0}
    status, why = momentum.apply_aggressive_gate(good, gate, spy_cagr=15.0, ew_cagr=14.0)
    assert why == [] and "przechodzi" in status
    _, why = momentum.apply_aggressive_gate(dict(good, max_dd_pct=35.0), gate, 15.0, 14.0)
    assert any("obsunięcie" in w for w in why)
    _, why = momentum.apply_aggressive_gate(dict(good, cagr_pct=12.0), gate, 15.0, 11.0)
    assert any("SPY" in w for w in why)
    _, why = momentum.apply_aggressive_gate(good, gate, 15.0, 19.0)
    assert any("równej wagi" in w for w in why)
    _, why = momentum.apply_aggressive_gate(good, gate, None, 14.0)
    assert why                                           # brak benchmarku = brak dowodu


def test_to_pln_cagr():
    fx = pd.Series([3.0, 4.0], index=pd.to_datetime(["2015-01-01", "2025-01-01"]))
    b = {"cagr_pct": 10.0, "start": "2015-01-01", "end": "2025-01-01"}
    years = (pd.Timestamp("2025-01-01") - pd.Timestamp("2015-01-01")).days / 365.25
    expect = (1.1 * (4 / 3) ** (1 / years) - 1) * 100
    assert momentum.to_pln_cagr(b, fx) == pytest.approx(expect)
    assert momentum.to_pln_cagr(None, fx) is None


def test_simulation_runs_with_registered_portfolio():
    u = _universe(days=600)
    spec = forward.load_frozen(SPEC)
    spec = dict(spec, period={"test_start": "2024-06-01"})
    run = momentum.simulate(u, P, spec, cache=_NoBench())
    assert run.metrics["trades"] > 0
    assert run.status == "odrzucona"                     # brak benchmarku → brak dowodu przewagi


class _NoBench:
    """Pamięć bez notowań: benchmark SPY niedostępny."""

    def execute(self, *a, **k):
        class _R:
            def fetchall(self):
                return []

            def fetchone(self):
                return None
        return _R()


def test_score_mean_3_6_12_uses_only_past():
    c = np.linspace(100, 200, 400)
    p = dict(P, score="mean_3_6_12")
    t = 300
    expect = np.mean([c[t] / c[t - n] - 1 for n in (63, 126, 252)])
    assert momentum.score_at(c, t, p) == pytest.approx(expect)
    c2 = c.copy()
    c2[t + 1:] = 1.0
    assert momentum.score_at(c2, t, p) == pytest.approx(expect)
    assert np.isnan(momentum.score_at(c, 200, p))


def test_sector_spec_registered():
    spec = forward.load_frozen(ROOT / "paper-trading" / "frozen" / "strategia-v3-sektory.yaml")
    p = momentum.params_from_spec(spec)
    assert p["score"] == "mean_3_6_12" and p["top_n"] == 3 and p["key"] == "sektory"
    assert spec["portfolio"]["risk_pct"] * 1 / p["stop_pct"] == pytest.approx(1 / 3)


@pytest.mark.parametrize("name", ["strategia-v2-momentum.yaml", "strategia-v3-sektory.yaml"])
def test_policy_matches_registered_portfolio(name):
    """Wariant główny: wielkość pozycji i limit z reguły „po równo na top_n” = zapisane w specyfikacji."""
    spec = forward.load_frozen(ROOT / "paper-trading" / "frozen" / name)
    pol = momentum.policy_for(momentum.params_from_spec(spec))
    assert pol.risk_pct == pytest.approx(spec["portfolio"]["risk_pct"])
    assert pol.max_positions == spec["portfolio"]["max_positions"]


def test_robustness_variant_rescales_positions():
    pol = momentum.policy_for(dict(P, top_n=5, stop_pct=0.20))
    assert pol.max_positions == 5 and pol.risk_pct == pytest.approx(0.04)


def test_gate_requires_deflated_sharpe_only_when_registered():
    gate = dict(forward.load_frozen(SPEC)["gate"])
    good = {"trades": 300, "profit_factor": 1.6, "expectancy_r": 0.2, "max_dd_pct": 25.0, "cagr_pct": 18.0}
    weak = {"dsr": 0.40, "n_trials": 49, "sr_annual": 0.7, "sr0_annual": 0.57}
    assert momentum.apply_aggressive_gate(good, gate, 15.0, 14.0, weak)[1] == []   # stare specyfikacje bez zmian
    gate["min_deflated_sharpe"] = 0.95
    _, why = momentum.apply_aggressive_gate(good, gate, 15.0, 14.0, weak)
    assert any("Deflated Sharpe 0.40" in w for w in why)
    _, why = momentum.apply_aggressive_gate(good, gate, 15.0, 14.0, None)
    assert any("Deflated Sharpe" in w for w in why)
    strong = dict(weak, dsr=0.99)
    assert momentum.apply_aggressive_gate(good, gate, 15.0, 14.0, strong)[1] == []
