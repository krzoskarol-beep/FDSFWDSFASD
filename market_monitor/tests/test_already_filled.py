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
