import json

import pandas as pd
import pytest

from market_monitor import broker, db
from market_monitor.data import parse_chart_json
from market_monitor.indicators import opening_range, rsi, vwap
from market_monitor.markets import MARKETS, commission
from market_monitor.scanner import daily_metrics
from market_monitor.costs import loss_at_stop_pln, max_qty
from market_monitor.strategy import orb_plan

US = MARKETS["US"]
GPW = MARKETS["GPW"]


def bars(rows, start="2026-12-07T14:30:00Z", step=5):
    idx = pd.date_range(start, periods=len(rows), freq=f"{step}min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def order(**kw):
    base = dict(qty=10, trigger=None, entry=None, stop=99.0, target1=101.0, target2=102.0,
                created="2026-12-07T14:45:00Z", expires="2026-12-07T16:00:00Z", close_at="2026-12-07T20:45:00Z")
    base.update(kw)
    return base


# ---------- wskaźniki

def test_vwap_weighted_by_volume():
    df = bars([[10, 12, 8, 10, 100], [20, 22, 18, 20, 300]])
    assert vwap(df).iloc[-1] == pytest.approx((10 * 100 + 20 * 300) / 400)


def test_opening_range_first_15_minutes():
    df = bars([[1, 5, 1, 2, 1], [2, 6, 2, 3, 1], [3, 4, 0.5, 3, 1], [3, 9, 3, 8, 1]])
    hi, lo = opening_range(df, df.index[0], 15)
    assert (hi, lo) == (6, 0.5)


def test_rsi_all_gains_is_100():
    s = pd.Series(range(1, 40), dtype=float)
    assert rsi(s).iloc[-1] == pytest.approx(100.0)


# ---------- koszty

def test_gpw_commission_minimum():
    assert commission(GPW, 100) == 5.0
    assert commission(GPW, 10_000) == pytest.approx(39.0)


# ---------- strategia

def test_orb_plan_sizes_position_from_risk():
    df = bars([[100, 101, 99, 100.5, 1000], [100.5, 102, 100, 101.5, 1000], [101.5, 102, 101, 101.8, 1000]])
    p = orb_plan("X", df, US, df.index[0], prev_close=99, or_minutes=15, risk_pln=100, capital_pln=10_000, fx=4.0)
    assert p.ok
    assert p.trigger == 102.02
    r = p.trigger - p.stop
    assert p.qty == max_qty(US, p.trigger, p.stop, 100, 10_000, 4.0)
    assert p.qty >= 1
    assert round(loss_at_stop_pln(US, p.trigger, p.stop, p.qty, 4.0), 2) <= 100
    assert p.target1 == pytest.approx(p.trigger + r, abs=0.01)


def test_orb_plan_rejects_below_vwap():
    df = bars([[100, 105, 99, 104, 5000], [104, 104, 98, 98.5, 100], [98.5, 99, 98, 98.2, 100]])
    p = orb_plan("X", df, US, df.index[0], prev_close=97, or_minutes=15, risk_pln=100, capital_pln=10_000, fx=4.0)
    assert not p.ok
    assert any("pod VWAP" in r for r in p.reasons)


# ---------- symulator brokera

def test_stop_hit_first():
    df = bars([[100, 100.5, 98.5, 99, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert res.status == "closed"
    assert [f.reason for f in res.fills] == ["entry", "stop"]
    assert res.stopped_at is not None


def test_stop_and_target_same_bar_counts_stop():
    df = bars([[100, 103, 98, 101, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert res.fills[-1].reason == "stop"


def test_target1_then_breakeven():
    df = bars([[100, 101.2, 99.5, 101, 1], [101, 101.1, 99.9, 100, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert [f.reason for f in res.fills] == ["entry", "target1", "breakeven"]
    assert res.fills[1].qty == 5


def test_both_targets():
    df = bars([[100, 101.2, 99.5, 101, 1], [101, 102.5, 100.5, 102, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert [f.reason for f in res.fills] == ["entry", "target1", "target2"]
    assert res.pnl_ccy() > 0


def test_buy_stop_trigger_and_time_exit():
    df = bars([[100, 100.5, 99.5, 100, 1], [100, 100.8, 99.6, 100.6, 1], [100.6, 100.7, 100.2, 100.4, 1]],
              start="2026-12-07T20:35:00Z")
    res = broker.simulate(order(trigger=100.6, expires=None), df, US)
    assert [f.reason for f in res.fills] == ["entry", "time"]
    assert res.fills[0].price == pytest.approx(100.62)


def test_pending_order_expires():
    df = bars([[100, 100.2, 99.9, 100, 1]], start="2026-12-07T16:00:00Z")
    res = broker.simulate(order(trigger=101), df, US)
    assert res.status == "expired"


def test_open_position_unrealized():
    df = bars([[100, 100.5, 99.5, 100.3, 1]], start="2026-12-07T14:50:00Z")
    res = broker.simulate(order(entry=100.0), df, US)
    assert res.status == "open"
    assert res.unrealized_ccy() == pytest.approx(10 * 0.28 - 0.1 * 10 * 100.02 / 100, abs=0.01)


# ---------- dane i baza

def test_parse_chart_json_skips_zero_volume_points():
    payload = {"chart": {"result": [{"meta": {"symbol": "ABC", "dataGranularity": "5m"},
                                     "timestamp": [1796653800, 1796654100],
                                     "indicators": {"quote": [{"open": [1, 2], "high": [1, 2], "low": [1, 2],
                                                               "close": [1, 2], "volume": [10, 0]}]}}]}}
    df = parse_chart_json(json.dumps(payload))
    assert len(df) == 1 and df["ts"].iloc[0] == "2026-12-07T14:30:00Z"


def test_db_roundtrip(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    assert db.balance(conn) == 10_000
    df = pd.DataFrame([dict(symbol="A", interval="5m", ts="2026-12-07T14:30:00Z", open=1, high=2, low=0.5, close=1.5, volume=9)])
    db.upsert_bars(conn, df)
    out = db.load_bars(conn, "A", "5m")
    assert out["close"].iloc[0] == 1.5


def test_daily_metrics_trend():
    n = 260
    idx = pd.date_range("2025-12-01", periods=n, freq="B", tz="UTC")
    close = pd.Series([50 + i * 0.2 for i in range(n)], index=idx)
    df = pd.DataFrame({"open": close, "high": close + 1, "low": close - 1, "close": close, "volume": 1000.0})
    m = daily_metrics(df)
    assert m["above_sma50"] and m["above_sma200"]
    assert m["score"] > 0
    assert m["trend_template"] == 7
    assert m["turnover_m"] > 0
