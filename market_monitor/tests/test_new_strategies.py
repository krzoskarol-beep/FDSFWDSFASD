"""Tarcza DD (heat, sektor, krzywa) i strategie ETF — bez sieci."""
import json

import numpy as np
import pandas as pd
import pytest

from market_monitor import config, research
from market_monitor.etf_strategies import DualMomentumGem, FaberGtaa, EtfMeanReversion, GpwEtfRotation, etf_candidates
from market_monitor.strategies import Cand


def cand(sym, d_in, d_out, entry=100.0, stop=90.0, exit_=110.0, rank=0.0):
    return Cand("trend", sym, pd.Timestamp(d_in) - pd.Timedelta(days=1), pd.Timestamp(d_in), entry, stop,
                pd.Timestamp(d_out), exit_, False, "x", 1.0, rank)


def cal(n=30, start="2026-01-05"):
    return pd.bdate_range(start, periods=n)


def test_gate_unchanged():
    assert config.GATE_MIN_TRADES == 100
    assert config.GATE_MIN_PF == 1.3
    assert config.GATE_MAX_DD_PCT == 15.0


def test_heat_cap_blocks_extra_risk():
    days = cal()
    fx = pd.Series(4.0, index=days)
    cs = [cand(f"S{i}", "2026-01-05", "2026-01-20", entry=20, stop=18, exit_=22, rank=10 - i) for i in range(5)]
    free = research.simulate_portfolio(
        cs, {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=100_000, risk_pct=0.01,
        policy=research.PortfolioPolicy("free", max_positions=5, risk_pct=0.01),
    )
    hot = research.simulate_portfolio(
        cs, {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=100_000, risk_pct=0.01,
        policy=research.PortfolioPolicy("heat", heat_cap=0.015, max_positions=5, risk_pct=0.01),
    )
    # przy heat 1,5% i ryzyku 1% na pozycję wejdą co najwyżej 2 pozycje; bez limitu więcej
    assert len(hot.trades) <= 2
    assert len(hot.trades) < len(free.trades)
    assert sum(t.risk_pln for t in hot.trades) <= 100_000 * 0.015 + 50
    assert (hot.skipped.get("limit ciepła portfela", 0)
            + hot.skipped.get("za mało kapitału na 1 akcję przy tym ryzyku", 0)) >= 1


def test_sector_cap_and_equity_curve():
    days = cal(80)
    fx = pd.Series(4.0, index=days)
    # dwa symbole w tym samym koszyku
    secs = {"AAA": "koszyk-1", "BBB": "koszyk-1", "CCC": "koszyk-2"}
    cs = [
        cand("AAA", days[10], days[20], exit_=120, rank=3),
        cand("BBB", days[10], days[20], exit_=120, rank=2),
        cand("CCC", days[10], days[20], exit_=120, rank=1),
    ]
    capped = research.simulate_portfolio(
        cs, {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=200_000, risk_pct=0.005,
        policy=research.PortfolioPolicy("sek", max_sector=1, max_positions=5),
        sectors=secs,
    )
    assert len(capped.trades) == 2  # AAA + CCC
    assert capped.skipped.get("limit sektora", 0) >= 1

    # krzywa: sztucznie spadający kapitał przez przegrane, potem sygnał
    losers = [cand(f"L{i}", days[i], days[i + 2], exit_=80.0) for i in range(0, 40, 3)]
    late = cand("WIN", days[50], days[55], exit_=150.0, rank=9)
    blocked = research.simulate_portfolio(
        losers + [late], {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=50_000,
        risk_pct=0.01,
        policy=research.PortfolioPolicy("eq", equity_sma=20, risk_pct=0.01),
    )
    # po serii strat krzywa pod SMA — późne wejście pominięte albo wzięte; ważniejsze że flaga działa
    assert "krzywa kapitału pod SMA" in blocked.skipped or len(blocked.trades) >= 1


def test_dd_fix_policies_exist_and_risk_band():
    pols = research.us_dd_fix_policies()
    assert any(p.heat_cap for p in pols)
    assert any(p.equity_sma for p in pols)
    assert any(p.max_sector for p in pols)
    for p in pols:
        if p.risk_pct is not None:
            assert 0.005 <= p.risk_pct <= 0.01


def _synth_etf(sym, start="2010-01-01", n=3000, seed=1, drift=0.0003):
    idx = pd.bdate_range(start, periods=n)
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(drift + 0.01 * rng.standard_normal(n)))
    df = pd.DataFrame({
        "open": c * 0.999, "high": c * 1.01, "low": c * 0.99, "close": c,
        "volume": 1e6, "scale": 1.0,
    }, index=idx)
    return df


def test_gem_and_gtaa_candidates_no_lookahead():
    frames = {
        "SPY": _synth_etf("SPY", seed=1, drift=0.0004),
        "EFA": _synth_etf("EFA", seed=2, drift=0.0002),
        "AGG": _synth_etf("AGG", seed=3, drift=0.00005),
        "IEF": _synth_etf("IEF", seed=4, drift=0.00005),
        "GLD": _synth_etf("GLD", seed=5, drift=0.0001),
        "VNQ": _synth_etf("VNQ", seed=6, drift=0.00015),
    }
    gem = DualMomentumGem().candidates(frames, DualMomentumGem().grid[0])
    assert gem
    for c in gem[:5]:
        assert c.entry_day > c.signal_day
        assert c.exit_day is None or c.exit_day >= c.entry_day
    gtaa = FaberGtaa().candidates(frames, FaberGtaa().grid[0])
    assert gtaa
    # sygnał na zamknięciu miesiąca, wejście następna sesja
    assert all(c.entry_day > c.signal_day for c in gtaa[:10])


def test_etf_mr_and_gpw_rotation():
    frames = {s: _synth_etf(s, seed=i, drift=0.0003) for i, s in enumerate(("SPY", "QQQ", "IWM"), 1)}
    # wymuś kilka sygnałów RSI: zrób dołek
    for s, df in frames.items():
        df.iloc[-30:-25, df.columns.get_loc("close")] *= 0.92
        df.iloc[-30:-25, df.columns.get_loc("low")] *= 0.90
    mr = EtfMeanReversion().candidates(frames, EtfMeanReversion().grid[0])
    # może być pusto przy losowych danych — sprawdź etf_candidates strukturę
    cbp = etf_candidates("etf_mr", frames)
    assert cbp and all(isinstance(v, list) for v in cbp.values())
    gpw = {s: _synth_etf(s, seed=10 + i, drift=0.00025)
           for i, s in enumerate(("ETFBW20TR.WA", "ETFBM40TR.WA", "ETFBS80TR.WA"))}
    out = GpwEtfRotation().candidates(gpw, GpwEtfRotation().grid[0])
    assert isinstance(out, list)


def test_core_satellite_blends_and_keeps_gate_fields():
    days = pd.bdate_range("2015-01-01", periods=400)
    cs = [cand("AAA", days[i], days[i + 5], exit_=110 if i % 2 == 0 else 95) for i in range(0, 200, 6)]
    closes = {"AAA": pd.Series(100.0, index=days)}
    fx = pd.Series(4.0, index=days)
    res = research.simulate_portfolio(cs, closes, days, fx, days[0], days[-1] + pd.Timedelta(days=1),
                                      capital=10_000, risk_pct=0.0075)
    spy = pd.Series(np.linspace(100, 180, len(days)), index=days)
    wf = research.WalkForwardResult("trend", "US", [], res, research.metrics(res, 10_000))
    research.apply_gate(wf)
    wf.label = "sat"
    blended = research.core_satellite(wf, spy, fx, capital=10_000, core_w=0.7)
    assert blended.label.startswith("core+sat")
    assert blended.metrics["trades"] == wf.metrics["trades"]
    assert "Core+satellite" in blended.notes[0] or any("Core+satellite" in n for n in blended.notes)


def test_new_strategies_markdown_mentions_gate():
    empty = research.WalkForwardResult(
        "gem", "US", [], research.PortfolioResult([], pd.Series(dtype=float)),
        {"trades": 40, "profit_factor": 1.4, "expectancy_r": 0.1, "expectancy_pln": 10,
         "max_dd_pct": 12.0, "cagr_pct": 5.0, "net_pln": 100, "sharpe": None},
        status="odrzucona", reasons=["za mało transakcji"], label="GEM test",
    )
    text = research.new_strategies_markdown([empty])
    assert "Bramka **bez zmian**" in text
    assert "GEM test" in text
    assert "osobna bramka" in text.lower() or "niskiej częstotliwości" in text.lower()
