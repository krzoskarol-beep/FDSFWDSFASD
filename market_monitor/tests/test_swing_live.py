"""Papierowy swing: zgodność z backtestem, brak wpisywania wstecz, ścisłe stopy przy zaległych sesjach, uczenie."""
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from market_monitor import db, learn, swing, swing_live

WAW = ZoneInfo("Europe/Warsaw")

@pytest.fixture(autouse=True)
def _strategies_approved(monkeypatch):
    """Testy mechaniki zakładają strategię dopuszczoną przez bramkę (osobne testy sprawdzają blokadę)."""
    from market_monitor import research

    monkeypatch.setattr(research, "is_approved", lambda conn, strategy, market: True)



def _walk(seed, n=420, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    c = 20 * np.exp(np.cumsum(rng.normal(0.0012, 0.02, n)))
    idx = pd.bdate_range(start, periods=n)
    close = pd.Series(c, index=idx)
    open_ = close.shift(1).fillna(close.iloc[0]) * (1 + rng.normal(0, 0.004, n))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.006, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.006, n)))
    return pd.DataFrame({"open": open_, "high": high, "low": low, "close": close, "volume": 1_000_000.0}, index=idx)


def _after_close(day: date, hh=18, mm=30) -> datetime:
    return datetime.combine(day, time(hh, mm), tzinfo=WAW)


@pytest.fixture(autouse=True)
def _all_markets(monkeypatch):
    from market_monitor import rules

    monkeypatch.setattr(rules, "ACTIVE_MARKETS", ("GPW", "US"))


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "t.db")
    db.set_setting(c, swing_live.VARIANT_KEY, "samo wybicie20")
    return c


def test_daily_paper_runs_match_backtest_exactly(conn):
    data = {f"S{i}.WA": _walk(i) for i in range(4)}
    cfg = swing.swing_variant("samo wybicie20")
    days = sorted({d for df in data.values() for d in df.index})
    start = days[300].date()
    bt = swing.simulate_swing(data, cfg, start=start)

    for ts in [d for d in days if d.date() >= start]:
        swing_live.run(conn, list(data), now=_after_close(ts.date()), data=data, fx=None)

    live = swing_live.closed_trades(conn)
    bt_closed = [t for t in bt.trades if t.reason != "otwarta"]
    assert len(bt_closed) >= 3, "dane testowe powinny dać kilka transakcji"
    assert [(t["symbol"], t["entry_date"], t["exit_date"], t["reason"]) for t in live] == \
        [(t.symbol, str(t.entry_date), str(t.exit_date), t.reason) for t in bt_closed]
    assert [t["pnl_pln"] for t in live] == pytest.approx([t.pnl_pln for t in bt_closed])
    st = swing_live.status(conn)
    assert set(st["positions"]) == {t.symbol for t in bt.trades if t.reason == "otwarta"}
    assert st["equity"] == pytest.approx(float(bt.equity.iloc[-1]))


def test_signal_seen_after_next_open_is_dropped_not_backfilled(conn):
    data = {"S1.WA": _walk(1)}
    cfg = swing.swing_variant("samo wybicie20")
    prep = swing.prepare(data["S1.WA"], cfg)
    sig_days = [d for d in prep.index[prep["signal"]] if d > prep.index[300]]
    d0 = sig_days[0]
    i0 = prep.index.get_loc(d0)
    d1 = prep.index[i0 + 1]
    # pierwsze uruchomienie dopiero w trakcie sesji d1: sygnał z d0 już nie zdąży na otwarcie d1
    rep = swing_live.run(conn, ["S1.WA"], now=datetime.combine(d1.date(), time(12, 0), tzinfo=WAW), data=data)
    assert rep.pending == []
    swing_live.run(conn, ["S1.WA"], now=_after_close(d1.date()), data=data)
    st = swing_live.status(conn)
    entries = [p["trade"]["entry_date"] for p in st["positions"].values()]
    assert str(d1.date()) not in entries


def test_signal_after_close_fills_next_open(conn):
    data = {"S1.WA": _walk(1)}
    cfg = swing.swing_variant("samo wybicie20")
    prep = swing.prepare(data["S1.WA"], cfg)
    sig_days = [d for d in prep.index[prep["signal"]] if d > prep.index[300]]
    d0 = sig_days[0]
    d1 = prep.index[prep.index.get_loc(d0) + 1]
    rep = swing_live.run(conn, ["S1.WA"], now=_after_close(d0.date()), data=data)
    assert [p["symbol"] for p in rep.pending] == ["S1.WA"]
    rep = swing_live.run(conn, ["S1.WA"], now=_after_close(d1.date()), data=data)
    entries = [p["trade"]["entry_date"] for p in swing_live.status(conn)["positions"].values()] + \
        [t["entry_date"] for t in swing_live.closed_trades(conn)]
    assert entries == [str(d1.date())]
    assert any("kupno" in e for e in rep.events)


def test_in_time_uses_session_open():
    d = date(2026, 12, 8)
    assert swing.in_time(None, "PKO.WA", d)
    assert swing.in_time("2026-12-07T21:07:00Z", "PKO.WA", d)        # wieczór przed sesją
    assert not swing.in_time("2026-12-08T08:30:00Z", "PKO.WA", d)    # 9:30 w Warszawie, po otwarciu
    assert swing.in_time("2026-12-08T13:00:00Z", "DOCU", d)          # USA otwiera 14:30 UTC


def test_ratcheted_stop_waits_for_next_session_in_catch_up():
    cfg = swing.SwingConfig(tt_min=0, min_turnover_m=0)
    eng = swing.SwingEngine(cfg)
    eng.positions["A.WA"] = swing._Pos(
        trade=swing.SwingTrade("A.WA", date(2026, 12, 1), 100.0, 10, 90.0, 100.0),
        stop=95.0, entry_fx=1.0, cost_in_pln=1000.0, stop_made="2026-12-03T20:00:00Z", stop_prev=90.0,
    )
    bar = {"open": 96.0, "high": 97.0, "low": 93.0, "close": 96.5, "atr": 2.0, "sma_exit": 80.0,
           "signal": False, "mom": 0.1, "tt": 7}
    # sesja 3.12 zaczęła się przed decyzją o podniesieniu stopu → obowiązuje stary stop 90 → brak wyjścia
    eng.step(pd.Timestamp("2026-12-03"), {"A.WA": bar}, now="2026-12-03T20:00:00Z")
    assert "A.WA" in eng.positions
    # następna sesja: nowy stop już obowiązuje
    eng.positions["A.WA"].stop_prev = eng.positions["A.WA"].stop
    eng.step(pd.Timestamp("2026-12-04"), {"A.WA": dict(bar, low=92.0)}, now="2026-12-04T20:00:00Z")
    assert "A.WA" not in eng.positions


def test_state_round_trip(conn):
    data = {f"S{i}.WA": _walk(i) for i in range(3)}
    days = sorted({d for df in data.values() for d in df.index})
    for ts in days[300:340]:
        swing_live.run(conn, list(data), now=_after_close(ts.date()), data=data)
    eng, state = swing_live.load_engine(conn, swing_live.current_variant(conn), None)
    again = swing.SwingEngine.from_state(eng.to_state(), eng.cfg)
    assert again.to_state() == eng.to_state()
    assert state["last_done"]["GPW"] == str(days[339].date())


def test_rerun_same_time_is_idempotent(conn):
    data = {f"S{i}.WA": _walk(i) for i in range(3)}
    days = sorted({d for df in data.values() for d in df.index})
    for ts in days[300:330]:
        swing_live.run(conn, list(data), now=_after_close(ts.date()), data=data)
    before = (swing_live.status(conn)["equity"], len(swing_live.closed_trades(conn)))
    rep = swing_live.run(conn, list(data), now=_after_close(days[329].date(), 19, 0), data=data)
    assert rep.processed_days == []
    assert (swing_live.status(conn)["equity"], len(swing_live.closed_trades(conn))) == before


# ---------------------------------------------------------------- uczenie

def test_risk_multiplier_needs_sample_and_cuts_on_bad_window():
    assert learn.risk_multiplier([-1.0] * 9).mult == 1.0
    assert learn.risk_multiplier([-1.0] * 10).mult == learn.RISK_CUT_MULT
    good = [-1.0] * 10 + [1.5] * 20
    assert learn.risk_multiplier(good).mult == 1.0
    # liczy się tylko okno ostatnich 20: dobre początki nie ratują słabej końcówki
    assert learn.risk_multiplier([1.0] * 15 + [-1.0] * 15).mult == learn.RISK_CUT_MULT


def test_risk_multiplier_window_average():
    rs = [2.0] * 20 + [-1.0] * 20
    dec = learn.risk_multiplier(rs)
    assert dec.window_ev_r == pytest.approx(-1.0)
    assert dec.mult == learn.RISK_CUT_MULT


def test_pick_swing_hysteresis():
    S = learn.VariantScore
    cur = S("a", 10.0, 10.0, 50, 0.3)                     # MAR 1.0
    slightly = S("b", 11.0, 10.0, 50, 0.3)                # 1.1 < 1.15
    clearly = S("c", 13.0, 10.0, 50, 0.3)                 # 1.3
    few = S("d", 40.0, 10.0, 5, 0.3)                      # za mało transakcji
    assert learn.pick_swing([cur, slightly], "a")[0] == "a"
    assert learn.pick_swing([cur, slightly, clearly], "a")[0] == "c"
    assert learn.pick_swing([cur, few], "a")[0] == "a"


def test_pick_orb_margin_and_sample():
    O = learn.OrbScore
    assert learn.pick_orb([O("a", 20, -0.10), O("b", 20, -0.07)], "a")[0] == "a"
    new, reason = learn.pick_orb([O("a", 20, -0.10), O("b", 20, 0.05)], "a")
    assert new == "b" and "brak przewagi" not in reason
    assert learn.pick_orb([O("a", 20, -0.10), O("b", 5, 0.50)], "a")[0] == "a"
    assert "brak przewagi" in learn.pick_orb([O("a", 20, -0.30), O("b", 20, -0.20)], "a")[1]


def test_learning_log_and_due(conn):
    now = datetime(2026, 12, 11, 21, 0, tzinfo=ZoneInfo("UTC"))
    assert learn.due(conn, "swing", now)
    learn.log(conn, now, "swing", "variant", "a", "a", "bez zmian", {})
    assert not learn.due(conn, "swing", now)
    assert learn.due(conn, "swing", now.replace(day=18))
    assert learn.history(conn)[0]["changed"] == 0


def test_no_signal_from_stale_bar():
    fri = date(2026, 12, 4)
    assert swing_live.next_session_not_started("DOCU", fri, datetime(2026, 12, 7, 12, 0, tzinfo=WAW))
    assert not swing_live.next_session_not_started("DOCU", fri, datetime(2026, 12, 7, 19, 0, tzinfo=WAW))
    assert not swing_live.next_session_not_started("PKO.WA", fri, datetime(2026, 12, 7, 9, 30, tzinfo=WAW))


def test_inactive_market_pending_cancelled_and_no_new_entries(conn, monkeypatch):
    from market_monitor import rules

    data = {"S1.WA": _walk(1)}
    cfg = swing.swing_variant("samo wybicie20")
    prep = swing.prepare(data["S1.WA"], cfg)
    d0 = [d for d in prep.index[prep["signal"]] if d > prep.index[300]][0]
    d1 = prep.index[prep.index.get_loc(d0) + 1]
    rep = swing_live.run(conn, ["S1.WA"], now=_after_close(d0.date()), data=data)
    assert [p["symbol"] for p in rep.pending] == ["S1.WA"]
    monkeypatch.setattr(rules, "ACTIVE_MARKETS", ("US",))
    rep = swing_live.run(conn, ["S1.WA"], now=_after_close(d1.date()), data=data)
    assert rep.pending == [] and rep.positions == {}
    assert any("anulowane" in e for e in rep.events)


def test_pick_orb_does_not_switch_to_worse_variant_when_current_sample_small():
    O = learn.OrbScore
    assert learn.pick_orb([O("cur", 13, -0.32), O("b", 15, -0.33)], "cur")[0] == "cur"
    assert learn.pick_orb([O("cur", 13, -0.32), O("b", 15, -0.20)], "cur")[0] == "b"


def test_orb_pause_and_resume():
    O = learn.OrbScore
    bad = [O("a", 20, -0.30), O("b", 16, -0.15)]
    assert learn.orb_enabled_decision(bad, True)[0] is False
    assert learn.orb_enabled_decision([O("a", 20, -0.05)], False)[0] is False      # histereza: -0,05 nie wznawia
    assert learn.orb_enabled_decision([O("a", 20, 0.02)], False)[0] is True
    assert learn.orb_enabled_decision([O("a", 5, -1.0)], True)[0] is True          # za mała próba
