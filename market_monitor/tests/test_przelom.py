"""Przełom miesiąca na SPY (strategia v4) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward, momentum, przelom

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v4-przelom-miesiaca.yaml"
P = {"entry_offset": -2, "exit_offset": 3, "stop_pct": 0.05, "key": "przelom_miesiaca"}


def _universe(start="2024-01-01", end="2024-06-14", close=None) -> dict:
    idx = pd.bdate_range(start, end)
    c = np.linspace(100, 120, len(idx)) if close is None else np.asarray(close, float)
    df = pd.DataFrame({"open": c, "high": c * 1.002, "low": c * 0.998, "close": c, "volume": 1e6, "scale": 1.0},
                      index=idx)
    return {"data": {"SPY": df}, "allowed": {"SPY": np.ones(len(idx), bool)}, "calendar": idx,
            "closes": {"SPY": df["close"]}, "fx": pd.Series(4.0, index=idx), "bench": df["close"]}


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert przelom.params_from_spec(spec) == P
    pol = przelom.policy_for(P)
    assert pol.max_positions == 1 and pol.risk_pct == 0.05          # cały kapitał w oknie
    assert spec["gate"]["min_deflated_sharpe"] == 0.95 and spec["gate"]["max_dd_pct"] == 30.0


def test_entry_on_penultimate_session_exit_on_third_session_of_next_month():
    u = _universe()
    cands = przelom.candidates(u, P)
    by_entry = {c.entry_day: c for c in cands}
    jan = by_entry[pd.Timestamp("2024-01-30")]                     # 31.01 to ostatnia sesja stycznia
    assert jan.exit_day == pd.Timestamp("2024-02-05")              # 1, 2, 5 lutego
    assert jan.entry == u["data"]["SPY"].loc["2024-01-30", "close"]
    assert not jan.exit_at_open and jan.exit == u["data"]["SPY"].loc["2024-02-05", "close"]
    assert jan.signal_day == jan.entry_day


def test_unfinished_month_gives_no_entry():
    u = _universe(end="2024-06-14")                                 # czerwiec trwa
    entries = {c.entry_day for c in przelom.candidates(u, P)}
    assert max(entries) == pd.Timestamp("2024-05-30")
    assert not any(d.month == 6 for d in entries)


def test_open_position_when_exit_day_not_yet_in_data():
    u = _universe(end="2024-06-03")                                 # 1 sesja czerwca
    last = max(przelom.candidates(u, P), key=lambda c: c.entry_day)
    assert last.entry_day == pd.Timestamp("2024-05-30")
    assert last.exit_day is None and last.exit is None


def test_no_lookahead_future_prices_do_not_change_entries():
    base = _universe()
    a = przelom.candidates(base, P)
    c = base["data"]["SPY"]["close"].to_numpy().copy()
    cut = base["calendar"].get_loc(pd.Timestamp("2024-03-28"))
    c[cut + 1:] *= 0.5                                             # przyszłość po 28.03 zupełnie inna
    changed = _universe(close=c)
    b = przelom.candidates(changed, P)
    early = lambda cs: [(x.entry_day, x.entry, x.exit_day, x.exit) for x in cs
                        if x.exit_day is not None and x.exit_day <= pd.Timestamp("2024-03-28")]
    assert early(a) == early(b) and early(a)
    ea = {x.entry_day: x.entry for x in a}
    eb = {x.entry_day: x.entry for x in b}
    assert ea[pd.Timestamp("2024-03-28")] == eb[pd.Timestamp("2024-03-28")]   # wejście znane w dniu wejścia


def test_stop_intraday_and_gap_below_stop():
    u = _universe()
    df = u["data"]["SPY"]
    entry = df.loc["2024-01-30", "close"]
    d = pd.Timestamp("2024-02-01")
    df.loc[d, "low"] = entry * 0.90                                 # dzień w oknie: minimum pod stopem
    c = przelom.candidates(u, P)
    jan = next(x for x in c if x.entry_day == pd.Timestamp("2024-01-30"))
    assert jan.exit_day == d and not jan.exit_at_open
    assert abs(jan.exit - entry * 0.95) < 1e-9

    u2 = _universe()
    df2 = u2["data"]["SPY"]
    df2.loc[d, ["open", "low"]] = entry * 0.90                     # luka pod stopem
    jan2 = next(x for x in przelom.candidates(u2, P) if x.entry_day == pd.Timestamp("2024-01-30"))
    assert jan2.exit_at_open and jan2.exit == entry * 0.90


def test_stop_not_checked_on_entry_day():
    u = _universe()
    df = u["data"]["SPY"]
    df.loc["2024-01-30", "low"] = df.loc["2024-01-30", "close"] * 0.5   # minimum dnia wejścia przed zakupem
    jan = next(x for x in przelom.candidates(u, P) if x.entry_day == pd.Timestamp("2024-01-30"))
    assert jan.exit_day == pd.Timestamp("2024-02-05")


def test_simulate_uses_full_capital_and_is_rejected_without_benchmark():
    from market_monitor.tests.test_momentum import _NoBench

    u = _universe(start="2023-01-02", end="2024-06-14")
    spec = dict(forward.load_frozen(SPEC), period={"test_start": "2023-01-02"})
    run = przelom.simulate(u, P, spec, cache=_NoBench())
    assert run.metrics["trades"] == 17
    assert run.status == "odrzucona"                                # brak SPY → brak dowodu przewagi
    assert 0.15 < run.exposure < 0.35                               # ok. 5 z 21 sesji
    text = momentum.report_markdown(run, [], spec)
    assert "Zaangażowanie kapitału" in text and "równa waga uniwersum" not in text
