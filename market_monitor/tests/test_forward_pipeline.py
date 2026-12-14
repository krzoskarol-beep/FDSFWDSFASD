"""Przebiegi od lokalnej bazy notowań po raport i wznowienie po awarii, bez sieci."""
import json
import sqlite3

import pandas as pd
import pytest

from market_monitor import cli, datastore, forward, forward_ledger, universe
from market_monitor.audit_ledger import verify_jsonl


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.delenv("FORWARD_AUDIT_STREAM", raising=False)
    monkeypatch.setattr(datastore, "CACHE_DB", tmp_path / "cache.db")
    cfg = forward.load_frozen()
    cfg["paths"] = {"state_json": str(tmp_path / "state.json"),
                    "journal_db": str(tmp_path / "journal.sqlite"), "weekly_dir": str(tmp_path)}
    return cfg


def seed():
    with datastore.connect() as db:
        for sym in ("AAA", "BBB", "CCC", "PLN=X", "SPY"):
            if sym not in ("PLN=X", "SPY"):
                db.execute("INSERT INTO membership VALUES (?,?,'2010-01-01',NULL)", (universe.SP500, sym))
            days = pd.bdate_range(end="2026-12-11", periods=310)
            for i, day in enumerate(days):
                price = 4 if sym == "PLN=X" else 100 + i * .2
                if sym == "AAA" and str(day.date()) >= "2026-12-08":
                    price += 4
                volume = 3000 if sym == "AAA" and str(day.date()) == "2026-12-08" else 1000
                db.execute("INSERT INTO daily VALUES (?,?,?,?,?,?,?,?,'test',0)",
                           (sym, str(day.date()), price, price+.4, price-.4, price, price, volume))


def test_stop_on_both_entry_points_before_data_access(setup, tmp_path, monkeypatch):
    (tmp_path / "state.json").write_text(json.dumps({"stopped": True, "stop_reason": "test"}))
    monkeypatch.setattr(forward, "load_frozen", lambda *_: setup)
    monkeypatch.setattr(datastore, "connect", lambda: pytest.fail("STOP ma działać przed pobraniem danych"))
    assert forward.main(["run"]) == 2
    assert cli.main(["--db", str(tmp_path / "m.db"), "forward-run"]) == 2
    with pytest.raises(RuntimeError, match="test"):
        forward.run_forward(setup)


def test_offline_is_actually_offline(setup, monkeypatch):
    monkeypatch.setattr(universe, "fetch_sp500", lambda: pytest.fail("wywołanie sieci"))
    with pytest.raises(RuntimeError, match="skład"):
        forward.run_forward(setup, refresh=False)


def test_coverage_requires_bars_on_same_day():
    days = pd.bdate_range("2026-12-08", periods=3)
    a = pd.DataFrame({"close": [1, 2]}, index=days[[0, 2]])
    b = pd.DataFrame({"close": [1, 2]}, index=days[[0, 1]])
    assert forward.last_complete_session({"a": a, "b": b}, ["a", "b"]) == days[0]


def test_offline_replay_restore_and_daily_positions(setup, tmp_path):
    seed()
    state = forward.run_forward(setup, refresh=False)
    assert state["period"]["end"] == "2026-12-11"
    assert state["open_positions"] == 1
    with sqlite3.connect(tmp_path / "journal.sqlite") as db:
        rows = db.execute("SELECT open_positions,cash_pln FROM equity ORDER BY day").fetchall()
    assert [r[0] for r in rows] == [0, 1, 1, 1]
    assert rows[0][1] == 10000 and 0 < rows[-1][1] < 10000
    (tmp_path / "observations.sqlite").unlink()
    forward.run_forward(setup, refresh=False)
    assert verify_jsonl(tmp_path / "obserwacje.jsonl")["events"] == 2
    assert "2026-12-11" in forward.weekly_report(setup)


def test_bad_archive_does_not_change_journal(setup, tmp_path):
    seed()
    forward.run_forward(setup, refresh=False)
    path = tmp_path / "journal.sqlite"
    before = path.read_bytes()
    (tmp_path / "obserwacje.jsonl").write_text("INVALID")
    with pytest.raises(ValueError):
        forward.run_forward(setup, refresh=False)
    assert path.read_bytes() == before


def test_no_rewind_when_quotes_disappear(setup, tmp_path):
    seed()
    forward.run_forward(setup, refresh=False)
    with datastore.connect() as db:
        db.execute("DELETE FROM daily WHERE day='2026-12-11'")
    with pytest.raises(RuntimeError, match="cofn"):
        forward.run_forward(setup, refresh=False)
    assert verify_jsonl(tmp_path / "obserwacje.jsonl")["events"] == 1


def test_one_day_loss_is_counted_and_stop_survives_lost_state(setup, tmp_path):
    seed()
    with datastore.connect() as db:
        db.execute("DELETE FROM daily WHERE day>'2026-12-08'")
        db.execute("UPDATE daily SET volume=3000, close=165, high=166, adj_close=165 "
                   "WHERE day='2026-12-07' AND symbol='AAA'")
    setup["forward_stop"]["max_dd_pct"] = 0.0001
    state = forward.run_forward(setup, refresh=False)
    assert state["max_dd_pct"] > 0 and state["stopped"]
    assert state["cagr_pct"] is None and "∞" not in forward.weekly_report(setup)
    (tmp_path / "state.json").unlink()
    with pytest.raises(RuntimeError, match="STOP"):
        forward.run_forward(setup, refresh=False)


def test_download_outage_halts_without_replacing_state(setup, tmp_path, monkeypatch):
    seed()
    forward.run_forward(setup, refresh=False)
    old = (tmp_path / "state.json").read_bytes()
    symbols = [f"S{n}" for n in range(503)]
    members = pd.DataFrame({"symbol": symbols, "start": pd.to_datetime(["2020-01-01"]*len(symbols)),
                            "end": pd.to_datetime([None]*len(symbols))})
    monkeypatch.setattr(universe, "fetch_sp500", lambda: members)
    calls = []

    def outage(cache, batch, **kw):
        calls.append(batch)
        return datastore.UpdateReport(failed=dict.fromkeys(batch, "timeout"))

    monkeypatch.setattr(datastore, "update_daily", outage)
    assert forward.run_command(setup, refresh=True) == 2
    assert len(calls) == 1 and calls[0][:2] == ["SPY", "PLN=X"]
    assert (tmp_path / "state.json").read_bytes() == old


def test_closed_trade_serializes_in_audit_and_weekly(setup, tmp_path):
    seed()
    with datastore.connect() as db:
        db.execute("UPDATE daily SET low=100 WHERE symbol='AAA' AND day='2026-12-10'")
    state = forward.run_forward(setup, refresh=False)
    assert state["trades"] == 1 and state["open_positions"] == 0
    assert state["net_pln"] < 0
    event = json.loads((tmp_path / "obserwacje.jsonl").read_text())
    assert json.loads(event["payload"])["trades"][0]["symbol"] == "AAA"
    assert "AAA" in forward.weekly_report(setup)


@pytest.mark.parametrize("sym", ["PLN=X", "SPY"])
@pytest.mark.parametrize("change", ["delete", "zero", "gap"])
def test_reference_data_required_even_offline(setup, tmp_path, sym, change):
    seed()
    forward.run_forward(setup, refresh=False)
    files = [tmp_path / name for name in ("state.json", "journal.sqlite", "obserwacje.jsonl")]
    before = [p.read_bytes() for p in files]
    with datastore.connect() as db:
        if change == "zero":
            db.execute("UPDATE daily SET close=0,adj_close=0 WHERE symbol=? AND day='2026-12-11'", (sym,))
        else:
            db.execute("DELETE FROM daily WHERE symbol=? AND day=?", (sym, "2026-12-09" if change=="gap" else "2026-12-11"))
    assert forward.run_command(setup, refresh=False) == 2
    assert before == [p.read_bytes() for p in files]


def test_calendar_holiday_early_close_and_dst():
    from market_monitor.sessions import last_closed
    assert str(last_closed("2026-11-26T23:00Z").date()) == "2026-11-25"
    assert str(last_closed("2026-11-27T18:14Z").date()) == "2026-11-25"
    assert str(last_closed("2026-11-27T18:15Z").date()) == "2026-11-27"
    assert str(last_closed("2026-06-01T20:15Z").date()) == "2026-06-01"


def test_online_cannot_use_previous_session(setup, monkeypatch):
    from market_monitor import sessions
    seed()
    monkeypatch.setattr(forward, "refresh_data", lambda *a, **kw: {})
    monkeypatch.setattr(sessions, "last_closed", lambda now: pd.Timestamp("2026-12-14"))
    with pytest.raises(RuntimeError, match="Nieaktualne"):
        forward.run_forward(setup)


def test_gap_across_all_stocks_cannot_be_skipped(setup):
    seed()
    with datastore.connect() as db:
        db.execute("DELETE FROM daily WHERE day='2026-12-09' AND symbol IN ('AAA','BBB','CCC')")
    with pytest.raises(RuntimeError, match="2026-12-09"):
        forward.run_forward(setup, refresh=False)


def test_restore_from_only_jsonl_without_doubling_positions(setup, tmp_path):
    seed()
    first = forward.run_forward(setup, refresh=False)
    forward.run_forward(setup, refresh=False)
    with sqlite3.connect(tmp_path / "journal.sqlite") as db:
        assert db.execute("SELECT COUNT(*) FROM executions").fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM executions")
    db.close()
    for name in ("state.json", "journal.sqlite", "observations.sqlite"):
        (tmp_path / name).unlink()
    restored = forward.recover(setup)
    assert restored["positions"] == first["positions"]
    assert restored["cash_pln"] == first["cash_pln"]
    assert "2026-12-11" in forward.weekly_report(setup)
    assert verify_jsonl(tmp_path / "obserwacje.jsonl")["events"] == 2


def test_correction_cannot_rewrite_fills(setup, tmp_path):
    seed()
    forward.run_forward(setup, refresh=False)
    with datastore.connect() as db:
        db.execute("UPDATE daily SET open=open+0.1 WHERE symbol='AAA' AND day='2026-12-09'")
    with pytest.raises(RuntimeError, match="historyczne wykonania"):
        forward.run_forward(setup, refresh=False)
    assert verify_jsonl(tmp_path / "obserwacje.jsonl")["events"] == 1


def test_fx_revision_after_close_keeps_forward_running(setup, tmp_path):
    """Yahoo domyka dzienną świecę USD/PLN o północy UTC, a przebieg CI jest o 22:00 UTC.
    Korekta kursu o kilka pipsów zmienia tylko przeliczenie na PLN, nie samo wykonanie."""
    seed()
    first = forward.run_forward(setup, refresh=False)
    assert first["trades"] == 0 and first["open_positions"] == 1
    with datastore.connect() as db:
        db.execute("UPDATE daily SET close=close*1.002, adj_close=adj_close*1.002 "
                   "WHERE symbol='PLN=X' AND day>='2026-12-08'")
    second = forward.run_forward(setup, refresh=False)
    assert second["open_positions"] == 1
    assert verify_jsonl(tmp_path / "obserwacje.jsonl")["events"] == 2
    with sqlite3.connect(tmp_path / "journal.sqlite") as db:
        assert db.execute("SELECT COUNT(*) FROM executions").fetchone()[0] == 1


def test_fx_of_execution_day_does_not_move_the_fill(setup, tmp_path):
    """Kurs z dnia wykonania (jeszcze otwarta świeca) zmienia tylko wycenę, nie wykonanie."""
    seed()
    first = forward.run_forward(setup, refresh=False)
    snap = forward_ledger.latest(*forward.observation_paths(forward._paths(setup)))
    fill = snap["executions"][0]
    with datastore.connect() as db:
        db.execute("UPDATE daily SET close=close*1.05, adj_close=adj_close*1.05 "
                   "WHERE symbol='PLN=X' AND day>=?", (fill["day"],))
    second = forward.run_forward(setup, refresh=False)
    again = forward_ledger.latest(*forward.observation_paths(forward._paths(setup)))["executions"][0]
    assert again == fill
    assert second["equity_pln"] != pytest.approx(first["equity_pln"])


def test_fx_jump_beyond_revision_is_still_rejected(setup, tmp_path):
    seed()
    forward.run_forward(setup, refresh=False)
    with datastore.connect() as db:
        db.execute("UPDATE daily SET close=close*1.05, adj_close=adj_close*1.05 "
                   "WHERE symbol='PLN=X' AND day>='2026-12-01'")
    with pytest.raises(RuntimeError, match="Korekta"):
        forward.run_forward(setup, refresh=False)
    assert verify_jsonl(tmp_path / "obserwacje.jsonl")["events"] == 1


def test_ledger_allows_only_small_pln_revision():
    base = {"id": "v1:AAA:2026-12-08:buy", "side": "buy", "qty": 10, "price": 100.0, "amount": -4000.0}
    assert forward_ledger._check_same(dict(base, amount=-4008.0), base) is None
    assert "kursu" in forward_ledger._check_same(dict(base, amount=-4100.0), base)
    assert "historyczne" in forward_ledger._check_same(dict(base, qty=11), base)
    assert forward_ledger._check_same(dict(base, amount=1.0), base)


def test_manual_stop_and_status(setup, tmp_path, monkeypatch):
    monkeypatch.setattr(forward, "load_frozen", lambda *_: setup)
    assert forward.main(["stop"]) == 0
    assert forward.main(["run"]) == 2
    assert "STOP" in forward.status(setup)


def test_backup_csv_is_whole_and_validated(tmp_path, monkeypatch):
    from market_monitor.quote_backup import fill_missing
    monkeypatch.setenv("FORWARD_QUOTES_DIR", str(tmp_path))
    path = tmp_path / "PLN=X.csv"
    path.write_text("date,open,high,low,close,adj_close,volume,split\n2026-12-11,4,5,3,4,4,0,0\n")
    with datastore.connect(tmp_path / "quotes.db") as db:
        def load():
            return fill_missing(db, ["PLN=X"], "2026-12-07", pd.Timestamp("2026-12-11"))
        assert load() == ["PLN=X"]
        path.write_text(path.read_text().replace(",4,4,0,0", ",0,0,0,0"))
        with pytest.raises(ValueError, match="Błędne świece"):
            load()
        assert datastore.load(db, ["PLN=X"])["PLN=X"].close.iloc[-1] == 4


def test_dashboard_export_offline(setup, tmp_path):
    from market_monitor import control_center
    seed()
    forward.run_forward(setup, refresh=False)
    control_center.export(tmp_path / "panel.html", tmp_path)
    page = (tmp_path / "panel.html").read_text(encoding="utf8")
    assert "/*SNAPSHOT*/null" not in page and "AAA" in page
    assert control_center.status(tmp_path)["zgodne_dzienniki"]


def test_first_online_load_rejects_truncated_index(setup, monkeypatch):
    members = pd.DataFrame({"symbol": ["AAA"], "start": pd.to_datetime(["2010-01-01"]),
                            "end": pd.to_datetime([None])})
    monkeypatch.setattr(universe, "fetch_sp500", lambda: members)
    with datastore.connect() as db:
        with pytest.raises(RuntimeError, match="Niepełny skład"):
            forward.refresh_data(db, since="2026-12-07")
        assert universe.load_membership(db, universe.SP500).empty


def test_short_period_does_not_extrapolate_one_year(setup):
    seed()
    state = forward.run_forward(setup, refresh=False)
    assert state["cagr_pct"] is None
    assert "SPY CAGR: —" in forward.weekly_report(setup)


def test_report_distinguishes_open_positions_from_closed_trades(setup):
    seed()
    forward.run_forward(setup, refresh=False)
    report = forward.weekly_report(setup)
    assert "| Otwarte pozycje | 1 |" in report
    assert "| Zamknięte transakcje | 0 |" in report
    assert "bez wejść" not in report
