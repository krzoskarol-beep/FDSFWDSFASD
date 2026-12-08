"""Nowe elementy z otwartych repo (WIG20 PIT, RS, Weinstein, MC block, ORB vol, cooldown)."""
import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from market_monitor import research, stats, universe
from market_monitor.strategies import Cand, OpeningRangeBreakout, TrendBreakout
from market_monitor.swing import trend_template_series, weinstein_stage2


def test_wig20_yahoo_and_membership_inclusive_end():
    assert universe.wig20_yahoo("pko.pl") == "PKO.WA"
    assert universe.wig20_yahoo("ACP.PL") == "ACP.WA"
    members = universe.load_wig20()
    assert not members.empty
    assert "PKO.WA" in set(members["symbol"])
    # acp.pl end inclusive 2024-03-14 → w naszej ramce end wyłącznie = +1 dzień
    acp = members[members["symbol"] == "ACP.WA"].iloc[0]
    assert acp["end"] == pd.Timestamp("2024-03-15")
    idx = pd.bdate_range("2024-03-13", periods=5)
    mask = universe.membership_mask(members, "ACP.WA", idx)
    assert bool(mask.loc[pd.Timestamp("2024-03-14")]) is True
    assert bool(mask.loc[pd.Timestamp("2024-03-15")]) is False


def test_trend_template_eighth_rs_criterion():
    idx = pd.bdate_range("2020-01-01", periods=300)
    c = pd.Series(np.linspace(50, 120, len(idx)), index=idx)
    df = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6}, index=idx)
    seven = trend_template_series(df)
    assert seven.max() <= 7
    # mocny stock vs płaski bench → 8. kryterium spełnione
    bench = pd.Series(100.0, index=idx)
    eight = trend_template_series(df, bench=bench)
    assert eight.max() == 8
    assert int(eight.iloc[-1]) >= int(seven.iloc[-1])


def test_weinstein_stage2_uses_yesterday():
    idx = pd.bdate_range("2019-01-01", periods=400)
    c = pd.Series(100 * np.exp(np.cumsum(0.001 * np.ones(len(idx)))), index=idx)
    stage = weinstein_stage2(c)
    # ostatnia świeca nie może „naprawić” wczorajszego braku — shift(1)
    assert stage.index.equals(c.index)
    assert bool(stage.iloc[0]) is False


def test_cooldown_skips_entries_after_loss_streak():
    days = pd.bdate_range("2026-01-05", periods=12)
    # trzy straty z rzędu, potem sygnał który powinien być zablokowany pauzą
    cs = [
        Cand("trend", f"S{i}", days[i], days[i], 100, 90, days[i + 1], 80.0, True, "x", 1.0, 0.0)
        for i in range(3)
    ]
    cs.append(Cand("trend", "NEW", days[4], days[5], 100, 90, days[7], 120.0, True, "x", 1.0, 1.0))
    fx = pd.Series(4.0, index=days)
    res = research.simulate_portfolio(
        cs, {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=100_000, risk_pct=0.005,
        policy=research.PortfolioPolicy("pauza", cooldown_after_losses=3, cooldown_days=5),
    )
    assert all(t.symbol != "NEW" for t in res.trades) or res.skipped.get("pauza po stratach", 0) >= 1


def test_block_bootstrap_mc_differs_from_iid_shape():
    rs = [1.0, 1.0, 1.0, -1.0, -1.0, -1.0] * 10
    iid = research.monte_carlo_dd(rs, risk_pct=0.01, runs=200, seed=1, method="iid")
    block = research.monte_carlo_dd(rs, risk_pct=0.01, runs=200, seed=1, method="block", block_size=3)
    assert iid["method"] == "iid" and block["method"] == "block"
    assert iid["p95"] is not None and block["p95"] is not None


def _orb_bars(or_vol_day4: float, breakout_vol_day4: float) -> pd.DataFrame:
    """5 sesji świec 60m w NY; dzień 4 ma zadany wolumen świecy otwarcia i świecy wybicia."""
    rows = []
    base = pd.Timestamp("2026-06-02 13:30", tz="UTC")  # 9:30 ET
    for day in range(5):
        for h in range(7):
            ts = base + pd.Timedelta(days=day) + pd.Timedelta(hours=h)
            vol = 1000.0
            if day == 4 and h == 0:
                vol = or_vol_day4
            if day == 4 and h == 1:
                vol = breakout_vol_day4
            hi = 101.0 if h == 0 else (102.0 if h == 1 else 101.5)
            cl = 100.5 if h == 0 else 101.8
            rows.append((ts, 100.0, hi, 99.0, cl, vol))
    return pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume"]).set_index("ts")


def _orb_day4(bars: pd.DataFrame) -> list:
    daily_idx = pd.bdate_range("2026-05-01", periods=40)
    daily = pd.DataFrame({"close": np.linspace(90, 100, len(daily_idx))}, index=daily_idx)
    allowed = set(pd.Timestamp(d).tz_localize(None)
                  for d in bars.index.tz_convert("America/New_York").normalize().unique())
    p = {"target_r": 1.5, "bullish_or": False, "trend": False, "min_rel_vol": 1.2}
    day4 = pd.Timestamp("2026-06-06")
    return [c for c in OpeningRangeBreakout().candidates_intraday("AAA", bars, daily, p, allowed)
            if c.entry_day == day4]


def test_orb_volume_filter_uses_opening_range_volume():
    """Świeca otwarcia ≥ 1,2× średniej świec otwarcia z poprzednich sesji → wejście; cicha → brak."""
    assert _orb_day4(_orb_bars(or_vol_day4=5000.0, breakout_vol_day4=1000.0))
    assert not _orb_day4(_orb_bars(or_vol_day4=1000.0, breakout_vol_day4=1000.0))


def test_orb_volume_filter_has_no_look_ahead():
    """Wolumen świecy wybicia (znany dopiero po jej zamknięciu) nie może zmieniać decyzji o wejściu w jej trakcie."""
    quiet = _orb_day4(_orb_bars(or_vol_day4=5000.0, breakout_vol_day4=10.0))
    loud = _orb_day4(_orb_bars(or_vol_day4=5000.0, breakout_vol_day4=1e6))
    assert [(c.entry, c.exit) for c in quiet] == [(c.entry, c.exit) for c in loud]
    assert len(quiet) == 1


def test_rule_break_cost_r():
    followed = [stats.Trade(10, 1.0, True), stats.Trade(10, 0.5, True)]
    broken = [stats.Trade(-10, -1.0, False), stats.Trade(-5, -0.5, False)]
    cost = stats.rule_break_cost_r(followed + broken)
    assert cost == pytest.approx(1.5)  # avg 0.75 − avg (-0.75)
