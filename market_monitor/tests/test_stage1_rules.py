"""Etap 1: min. stop zależny od rynku, próg 0,8 R netto przy 1R, stop po T1, filtr wyników z porą raportu."""
from datetime import date

import pandas as pd
import pytest

from market_monitor import broker, config, costs, earnings
from market_monitor.markets import MARKETS
from market_monitor.strategy import orb_plan

US, GPW = MARKETS["US"], MARKETS["GPW"]


def bars(rows, start="2026-12-08T14:30:00Z"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


# ---------- minimalny stop

def test_min_stop_per_market():
    assert config.MIN_STOP_PCT["US"] == pytest.approx(0.004)
    assert 0.015 <= config.MIN_STOP_PCT["GPW"] <= 0.02


def test_us_plan_stop_never_closer_than_min():
    df = bars([[100, 100.3, 99.95, 100.2, 5000], [100.2, 100.4, 100.1, 100.3, 5000], [100.3, 100.4, 100.25, 100.35, 5000]])
    p = orb_plan("X", df, US, df.index[0], 99, 15, 100, 10_000, 4.0)
    assert (p.trigger - p.stop) / p.trigger >= config.MIN_STOP_PCT["US"] - 1e-4


def test_gpw_plan_stop_never_closer_than_min():
    df = bars([[100, 100.3, 99.9, 100.2, 5000], [100.2, 100.4, 100.1, 100.3, 5000], [100.3, 100.4, 100.2, 100.35, 5000]],
              start="2026-12-08T08:00:00Z")
    p = orb_plan("PKO.WA", df, GPW, df.index[0], 99, 15, 100, 10_000, 1.0)
    assert (p.trigger - p.stop) / p.trigger >= config.MIN_STOP_PCT["GPW"] - 1e-4


# ---------- próg 0,8 R netto przy 1R

def test_rule_threshold_is_08():
    assert config.MIN_NET_R_AT_1R == pytest.approx(0.8)


def test_plan_rejected_below_08_net_r():
    # US, stop ok. 1% pod wejściem: koszty obu stron zjadają za dużo zysku przy 1R
    df = bars([[100, 101, 99, 100.5, 1000], [100.5, 102, 100, 101.5, 1000], [101.5, 102, 101, 101.8, 1000]])
    p = orb_plan("X", df, US, df.index[0], 99, 15, 100, 10_000, 4.0)
    ratio = costs.t1_net_ratio(US, p.trigger, p.stop, p.target1, p.qty, 4.0)
    assert ratio < 0.8 and not p.ok
    assert any("0.80 R" in r for r in p.reasons)


def test_plan_accepted_at_or_above_08_net_r():
    df = bars([[100, 101, 96, 97, 1000], [97, 102, 96.5, 101.5, 1000], [101.5, 102, 101, 101.8, 100]])
    p = orb_plan("X", df, US, df.index[0], 99, 15, 100, 10_000, 4.0)
    assert p.ok
    assert costs.t1_net_ratio(US, p.trigger, p.stop, p.target1, p.qty, 4.0) >= 0.8


def test_net_ratio_definition_matches_manual_calc():
    # 10 akcji, wejście 100 (+0,02), stop 97, 1R = 3 → cel 103 (−0,02)
    q, fx = 10, 4.0
    entry, stop_fill, t1_fill = 100.02, 96.98, 102.98
    fee = lambda px: px * q * 0.001
    net_profit = (t1_fill - entry) * q - fee(entry) - fee(t1_fill)
    net_risk = (entry - stop_fill) * q + fee(entry) + fee(stop_fill)
    assert costs.t1_net_ratio(US, 100, 97, 103, q, fx) == pytest.approx(net_profit / net_risk, rel=1e-9)


# ---------- stop po pierwszym celu

def _order(**kw):
    base = dict(qty=10, trigger=None, entry=100.0, stop=95.0, target1=105.0, target2=110.0,
                created="2026-12-08T08:00:00Z", expires=None, close_at="2026-12-08T15:45:00Z", partial=True)
    base.update(kw)
    return base


def test_stop_after_t1_never_above_half_sale_price_gpw():
    # GPW, cel tylko 0,6% nad wejściem: próg rentowności po prowizjach byłby nad ceną sprzedaży połowy
    o = _order(entry=100.0, stop=99.5, target1=100.6, target2=101.2)
    df = bars([[100.0, 100.7, 100.0, 100.6, 1000], [100.6, 100.6, 99.9, 100.0, 1000]], start="2026-12-08T08:00:00Z")
    res = broker.simulate(o, df, GPW)
    t1 = next(f for f in res.fills if f.reason == "target1")
    last = res.fills[-1]
    entry = next(f for f in res.fills if f.reason == "entry")
    assert last.reason == "breakeven"
    # stop został na wejściu (nie nad ceną sprzedaży połowy)
    assert last.price == pytest.approx(min(entry.price, 100.0))
    assert last.price <= t1.price


def test_stop_after_t1_us_uses_breakeven_below_half_sale():
    o = _order(entry=100.0, stop=97.0, target1=103.0, target2=106.0)
    df = bars([[100.0, 103.2, 100.0, 103.0, 1000], [103.0, 103.0, 99.0, 99.5, 1000]])
    res = broker.simulate(o, df, US)
    t1 = next(f for f in res.fills if f.reason == "target1")
    last = res.fills[-1]
    assert last.reason == "breakeven"
    assert last.price <= t1.price


# ---------- filtr wyników z porą raportu

def _frame(*stamps):
    idx = pd.DatetimeIndex([pd.Timestamp(s) for s in stamps])
    return pd.DataFrame({"EPS Estimate": [1.0] * len(idx)}, index=idx)


def test_timing_from_timestamp():
    assert earnings.timing_of(pd.Timestamp("2026-12-09 07:00", tz="America/New_York")) == earnings.BMO
    assert earnings.timing_of(pd.Timestamp("2026-12-09 16:05", tz="America/New_York")) == earnings.AMC
    assert earnings.timing_of(pd.Timestamp("2026-12-09 00:00", tz="America/New_York")) == earnings.UNKNOWN
    assert earnings.timing_of(pd.Timestamp("2026-12-09 12:00", tz="America/New_York")) == earnings.UNKNOWN


def test_bmo_blocks_day_before_but_not_gap_day():
    ev = earnings.dates_from_frame(_frame("2026-12-09 07:00-05:00"))
    assert ev == {date(2026, 12, 9): earnings.BMO}
    assert earnings.decision(date(2026, 12, 8), ev)[0] is True          # dzień przed
    assert earnings.decision(date(2026, 12, 9), ev)[0] is False         # dzień luki: wolno
    assert earnings.decision(date(2026, 12, 10), ev)[0] is False


def test_amc_blocks_day_before_and_report_day():
    ev = earnings.dates_from_frame(_frame("2026-12-09 16:05-05:00"))
    assert earnings.decision(date(2026, 12, 8), ev)[0] is True
    assert earnings.decision(date(2026, 12, 9), ev)[0] is True
    assert earnings.decision(date(2026, 12, 10), ev)[0] is False        # dzień luki po raporcie z wieczora


def test_unknown_timing_is_conservative_and_monday_report_blocks_friday():
    ev = {date(2026, 12, 14): earnings.UNKNOWN}
    assert earnings.decision(date(2026, 12, 11), ev)[0] is True        # piątek przed poniedziałkiem
    assert earnings.decision(date(2026, 12, 14), ev)[0] is True
    assert earnings.decision(date(2026, 12, 14), None)[0] is True       # brak kalendarza
