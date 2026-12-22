"""AUDIT V2 pkt 28 — niezależny audyt księgowości (V2-K1…V2-K4). Każdy test odtwarza błąd znaleziony przez
audytora; przed poprawką kończył się niepowodzeniem."""
import sqlite3

import pytest

from quant_lab import auditor, db

T = 1_800_000_000 - 1_800_000_000 % 3600
FEE = 10.0


def _bar(conn, ts, px, sym="BTC"):
    conn.execute("INSERT OR IGNORE INTO bars VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                 (sym, "1h", ts, px, px * 1.01, px * 0.99, px, 100.0, 50.0, "test", db.now_iso()))


def _fill(conn, sid, ts, side, qty, price, reason="rebalance", fid=None):
    seq, prev = db.last_fill(conn)
    fid = fid or db.new_id("F")
    fee = round(qty * price * FEE / 1e4, 10)
    fields = {"fill_id": fid, "seq": seq + 1, "order_id": None, "strategy_id": sid, "ts": ts, "symbol": "BTC",
              "side": side, "qty": qty, "price": price, "fee": fee}
    h = db.fill_hash(prev, fields)
    conn.execute("INSERT INTO fills(fill_id, seq, order_id, decision_id, strategy_id, ts, symbol, side, qty, price, "
                 "ref_price, fee, slippage_cost, partial, reason, prev_hash, hash, created_at) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (fid, seq + 1, None, None, sid, ts, "BTC", side, qty, price, price, fee, 0.0, 0, reason, prev, h,
                  db.now_iso()))
    return fee


def _world(tmp_path):
    """Jeden portfel: zakup 10 BTC po 100, sprzedaż 4 po 110; stan pochodny zgodny z dziennikiem."""
    conn = db.connect(tmp_path / "w.sqlite")
    conn.execute("INSERT INTO strategies(strategy_id, family, params, capital, status, created_at, kind) "
                 "VALUES('S1','trend','{}',6000,'active',?, 'lab')", (db.now_iso(),))
    for k, px in enumerate((100.0, 110.0, 110.0)):
        _bar(conn, T + 3600 * k, px)
    f1 = _fill(conn, "S1", T, "buy", 10.0, 100.0)
    f2 = _fill(conn, "S1", T + 3600, "sell", 4.0, 110.0)
    cash = 6000 - 1000 - f1 + 440 - f2
    conn.execute("INSERT INTO accounts(strategy_id, cash, initial, fees, slippage, equity, peak_equity, last_ts) "
                 "VALUES('S1',?,6000,?,0,?,?,?)", (cash, f1 + f2, cash + 6 * 110, cash + 6 * 110, T + 7200))
    conn.execute("INSERT INTO positions(strategy_id, symbol, qty, avg_price) VALUES('S1','BTC',6,100)")
    conn.execute("INSERT INTO equity(strategy_id, ts, equity, cash, exposure, stress_equity) VALUES('S1',?,?,?,0.1,?)",
                 (T + 7200, cash + 6 * 110, cash, cash + 6 * 110))
    conn.commit()
    r = auditor.run(conn)
    assert r["ok"], r["problems"]
    return conn


def test_v2k1_duplicate_in_journal_keeps_halt_and_does_not_rewrite_accounts(tmp_path):
    """V2-K1: duplikat w dzienniku (poprawny skrót) nie może zostać „naprawiony” odbudową kont z podejrzanego
    dziennika i automatycznym wznowieniem — wstrzymanie zostaje do decyzji człowieka."""
    conn = _world(tmp_path)
    cash0 = conn.execute("SELECT cash FROM accounts").fetchone()[0]
    _fill(conn, "S1", T + 3600, "sell", 4.0, 110.0)                     # to samo wykonanie drugi raz
    conn.commit()
    r = auditor.run(conn)
    kinds = {p["kind"] for p in r["problems"]}
    assert "audit_duplicates" in kinds
    assert db.trading_halt(conn)[0] is True
    assert conn.execute("SELECT cash FROM accounts").fetchone()[0] == cash0          # konta nie przepisane
    assert r["after_recovery"]["halted"]
    auditor.run(conn)
    assert db.trading_halt(conn)[0] is True
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='audit_resume'").fetchone()[0] == 0


def test_v2k1_fee_mismatch_keeps_halt(tmp_path):
    conn = _world(tmp_path)
    seq, prev = db.last_fill(conn)
    fields = {"fill_id": "Z", "seq": seq + 1, "order_id": None, "strategy_id": "S1", "ts": T + 7200, "symbol": "BTC",
              "side": "buy", "qty": 1.0, "price": 110.0, "fee": 0.0}
    conn.execute("INSERT INTO fills(fill_id, seq, order_id, decision_id, strategy_id, ts, symbol, side, qty, price, "
                 "ref_price, fee, slippage_cost, partial, reason, prev_hash, hash, created_at) "
                 "VALUES('Z',?,NULL,NULL,'S1',?,'BTC','buy',1,110,110,0,0,0,'rebalance',?,?,?)",
                 (seq + 1, T + 7200, prev, db.fill_hash(prev, fields), db.now_iso()))
    conn.commit()
    r = auditor.run(conn)
    assert "audit_fees" in {p["kind"] for p in r["problems"]}
    assert db.trading_halt(conn)[0] is True


def test_v2k1_derived_state_drift_still_auto_recovers(tmp_path):
    """Zachowane zabezpieczenie: sam rozjazd stanu pochodnego (dziennik czysty) jest odbudowywany i wznawiany."""
    conn = _world(tmp_path)
    conn.execute("UPDATE accounts SET cash=cash+100")
    conn.commit()
    r = auditor.run(conn)
    assert {p["kind"] for p in r["problems"]} == {"audit_portfolio_mismatch"}
    assert r["after_recovery"]["consistent"] and not r["after_recovery"]["halted"]


def test_v2k2_insert_or_replace_cannot_overwrite_append_only_journals(tmp_path):
    """V2-K2: INSERT OR REPLACE kasował wiersz dziennika z pominięciem wyzwalaczy DELETE."""
    conn = _world(tmp_path)
    fid = conn.execute("SELECT fill_id FROM fills ORDER BY seq LIMIT 1").fetchone()[0]
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("INSERT OR REPLACE INTO fills(fill_id, seq, strategy_id, ts, symbol, side, qty, price, fee, reason) "
                     "VALUES(?,1,'S1',?,'BTC','buy',10,100,1,'stop')", (fid, T))
    conn.rollback()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("INSERT OR REPLACE INTO equity(strategy_id, ts, equity, cash, exposure, stress_equity) "
                     "VALUES('S1',?,999999,0,0,0)", (T + 7200,))
    conn.rollback()
    assert conn.execute("SELECT MAX(equity) FROM equity").fetchone()[0] < 10000


def test_v2k2_rewritten_journal_tail_is_detected_by_audit_anchor(tmp_path):
    """V2-K2: łańcuch skrótów można przeliczyć po zmianie (brak kotwicy). Audyt zapisuje kotwicę (seq, skrót) i przy
    kolejnym przebiegu sprawdza, że historia sprzed niej się nie zmieniła."""
    conn = _world(tmp_path)
    conn.execute("DROP TRIGGER fills_no_update")                       # zmiana pliku poza aplikacją
    seq, prev_of_last = conn.execute("SELECT seq, prev_hash FROM fills ORDER BY seq DESC LIMIT 1").fetchone()
    row = dict(conn.execute("SELECT * FROM fills WHERE seq=?", (seq,)).fetchone())
    row["qty"] = row["qty"] * 2
    fields = {k: row[k] for k in db.HASH_FIELDS}
    conn.execute("UPDATE fills SET qty=?, hash=? WHERE seq=?", (row["qty"], db.fill_hash(prev_of_last, fields), seq))
    conn.commit()
    assert not auditor.check_chain(conn)                                # sam łańcuch wygląda poprawnie
    r = auditor.run(conn)
    assert "audit_hash_chain" in {p["kind"] for p in r["problems"]}
    assert db.trading_halt(conn)[0] is True


def test_v2k3_stale_valuation_is_not_reported_as_portfolio_mismatch(tmp_path):
    """V2-K3: przy niepełnej wycenie (STALE: brak świecy instrumentu) kapitał trzyma ostatnią pełną wycenę —
    porównanie z ceną sprzed godzin dawało fałszywą rozbieżność, wstrzymanie i przebudowę wszystkich portfeli."""
    conn = _world(tmp_path)
    _bar(conn, T + 3 * 3600, 50.0, sym="ETH")                           # nowa świeca tylko innego instrumentu
    eq = conn.execute("SELECT equity, cash FROM equity ORDER BY ts DESC LIMIT 1").fetchone()
    conn.execute("INSERT INTO equity(strategy_id, ts, equity, cash, exposure, stress_equity, valuation_status) "
                 "VALUES('S1',?,?,?,0.1,?, 'STALE')", (T + 3 * 3600, eq[0] - 37.0, eq[1], eq[0] - 37.0))
    conn.commit()
    r = auditor.run(conn)
    assert r["ok"], r["problems"]
