"""Hipoteza 13 (v14): efekt Halloween, SPY listopad–kwiecień / SHY maj–październik — testy bez sieci."""
import numpy as np
import pandas as pd
import pytest

from market_monitor import forward
from market_monitor import halloween as hw


def market(start="2002-08-01", end="2026-12-11", seed=3):
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    close, opens = {}, {}
    for s, (mu, sd) in {"SPY": (0.0004, 0.012), "SHY": (0.00008, 0.0015)}.items():
        c = 100 * np.exp(np.cumsum(rng.normal(mu, sd, len(idx))))
        close[s] = c
        opens[s] = c * np.exp(rng.normal(0, 0.002, len(idx)))
    return pd.DataFrame(opens, index=idx), pd.DataFrame(close, index=idx)


def fx_irx(index):
    return pd.Series(3.8 + 0.3 * np.sin(np.arange(len(index)) / 300), index=index), pd.Series(2.0, index=index)


def test_spec_registered_with_plan_parameters():
    spec = forward.load_frozen(hw.SPEC)
    p = hw.params_from_spec(spec)
    assert p == {"spy_months": [11, 12, 1, 2, 3, 4], "cost_bps_per_side": 10.0, "cash": "SHY"}
    g = spec["gate"]
    assert g["min_trades"] == 100 and g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"]


def test_targets_hold_spy_when_next_month_is_november_to_april():
    _, c = market(end="2012-12-31")
    tg = hw.targets(c, [11, 12, 1, 2, 3, 4], "SHY")
    last_oct = c.index[(c.index.year == 2011) & (c.index.month == 10)][-1]
    last_apr = c.index[(c.index.year == 2012) & (c.index.month == 4)][-1]
    last_sep = c.index[(c.index.year == 2011) & (c.index.month == 9)][-1]
    assert tg.loc[last_oct, "SPY"] == 1 and tg.loc[last_oct, "SHY"] == 0      # → listopad w SPY
    assert tg.loc[last_apr, "SPY"] == 0 and tg.loc[last_apr, "SHY"] == 1      # → maj w SHY
    assert tg.loc[last_sep, "SPY"] == 0                                      # → październik w SHY
    assert np.allclose(tg.sum(axis=1), 1.0)


def test_simulation_switches_on_first_session_of_november_and_may():
    o, c = market(end="2013-12-31")
    tg = hw.targets(c, [11, 12, 1, 2, 3, 4], "SHY")
    eq, eq_open, trades, turn, risky = hw.tw.simulate(o, c, tg, 10.0, pd.Timestamp("2011-01-01"), 1000.0, "SHY")
    first_nov = c.index[(c.index.year == 2011) & (c.index.month == 11)][0]
    first_may = c.index[(c.index.year == 2012) & (c.index.month == 5)][0]
    first_dec = c.index[(c.index.year == 2011) & (c.index.month == 12)][0]
    assert risky.loc[first_nov] == 1.0 and risky.loc[first_may] == 0.0
    assert turn.loc[first_nov] == pytest.approx(2.0) and turn.loc[first_may] == pytest.approx(2.0)
    assert turn.loc[first_dec] == pytest.approx(0.0, abs=1e-12)              # w sezonie bez obrotu
    assert {t.symbol for t in trades} == {"SPY"}                              # SHY nie daje transakcji


def test_no_lookahead_prefix_invariance():
    o, c = market(end="2014-12-31")
    cut = pd.Timestamp("2012-01-17")                      # w sezonie SPY (styczeń)

    def run(o_, c_):
        return hw.run_variant(o_, c_, {"spy_months": [11, 12, 1, 2, 3, 4], "cost_bps_per_side": 10.0,
                                       "cash": "SHY"}, forward.load_frozen(hw.SPEC), *fx_irx(o_.index),
                              pd.Timestamp("2011-01-01"), None)

    a = run(o, c)
    o2, c2 = o.copy(), c.copy()
    later = o2.index > cut
    o2.loc[later] *= 3.0
    c2.loc[later] *= 0.2
    b = run(o2, c2)
    ea, eb = a.info["equity_usd"], b.info["equity_usd"]
    pd.testing.assert_series_equal(ea[ea.index <= cut], eb[eb.index <= cut])


def test_run_study_on_synthetic_data_offline():
    o, c = market()
    fx, irx = fx_irx(o.index)
    main, rob, cov = hw.run_study(hw.SPEC, progress=lambda *_: None, data=(o, c, fx, irx))
    spec = forward.load_frozen(hw.SPEC)
    assert len(rob) == len(spec["robustness"]["variants"])
    assert main.status == "odrzucona"                         # < 100 „transakcji” z założenia (plan)
    assert main.metrics["trades"] < 100
    assert any("liczba transakcji" in r or "transakcji" in r for r in main.reasons)
    assert {k["nazwa"] for k in cov["kryzysy"]} == {k["nazwa"] for k in spec["crises"]}
    md = hw.extra_markdown(main, rob, cov)
    assert "Kryzysy" in md and "50/50" in md and "Odporność w USD" in md and "Rok po roku SPY" in md
