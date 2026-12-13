"""Tryb wejścia zlecenia (`already_filled`): symulator, baza z migracją i CLI. Bez sieci."""
import argparse
import sqlite3

import pandas as pd
import pytest

from market_monitor import broker, cli, db
from market_monitor.markets import MARKETS, slippage

US = MARKETS["US"]


def bars(rows, start="2026-12-07T14:30:00Z"):
    idx = pd.date_range(start, periods=len(rows), freq="5min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=idx)


def order(**kw):
    base = dict(qty=10, trigger=None, entry=None, stop=95.0, target1=110.0, target2=120.0,
                created="2026-12-07T14:32:00Z", expires="2026-12-07T16:00:00Z", close_at="2026-12-07T20:45:00Z")
    base.update(kw)
    return base


DF = bars([[100, 101, 99, 100.5, 1], [102, 103, 101, 102.5, 1], [102.5, 103, 102, 102.8, 1]])


# ---------- symulator

def test_market_entry_skips_unfinished_candle():
    """Zlecenie o 14:32: świeca 14:30 jeszcze trwa — wejście na otwarciu świecy 14:35."""
    res = broker.simulate(order(entry=100.0), DF, US)
    assert res.fills[0].ts == DF.index[1]
    assert res.fills[0].price == pytest.approx(102 + slippage(US))


def test_filled_uses_recorded_price_without_extra_slippage():
    res = broker.simulate(order(entry=100.0, already_filled=1), DF, US)
    assert res.fills[0].ts == pd.Timestamp("2026-12-07T14:32:00Z")
    assert res.fills[0].price == pytest.approx(100.0)


def test_legacy_mode_reproduces_old_rule():
    """Zapis sprzed migracji: entry + poślizg w chwili utworzenia, świeca 14:30 liczona jak dawniej."""
    res = broker.simulate(order(entry=100.0, already_filled=2), DF, US)
    assert res.fills[0].ts == pd.Timestamp("2026-12-07T14:32:00Z")
    assert res.fills[0].price == pytest.approx(100.0 + slippage(US))
    assert res.last_price == pytest.approx(102.8)


def test_legacy_row_with_entry_and_trigger_behaves_like_old_code():
    """Stary kod przy entry i trigger naraz brał entry (+ poślizg w chwili utworzenia), trigger pomijał."""
    a = broker.simulate(order(entry=100.0, trigger=101.0, already_filled=2), DF, US)
    b = broker.simulate(order(entry=100.0, already_filled=2), DF, US)
    assert [(f.ts, f.price, f.reason) for f in a.fills] == [(f.ts, f.price, f.reason) for f in b.fills]


def test_missing_key_means_market_entry():
    a = broker.simulate(order(entry=100.0), DF, US)
    b = broker.simulate(order(entry=100.0, already_filled=0), DF, US)
    assert [f.price for f in a.fills] == [f.price for f in b.fills]


@pytest.mark.parametrize("kw", [
    dict(already_filled=1),                              # kupione bez ceny
    dict(entry=100.0, trigger=101.0, already_filled=1),  # kupione i jednocześnie kupno stop
    dict(entry=100.0, already_filled=3),                 # nieznany tryb
    dict(),                                              # ani entry, ani trigger
])
def test_invalid_combinations_rejected(kw):
    with pytest.raises(ValueError):
        broker.simulate(order(**kw), DF, US)


# ---------- baza i migracja

OLD_SCHEMA = "\n".join(l for l in db.SCHEMA.splitlines() if not l.strip().startswith("already_filled")
                       and "-- 0 po rynku" not in l)


def _old_db(path):
    assert "already_filled INTEGER" not in OLD_SCHEMA
    conn = sqlite3.connect(path)
    conn.executescript(OLD_SCHEMA)
    conn.execute("INSERT INTO orders (created, symbol, qty, trigger, entry, stop, target1, target2, close_at)"
                 " VALUES ('2026-12-07T14:32:00Z','X',10,NULL,100.0,95,110,120,'2026-12-07T20:45:00Z')")
    conn.execute("INSERT INTO orders (created, symbol, qty, trigger, entry, stop, target1, target2, close_at)"
                 " VALUES ('2026-12-07T14:32:00Z','Y',10,101.0,NULL,95,110,120,'2026-12-07T20:45:00Z')")
    conn.commit()
    conn.close()


def test_migration_marks_legacy_rows(tmp_path):
    path = tmp_path / "old.db"
    _old_db(path)
    conn = db.connect(path)
    rows = {r["symbol"]: r["already_filled"] for r in conn.execute("SELECT symbol, already_filled FROM orders")}
    assert rows == {"X": broker.LEGACY, "Y": broker.MARKET}
    conn.close()
    conn = db.connect(path)                               # druga migracja nic nie zmienia
    rows2 = {r["symbol"]: r["already_filled"] for r in conn.execute("SELECT symbol, already_filled FROM orders")}
    assert rows2 == rows


def test_legacy_row_result_unchanged_after_migration(tmp_path):
    path = tmp_path / "old.db"
    _old_db(path)
    conn = db.connect(path)
    row = dict(conn.execute("SELECT * FROM orders WHERE symbol='X'").fetchone())
    res = broker.simulate(row, DF, US)
    assert res.fills[0].price == pytest.approx(100.0 + slippage(US))   # jak przed migracją


def test_check_constraint_rejects_unknown_mode(tmp_path):
    conn = db.connect(tmp_path / "new.db")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO orders (created, symbol, qty, entry, stop, target1, target2, close_at,"
                     " already_filled) VALUES ('t','X',1,1.0,1,2,3,'t',5)")


# ---------- CLI

def _args(**kw):
    base = dict(symbol="AAPL", qty=10, trigger=None, entry=100.0, wypelnione=False, stop=95.0, t1=110.0,
                t2=120.0, expires="2026-12-07T16:00:00Z", close_at="2026-12-07T20:45:00Z", fx=4.0,
                parent=None, note=None, created="2026-12-07T14:32:00Z")
    base.update(kw)
    return argparse.Namespace(**base)


def test_cli_order_stores_mode(tmp_path, capsys):
    conn = db.connect(tmp_path / "cli.db")
    cli.cmd_order(conn, _args(wypelnione=True))
    cli.cmd_order(conn, _args())
    modes = [r[0] for r in conn.execute("SELECT already_filled FROM orders ORDER BY id")]
    assert modes == [broker.FILLED, broker.MARKET]
    out = capsys.readouterr().out
    assert "już kupione" in out and "po rynku" in out


def test_cli_rejects_filled_without_entry(tmp_path, capsys):
    conn = db.connect(tmp_path / "cli.db")
    cli.cmd_order(conn, _args(entry=None, trigger=101.0, wypelnione=True))
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0
    assert "odrzucone" in capsys.readouterr().out


def test_cli_parser_has_flag():
    ns = cli.build_parser().parse_args(["order", "AAPL", "--qty", "1", "--entry", "1", "--wypelnione",
                                        "--stop", "0.5", "--t1", "2", "--t2", "3"])
    assert ns.wypelnione is True


@pytest.mark.parametrize("bad", [
    {"trigger": 101.0}, {"qty": 0}, {"fx": -2}, {"entry": float("nan")},
    {"stop": 102.0}, {"t2": float("inf")}, {"parent": 999},
    {"created": "NaT"}, {"close_at": "wczoraj"},
])
def test_bad_order_never_reaches_database(tmp_path, bad):
    conn = db.connect(tmp_path / "bad.db")
    assert cli.cmd_order(conn, _args(**bad)) == 2
    assert not cli.open_orders(conn)


def test_exit_code_of_real_entry_point(tmp_path):
    import subprocess
    import sys

    result = subprocess.run([
        sys.executable, "-m", "market_monitor", "--db", str(tmp_path / "cli.db"),
        "order", "AAPL", "--qty", "1", "--trigger", "100", "--wypelnione",
        "--stop", "95", "--t1", "110", "--t2", "120", "--fx", "4",
    ], capture_output=True, text=True)
    assert result.returncode == 2 and "odrzucone" in result.stdout


def test_missing_quotes_do_not_turn_cost_into_loss(tmp_path):
    from market_monitor import costs
    from market_monitor.markets import commission

    conn = db.connect(tmp_path / "empty.db")
    cli.cmd_order(conn, _args())
    cli.cmd_order(conn, _args(wypelnione=True, close_at=None, expires=None))
    pending, filled = cli.open_orders(conn)
    assert cli.evaluate(conn, pending).status == "pending"
    position = cli.evaluate(conn, filled)
    assert position.status == "open"
    assert position.unrealized_ccy() == pytest.approx(-commission(US, 1000))
    assert filled["close_at"].startswith("2026-12-07")
    assert filled["risk_pln"] == round(costs.initial_risk_pln(US, 100, commission(US, 1000), 95, 10, 4), 2)


def test_conditional_order_cannot_be_filled_before_creation():
    res = broker.simulate(order(entry=100.0, created="2026-12-07T14:40:00Z"), DF, US,
                          active_from=DF.index[0])
    assert res.fills[0].ts == DF.index[2]


def test_liquidity_spread_latency_roundtrip(tmp_path):
    conn = db.connect(tmp_path / "liq.db")
    cli.cmd_order(conn, _args(volume_share=.1, spread=.20, delay_bars=1))
    row = dict(cli.open_orders(conn)[0])
    frame = DF.copy()
    frame["volume"] = [1000, 30, 100000]
    res = broker.simulate(row, frame, US)
    assert res.fills[0].ts == DF.index[2]
    assert res.fills[0].qty == 3
    assert res.fills[0].price == pytest.approx(102.5 + slippage(US) + .1)
    frame.loc[frame.index[1], "volume"] = 0
    rejected = broker.simulate(row, frame, US)
    assert rejected.status == "rejected" and not rejected.fills


def test_rejected_order_has_no_ledger_posting(tmp_path, monkeypatch):
    conn = db.connect(tmp_path / "settle.db")
    cli.cmd_order(conn, _args(volume_share=.1))
    monkeypatch.setattr(cli, "refresh", lambda *a: None)
    monkeypatch.setattr(db, "load_bars", lambda *a, **k: DF)
    cli.cmd_settle(conn, None)
    assert conn.execute("SELECT status FROM orders").fetchone()[0] == "rejected"
    assert conn.execute("SELECT COUNT(*) FROM ledger WHERE order_id IS NOT NULL").fetchone()[0] == 0
