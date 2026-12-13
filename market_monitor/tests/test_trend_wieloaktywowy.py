"""Hipoteza trendu wieloaktywowego (v10): zgodność z kodem Karola, brak zaglądania w przyszłość, gotówka,
porównania i badanie na danych syntetycznych (bez sieci)."""
import math

import numpy as np
import pandas as pd
import pytest

from market_monitor import diversified_trend as dt
from market_monitor import forward
from market_monitor import trend_wieloaktywowy as tw

SYMS = ["SPY", "EFA", "EEM", "IEF", "GLD", "VNQ", "SHY"]


def market(start="2004-11-18", end="2026-12-11", seed=7):
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    close, opens = {}, {}
    for k, s in enumerate(SYMS):
        drift = 0.0001 * (k - 2)
        r = rng.normal(drift, 0.004 if s == "SHY" else 0.012, len(idx))
        c = 100 * np.exp(np.cumsum(r))
        close[s] = c
        opens[s] = c * np.exp(rng.normal(0, 0.003, len(idx)))
    return pd.DataFrame(opens, index=idx), pd.DataFrame(close, index=idx)


def fx_irx(index):
    fx = pd.Series(3.5 + 0.5 * np.sin(np.arange(len(index)) / 400), index=index)
    irx = pd.Series(2.0, index=index)
    return fx, irx


def test_targets_match_karol_for_main_lookbacks():
    _, c = market(end="2008-12-31")
    a = tw.targets(c, [63, 126, 252], dt.ASSETS, dt.CASH)
    b = dt.targets(c)
    pd.testing.assert_frame_equal(a[b.columns].iloc[252:], b.iloc[252:])
    assert a.iloc[:252].isna().all().all()          # rozgrzewka: brak sygnału, nie „cała gotówka”


def test_simulation_matches_karol_loop():
    o, c = market(end="2009-12-31")
    names = list(dt.ASSETS) + [dt.CASH]
    ref = dt.simulate(o, c, 10.0)
    tg = tw.targets(c[names], [63, 126, 252], dt.ASSETS, dt.CASH)[names]
    _, eq_open, trades, turn, _ = tw.simulate(o[names], c[names], tg, 10.0, o.index[253], 1.0, dt.CASH)
    assert np.allclose(eq_open.to_numpy(), ref.equity.loc[eq_open.index].to_numpy(), rtol=1e-12)
    assert np.allclose(turn.to_numpy(), ref.turnover.loc[turn.index].to_numpy())
    assert trades, "miesiące trzymania aktywów muszą dać transakcje do bramki"


def test_no_lookahead_prefix_invariance():
    o, c = market(end="2012-12-31")
    names = list(dt.ASSETS) + [dt.CASH]
    cut = pd.Timestamp("2011-06-15")

    def run(o_, c_):
        tg = tw.targets(c_[names], [63, 126, 252], dt.ASSETS, dt.CASH)[names]
        return tw.simulate(o_[names], c_[names], tg, 10.0, pd.Timestamp("2010-01-01"), 1000.0, dt.CASH)

    a = run(o, c)
    o2, c2 = o.copy(), c.copy()
    later = o2.index > cut
    o2.loc[later] *= 3.0                          # przyszłość zmieniona radykalnie
    c2.loc[later] *= 0.2
    b = run(o2, c2)
    pd.testing.assert_series_equal(a[0][a[0].index <= cut], b[0][b[0].index <= cut])
    done_a = [t for t in a[2] if pd.Timestamp(t.exit_day) <= cut]
    done_b = [t for t in b[2] if pd.Timestamp(t.exit_day) <= cut]
    assert [round(t.pnl_pln, 9) for t in done_a] == [round(t.pnl_pln, 9) for t in done_b]


def test_signal_uses_previous_session_only():
    o, c = market(end="2010-12-31")
    names = list(dt.ASSETS) + [dt.CASH]
    tg = tw.targets(c[names], [63, 126, 252], dt.ASSETS, dt.CASH)[names]
    tg2 = tg.copy()
    first_jan = tg.index[tg.index.searchsorted(pd.Timestamp("2010-01-01"))]
    tg2.loc[first_jan] = 0.0                       # wiersz z dnia wykonania nie może mieć wpływu
    tg2.loc[first_jan, dt.CASH] = 1.0
    a = tw.simulate(o[names], c[names], tg, 10.0, pd.Timestamp("2010-01-01"), 1.0, dt.CASH)[0]
    b = tw.simulate(o[names], c[names], tg2, 10.0, pd.Timestamp("2010-01-01"), 1.0, dt.CASH)[0]
    assert a.loc[:"2010-01-31"].equals(b.loc[:"2010-01-31"])


def test_constant_spy_without_cost_equals_buy_and_hold():
    o, c = market(end="2012-12-31")
    tg = tw.constant_targets(o.index, {"SPY": 1.0})
    eq = tw.simulate(o[["SPY"]], c[["SPY"]], tg, 0.0, pd.Timestamp("2011-01-01"), 1.0)[0]
    first = eq.index[0]
    expect = c["SPY"].loc[first:] / o["SPY"].loc[first]
    assert np.allclose(eq.to_numpy(), expect.to_numpy())


def test_costs_reduce_result_and_trade_count_matches_months():
    o, c = market(end="2014-12-31")
    names = list(dt.ASSETS) + [dt.CASH]
    tg = tw.targets(c[names], [63, 126, 252], dt.ASSETS, dt.CASH)[names]
    lo = tw.simulate(o[names], c[names], tg, 10.0, pd.Timestamp("2011-01-01"), 1.0, dt.CASH)
    hi = tw.simulate(o[names], c[names], tg, 50.0, pd.Timestamp("2011-01-01"), 1.0, dt.CASH)
    assert hi[0].iloc[-1] < lo[0].iloc[-1]
    held = sum(int((tg.iloc[tg.index.get_loc(d) - 1][list(dt.ASSETS)] > 0).sum()) for d in lo[1].index[:-1])
    assert len(lo[2]) == held                       # ostatni, niezakończony miesiąc nie jest transakcją


def test_cash_variants():
    idx = pd.bdate_range("2020-01-01", periods=10)
    zero = tw.cash_prices(idx, "ZERO")
    assert (zero == 1.0).all()
    irx = pd.Series(5.04, index=idx)
    px = tw.cash_prices(idx, "IRX", irx)
    assert px.iloc[0] == 1.0                        # pierwsza sesja: stopa z dnia poprzedniego nieznana
    assert math.isclose(px.iloc[1] / px.iloc[0] - 1, 5.04 / 100 / 252)
    with pytest.raises(ValueError):
        tw.cash_prices(idx, "IRX", None)
    with pytest.raises(ValueError):
        tw.cash_prices(idx, "X")


def test_invalid_input_fails_closed():
    o, c = market(end="2007-12-31")
    names = list(dt.ASSETS) + [dt.CASH]
    tg = tw.targets(c[names], [63, 126, 252], dt.ASSETS, dt.CASH)[names]
    with pytest.raises(ValueError):                 # za krótka rozgrzewka
        tw.simulate(o[names], c[names], tg, 10.0, o.index[100], 1.0, dt.CASH)
    with pytest.raises(ValueError):
        tw.simulate(o[names], c[names], tg, -1.0, o.index[300], 1.0, dt.CASH)
    bad = c.copy()
    bad.iloc[50, 0] = np.nan
    with pytest.raises(ValueError):
        tw.targets(bad[names], [63], dt.ASSETS, dt.CASH)
    with pytest.raises(ValueError):
        tw.constant_targets(o.index, {"SPY": 0.7, "IEF": 0.4})


def test_window_and_stats():
    idx = pd.bdate_range("2020-01-01", periods=6)
    eq = pd.Series([100, 110, 99, 88, 95, 120], index=idx, dtype=float)
    w = tw.window(eq, "2020-01-02", "2020-01-06")
    assert math.isclose(w["zwrot_pct"], (88 / 100 - 1) * 100)
    assert math.isclose(w["dd_pct"], 20.0)
    s = tw.stats(eq)
    assert s["max_dd_pct"] == pytest.approx(20.0)


def test_risk_matched_weight_hits_target_vol():
    o, c = market(end="2014-12-31")
    start = pd.Timestamp("2011-01-01")
    spy = tw.stats(tw.simulate(o[["SPY"]], c[["SPY"]], tw.constant_targets(o.index, {"SPY": 1.0}), 10.0, start)[0])
    x = tw.risk_matched_weight(o, c, start, spy["vol_pct"] / 2, 10.0)
    mix = tw.simulate(o[["SPY", "SHY"]], c[["SPY", "SHY"]], tw.constant_targets(o.index, {"SPY": x, "SHY": 1 - x}),
                      10.0, start, cash="SHY")[0]
    assert tw.stats(mix)["vol_pct"] == pytest.approx(spy["vol_pct"] / 2, rel=1e-3)


def test_frozen_spec_loads_and_matches_karol_parameters():
    spec = forward.load_frozen(tw.SPEC)
    assert spec["strategy_key"] == tw.KEY
    assert tuple(spec["universe"]["symbols"]) == dt.ASSETS and spec["universe"]["cash"] == dt.CASH
    assert spec["signal"]["lookbacks"] == [63, 126, 252]
    assert spec["costs"]["cost_bps_per_side"] == 10.0
    assert spec["gate"]["also_in_usd"] is True and spec["gate"]["must_beat_equal_weight_universe"] is True
    assert spec["gate"]["min_deflated_sharpe"] == 0.95 and spec["gate"]["max_dd_pct"] == 30.0


def test_run_study_on_synthetic_data_offline():
    o, c = market()
    fx, irx = fx_irx(o.index)
    main, rob, cov = tw.run_study(tw.SPEC, progress=lambda *_: None, data=(o, c, fx, irx))
    spec = forward.load_frozen(tw.SPEC)
    assert len(rob) == len(spec["robustness"]["variants"])
    assert main.status in ("odrzucona", "przechodzi bramkę profilu agresywnego")
    assert main.usd["cagr_pct"] is not None and main.metrics["trades"] > 100
    assert {k["nazwa"] for k in cov["kryzysy"]} == {k["nazwa"] for k in spec["crises"]}
    assert any("podobne ryzyko" in n for n in cov["benchmarki"])
    md = tw.extra_markdown(main, rob, cov)
    assert "Kryzysy" in md and "60/40" in md and "Odporność w USD" in md
