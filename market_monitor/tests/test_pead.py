"""Dryf po wynikach (strategia v5) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward, momentum, pead

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v5-pead.yaml"
P = {"min_surprise_pct": 5.0, "min_gap_pct": 2.0, "hold_sessions": 20, "stop_atr": 2.0, "atr_period": 14,
     "max_positions": 10, "risk_pct": 0.01, "key": "pead"}


def _universe(days: int = 80, start: str = "2024-01-01") -> dict:
    idx = pd.bdate_range(start, periods=days)
    c = np.full(days, 100.0)
    df = pd.DataFrame({"open": c.copy(), "high": c * 1.01, "low": c * 0.99, "close": c.copy(), "volume": 1e6,
                       "scale": 1.0}, index=idx)
    return {"data": {"AAA": df}, "allowed": {"AAA": np.ones(days, bool)}, "calendar": idx,
            "closes": {"AAA": df["close"]}, "fx": pd.Series(4.0, index=idx), "bench": df["close"]}


def _ev(ts: str, sur: float) -> dict[str, pd.DataFrame]:
    return {"AAA": pd.DataFrame({"ts": [pd.Timestamp(ts, tz=pead.NY)], "eps_est": [1.0], "eps_rep": [1.1],
                                 "surprise_pct": [sur]})}


def _gap(u, day: str, pct: float):
    df = u["data"]["AAA"]
    i = df.index.get_loc(pd.Timestamp(day))
    df.iloc[i:, :4] = df.iloc[i:, :4] * (1 + pct / 100)        # cała przyszłość wyżej o lukę


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert pead.params_from_spec(spec) == P
    assert spec["gate"]["min_deflated_sharpe"] == 0.95 and spec["gate"]["must_beat_equal_weight_universe"]
    pol = pead.policy_for(P)
    assert pol.max_positions == 10 and pol.risk_pct == 0.01


def test_reaction_session_by_report_time():
    s = pd.bdate_range("2024-03-04", periods=5)               # pon–pt
    tue = pd.Timestamp("2024-03-05")
    assert s[pead.reaction_index(s, pd.Timestamp("2024-03-05 07:00", tz=pead.NY))] == tue       # przed otwarciem
    assert s[pead.reaction_index(s, pd.Timestamp("2024-03-05 16:05", tz=pead.NY))] == tue + pd.Timedelta(days=1)
    assert s[pead.reaction_index(s, pd.Timestamp("2024-03-05 00:00", tz=pead.NY))] == tue + pd.Timedelta(days=1)
    assert s[pead.reaction_index(s, pd.Timestamp("2024-03-05 09:45", tz=pead.NY))] == tue + pd.Timedelta(days=1)
    assert pead.reaction_index(s, pd.Timestamp("2024-03-08 16:00", tz=pead.NY)) is None         # sesji jeszcze nie ma


def test_entry_on_reaction_open_exit_after_20_sessions():
    u = _universe()
    _gap(u, "2024-02-01", 5.0)                                 # raport 31.01 po sesji → luka 1.02
    cands = pead.candidates(u, _ev("2024-01-31 16:05", 8.0), P)
    assert len(cands) == 1
    c = cands[0]
    df = u["data"]["AAA"]
    assert c.entry_day == pd.Timestamp("2024-02-01") and c.entry == df.loc["2024-02-01", "open"]
    i = df.index.get_loc(c.entry_day)
    assert c.exit_day == df.index[i + 19] and not c.exit_at_open
    assert c.rank == 8.0


def test_filters_surprise_and_gap():
    u = _universe()
    _gap(u, "2024-02-01", 5.0)
    assert not pead.candidates(u, _ev("2024-01-31 16:05", 5.0), P)        # zaskoczenie nie > 5%
    u2 = _universe()
    _gap(u2, "2024-02-01", 1.5)
    assert not pead.candidates(u2, _ev("2024-01-31 16:05", 9.0), P)      # luka nie > 2%


def test_no_lookahead_future_prices_do_not_change_entry_or_stop():
    u = _universe()
    _gap(u, "2024-02-01", 5.0)
    a = pead.candidates(u, _ev("2024-01-31 16:05", 8.0), P)[0]
    u2 = _universe()
    _gap(u2, "2024-02-01", 5.0)
    df = u2["data"]["AAA"]
    i = df.index.get_loc(pd.Timestamp("2024-02-01"))
    df.iloc[i, df.columns.get_loc("close")] *= 1.03          # zamknięcie dnia wejścia i przyszłość inne
    df.iloc[i + 1:, :4] = df.iloc[i + 1:, :4] * 1.10
    df.iloc[i, df.columns.get_loc("high")] = df.iloc[i, df.columns.get_loc("close")] * 1.01
    b = pead.candidates(u2, _ev("2024-01-31 16:05", 8.0), P)[0]
    assert (a.entry_day, a.entry, a.stop) == (b.entry_day, b.entry, b.stop)


def test_stop_on_entry_day_low_and_gap_later():
    u = _universe()
    _gap(u, "2024-02-01", 5.0)
    df = u["data"]["AAA"]
    c0 = pead.candidates(u, _ev("2024-01-31 16:05", 8.0), P)[0]
    df.loc["2024-02-01", "low"] = c0.stop * 0.99                # minimum dnia wejścia pod stopem
    c1 = pead.candidates(u, _ev("2024-01-31 16:05", 8.0), P)[0]
    assert c1.exit_day == pd.Timestamp("2024-02-01") and c1.exit == c1.stop and not c1.exit_at_open

    u2 = _universe()
    _gap(u2, "2024-02-01", 5.0)
    df2 = u2["data"]["AAA"]
    df2.loc["2024-02-05", ["open", "low"]] = c0.stop * 0.95     # luka pod stop kilka sesji później
    c2 = pead.candidates(u2, _ev("2024-01-31 16:05", 8.0), P)[0]
    assert c2.exit_day == pd.Timestamp("2024-02-05") and c2.exit_at_open and c2.exit == c0.stop * 0.95


def test_open_position_when_data_ends_before_exit():
    u = _universe(days=30)
    _gap(u, "2024-02-01", 5.0)
    c = pead.candidates(u, _ev("2024-01-31 16:05", 8.0), P)[0]
    assert c.exit_day is None and c.exit is None


def test_store_and_load_roundtrip():
    conn = sqlite3.connect(":memory:")
    df = pd.DataFrame({"EPS Estimate": [1.0, 2.0], "Reported EPS": [1.2, np.nan], "Surprise(%)": [20.0, np.nan]},
                      index=pd.DatetimeIndex([pd.Timestamp("2024-01-31 16:05", tz=pead.NY),
                                              pd.Timestamp("2027-01-31 16:05", tz=pead.NY)]))
    assert pead.store(conn, "AAA", df) == 1                     # przyszły raport bez wyniku pominięty
    e = pead.load(conn, ["AAA"])["AAA"]
    assert len(e) == 1 and e["surprise_pct"].iloc[0] == 20.0
    assert e["ts"].iloc[0] == pd.Timestamp("2024-01-31 16:05", tz=pead.NY)


def test_simulate_is_rejected_without_benchmark():
    from market_monitor.tests.test_momentum import _NoBench

    u = _universe(days=300, start="2023-01-02")
    df = u["data"]["AAA"]
    evs = []
    for k, d in enumerate(df.index[20:280:60]):
        i = df.index.get_loc(d)
        df.iloc[i + 1:, :4] = df.iloc[i + 1:, :4] * 1.05
        evs.append(pd.Timestamp(d.date()).tz_localize(pead.NY) + pd.Timedelta(hours=16, minutes=5))
    earn = {"AAA": pd.DataFrame({"ts": evs, "eps_est": 1.0, "eps_rep": 1.1, "surprise_pct": 10.0})}
    spec = dict(forward.load_frozen(SPEC), period={"test_start": "2023-01-02"})
    run = pead.simulate(u, earn, P, spec, cache=_NoBench())
    assert run.metrics["trades"] == 5
    assert run.status == "odrzucona"
    text = momentum.report_markdown(run, [], spec)
    assert "równa waga uniwersum" in text and "Deflated Sharpe ≥ 0.95" in text
