"""Próba obciążeniowa symulatora i ścieżki operacyjne, bez ruchu sieciowego."""
import json
import sqlite3

import pandas as pd
import pytest

from market_monitor import alerts, control_center, datastore, forward, monitor, sessions, universe
from market_monitor.strategies import Cand
from market_monitor.tests.test_forward_pipeline import seed


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.delenv("FORWARD_AUDIT_STREAM", raising=False)
    monkeypatch.setattr(datastore, "CACHE_DB", tmp_path / "cache.db")
    cfg = forward.load_frozen()
    cfg["paths"] = {"journal_db": str(tmp_path / "journal.sqlite"),
                    "state_json": str(tmp_path / "state.json"), "weekly_dir": str(tmp_path)}
    return cfg


def test_offline_operator_and_interruption(tmp_path, local, monkeypatch):
    seed()
    monkeypatch.setattr(universe, "fetch_sp500", lambda: pytest.fail("sieć"))
    assert monitor.cycle(local, offline=True) == 0
    assert (tmp_path / "panel.html").exists() and list(tmp_path.glob("tydzien*.md"))
    (tmp_path / "STOP").touch()
    assert monitor.cycle(local, offline=True) == 2
    assert "STOP" in control_center.status(tmp_path)["warning"]


def test_holiday_skips_refresh(tmp_path, local, monkeypatch):
    monkeypatch.setattr(sessions, "last_closed", lambda: pd.Timestamp("2020-01-02"))
    monkeypatch.setattr(datastore, "connect", lambda: pytest.fail("niepotrzebna aktualizacja"))
    assert monitor.cycle(local, scheduled=True) == 0
    assert not (tmp_path / "state.json").exists()


def test_explicit_alerts_deduplicated(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor.modes, "load_env", lambda: None)
    monkeypatch.setattr(monitor.modes, "install_secret_filter", lambda: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "dummy")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "dummy")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    sent = []
    monkeypatch.setattr(alerts, "send_telegram", lambda text, env, post: sent.append(text))
    assert monitor.notification(tmp_path, "raport", "ABC") == "wysłany"
    assert monitor.notification(tmp_path, "raport", "ABC") == "bez zmian"
    assert sent == ["[raport] ABC"]


def test_30_synthetic_sessions_120_round_trips_restart_and_replay(tmp_path, local, monkeypatch):
    # Kontrolowane sygnały sprawdzają księgowanie. Nie oceniamy tu skuteczności strategii.
    days = sessions.nyse().sessions_in_range("2026-09-01", "2026-12-11")[-31:]
    local["freeze_date"] = str(days[0].date())
    symbols = ["AAA", "BBB", "CCC", "DDD"]

    class Signals:
        def candidates(self, sym, df, params, allowed, bench=None):
            return [Cand("trend", sym, days[i-1], d, 100., 90., d, 101., False, "test", 1., 0.)
                    for i, d in enumerate(days[1:], 1) if d <= df.index[-1]]

    monkeypatch.setitem(forward.STRATEGIES, local["strategy_key"], Signals())
    with datastore.connect() as db:
        for sym in symbols:
            db.execute("INSERT INTO membership VALUES (?,?,'2010-01-01',NULL)", (universe.SP500, sym))
    def add(block):
        with datastore.connect() as db:
            for sym in symbols + ["SPY", "PLN=X"]:
                px = 4 if sym == "PLN=X" else 100
                db.executemany("INSERT INTO daily VALUES (?,?,?,?,?,?,?,?,'test',0)",
                               [(sym,str(d.date()),px,px+2,px-1,px,px,1000) for d in block])
    add(pd.bdate_range(end=days[0], periods=290))
    for i, day in enumerate(days[1:], 1):
        add([day])
        state = forward.run_forward(local, refresh=False, progress=lambda *_: None)
        assert state["trades"] == 4*i and state["open_positions"] == 0
        assert state["cash_pln"] == pytest.approx(state["equity_pln"])
        if i == 15:
            (tmp_path / "journal.sqlite").unlink()
            (tmp_path / "state.json").unlink()
            (tmp_path / "observations.sqlite").unlink()
            assert forward.recover(local) == state
    forward.run_forward(local, refresh=False, progress=lambda *_: None)
    with sqlite3.connect(tmp_path / "journal.sqlite") as db:
        records = [json.loads(r[0]) for r in db.execute("SELECT payload FROM executions")]
        assert len(records) == len({r["id"] for r in records}) == 240
        assert db.execute("SELECT COUNT(*) FROM equity").fetchone()[0] == 30
        assert db.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 120
        expected = 10_000 + sum((100.98 * .999 - 100.02 * 1.001) * f["qty"] * 4
                                for f in records if f["side"] == "buy")
        assert state["equity_pln"] == pytest.approx(expected, abs=.005)


def test_demo_reconciliation_detects_missing_and_doubled_orders(tmp_path, local):
    from market_monitor import reconcile, forward_ledger
    seed()
    forward.run_forward(local, refresh=False)
    snap = forward_ledger.latest(*forward.observation_paths(forward._paths(local)))
    file = tmp_path / "statement.csv"
    expected = snap["executions"]
    reconcile.export(expected, file)
    assert reconcile.compare(expected, file) == []
    header, row = file.read_text().splitlines()
    file.write_text(header + "\n")
    assert "Brak wykonania" in reconcile.compare(expected, file)[0]
    file.write_text("\n".join([header, row, row]))
    assert "duplikat" in reconcile.compare(expected, file)[0]
    file.write_text("\n".join([header, row.rsplit(",", 1)[0] + ",NaN"]))
    assert "amount" in reconcile.compare(expected, file)[0]
