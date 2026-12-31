"""Strategie i silnik badań — bez sieci, na danych syntetycznych."""
import json
import math

import numpy as np
import pandas as pd
import pytest

from market_monitor import config, db, research, universe
from market_monitor.markets import MARKETS
from market_monitor.strategies import (STRATEGIES, Cand, MeanReversion, OpeningRangeBreakout, PullbackSwing,
                                       TrendBreakout, _Arrays, _walk)


def bars(o, h, l, c, start="2026-01-05", scale=None):
    idx = pd.bdate_range(start, periods=len(c))
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 1000.0}, index=idx)
    if scale is not None:
        df["scale"] = scale
    return df


def trending(n=600, seed=1, drift=0.0008, vol=0.015, start=50.0):
    rng = np.random.default_rng(seed)
    c = start * np.exp(np.cumsum(drift + vol * rng.standard_normal(n)))
    o = np.r_[c[0], c[:-1]] * (1 + 0.002 * rng.standard_normal(n))
    h = np.maximum(o, c) * (1 + np.abs(0.006 * rng.standard_normal(n)))
    l = np.minimum(o, c) * (1 - np.abs(0.006 * rng.standard_normal(n)))
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c,
                       "volume": 1e6 * (1 + 0.5 * rng.random(n))}, index=pd.bdate_range("2015-01-01", periods=n))
    df["scale"] = 1.0
    return df


# ---------------------------------------------------------------- symulacja wyjścia

def test_walk_stop_on_entry_day_and_gap():
    a = _Arrays(bars([10, 10, 8.5], [10.2, 10.1, 8.6], [9.9, 9.4, 8.4], [10, 9.6, 8.5]))
    assert _walk(a, 0, 9.5) == (1, 9.5, False, "stop")
    res = _walk(a, 0, 9.0)                       # dzień 2: otwarcie 8,5 pod stopem 9 → luka
    assert res == (2, 8.5, True, "stop (luka)")


def test_walk_target_not_counted_on_entry_bar_after_stop_order():
    a = _Arrays(bars([10, 10.5], [11.5, 11.2], [9.95, 10.4], [11, 11]))
    res = _walk(a, 0, 9.0, target=11.0, entry_after_open=True)
    assert res[0] == 1 and res[3] == "cel"        # cel dopiero w następnej świecy
    res2 = _walk(a, 0, 9.0, target=11.0, entry_after_open=False)
    assert res2[0] == 0


def test_walk_stop_before_target_in_same_bar():
    a = _Arrays(bars([10, 10], [10.2, 12], [9.9, 8], [10, 11]))
    assert _walk(a, 0, 9.0, target=11.0)[3] == "stop"


def test_walk_close_rule_exits_next_open_and_open_trade_is_none():
    a = _Arrays(bars([10, 10, 9.7], [10.2, 10.1, 9.9], [9.9, 9.5, 9.6], [10, 9.6, 9.8]))
    ma = np.full(3, 9.8)
    assert _walk(a, 0, 5.0, exit_close_below=ma) == (2, 9.7, True, "zamknięcie pod średnią")
    a2 = _Arrays(bars([10, 10], [10.2, 10.1], [9.9, 9.5], [10, 9.6]))
    assert _walk(a2, 0, 5.0, exit_close_below=np.full(2, 9.8)) is None     # decyzja jest, otwarcia jeszcze nie ma


def test_walk_max_hold():
    a = _Arrays(bars([10] * 6, [10.1] * 6, [9.9] * 6, [10] * 6))
    k, px, at_open, why = _walk(a, 0, 5.0, max_hold=3)
    assert (k, at_open, why) == (3, True, "limit czasu")


# ---------------------------------------------------------------- brak zaglądania w przyszłość

@pytest.mark.parametrize("key", ["trend", "meanrev", "pullback"])
def test_candidates_do_not_depend_on_future_data(key):
    st = STRATEGIES[key]
    df = trending(700, seed=3)
    allowed = np.ones(len(df), bool)
    cut = 500
    p = st.grid[0]
    full = st.candidates("AAA", df, p, allowed)
    part = st.candidates("AAA", df.iloc[:cut], p, allowed[:cut])
    last_day = df.index[cut - 1]
    closed_part = {(c.signal_day, c.entry_day, round(c.entry, 9), c.exit_day, round(c.exit, 9)) for c in part
                   if c.exit_day is not None}
    closed_full = {(c.signal_day, c.entry_day, round(c.entry, 9), c.exit_day, round(c.exit, 9)) for c in full
                   if c.exit_day is not None and c.exit_day <= last_day}
    assert closed_part == closed_full
    assert all(c.entry_day > c.signal_day for c in full)


def test_signal_on_last_bar_creates_no_candidate():
    st = MeanReversion()
    df = trending(400, seed=5)
    allowed = np.ones(len(df), bool)
    assert all(c.entry_day <= df.index[-1] and c.signal_day < df.index[-1] for c in
               st.candidates("AAA", df, st.grid[0], allowed))


def test_membership_mask_blocks_signals():
    st = MeanReversion()
    df = trending(500, seed=6, drift=0.0005, vol=0.02)
    none = st.candidates("AAA", df, {"rsi_max": 30, "max_hold": 5, "stop_atr": 2.5}, np.zeros(len(df), bool))
    assert none == []


def test_min_stop_distance_enforced_per_market():
    st = MeanReversion()
    df = trending(500, seed=7, vol=0.001, drift=0.0001)
    df["scale"] = 1.0
    p = {"rsi_max": 50, "max_hold": 5, "stop_atr": 0.1}
    for sym, pct in (("AAA", config.MIN_STOP_PCT["US"]), ("PKO.WA", config.MIN_STOP_PCT["GPW"])):
        cs = st.candidates(sym, df, p, np.ones(len(df), bool))
        assert cs and all((c.entry - c.stop) / c.entry >= pct - 1e-9 for c in cs)


@pytest.mark.parametrize("key", [k for k, st in STRATEGIES.items() if hasattr(st, "grid") and not hasattr(st, "candidates_intraday")])
def test_daily_candidates_with_benchmark_runs_for_every_strategy(key):
    """run_all podaje indeks odniesienia (bench) każdej strategii dziennej — żadna nie może się wywrócić."""
    df = trending(400, seed=3)
    df["scale"] = 1.0
    u = {"data": {"AAA": df}, "allowed": {"AAA": np.ones(len(df), bool)}, "bench": trending(400, seed=4)["close"]}
    out = research.daily_candidates(key, u, [STRATEGIES[key].grid[0]])
    assert len(out) == 1


# ---------------------------------------------------------------- portfel

def cand(sym, d_in, d_out, entry=100.0, stop=90.0, exit_=110.0, rank=0.0, at_open=False, scale=1.0):
    return Cand("test", sym, pd.Timestamp(d_in) - pd.Timedelta(days=1), pd.Timestamp(d_in), entry, stop,
                pd.Timestamp(d_out), exit_, at_open, "x", scale, rank)


def cal(n=10):
    return pd.bdate_range("2026-01-05", periods=n)


def test_portfolio_us_costs_and_r():
    c = cand("AAA", "2026-01-05", "2026-01-07")
    fx = pd.Series(4.0, index=cal())
    res = research.simulate_portfolio([c], {"AAA": pd.Series(100.0, index=cal())}, cal(), fx,
                                      cal()[0], cal()[-1] + pd.Timedelta(days=1), capital=10_000, risk_pct=0.0075)
    t = res.trades[0]
    fill_in, fill_out = 100.02, 109.98
    qty = t.qty
    expected = ((fill_out * qty - fill_out * qty * 0.001) - (fill_in * qty + fill_in * qty * 0.001)) * 4.0
    assert t.pnl_pln == pytest.approx(expected)
    assert t.risk_pln <= 75.0 + 1e-6
    assert t.r == pytest.approx(t.pnl_pln / t.risk_pln)


def test_portfolio_gpw_min_commission_blocks_small_risk():
    c = cand("PKO.WA", "2026-01-05", "2026-01-07", entry=100, stop=92, exit_=120)
    res = research.simulate_portfolio([c], {}, cal(), None, cal()[0], cal()[-1], capital=10_000, risk_pct=0.0075)
    assert res.trades == [] and "zysk netto przy 1R" in next(iter(res.skipped))
    big = research.simulate_portfolio([c], {}, cal(), None, cal()[0], cal()[-1], capital=50_000, risk_pct=0.01)
    assert len(big.trades) == 1


def test_portfolio_uses_real_price_for_per_share_slippage():
    # cena w ramce 1 USD, notowana 100 USD (scale 100): poślizg 0,02 od ceny notowanej, nie 2%
    c = cand("AAA", "2026-01-05", "2026-01-07", entry=1.0, stop=0.9, exit_=1.1, scale=100.0)
    fx = pd.Series(4.0, index=cal())
    res = research.simulate_portfolio([c], {}, cal(), fx, cal()[0], cal()[-1], capital=10_000, risk_pct=0.0075)
    assert res.trades[0].entry == pytest.approx(100.02)


def test_portfolio_max_positions_and_rank_order():
    cs = [cand(f"S{i}", "2026-01-05", "2026-01-09", rank=i) for i in range(8)]
    fx = pd.Series(4.0, index=cal())
    res = research.simulate_portfolio(cs, {}, cal(), fx, cal()[0], cal()[-1] + pd.Timedelta(days=1),
                                      capital=100_000, risk_pct=0.001, max_positions=3)
    assert sorted(t.symbol for t in res.trades) == ["S5", "S6", "S7"]
    assert res.skipped["brak wolnego miejsca"] == 5


def test_exit_at_open_frees_slot_for_same_day_entry():
    a = cand("A", "2026-01-05", "2026-01-07", at_open=True)
    b = cand("B", "2026-01-07", "2026-01-08", rank=1)
    fx = pd.Series(4.0, index=cal())
    res = research.simulate_portfolio([a, b], {}, cal(), fx, cal()[0], cal()[-1], capital=100_000, risk_pct=0.001,
                                      max_positions=1)
    assert [t.symbol for t in res.trades] == ["A", "B"]


def test_equity_marked_daily_with_closes():
    c = cand("AAA", "2026-01-05", "2026-01-09", exit_=100)
    closes = pd.Series([100, 95, 90, 100, 100, 100, 100, 100, 100, 100], index=cal(), dtype=float)
    fx = pd.Series(4.0, index=cal())
    res = research.simulate_portfolio([c], {"AAA": closes}, cal(), fx, cal()[0], cal()[-1], capital=10_000,
                                      risk_pct=0.0075)
    assert research.max_drawdown_pct(res.equity) > 0


# ---------------------------------------------------------------- metryki i bramka

def test_metrics_and_streak():
    trades = [research.ClosedTrade("t", "A", "", "", "", 1, 1, 1, 100, p, p / 100, "") for p in
              (100, -100, -100, -100, 200, -50)]
    eq = pd.Series(10_000 + np.cumsum([0, 100, -100, -100, -100, 200, -50]), index=cal(7), dtype=float)
    m = research.metrics(research.PortfolioResult(trades, eq), 10_000, 0.01)
    assert m["trades"] == 6 and m["longest_losing_streak"] == 3
    assert m["profit_factor"] == pytest.approx(300 / 350)
    assert m["expectancy_r"] == pytest.approx((1 - 1 - 1 - 1 + 2 - 0.5) / 6)
    assert m["win_rate_pct"] == pytest.approx(100 * 2 / 6)


def test_monte_carlo_percentiles_ordered_and_deterministic():
    rs = [1.5, -1, -1, 2, -1, 0.5, -1, 3, -1, -1] * 10
    a = research.monte_carlo_dd(rs, 0.01, runs=500)
    b = research.monte_carlo_dd(rs, 0.01, runs=500)
    assert a == b and a["p5"] <= a["p50"] <= a["p95"]


def _wf(n, pf, exp, dd):
    m = {"trades": n, "profit_factor": pf, "expectancy_r": exp, "expectancy_pln": exp and exp * 75, "max_dd_pct": dd}
    return research.WalkForwardResult("trend", "US", [], research.PortfolioResult([], pd.Series(dtype=float)), m)


def test_gate():
    assert research.apply_gate(_wf(150, 1.5, 0.2, 10)).status == "dopuszczona"
    for args in ((99, 1.5, 0.2, 10), (150, 1.2, 0.2, 10), (150, 1.5, -0.01, 10), (150, 1.5, 0.2, 30)):
        r = research.apply_gate(_wf(*args))
        assert r.status == "odrzucona" and len(r.reasons) == 1


def test_windows_roll():
    w = research.windows(pd.Timestamp("2008-01-01"), pd.Timestamp("2012-06-30"), 36, 12)
    assert [str(x[1].date()) for x in w] == ["2011-01-01", "2012-01-01"]
    assert w[-1][2] == pd.Timestamp("2012-07-01")


def test_walk_forward_picks_params_from_in_sample_only():
    """Parametr A świetny w optymalizacji i fatalny na sprawdzianie; B odwrotnie. Wybrany musi być A."""
    days = pd.bdate_range("2008-01-01", "2012-12-31")
    good_is, good_oos = [], []
    for i, d in enumerate(days[:-3]):
        if i % 3:
            continue
        in_is = d < pd.Timestamp("2011-01-01")
        win_a = 120.0 if in_is else 95.0
        win_b = 95.0 if in_is else 120.0
        good_is.append(cand(f"A{i}", d, days[i + 2], exit_=win_a))
        good_oos.append(cand(f"B{i}", d, days[i + 2], exit_=win_b))
    cbp = {json.dumps({"p": "A"}): good_is, json.dumps({"p": "B"}): good_oos}
    fx = pd.Series(4.0, index=days)
    wf = research.walk_forward("trend", "US", cbp, [{"p": "A"}, {"p": "B"}], {}, days, fx,
                               pd.Timestamp("2008-01-01"), 36, 12)
    assert wf.windows[0]["params"] == {"p": "A"}
    assert wf.metrics["expectancy_r"] < 0           # wynik sprawdzianu uczciwie ujemny


def test_window_without_in_sample_edge_does_not_trade():
    days = pd.bdate_range("2008-01-01", "2011-12-31")
    cs = [cand(f"A{i}", d, days[i + 2], exit_=95.0) for i, d in enumerate(days[:-3]) if i % 3 == 0]
    wf = research.walk_forward("trend", "US", {json.dumps({"p": 1}): cs}, [{"p": 1}], {}, days,
                               pd.Series(4.0, index=days), pd.Timestamp("2008-01-01"), 36, 12)
    assert wf.windows[0]["traded"] is False and wf.metrics["trades"] == 0


# ---------------------------------------------------------------- ORB na świecach godzinowych

def test_orb_intraday_candidate():
    idx = pd.date_range("2026-03-10 13:30Z", periods=7, freq="60min")  # 9:30–15:30 NY (czas letni)
    b = pd.DataFrame({"open": [100, 100.5, 101.2, 101.8, 102.0, 102.5, 102.6],
                      "high": [101, 101.3, 102.0, 102.2, 102.9, 103.6, 103.0],
                      "low": [99, 100.3, 101.0, 101.5, 101.9, 102.4, 102.3],
                      "close": [100.5, 101.2, 101.8, 102.0, 102.5, 102.6, 102.8], "volume": 1.0}, index=idx)
    daily = pd.DataFrame({"close": [100.0] * 60}, index=pd.bdate_range(end="2026-03-10", periods=60))
    st = OpeningRangeBreakout()
    cs = st.candidates_intraday("AAA", b, daily, {"target_r": 1.0, "bullish_or": True, "trend": False},
                                {pd.Timestamp("2026-03-10")})
    assert len(cs) == 1
    c = cs[0]
    assert c.entry == pytest.approx(101.01) and c.stop == pytest.approx(98.99)
    assert c.exit_day == c.entry_day and c.reason in ("cel", "koniec sesji", "stop")


# ---------------------------------------------------------------- skład indeksu, zapis

def test_membership_parse_and_mask():
    text = "ticker,start_date,end_date\nBRK.B,2010-02-16,\nAAA,2009-01-01,2010-01-01\nAAA,2012-01-01,\n"
    m = universe.parse_membership(text)
    assert "BRK-B" in set(m["symbol"])
    idx = pd.to_datetime(["2008-06-01", "2009-06-01", "2011-01-01", "2013-01-01"])
    assert list(universe.membership_mask(m, "AAA", idx)) == [False, True, False, True]
    assert universe.members_since(m, "2010-06-01") == ["AAA", "BRK-B"]
    with pytest.raises(ValueError):
        universe.parse_membership("<html>")


def test_membership_parse_accepts_extra_company_column():
    # format źródła od grudnia 2026: dodatkowa kolumna company między ticker a start_date
    text = ("ticker,company,start_date,end_date\nBRK.B,Berkshire Hathaway,2010-02-16,\n"
            "AAA,,2009-01-01,2010-01-01\n")
    m = universe.parse_membership(text)
    assert list(m.columns) == ["symbol", "start", "end"]
    assert set(m["symbol"]) == {"BRK-B", "AAA"}
    assert m.loc[m["symbol"] == "AAA", "end"].iloc[0] == pd.Timestamp("2010-01-01")
    with pytest.raises(ValueError):
        universe.parse_membership("ticker,company\nAAA,x\n")


def test_save_and_approval(tmp_path):
    conn = db.connect(tmp_path / "m.db")
    ok = research.apply_gate(_wf(150, 1.5, 0.2, 10))
    ok.windows = [{"params": {"x": 1}}]
    bad = research.apply_gate(_wf(10, 0.5, -0.2, 10))
    bad.strategy = "orb"
    for r in (ok, bad):
        r.metrics.update({"mc_dd": {}, "skipped": {}})
    appr = research.save(conn, [ok, bad])
    assert research.is_approved(conn, "trend", "US") and not research.is_approved(conn, "orb", "US")
    assert appr["trend"]["US"]["params"] == {"x": 1}
    assert conn.execute("SELECT COUNT(*) FROM research_results").fetchone()[0] == 2


def test_sp500_url_points_to_renamed_file():
    # 21.12.2026 źródło przemianowało sp500_ticker_start_end.csv; stary adres zwraca 404
    assert universe.SP500_URL.endswith("/S%26P%20500%20Ticker%20Intervals.csv")
    seen = []
    m = universe.fetch_sp500(lambda url: seen.append(url) or "ticker,company,start_date,end_date\nAAA,x,2020-01-01,\n")
    assert seen == [universe.SP500_URL] and list(m["symbol"]) == ["AAA"]
