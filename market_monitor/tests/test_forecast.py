"""Prognozy: brak zaglądania w przyszłość, przerwa przed prognozą, rozliczanie, portfel bez wpisywania wstecz."""
from datetime import datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from market_monitor import db, forecast, learn, predict, swing_live

WAW = ZoneInfo("Europe/Warsaw")


def _walk(seed, n=520, start="2023-01-02", drift=0.0008):
    rng = np.random.default_rng(seed)
    c = 30 * np.exp(np.cumsum(rng.normal(drift, 0.018, n)))
    idx = pd.bdate_range(start, periods=n)
    close = pd.Series(c, index=idx)
    open_ = close.shift(1).fillna(close.iloc[0])
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) * 1.004,
                         "low": np.minimum(open_, close) * 0.996, "close": close,
                         "volume": 1e6 + rng.integers(0, 1e5, n)}, index=idx)


def _data(k=8):
    return {f"S{i}.WA": _walk(i, drift=0.0002 * i) for i in range(k)}


def test_features_do_not_use_future_data():
    df = _walk(3)
    full = predict.symbol_features(df, "S3.WA").drop(columns=["fwd"])
    cut = predict.symbol_features(df.iloc[:400], "S3.WA").drop(columns=["fwd"])
    pd.testing.assert_frame_equal(full.iloc[:400], cut, check_exact=False)


def test_target_is_forward_return_and_not_a_feature():
    df = _walk(4)
    f = predict.symbol_features(df, "S4.WA")
    assert f["fwd"].iloc[10] == pytest.approx(df["close"].iloc[30] / df["close"].iloc[10] - 1)
    assert "fwd" not in predict.FEATURES and "target" not in predict.FEATURES and "fwd_ex" not in predict.FEATURES


def test_training_rows_respect_purge_gap():
    panel = predict.build_panel(_data(), None)
    dates = predict.weekly_dates(panel)
    until = pd.Timestamp("2024-09-02")
    rows = predict.training_rows(panel, until, dates)
    assert rows["date"].max() <= until - pd.Timedelta(days=predict.PURGE_DAYS)
    # cel ostatniego wiersza treningu kończy się przed datą prognozy
    assert rows["date"].max() + pd.offsets.BDay(predict.HORIZON) < until


def test_cross_sectional_target_rank_in_unit_interval():
    panel = predict.build_panel(_data(), None)
    t = panel["target"].dropna()
    assert t.between(0, 1).all()
    day = panel.dropna(subset=["fwd"]).groupby("date")["fwd_ex"].mean()
    assert day.abs().max() < 1e-12


def test_pick_ranker_needs_clear_and_significant_edge():
    mom = {"mean": 0.035, "t": 1.2}
    assert learn.pick_ranker({"mean": 0.040, "t": 3.0}, mom, "momentum")[0] == "momentum"   # za mała różnica
    assert learn.pick_ranker({"mean": 0.060, "t": 1.5}, mom, "momentum")[0] == "momentum"   # nieistotne
    assert learn.pick_ranker({"mean": 0.060, "t": 2.5}, mom, "momentum")[0] == "model"
    assert learn.pick_ranker({"mean": 0.020, "t": 2.5}, mom, "model")[0] == "momentum"      # powrót


def test_matured_predictions_are_scored_once(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    panel = predict.build_panel(_data(), None)
    asof = sorted(panel["date"].unique())[-60]
    ranked = forecast.momentum_scores(panel, pd.Timestamp(asof))
    now = datetime(2025, 1, 1, tzinfo=ZoneInfo("UTC"))
    forecast.record(conn, ranked, "momentum", now)
    out = forecast.evaluate_matured(conn, panel, now)
    assert len(out) == 1 and -1 <= out[0]["ic"] <= 1
    assert forecast.evaluate_matured(conn, panel, now) == []
    # świeża prognoza (bez znanego wyniku) czeka
    fresh = forecast.momentum_scores(panel, panel["date"].max())
    forecast.record(conn, fresh, "momentum", now)
    assert forecast.evaluate_matured(conn, panel, now) == []


def _book_run(conn, data, ranked, day, hh=22, mm=10):
    now = datetime.combine(day, time(hh, mm), tzinfo=WAW)
    return forecast.run_book(conn, data, None, ranked, now, swing_live.session_complete,
                             swing_live.next_session_not_started)


def test_book_buys_at_next_open_after_decision_and_rebalances_after_20(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    data = _data()
    panel = predict.build_panel(data, None)
    days = sorted(panel["date"].unique())
    d0 = pd.Timestamp(days[-40])
    ranked = forecast.momentum_scores(panel, d0)
    ev = _book_run(conn, {s: df[df.index <= d0] for s, df in data.items()}, ranked, d0.date())
    assert any("Nowa piątka" in e for e in ev)
    d1 = pd.Timestamp(days[-39])
    _book_run(conn, {s: df[df.index <= d1] for s, df in data.items()}, None, d1.date())
    trades = conn.execute("SELECT day, side, symbol, price FROM forecast_trades").fetchall()
    assert {t["day"] for t in trades} == {str(d1.date())}
    for t in trades:
        assert t["price"] == pytest.approx(data[t["symbol"]].loc[d1, "open"])
    st = forecast.book_status(conn)
    assert len(st["holdings"]) == 5 and st["pending"] is None
    # przez kolejne 19 sesji bez nowej decyzji
    for d in days[-38:-20]:
        ts = pd.Timestamp(d)
        ev = _book_run(conn, {s: df[df.index <= ts] for s, df in data.items()},
                       forecast.momentum_scores(panel, ts), ts.date())
        assert not any("Nowa piątka" in e for e in ev)
    ts = pd.Timestamp(days[-19])
    ev = _book_run(conn, {s: df[df.index <= ts] for s, df in data.items()}, forecast.momentum_scores(panel, ts),
                   ts.date())
    assert any("Nowa piątka" in e for e in ev)


def test_book_no_decision_when_next_session_already_open(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    data = _data()
    panel = predict.build_panel(data, None)
    days = sorted(panel["date"].unique())
    d0, d1 = pd.Timestamp(days[-40]), pd.Timestamp(days[-39])
    ranked = forecast.momentum_scores(panel, d0)
    # uruchomienie w trakcie sesji d1: świeca d0 jest już nieaktualna
    ev = _book_run(conn, {s: df[df.index <= d0] for s, df in data.items()}, ranked, d1.date(), hh=12, mm=0)
    assert not any("Nowa piątka" in e for e in ev)
    assert forecast.book_status(conn)["pending"] is None
