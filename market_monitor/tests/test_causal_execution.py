import pandas as pd
from market_monitor.backtest import _index_change
from market_monitor.forward import last_complete_session

def test_index_filter_excludes_unfinished_candle():
    idx = pd.date_range("2026-12-08 14:30", periods=4, freq="5min", tz="UTC")
    bars = pd.DataFrame({"close": [100, 101, 102, 150]}, index=idx)
    assert abs(_index_change(bars, 100, idx[3]) - 2) < 1e-8

def test_missing_symbols_count_against_coverage():
    frame = pd.DataFrame({"close": [100]}, index=pd.DatetimeIndex(["2026-12-08"]))
    assert last_complete_session({"A": frame}, ["A", "B"]) is None

def test_coverage_rounds_up():
    frame = pd.DataFrame({"close": [100]}, index=pd.DatetimeIndex(["2026-12-08"]))
    assert last_complete_session({"A": frame, "B": frame}, ["A", "B"]) == frame.index[0]
