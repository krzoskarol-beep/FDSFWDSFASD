"""Kontrola obsunięcia, metryki okien sprawdzianu i siatka prowizji GPW. Bez sieci."""
import json

import numpy as np
import pandas as pd
import pytest

from market_monitor import config, research
from market_monitor.strategies import Cand


def cand(sym, d_in, d_out, entry=100.0, stop=90.0, exit_=110.0, rank=0.0):
    return Cand("trend", sym, pd.Timestamp(d_in) - pd.Timedelta(days=1), pd.Timestamp(d_in), entry, stop,
                pd.Timestamp(d_out), exit_, False, "x", 1.0, rank)


def cal(n=10, start="2026-01-05"):
    return pd.bdate_range(start, periods=n)


def test_gate_thresholds_stay_put():
    assert config.GATE_MIN_TRADES == 100
    assert config.GATE_MIN_PF == 1.3
    assert config.GATE_MAX_DD_PCT == 15.0
    assert config.MIN_NET_R_AT_1R == 0.8


def test_window_test_metrics_are_stored():
    days = pd.bdate_range("2008-01-01", "2012-12-31")
    cs = []
    for i, d in enumerate(days[:-3]):
        if i % 4:
            continue
        cs.append(cand(f"A{i}", d, days[i + 2], exit_=120.0 if d < pd.Timestamp("2011-01-01") else 96.0))
    wf = research.walk_forward(
        "trend", "US", {json.dumps({"p": 1}): cs}, [{"p": 1}], {}, days, pd.Series(4.0, index=days),
        pd.Timestamp("2008-01-01"), 36, 12,
    )
    assert wf.windows
    for w in wf.windows:
        assert {"oos_trades", "oos_profit_factor", "oos_expectancy_r", "oos_max_dd_pct", "oos_return_pct"} <= set(w)
    traded = [w for w in wf.windows if w["traded"]]
    quiet = [w for w in wf.windows if not w["traded"]]
    if traded:
        assert traded[0]["oos_trades"] > 0
    for w in quiet:
        assert w["oos_trades"] == 0
    text = research.report_markdown([research.apply_gate(wf)])
    assert "Test: transakcje" in text and "Test: DD" in text


def test_regime_uses_previous_close_not_today():
    close = pd.Series(100.0, index=pd.bdate_range("2020-01-01", periods=260))
    close.iloc[-1] = 40.0
    allow = research.regime_allows(close)
    assert bool(allow.iloc[-1]) is True
    close.iloc[-2] = 40.0
    assert bool(research.regime_allows(close).iloc[-1]) is False


def test_atr_mult_is_yesterdays_and_clipped():
    idx = pd.bdate_range("2018-01-01", periods=400)
    rng = np.random.default_rng(2)
    c = 100 * np.exp(np.cumsum(0.01 * rng.standard_normal(len(idx))))
    df = pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c}, index=idx)
    df.iloc[-1, df.columns.get_loc("high")] = c[-1] * 1.5
    df.iloc[-1, df.columns.get_loc("low")] = c[-1] * 0.5
    mult = research.atr_risk_mult(df)
    assert 0.67 - 1e-9 <= float(mult.min()) and float(mult.max()) <= 1.33 + 1e-9
    # szok na ostatniej świecy nie zmienia mnożnika z wczoraj
    from market_monitor.indicators import atr
    atr_pct = atr(df, 14) / df["close"]
    ref = atr_pct.rolling(252, min_periods=60).median()
    yesterday = float((ref / atr_pct).shift(1).clip(0.67, 1.33).iloc[-1])
    assert float(mult.iloc[-1]) == pytest.approx(yesterday)


def test_regime_filter_blocks_new_longs_only():
    days = cal()
    c = cand("AAA", "2026-01-05", "2026-01-07", exit_=120)
    fx = pd.Series(4.0, index=days)
    regime = pd.Series(False, index=days)
    blocked = research.simulate_portfolio(
        [c], {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=10_000, risk_pct=0.0075,
        policy=research.PortfolioPolicy("reżim", block_below_sma=True), regime=regime,
    )
    assert blocked.trades == []
    assert blocked.skipped["reżim: indeks pod SMA200"] == 1
    allowed = research.simulate_portfolio(
        [c], {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=10_000, risk_pct=0.0075,
        policy=research.PortfolioPolicy("reżim", block_below_sma=True),
        regime=pd.Series(True, index=days),
    )
    assert len(allowed.trades) == 1


def test_weak_regime_caps_positions_and_eight_slots_take_more_names():
    days = cal()
    cs = [cand(f"S{i}", "2026-01-05", "2026-01-08", rank=i, exit_=110) for i in range(6)]
    fx = pd.Series(4.0, index=days)
    weak = research.simulate_portfolio(
        cs, {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=200_000, risk_pct=0.005,
        policy=research.PortfolioPolicy("ekspozycja", max_positions=5, weak_max_positions=2),
        regime=pd.Series(False, index=days),
    )
    assert len(weak.trades) == 2
    wide = research.simulate_portfolio(
        cs, {}, days, fx, days[0], days[-1] + pd.Timedelta(days=1), capital=200_000,
        policy=research.PortfolioPolicy("osiem", max_positions=8, risk_pct=0.005),
    )
    assert len(wide.trades) == 6


def test_atr_scale_changes_size_but_stays_inside_risk_band():
    days = cal()
    c = cand("AAA", "2026-01-05", "2026-01-07", entry=20, stop=18, exit_=22)
    fx = pd.Series(4.0, index=days)
    base = research.simulate_portfolio(
        [c], {}, days, fx, days[0], days[-1], capital=50_000,
        policy=research.PortfolioPolicy("baza", risk_pct=0.0075),
    )
    hot = research.simulate_portfolio(
        [c], {}, days, fx, days[0], days[-1], capital=50_000,
        policy=research.PortfolioPolicy("atr", risk_pct=0.0075, atr_scale=True),
        atr_mult=pd.Series(0.67, index=days),
    )
    assert hot.trades[0].qty < base.trades[0].qty
    assert hot.trades[0].risk_pln <= 50_000 * 0.0075 * 0.67 + 1.0


def test_min_notional_and_lower_gpw_commission():
    days = cal()
    c = cand("PKO.WA", "2026-01-05", "2026-01-07", entry=100, stop=92, exit_=120)
    plain = research.simulate_portfolio(
        [c], {}, days, None, days[0], days[-1], capital=10_000, risk_pct=0.0075,
    )
    cheap = research.simulate_portfolio(
        [c], {}, days, None, days[0], days[-1], capital=10_000, risk_pct=0.0075,
        policy=research.PortfolioPolicy("taniej", gpw_rate=0.0, gpw_minimum=0.0),
    )
    assert plain.trades == []
    assert len(cheap.trades) == 1
    us = cand("AAA", "2026-01-05", "2026-01-07", exit_=120)
    fx = pd.Series(4.0, index=days)
    blocked = research.simulate_portfolio(
        [us], {}, days, fx, days[0], days[-1], capital=10_000, risk_pct=0.0075,
        policy=research.PortfolioPolicy("min", min_notional_pln=10**9),
    )
    assert blocked.trades == []
    assert blocked.skipped["poniżej minimalnej wartości pozycji"] == 1


def test_training_window_picks_policy_without_looking_at_test():
    """Wariant, który wygrywa tylko na sprawdzianie, nie może zostać wybrany."""
    days = pd.bdate_range("2008-01-01", "2012-12-31")
    good_is, bad_is = [], []
    for i, d in enumerate(days[:-3]):
        if i % 3:
            continue
        in_is = d < pd.Timestamp("2011-01-01")
        good_is.append(cand(f"G{i}", d, days[i + 2], exit_=130.0 if in_is else 90.0))
        bad_is.append(cand(f"B{i}", d, days[i + 2], exit_=90.0 if in_is else 130.0))
    # „blokada” dostaje fatalne IS (bad_is) przez osobny klucz parametru; wybór idzie po wyniku uczenia.
    cands = {
        json.dumps({"p": "dobry"}): good_is,
        json.dumps({"p": "zly"}): bad_is,
    }
    allow = research.PortfolioPolicy("otwarty")
    # Drugi wariant blokuje wszystko, więc na uczeniu ma za mało transakcji.
    blocked = research.PortfolioPolicy("zamknięty", block_below_sma=True)
    regime = pd.Series(False, index=days)
    wf = research._walk_forward_choose_policy(
        "trend", "US", cands, [{"p": "dobry"}, {"p": "zly"}], [blocked, allow], {}, days,
        pd.Series(4.0, index=days), pd.Timestamp("2008-01-01"), 36, 12, regime, None,
    )
    assert wf.windows[0]["policy"] == "otwarty"
    assert wf.windows[0]["params"] == {"p": "dobry"}
    assert wf.metrics["expectancy_r"] < 0


def test_save_labeled_controls_does_not_wipe_approved(tmp_path):
    from market_monitor import db

    conn = db.connect(tmp_path / "m.db")
    research.ensure_schema(conn)
    db.set_setting(conn, research.APPROVED_KEY,
                   json.dumps({"trend": {"US": {"params": {"base": 20}, "ts": "t"}}}))
    empty = research.PortfolioResult([], pd.Series(dtype=float))
    m = research.metrics(empty)
    labeled = research.WalkForwardResult(
        "trend", "US-kontrola", [], empty, m, status="odrzucona", label="baza",
    )
    research.save(conn, [labeled])
    assert "US" in research.approved(conn)["trend"]


def test_close_uses_entry_commission_when_policy_changes():
    """Zmiana wariantu w trakcie pozycji nie może przepisać prowizji wyjścia."""
    days = cal(6)
    c = cand("PKO.WA", "2026-01-05", "2026-01-08", entry=100, stop=90, exit_=120)

    def policy_for_day(d):
        if d >= pd.Timestamp("2026-01-07"):
            return research.PortfolioPolicy("drogo", gpw_rate=0.05, gpw_minimum=100.0, max_positions=5)
        return research.PortfolioPolicy("tanio", gpw_rate=0.0, gpw_minimum=0.0, max_positions=5)

    switched = research.simulate_portfolio(
        [c], {}, days, None, days[0], days[-1] + pd.Timedelta(days=1), capital=50_000, risk_pct=0.01,
        policy_for_day=policy_for_day,
    )
    cheap = research.simulate_portfolio(
        [c], {}, days, None, days[0], days[-1] + pd.Timedelta(days=1), capital=50_000, risk_pct=0.01,
        policy=research.PortfolioPolicy("tanio", gpw_rate=0.0, gpw_minimum=0.0),
    )
    assert len(switched.trades) == 1 and len(cheap.trades) == 1
    assert switched.trades[0].pnl_pln == pytest.approx(cheap.trades[0].pnl_pln, rel=1e-9)


def test_controls_markdown_marks_gpw_as_informational():
    empty = research.PortfolioResult([], pd.Series(dtype=float))
    m = {**research.metrics(empty), "trades": 12, "profit_factor": 2.0, "expectancy_r": 0.4,
         "max_dd_pct": 10.0, "cagr_pct": 5.0, "net_pln": 100.0}
    us = [research.WalkForwardResult(
        "trend", "US", [], empty, {**m, "trades": 50, "max_dd_pct": 20},
        status="odrzucona", reasons=["maks. obsunięcie"], label="baza",
    )]
    gpw = [research.WalkForwardResult(
        "trend", "GPW", [], empty, m, status="informacyjnie (dopuszczona)",
        label="GPW prowizja 0.39%, min. wartość 0 zł, kapitał 12,000 zł",
    )]
    text = research.controls_markdown(us, gpw)
    assert "Progi (informacyjnie)" in text
    assert "nie włącza handlu" in text
    assert "12,000 zł" in text


def _wf_for_report():
    days = pd.bdate_range("2008-01-01", "2012-12-31")
    cs = [cand(f"A{i}", d, days[i + 2], exit_=120.0 if i % 3 else 95.0)
          for i, d in enumerate(days[:-3]) if not i % 4]
    return research.apply_gate(research.walk_forward(
        "trend", "US", {json.dumps({"p": 1}): cs}, [{"p": 1}], {}, days, pd.Series(4.0, index=days),
        pd.Timestamp("2008-01-01"), 36, 12,
    ))


def test_report_shows_deflated_sharpe_with_trial_count_but_gate_unchanged():
    wf = _wf_for_report()
    status = wf.status
    text = research.report_markdown([wf], n_trials=56)
    assert "Deflated Sharpe" in text and "56 prób" in text
    assert "informacyjnie" in text.split("Deflated Sharpe")[1][:200]
    assert wf.status == status          # tylko opis: bramka badania głównego bez zmian


def test_report_deflated_sharpe_falls_with_more_trials():
    import re
    wf = _wf_for_report()
    def dsr(n):
        text = research.report_markdown([wf], n_trials=n)
        return float(re.search(r"Deflated Sharpe ([0-9.]+)", text).group(1))
    assert dsr(1) >= dsr(56)
