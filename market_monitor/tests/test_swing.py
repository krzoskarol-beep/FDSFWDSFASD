"""Strategia swing: szablon trendu, brak zaglądania w przyszłość, stop z luką, miary."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from market_monitor import swing


def _frame(closes, start="2020-01-01", gap_open=None):
    idx = pd.bdate_range(start, periods=len(closes))
    c = pd.Series(closes, index=idx, dtype=float)
    o = c.shift(1).fillna(c.iloc[0])
    if gap_open:
        for day, px in gap_open.items():
            o.iloc[day] = px
    return pd.DataFrame(
        {"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998,
         "close": c, "volume": 1_000_000.0},
        index=idx,
    )


def test_trend_template_full_in_steady_uptrend_and_zero_without_history():
    df = _frame(np.linspace(10, 40, 400))
    tt = swing.trend_template_series(df)
    assert tt.iloc[-1] == 7
    assert tt.iloc[100] == 0          # brak SMA200 → 0


def test_entry_next_open_after_signal_and_never_before():
    closes = list(np.linspace(10, 20, 300)) + [19.5] * 30 + [21.0, 21.5, 22.0]
    df = _frame(closes)
    cfg = swing.SwingConfig(tt_min=0, min_turnover_m=0)
    prep = swing.prepare(df, cfg)
    sig_days = prep.index[prep["signal"]]
    res = swing.simulate_swing({"PKO.WA": df}, cfg, start=date(2020, 1, 1))
    assert res.trades, "oczekiwano transakcji"
    first = res.trades[0]
    first_sig = sig_days[0]
    assert pd.Timestamp(first.entry_date) > first_sig
    assert first.entry == pytest.approx(df.loc[pd.Timestamp(first.entry_date), "open"])


def test_gap_below_stop_exits_at_open_not_stop():
    closes = list(np.linspace(10, 20, 300)) + [20.5, 21.0, 21.2, 21.3]
    df = _frame(closes)
    cfg = swing.SwingConfig(tt_min=0, min_turnover_m=0, exit_sma=50)
    res0 = swing.simulate_swing({"PKO.WA": df}, cfg)
    t = [x for x in res0.trades if x.reason == "otwarta"]
    assert t, "pozycja powinna być otwarta na końcu danych"
    # dokładamy sesję z luką głęboko pod stopem
    gap_day = df.index[-1] + pd.offsets.BDay(1)
    gap = pd.DataFrame({"open": [15.0], "high": [15.5], "low": [14.8], "close": [15.2], "volume": [1e6]},
                       index=[gap_day])
    res = swing.simulate_swing({"PKO.WA": pd.concat([df, gap])}, cfg)
    last = res.trades[-1]
    assert last.reason == "stop"
    assert last.exit == pytest.approx(15.0)       # GPW bez poślizgu: cena otwarcia
    assert last.exit_date == gap_day.date()


def test_risk_per_trade_respects_budget_and_positions_cap():
    data = {f"S{i}.WA": _frame(np.linspace(10, 20 + i, 320)) for i in range(8)}
    cfg = swing.SwingConfig(tt_min=0, min_turnover_m=0, max_pos=3)
    res = swing.simulate_swing(data, cfg)
    for t in res.trades:
        assert t.risk_pln <= 0.01 * 12_000 + 1e-6
    # nigdy więcej niż 3 otwarte jednocześnie
    events = sorted([(t.entry_date, 1) for t in res.trades] +
                    [(t.exit_date or date.max, -1) for t in res.trades if t.reason != "otwarta"],
                    key=lambda x: (x[0], x[1]))
    live = peak = 0
    for _, delta in events:
        live += delta
        peak = max(peak, live)
    assert peak <= 3


def test_cagr_and_drawdown():
    idx = pd.to_datetime(["2020-01-01", "2021-01-01", "2022-01-01"])
    curve = pd.Series([100.0, 50.0, 121.0], index=idx)
    assert swing.max_drawdown_pct(curve) == pytest.approx(50.0)
    assert swing.cagr(curve) == pytest.approx(10.0, abs=0.1)


def test_equal_weight_benchmark_starts_at_capital():
    data = {"A.WA": _frame(np.linspace(10, 20, 50)), "B.WA": _frame(np.linspace(10, 5, 50))}
    ew = swing.equal_weight_pln(data, None, date(2020, 1, 1), date(2020, 12, 31))
    assert ew.iloc[0] == pytest.approx(10_000)
    assert ew.iloc[-1] == pytest.approx(10_000 * (2.0 + 0.5) / 2)


def test_unknown_variant_raises():
    with pytest.raises(ValueError):
        swing.swing_variant("nie ma")


def test_panel_renders_without_swing_results(tmp_path):
    from market_monitor import db, panel

    conn = db.connect(tmp_path / "t.db")
    page = panel.render(conn, tmp_path / "brak.json")
    assert "Panel papierowego tradingu" in page
    assert "10,000.00 zł" in page
    assert "Brak wyników backtestu swing" in page
