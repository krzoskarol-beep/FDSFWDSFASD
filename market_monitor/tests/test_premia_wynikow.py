"""Premia za ogłoszenie wyników (strategia v15) — bez sieci, na danych syntetycznych."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from market_monitor import forward, pead
from market_monitor import premia_wynikow as pw

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "paper-trading" / "frozen" / "strategia-v15-premia-wynikow.yaml"
P = {"predict_days": 364, "pre_sessions": 5, "post_sessions": 1, "stop_pct": 10.0, "stop_active": True,
     "max_positions": 10, "risk_pct": 0.01, "key": "premia_wynikow"}


def _universe(days: int = 400, start: str = "2023-01-02", syms=("AAA",)) -> dict:
    idx = pd.bdate_range(start, periods=days)
    data, allowed, closes = {}, {}, {}
    for k, s in enumerate(syms):
        c = np.full(days, 100.0)
        df = pd.DataFrame({"open": c.copy(), "high": c * 1.01, "low": c * 0.99, "close": c.copy(),
                           "volume": 1e6 * (k + 1), "scale": 1.0}, index=idx)
        data[s], allowed[s], closes[s] = df, np.ones(days, bool), df["close"]
    return {"data": data, "allowed": allowed, "calendar": idx, "closes": closes,
            "fx": pd.Series(4.0, index=idx), "bench": data[syms[0]]["close"]}


def _ev(*ts: str, sym: str = "AAA") -> dict[str, pd.DataFrame]:
    return {sym: pd.DataFrame({"ts": [pd.Timestamp(t, tz=pead.NY) for t in ts], "eps_est": 1.0, "eps_rep": 1.1,
                               "surprise_pct": 3.0})}


def test_spec_is_registered_and_hash_checked():
    spec = forward.load_frozen(SPEC)
    assert pw.params_from_spec(spec) == P
    g = spec["gate"]
    assert g["min_deflated_sharpe"] == 0.95 and g["also_in_usd"] and g["must_beat_equal_weight_universe"]
    pol = pw.policy_for(P)
    assert pol.max_positions == 10 and pol.risk_pct == 0.01


def test_predicted_date_is_last_year_report_plus_364_days():
    ev = _ev("2023-02-01 16:05")["AAA"]
    assert pw.predicted_dates(ev, 364) == [pd.Timestamp("2024-01-31")]


def test_entry_5_sessions_before_and_exit_close_of_session_after():
    u = _universe()
    c = pw.candidates(u, _ev("2023-02-01 16:05"), P)
    assert len(c) == 1
    idx = u["calendar"]
    j = idx.get_loc(pd.Timestamp("2024-01-31"))                 # środa — sesja przewidywanej daty
    assert c[0].entry_day == idx[j - 5] and c[0].signal_day == idx[j - 6]
    assert c[0].exit_day == idx[j + 1] and c[0].entry == 100.0 and c[0].exit == 100.0
    assert abs(c[0].stop - 90.0) < 1e-9


def test_weekend_predicted_date_rolls_to_next_session():
    u = _universe()
    c = pw.candidates(u, _ev("2023-02-05 16:05"), P)          # +364 dni = niedziela 2024-02-04
    j = u["calendar"].get_loc(pd.Timestamp("2024-02-05"))
    assert c[0].entry_day == u["calendar"][j - 5]


def test_stop_on_entry_day_low_and_gap_later():
    u = _universe()
    df = u["data"]["AAA"]
    j = df.index.get_loc(pd.Timestamp("2024-01-31"))
    df.iloc[j - 3, df.columns.get_loc("low")] = 85.0             # dzień w oknie przebija stop 90
    c = pw.candidates(u, _ev("2023-02-01 16:05"), P)[0]
    assert c.exit_day == df.index[j - 3] and c.exit == 90.0 and not c.exit_at_open
    q = dict(P, stop_active=False)
    c2 = pw.candidates(u, _ev("2023-02-01 16:05"), q)[0]
    assert c2.exit_day == df.index[j + 1]


def test_membership_required_on_entry_day():
    u = _universe()
    j = u["calendar"].get_loc(pd.Timestamp("2024-01-31"))
    u["allowed"]["AAA"][j - 5] = False
    assert pw.candidates(u, _ev("2023-02-01 16:05"), P) == []


def test_one_position_per_symbol_at_a_time():
    u = _universe()
    c = pw.candidates(u, _ev("2023-02-01 16:05", "2023-02-03 07:00"), P)   # dwa wpisy dzień po dniu
    assert len(c) == 1


def test_no_lookahead_future_prices_and_volume_do_not_change_decision():
    """Zmiana cen i wolumenu od dnia wejścia nie zmienia wejścia, stopu ani rangi (rangi: obrót do sesji decyzji)."""
    u = _universe()
    a = pw.candidates(u, _ev("2023-02-01 16:05"), P)[0]
    u2 = _universe()
    df = u2["data"]["AAA"]
    i = df.index.get_loc(a.entry_day)
    df.iloc[i, df.columns.get_loc("close")] *= 0.95             # zamknięcie dnia wejścia niżej niż otwarcie
    df.iloc[i, df.columns.get_loc("low")] = df.iloc[i, df.columns.get_loc("close")] * 0.99
    df.iloc[i + 1:, :4] = df.iloc[i + 1:, :4] * 1.20
    df.iloc[i:, df.columns.get_loc("volume")] *= 50
    b = pw.candidates(u2, _ev("2023-02-01 16:05"), P)[0]
    assert (a.entry_day, a.entry, a.stop, a.rank) == (b.entry_day, b.entry, b.stop, b.rank)


def test_rank_by_dollar_volume_prefers_larger_company():
    u = _universe(syms=("AAA", "BBB"))                           # BBB ma 2× większy wolumen
    earn = {**_ev("2023-02-01 16:05", sym="AAA"), **_ev("2023-02-01 16:05", sym="BBB")}
    c = {x.symbol: x for x in pw.candidates(u, earn, P)}
    assert c["BBB"].rank > c["AAA"].rank


def test_simulate_is_rejected_without_benchmark():
    from market_monitor.tests.test_momentum import _NoBench

    u = _universe(days=500)
    ev = [str(d.date()) + " 16:05" for d in u["calendar"][10:240:60]]
    spec = dict(forward.load_frozen(SPEC), period={"test_start": "2023-01-02"})
    run = pw.simulate(u, _ev(*ev), P, spec, cache=_NoBench())
    assert run.metrics["trades"] == 4
    assert run.status == "odrzucona"
