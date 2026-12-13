"""Odprawa rynkowa — bez sieci, na danych syntetycznych."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from market_monitor import odprawa


def _frame(closes: np.ndarray, idx: pd.DatetimeIndex) -> pd.DataFrame:
    return pd.DataFrame({"open": closes, "high": closes * 1.005, "low": closes * 0.995, "close": closes,
                         "volume": 1e6}, index=idx)


IDX = pd.bdate_range("2025-01-01", periods=300)


def test_index_row_trend_and_vol():
    up = _frame(np.linspace(100, 200, len(IDX)), IDX)
    r = odprawa.index_row("SPY", up)
    assert r.vs_sma50 > 0 and r.vs_sma200 > 0 and r.ret_1m > 0
    assert r.day == str(IDX[-1].date())
    down = _frame(np.linspace(200, 100, len(IDX)), IDX)
    assert odprawa.index_row("SPY", down).vs_sma200 < 0


def test_breadth_counts_only_stocks_with_the_session():
    data = {"UP": _frame(np.linspace(50, 100, len(IDX)), IDX),
            "DN": _frame(np.linspace(100, 50, len(IDX)), IDX),
            "OLD": _frame(np.linspace(50, 100, len(IDX) - 5), IDX[:-5])}
    b = odprawa.breadth(data, ["UP", "DN", "OLD", "MISSING"], IDX[-1])
    assert b.n == 2
    assert b.above50 == 50 and b.above200 == 50
    assert b.new_highs == 1 and b.new_lows == 1
    assert b.advancers == 1 and b.decliners == 1


def test_breadth_uses_no_data_after_day():
    data = {"A": _frame(np.linspace(50, 100, len(IDX)), IDX)}
    day = IDX[-20]
    before = odprawa.breadth(data, ["A"], day)
    data["A"].loc[IDX > day, ["close", "high", "low", "open"]] = 1.0     # krach po dniu odprawy
    assert odprawa.breadth(data, ["A"], day) == before


def test_sector_table_relative_to_spy_sorted():
    frames = {"SPY": _frame(np.linspace(100, 110, len(IDX)), IDX),
              "XLK": _frame(np.linspace(100, 150, len(IDX)), IDX),
              "XLE": _frame(np.linspace(100, 90, len(IDX)), IDX)}
    rows = odprawa.sector_table(frames)
    assert [r[0] for r in rows] == ["XLK", "XLE"]
    assert rows[0][3] > 0 > rows[1][3]


def test_leaders_need_positive_momentum_near_high():
    data = {"WIN": _frame(np.linspace(50, 150, len(IDX)), IDX),
            "LOSE": _frame(np.linspace(150, 50, len(IDX)), IDX)}
    peak = np.concatenate([np.linspace(50, 150, 250), np.linspace(150, 120, len(IDX) - 250)])
    data["FADED"] = _frame(peak, IDX)                                   # 20% pod szczytem
    assert [s for s, *_ in odprawa.leaders(data, list(data), IDX[-1])] == ["WIN"]


@pytest.mark.parametrize("spy_slope,above200,expect", [
    ((100, 200), 70.0, "sprzyjający"),
    ((200, 100), 70.0, "defensywny"),
    ((100, 200), 30.0, "defensywny"),
    ((100, 200), 50.0, "neutralny"),
])
def test_market_state_thresholds(spy_slope, above200, expect):
    rng = np.random.default_rng(1)
    c = np.linspace(*spy_slope, len(IDX)) * np.exp(rng.normal(0, 0.001, len(IDX)))
    row = odprawa.index_row("SPY", _frame(c, IDX))
    row.vol_pct = 50.0
    br = odprawa.Breadth("d", 500, 60.0, above200, 0, 0, 0, 0)
    state, why = odprawa.market_state([row], br)
    assert state.startswith(expect) and why


def test_build_and_render_without_network():
    frames = {"SPY": _frame(np.linspace(100, 130, len(IDX)), IDX),
              "XLK": _frame(np.linspace(100, 150, len(IDX)), IDX)}
    stocks = {f"S{i}": _frame(np.linspace(50, 50 + 10 * i, len(IDX)), IDX) for i in range(1, 11)}
    b = odprawa.build(frames, stocks, list(stocks))
    text = odprawa.render(b, {}, odprawa.core_status(frames["SPY"]))
    assert "Stan rynku" in text and "Szerokość S&P 500" in text and "NIE sygnał" in text
    assert "trzymaj szeroki fundusz S&P 500" in text and "Satelita: **nie handluj**" in text
    assert "nie zlecenie" in text


def test_core_status_is_description_not_order():
    c = np.r_[np.linspace(100, 200, len(IDX) - 10), np.linspace(200, 180, 10)]
    core = odprawa.core_status(_frame(c, IDX))
    assert core["od_szczytu"] == pytest.approx(-10.0, abs=0.01)
    text = "\n".join(odprawa.decision_lines({"x": 1}, core))
    assert "dopuszczone przez bramkę — x" in text and "nie handluj" not in text
    assert odprawa.core_status(None) is None
