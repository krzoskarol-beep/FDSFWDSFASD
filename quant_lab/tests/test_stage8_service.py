"""Etap 8: praca ciągła — pętla usługi, puls, opóźnienia, odzyskiwanie, kopie.

Scenariusze obowiązkowe: 6 (awaria giełdy), 7 (zerwanie WebSocket), 8 (restart w trakcie księgowania),
16 (pełne odtworzenie systemu z kopii)."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from quant_lab import auditor, db, health, lab, service
from quant_lab import market_data as md
from quant_lab.config import Paths
from quant_lab.tests.fixtures import synthetic_panel
from quant_lab.tests.test_data_engine import FakeProv, frame
from quant_lab.tests.test_stage7_portfolios import FWD, N, _new_lab, _snapshot

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def panel():
    now = int(time.time()) // 3600 * 3600
    return synthetic_panel(N, seed=7, start=now - N * 3600)


# ------------------------------------------------------------------ scenariusz 6: awaria giełdy

def test_exchange_outage_falls_back_to_next_provider(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    now = 3600 * 1000
    ts = list(range(now - 24 * 3600, now - 3600 + 1, 3600))
    down = FakeProv("binance", exc=ConnectionError("Connection refused"))
    up = FakeProv("coinbase", {"BTC": frame(ts)})
    r = md.MarketDataEngine(conn, [down, up]).sync("BTC", "1h", 24 * 3600, now=now)
    assert r.provider == "coinbase" and r.rows == 24 and r.gaps_after == 0
    st = dict(conn.execute("SELECT provider, status FROM fetch_log").fetchall())
    assert st == {"binance": "error", "coinbase": "ok"}
    assert set(conn.execute("SELECT DISTINCT source FROM bars").fetchall()[0]) == {"coinbase"}


def test_total_outage_stores_nothing_and_reports_gap(tmp_path):
    """Wszystkie giełdy niedostępne: brak świec (żadnych danych zastępczych), luka zgłoszona w stanie zdrowia."""
    conn = db.connect(tmp_path / "d.sqlite")
    now = 3600 * 1000
    eng = md.MarketDataEngine(conn, [FakeProv("a", exc=TimeoutError("timeout")),
                                     FakeProv("b", exc=ConnectionError("reset"))])
    r = eng.sync("BTC", "1h", 24 * 3600, now=now)
    assert r.provider is None and r.rows == 0 and len(r.errors) >= 2
    assert conn.execute("SELECT COUNT(*) FROM bars").fetchone()[0] == 0
    h = conn.execute("SELECT status, detail FROM health WHERE component='data:BTC:1h'").fetchone()
    assert h[0] == "error" and "timeout" in h[1] and "reset" in h[1]


# ------------------------------------------------------------------ scenariusz 7: zerwanie WebSocket

def test_websocket_disconnect_reconnects_and_keeps_messages(tmp_path, monkeypatch):
    conn = db.connect(tmp_path / "d.sqlite")
    calls = {"n": 0}
    t0 = int(time.time()) - 600

    async def fake(provider, assets, seconds, max_messages, on_msg):
        calls["n"] += 1
        if calls["n"] <= 2:
            on_msg({"type": "trade", "p": "1"})
            raise ConnectionResetError("połączenie zerwane")
        for i in range(5):
            on_msg({"type": "x", "i": i})
        return 5
    monkeypatch.setattr(md, "_ws_capture", fake)
    monkeypatch.setattr(md.time, "sleep", lambda s: None)
    r = md.ws_capture(conn, "coinbase", [md.BY_SYMBOL["BTC"]], seconds=30, reconnects=3)
    assert calls["n"] == 3 and r["reconnects"] == 2 and r["messages"] == 5
    assert len(r["errors"]) == 2 and "ConnectionResetError" in r["errors"][0]
    # wiadomości odebrane przed zerwaniem nie giną
    assert conn.execute("SELECT COUNT(*) FROM ws_messages").fetchone()[0] == 7
    assert conn.execute("SELECT status FROM health WHERE component='ws:coinbase' ORDER BY rowid DESC"
                        ).fetchone()[0] == "ok"
    del t0


def test_websocket_permanently_down_is_reported_not_crashing(tmp_path, monkeypatch):
    conn = db.connect(tmp_path / "d.sqlite")

    async def dead(*a, **k):
        raise OSError("sieć niedostępna")
    monkeypatch.setattr(md, "_ws_capture", dead)
    monkeypatch.setattr(md.time, "sleep", lambda s: None)
    r = md.ws_capture(conn, "kraken", [md.BY_SYMBOL["BTC"]], seconds=30, reconnects=2)
    assert r["messages"] == 0 and r["reconnects"] == 3
    assert conn.execute("SELECT status FROM health WHERE component='ws:kraken'").fetchone()[0] == "error"


# ------------------------------------------------------------------ scenariusz 8: restart w trakcie księgowania

CHILD = r"""
import os, sys
from quant_lab import db, lab
conn = db.connect(sys.argv[1])
kill_at, n = int(sys.argv[2]), {"k": 0}
orig = lab.save_state
def save_then_maybe_die(c, sid, st, cap):
    n["k"] += 1
    if n["k"] == kill_at:
        # wykonania, decyzje i krzywa tej strategii są już zapisane w niezatwierdzonej transakcji
        os._exit(9)
    return orig(c, sid, st, cap)
lab.save_state = save_then_maybe_die
lab.forward_step(conn, with_votes=False)
"""


def test_restart_during_booking_gives_identical_books(tmp_path, panel):
    """Proces księgujący zostaje zabity w połowie zapisu 40. portfela (po zapisaniu jego wykonań, przed
    zatwierdzeniem). Po restarcie wynik wszystkich 112 portfeli jest identyczny jak w przebiegu bez przerwy,
    a łańcuch skrótów dziennika jest ciągły."""
    ref = _new_lab(tmp_path / "ref.sqlite", panel)
    lab.forward_step(ref, with_votes=False)
    crash = _new_lab(tmp_path / "crash.sqlite", panel)
    crash.close()
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    p = subprocess.run([sys.executable, "-c", CHILD, str(tmp_path / "crash.sqlite"), "40"], env=env,
                       capture_output=True, text=True, timeout=600)
    assert p.returncode == 9, p.stderr[-2000:]
    conn = db.connect(tmp_path / "crash.sqlite")
    done = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
    assert done == 39  # 40. portfel nie został zatwierdzony
    partial = conn.execute("SELECT COUNT(DISTINCT strategy_id) FROM fills").fetchone()[0]
    assert partial <= 39
    s = lab.forward_step(conn, with_votes=False)
    assert s["strategies"] == 112
    assert _snapshot(conn) == _snapshot(ref)
    assert not auditor.check_chain(conn)
    assert conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == \
        ref.execute("SELECT COUNT(*) FROM fills").fetchone()[0]


# ------------------------------------------------------------------ scenariusz 16: odtworzenie z kopii

def test_full_recovery_from_backup_after_corruption(tmp_path, panel):
    paths = Paths(tmp_path / "home").ensure()
    conn = _new_lab(paths.db, panel)
    lab.forward_step(conn, with_votes=False)
    before = _snapshot(conn)
    n_fills = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    b = health.backup(paths.db, paths.backups, label="t1")
    assert health.verify_backup(paths.backups / b["file"])["ok"]
    conn.close()
    # uszkodzenie pliku bazy (np. awaria dysku): nadpisanie nagłówka i części stron
    raw = bytearray(paths.db.read_bytes())
    raw[0:4096] = os.urandom(4096)
    paths.db.write_bytes(bytes(raw))
    for suf in ("-wal", "-shm"):
        Path(str(paths.db) + suf).unlink(missing_ok=True)
    rec = service.startup_recovery(paths)
    assert rec["action"] == "restored" and rec["restored_from"] == b["file"]
    assert (paths.base / rec["corrupt_kept_as"]).exists()     # uszkodzony plik zachowany, nie skasowany
    assert rec["hash_chain_ok"]
    conn = db.connect(paths.db)
    assert _snapshot(conn) == before
    assert conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == n_fills
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='db_corrupt'").fetchone()[0] == 1
    a = auditor.run(conn)
    assert not [p for p in a["problems"] if p["kind"] in ("audit_portfolio_mismatch", "audit_hash_chain")]
    # V2-I3 (audyt infrastruktury): po odtworzeniu handel wstrzymany do decyzji człowieka (kopia może nie mieć
    # części dziennika); po wznowieniu przez człowieka kolejny krok forward bez nowych świec nic nie dubluje
    assert lab.forward_step(conn, with_votes=False)["halted"] is True
    db.set_control(conn, "halt", "0")                          # `resume --confirm` (człowiek)
    assert lab.forward_step(conn, with_votes=False)["fills"] == 0


def test_recovery_skips_backup_that_fails_verification(tmp_path, panel):
    paths = Paths(tmp_path / "home").ensure()
    conn = _new_lab(paths.db, panel)
    good = health.backup(paths.db, paths.backups, label="a-good")
    conn.close()
    time.sleep(0.01)
    bad = health.backup(paths.db, paths.backups, label="b-bad")
    gz = paths.backups / bad["file"]
    gz.write_bytes(gz.read_bytes()[:200])        # nowsza kopia uszkodzona
    os.utime(gz, (time.time() + 10, time.time() + 10))
    paths.db.write_bytes(b"to nie jest baza" * 100)
    rec = service.startup_recovery(paths)
    assert rec["restored_from"] == good["file"]
    assert [c["ok"] for c in rec["checked_backups"]] == [False, True]


def test_startup_with_broken_hash_chain_halts_paper_trading(tmp_path, panel):
    paths = Paths(tmp_path / "home").ensure()
    conn = _new_lab(paths.db, panel)
    lab.forward_step(conn, with_votes=False)
    conn.execute("DROP TRIGGER fills_no_update")   # przygotowanie testu: manipulacja dziennikiem z zewnątrz
    conn.execute("UPDATE fills SET qty=qty*2 WHERE seq=(SELECT MIN(seq) FROM fills)")
    conn.commit()
    conn.close()
    rec = service.startup_recovery(paths)
    assert rec["action"] == "none" and rec["hash_chain_ok"] is False
    conn = db.connect(paths.db)
    assert db.get_control(conn, "halt") == "1"


# ------------------------------------------------------------------ pętla usługi, puls, opóźnienia

class Clock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_service_loop_heartbeat_backoff_and_backup(tmp_path):
    paths = Paths(tmp_path).ensure()
    db.connect(paths.db).close()
    clk = Clock()
    seq = iter([RuntimeError("giełda nie odpowiada"), RuntimeError("znowu"), None, None])

    def cycle(p):
        clk.t += 120                       # cykl trwa 2 minuty
        e = next(seq)
        if e:
            raise e
        return {"duration_s": 120}
    st = service.run(paths, interval_s=3600, offset_s=360, max_cycles=4, cycle=cycle, clock=clk, sleep=clk.sleep)
    assert st["ok"] == 2 and st["error"] == 2 and st["cycles"] == 4
    conn = db.connect(paths.db)
    runs = conn.execute("SELECT started, finished, status FROM service_runs ORDER BY id").fetchall()
    assert [r["status"] for r in runs] == ["error", "error", "ok", "ok"]
    # odczekanie wykładnicze po błędach: 120 s, potem 240 s; po sukcesie — następna pełna godzina + 6 min
    assert runs[1]["started"] - runs[0]["finished"] == 120
    assert runs[2]["started"] - runs[1]["finished"] == 240
    assert runs[3]["started"] % 3600 == 360
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='service_cycle_error'").fetchone()[0] == 2
    # puls co najwyżej co minutę także w czasie oczekiwania
    ts = [r[0] for r in conn.execute("SELECT ts FROM heartbeat WHERE component='service' ORDER BY ts")]
    assert max(b - a for a, b in zip(ts, ts[1:])) <= 120 + 1
    u = service.uptime(conn, ts[0], ts[-1])
    assert u["coverage"] == 1.0
    assert len(list(paths.backups.glob("*.sqlite.gz"))) == 1   # jedna kopia na dobę
    # B18: kopia jest weryfikowana (skrót, integralność, liczby wierszy), a puls odzwierciedla wynik weryfikacji
    bk = conn.execute("SELECT status, detail FROM heartbeat WHERE component='backup'").fetchall()
    assert [r["status"] for r in bk] == ["ok"]
    assert json.loads(bk[0]["detail"])["verify"]["integrity"] == "ok"


def test_stop_signal_ends_loop(tmp_path):
    paths = Paths(tmp_path).ensure()
    stop = threading.Event()
    clk = Clock()

    def cycle(p):
        stop.set()
        return {}
    st = service.run(paths, max_cycles=None, cycle=cycle, clock=clk, sleep=clk.sleep, stop=stop)
    assert st["cycles"] == 1
    conn = db.connect(paths.db)
    assert conn.execute("SELECT status FROM heartbeat ORDER BY id DESC").fetchone()[0] == "stop"


def test_hung_cycle_process_is_killed(tmp_path, monkeypatch):
    """Zawieszony cykl (proces) jest zatrzymywany po limicie — nie zostaje w tle jak wątek."""
    paths = Paths(tmp_path).ensure()
    t0 = time.time()
    with pytest.raises(health.TimeoutExpired):
        service.subprocess_cycle(paths, timeout_s=2, cmd=[sys.executable, "-c", "import time; time.sleep(60)"])
    assert time.time() - t0 < 30


def test_uptime_detects_gaps():
    import sqlite3
    conn = sqlite3.connect(":memory:")
    for t in list(range(0, 3600, 60)) + list(range(7200, 10800, 60)):
        service.beat(conn, "service", "ok", now=t)
    u = service.uptime(conn, 0, 10800 - 60)
    assert u["gaps"] == [(3540, 7200)]
    assert u["coverage"] == pytest.approx(1 - 3660 / 10740)


def test_latency_percentiles_and_bar_age(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    now = 1_800_000_000
    iso = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now - 60))
    for i, ms in enumerate([100, 200, 300, 400, 1000]):
        conn.execute("INSERT INTO fetch_log(ts,provider,symbol,interval,rows,status,latency_ms,message) "
                     "VALUES(?,?,?,?,?,?,?,?)", (iso, "binance", "BTC", "1h", 1, "ok", ms, ""))
    conn.execute("INSERT INTO fetch_log(ts,provider,symbol,interval,rows,status,latency_ms,message) "
                 "VALUES(?,?,?,?,?,?,?,?)", (iso, "binance", "BTC", "1h", 0, "error", 5000, "x"))
    md.MarketDataEngine(conn, []).store("BTC", "1h", frame([now - 2 * 3600]), "t")
    lat = service.latency(conn, hours=1, now=now)
    b = lat["providers"]["binance"]
    assert b["requests"] == 6 and b["errors"] == 1 and b["p50_ms"] == 300 and b["max_ms"] == 1000
    assert lat["last_bar_close_age_s"] == 3600


def test_health_report_flags_stale_data_missing_heartbeat_and_halt(tmp_path):
    paths = Paths(tmp_path).ensure()
    conn = db.connect(paths.db)
    now = 1_800_000_000
    md.MarketDataEngine(conn, []).store("BTC", "1h", frame([now - 2 * 3600]), "t")
    service.beat(conn, "service", "idle", now=now - 30)
    conn.close()
    h = service.health_report(paths, now=now)
    assert h["ok"], h
    h = service.health_report(paths, now=now + 4 * 3600)
    assert not h["ok"] and any("puls" in p for p in h["problems"]) and any("nieświeże" in p for p in h["problems"])
    conn = db.connect(paths.db)
    db.set_control(conn, "halt", "1")
    conn.close()
    h = service.health_report(paths, now=now)
    assert not h["ok"] and any("wstrzymany" in p for p in h["problems"])


def test_healthcheck_cli_exit_code(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    p = subprocess.run([sys.executable, "-m", "quant_lab", "--home", str(tmp_path), "healthcheck"], env=env,
                       capture_output=True, text=True, timeout=120)
    assert p.returncode == 1
    assert json.loads(p.stdout)["ok"] is False


def test_deploy_files_reference_existing_commands():
    """Plik Compose, Dockerfile i jednostka systemd uruchamiają polecenia, które istnieją w CLI."""
    import yaml
    d = ROOT / "quant_lab" / "deploy"
    comp = yaml.safe_load((d / "docker-compose.yml").read_text())
    lab_svc = comp["services"]["lab"]
    assert lab_svc["restart"] == "unless-stopped"
    assert "service" in lab_svc["command"]
    assert "healthcheck" in " ".join(lab_svc["healthcheck"]["test"])
    assert "QUANT_LAB_LIVE" not in json.dumps(comp)          # brak przełącznika handlu na żywo
    unit = (d / "quant-lab.service").read_text()
    assert "Restart=always" in unit and "-m quant_lab" in unit and " service" in unit
    from quant_lab import cli
    helps = cli.build_parser().format_help()
    for c in ("service", "healthcheck", "portfolios"):
        assert c in helps


# ------------------------------------------------------------------ B17: serwer pulpitu

def _serve_in_thread(paths, port):
    from quant_lab import dashboard
    conn = db.connect(paths.db)
    p = dashboard.build(conn, paths.base / "dashboard.html")
    conn.close()
    th = threading.Thread(target=dashboard.serve, args=(p, port), kwargs={"home": paths}, daemon=True)
    th.start()
    import urllib.request
    for _ in range(50):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/dashboard.html", timeout=1)
            break
        except OSError:
            time.sleep(0.1)


def _get(port, path):
    import urllib.error
    import urllib.request
    try:
        r = urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5)
        return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_dashboard_server_does_not_expose_database_or_backups(tmp_path):
    """B17: serwer pulpitu udostępniał cały katalog roboczy (baza, kopie, logi)."""
    import socket
    paths = Paths(tmp_path).ensure()
    conn = db.connect(paths.db)
    lab.init_population(conn)
    conn.close()
    health.backup(paths.db, paths.backups, label="x")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    _serve_in_thread(paths, port)
    assert _get(port, "/dashboard.html")[0] == 200
    for leak in ("/lab.sqlite", "/backups/", "/backups/lab-x.sqlite.gz", "/logs/", "/../../etc/passwd"):
        code, body = _get(port, leak)
        assert code == 404, (leak, code)
        assert b"SQLite format" not in body
    code, body = _get(port, "/health")
    assert code in (200, 503) and "checks" in json.loads(body)


def test_soak_test_cannot_pass_before_72_hours(tmp_path):
    """„Nie uznawaj 72-godzinnego testu za zaliczony przed jego rzeczywistym zakończeniem.”"""
    conn = db.connect(tmp_path / "d.sqlite")
    t0 = 1_800_000_000
    assert service.soak_report(conn, now=t0)["status"] == "nie rozpoczęty"
    service.beat(conn, "service", "start", now=t0)
    for t in range(t0 + 60, t0 + 71 * 3600, 60):
        service.beat(conn, "service", "idle", now=t)
    # V2-I4 (audyt infrastruktury): zaliczenie wymaga realnej pracy w oknie — udane cykle co godzinę, czyste
    # audyty w oknie próby i świeże świece (sam puls nie wystarcza)
    for h in range(72):
        s = t0 + h * 3600 + 360
        conn.execute("INSERT INTO service_runs(started, finished, status, duration_s, detail) "
                     "VALUES(?,?,'ok',600,'{}')", (s, s + 600))
        conn.execute("INSERT INTO audit_runs(ts, ok) VALUES(?, 1)",
                     (time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(s + 500)),))
        conn.execute("INSERT OR IGNORE INTO bars VALUES('BTC','1h',?,1,1,1,1,1,1,'t','x')", ((s // 3600 - 1) * 3600,))
    conn.commit()
    r = service.soak_report(conn, now=t0 + 71 * 3600)
    assert r["passed"] is False and r["status"].startswith("W TOKU") and r["coverage"] == 1.0
    for t in range(t0 + 71 * 3600, t0 + 72 * 3600 + 60, 60):
        service.beat(conn, "service", "idle", now=t)
    r = service.soak_report(conn, now=t0 + 72 * 3600 + 60)
    assert r["passed"] is True and r["status"] == "ZALICZONY"


def test_soak_test_fails_on_downtime_or_failed_cycle(tmp_path):
    conn = db.connect(tmp_path / "d.sqlite")
    t0 = 1_800_000_000
    service.beat(conn, "service", "start", now=t0)
    for t in range(t0 + 60, t0 + 73 * 3600, 60):
        if not (t0 + 10 * 3600 < t < t0 + 12 * 3600):          # 2 h przerwy w pulsie
            service.beat(conn, "service", "idle", now=t)
    conn.execute("INSERT INTO audit_runs(ts, ok) VALUES(?, 1)", ("2027-01-01T00:00:00",))
    r = service.soak_report(conn, now=t0 + 73 * 3600)
    assert r["status"] == "NIEZALICZONY" and r["coverage"] < 0.99


def test_soak_test_reports_failure_as_soon_as_it_cannot_pass(tmp_path):
    """B19: przestój ponad dopuszczalny limit całego okna (1% z 72 h = 2592 s) przesądza wynik — raport nie może
    dalej pokazywać „W TOKU”, sugerując, że test wciąż można zaliczyć. Przestój w granicy limitu — nadal W TOKU."""
    conn = db.connect(tmp_path / "d.sqlite")
    t0 = 1_800_000_000
    service.beat(conn, "service", "start", now=t0)
    for t in range(t0 + 60, t0 + 3 * 3600, 60):
        if not (t0 + 3600 < t < t0 + 3600 + 2000):              # 2000 s przerwy: limit nieprzekroczony
            service.beat(conn, "service", "idle", now=t)
    conn.execute("INSERT INTO audit_runs(ts, ok) VALUES(?, 1)", ("2027-01-01T00:00:00",))
    r = service.soak_report(conn, now=t0 + 3 * 3600)
    assert r["status"].startswith("W TOKU") and r["passed"] is False
    for t in range(t0 + 3 * 3600 + 1000, t0 + 4 * 3600, 60):    # kolejne ~1000 s przerwy: razem > 2592 s
        service.beat(conn, "service", "idle", now=t)
    r = service.soak_report(conn, now=t0 + 4 * 3600)
    assert r["passed"] is False and r["status"].startswith("NIEZALICZONY"), r["status"]
    assert r["down_s"] > 0.01 * 72 * 3600
