"""AUDIT V2 pkt 28 — niezależny audyt infrastruktury (V2-I1…V2-I7). Każdy test odtwarza błąd znaleziony przez
audytora; przed poprawką kończył się niepowodzeniem."""
import json
import math
import sqlite3
from datetime import datetime, timezone

import pytest

from quant_lab import db, guard, health, lab, service
from quant_lab.config import Paths
from quant_lab.tests.fixtures import synthetic_panel
from quant_lab.tests.test_integration import store


def test_v2i1_failure_inside_forward_step_leaves_no_half_written_strategy(tmp_path, monkeypatch):
    """V2-I1: wyjątek w trakcie strategii zostawiał niezatwierdzone zapisy, które `hourly` zatwierdzało w `finally`
    (equity bez stanu konta) — każdy kolejny forward padał na UNIQUE(equity) i ~100 strategii stało na zawsze."""
    conn = db.connect(tmp_path / "lab.sqlite")
    lab.init_population(conn)
    panel = synthetic_panel(1200, seed=5)
    store(conn, panel, upto=1150)
    lab.forward_step(conn, kinds=("main",), with_votes=False)          # start forward
    store(conn, panel)                                                   # nowe świece
    real, calls = lab.save_state, {"n": 0}

    def flaky(c, sid, st, cap):
        calls["n"] += 1
        if calls["n"] == 3:
            raise sqlite3.OperationalError("disk I/O error (test)")
        return real(c, sid, st, cap)

    monkeypatch.setattr(lab, "save_state", flaky)
    with pytest.raises(sqlite3.OperationalError):
        lab.forward_step(conn, kinds=("main",), with_votes=False)
    conn.commit()                                                        # tak robiło `hourly` w `finally`
    monkeypatch.setattr(lab, "save_state", real)
    r = lab.forward_step(conn, kinds=("main",), with_votes=False)         # kolejny cykl musi przejść
    assert r["strategies"] == 12, r
    last = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
    n = conn.execute("SELECT COUNT(DISTINCT strategy_id) FROM equity WHERE ts=?", (last,)).fetchone()[0]
    assert n == 12


def _paths(tmp_path):
    p = Paths(tmp_path)
    p.ensure()
    return p


def test_v2i2_restore_keeps_wal_data_in_safety_copy_and_refuses_while_service_runs(tmp_path):
    """V2-I2: kopia bezpieczeństwa przed odtworzeniem pomijała zatwierdzone dane z pliku WAL; odtworzenie przy
    działającej usłudze kazało jej pisać do skasowanego pliku."""
    p = _paths(tmp_path)
    conn = db.connect(p.db)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA wal_autocheckpoint=0")
    for i in range(5):
        db.incident(conn, "t", "info", {"i": i})
    man = health.backup(p.db, p.backups)
    for i in range(45):
        db.incident(conn, "t", "info", {"i": 100 + i})                  # zatwierdzone, jeszcze w WAL
    service.beat(conn, "service", "idle")                               # usługa żyje
    with pytest.raises(RuntimeError):
        service.safe_restore(p, p.backups / man["file"])
    service.beat(conn, "service", "stop")                               # połączenie (np. po awarii) wciąż ma WAL
    res = service.safe_restore(p, p.backups / man["file"])
    before = sqlite3.connect(res["safety_copy"])
    assert before.execute("SELECT COUNT(*) FROM incidents WHERE kind='t'").fetchone()[0] == 50
    c2 = db.connect(p.db)
    assert c2.execute("SELECT COUNT(*) FROM incidents WHERE kind='t'").fetchone()[0] == 5
    assert db.trading_halt(c2)[0] is True                               # V2-I3: po odtworzeniu — decyzja człowieka


def test_v2i3_corrupt_db_without_backup_starts_halted(tmp_path):
    """V2-I3: uszkodzona baza bez poprawnej kopii zamieniała się po cichu w pustą, a handel nie był wstrzymany."""
    p = _paths(tmp_path)
    p.db.write_bytes(b"to nie jest baza SQLite" * 100)
    out = service.startup_recovery(p)
    assert out["action"] == "no_valid_backup"
    conn = db.connect(p.db)
    halted, why = db.trading_halt(conn)
    assert halted and "kopi" in why


def _soak_world(conn, t0, hours=72, cycles=True, bars=True, audits=True):
    service.beat(conn, "service", "start", now=t0)
    for t in range(t0 + 60, t0 + hours * 3600 + 60, 60):
        service.beat(conn, "service", "idle", now=t)
    for h in range(hours):
        s = t0 + h * 3600 + 360
        if cycles:
            conn.execute("INSERT INTO service_runs(started, finished, status, duration_s, detail) "
                         "VALUES(?,?,'ok',600,'{}')", (s, s + 600))
        if audits:
            iso = datetime.fromtimestamp(s + 500, timezone.utc).isoformat(timespec="seconds")
            conn.execute("INSERT INTO audit_runs(ts, ok) VALUES(?, 1)", (iso,))
        if bars:
            b = (s // 3600 - 1) * 3600
            conn.execute("INSERT OR IGNORE INTO bars VALUES('BTC','1h',?,1,1,1,1,1,1,'t','x')", (b,))
    conn.commit()


def test_v2i4_soak_report_requires_real_work(tmp_path):
    """V2-I4: 72 h samego pulsu bez żadnego udanego cyklu, bez świec i bez audytu w oknie dawało ZALICZONY."""
    conn = db.connect(tmp_path / "d.sqlite")
    t0 = 1_800_000_000
    _soak_world(conn, t0, cycles=False, bars=False, audits=False)
    conn.execute("INSERT INTO audit_runs(ts, ok) VALUES(?, 1)", ("2020-01-01T00:00:00",))   # audyt sprzed okna
    r = service.soak_report(conn, now=t0 + 72 * 3600 + 60)
    assert r["passed"] is False and r["status"].startswith("NIEZALICZONY"), r
    conn2 = db.connect(tmp_path / "e.sqlite")
    _soak_world(conn2, t0)
    r = service.soak_report(conn2, now=t0 + 72 * 3600 + 60)
    assert r["passed"] is True and r["status"] == "ZALICZONY", r


def test_v2i4_new_attempt_after_failure_can_pass(tmp_path):
    """V2-I4: po nieudanej próbie raport kazał zacząć „nowe 72 h od nowego startu”, ale zawsze liczył od pierwszego
    startu w historii bazy — nowa próba nie mogła zostać zaliczona."""
    conn = db.connect(tmp_path / "d.sqlite")
    t0 = 1_800_000_000
    service.beat(conn, "service", "start", now=t0)
    conn.execute("INSERT INTO service_runs(started, finished, status, duration_s, detail) "
                 "VALUES(?,?,'error',10,'{}')", (t0 + 400, t0 + 410))
    conn.commit()
    t1 = t0 + 7200
    _soak_world(conn, t1)
    r = service.soak_report(conn, now=t1 + 72 * 3600 + 60)
    assert r["started_ts"] == t1 and r["passed"] is True, r


def test_v2i5_service_survives_locked_database_on_heartbeat(tmp_path, monkeypatch):
    """V2-I5: puls i zapis przebiegu były poza obsługą błędów — jedna blokada SQLite kończyła usługę."""
    p = _paths(tmp_path)
    db.connect(p.db).close()
    real, n = service.beat, {"k": 0}

    def flaky(conn, component, status="ok", detail=None, now=None):
        n["k"] += 1
        if status == "cycle":
            raise sqlite3.OperationalError("database is locked")
        return real(conn, component, status, detail, now)

    monkeypatch.setattr(service, "beat", flaky)
    monkeypatch.setattr(service.time, "sleep", lambda s: None)           # odczekania ponowień
    from quant_lab.tests.test_stage8_service import Clock
    clk = Clock()
    st = service.run(p, max_cycles=2, cycle=lambda _: {"ok": True}, clock=clk, sleep=clk.sleep, backup_every_s=1e12)
    assert st["cycles"] == 2 and st["ok"] == 2


def test_v2i6_guard_rejects_non_finite_limits(tmp_path):
    """V2-I6: NaN w limicie przechodził kontrolę (porównania z NaN są fałszywe), a `99 >= NaN` wyłączało blokadę."""
    lim = json.loads(guard.LIMITS_FILE.read_text(encoding="utf-8"))
    for key in ("max_position_weight", "crash_block_buys_at", "strategy_max_drawdown_halt"):
        bad = dict(lim)
        bad[key] = float("nan")
        assert guard.loosened(bad), key
        f = tmp_path / f"{key}.json"
        f.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(guard.GuardViolation):
            guard.load_limits(f, approval=tmp_path / "none.json")
    assert all(math.isfinite(float(v)) for v in guard.load_limits().values() if isinstance(v, (int, float)))


def test_v2i7_soak_evidence_tables_are_append_only(tmp_path):
    """V2-I7: tabele dowodów testu 72 h (puls, przebiegi) można było edytować."""
    conn = db.connect(tmp_path / "d.sqlite")
    service.beat(conn, "service", "start", now=1)
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE heartbeat SET ts=0")
    conn.rollback()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM heartbeat")
    conn.rollback()
    conn.execute("INSERT INTO service_runs(started, finished, status, duration_s, detail) VALUES(1,2,'error',1,'{}')")
    conn.commit()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE service_runs SET status='ok'")
    conn.rollback()
