"""Etap 8: praca ciągła 24/7 (wyłącznie handel papierowy).

- `run`: pętla usługi — cykl godzinowy w osobnym procesie z limitem czasu (zawieszony cykl jest zabijany,
  a niezatwierdzona transakcja SQLite wycofywana), puls (heartbeat) co minutę, wykładnicze odczekanie po
  kolejnych błędach, codzienna kopia zapasowa z weryfikacją.
- `startup_recovery`: przy starcie sprawdza integralność bazy; uszkodzoną bazę zachowuje obok
  (nic nie jest kasowane) i odtwarza z najnowszej kopii, która przechodzi weryfikację.
- `latency`: opóźnienia dostawców (p50/p95) i wiek ostatniej świecy.
- `health_report`: stan dla Docker HEALTHCHECK / systemd / ręcznie (`python -m quant_lab healthcheck`).

Usługa nie zawiera żadnej ścieżki do prawdziwych zleceń: uruchamia ten sam cykl papierowy co CLI."""
from __future__ import annotations

import json
import logging
import math
import os
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

from . import auditor, db, health
from .config import Paths

log = logging.getLogger("quant_lab.service")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS heartbeat(
  id INTEGER PRIMARY KEY, ts INTEGER, component TEXT, status TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS heartbeat_comp_ts ON heartbeat(component, ts);
CREATE TABLE IF NOT EXISTS service_runs(
  id INTEGER PRIMARY KEY, started INTEGER, finished INTEGER, status TEXT, duration_s REAL, detail TEXT);
CREATE TRIGGER IF NOT EXISTS heartbeat_no_update BEFORE UPDATE ON heartbeat
  BEGIN SELECT RAISE(ABORT, 'dziennik heartbeat jest tylko do dopisywania'); END;
CREATE TRIGGER IF NOT EXISTS heartbeat_no_delete BEFORE DELETE ON heartbeat
  BEGIN SELECT RAISE(ABORT, 'dziennik heartbeat jest tylko do dopisywania'); END;
CREATE TRIGGER IF NOT EXISTS service_runs_no_update BEFORE UPDATE ON service_runs
  BEGIN SELECT RAISE(ABORT, 'dziennik service_runs jest tylko do dopisywania'); END;
CREATE TRIGGER IF NOT EXISTS service_runs_no_delete BEFORE DELETE ON service_runs
  BEGIN SELECT RAISE(ABORT, 'dziennik service_runs jest tylko do dopisywania'); END;
"""

HEARTBEAT_EVERY_S = 60


def _schema(conn) -> None:
    conn.executescript(SCHEMA_SQL)


def beat(conn, component: str, status: str = "ok", detail: dict | None = None, now: float | None = None) -> None:
    _schema(conn)
    conn.execute("INSERT INTO heartbeat(ts,component,status,detail) VALUES(?,?,?,?)",
                 (int(now if now is not None else time.time()), component, status,
                  json.dumps(detail or {}, default=str)))
    conn.commit()


def heartbeat_status(conn, component: str = "service", max_age_s: float = 3 * HEARTBEAT_EVERY_S,
                     now: float | None = None) -> dict:
    _schema(conn)
    now = now if now is not None else time.time()
    r = conn.execute("SELECT ts, status FROM heartbeat WHERE component=? ORDER BY ts DESC, id DESC LIMIT 1",
                     (component,)).fetchone()
    if not r:
        return {"alive": False, "age_s": None, "status": None}
    age = now - r[0]
    return {"alive": age <= max_age_s, "age_s": age, "status": r[1]}


def uptime(conn, start: float, end: float, component: str = "service",
           max_gap_s: float = 3 * HEARTBEAT_EVERY_S) -> dict:
    """Pokrycie okresu pulsami: przerwa dłuższa niż `max_gap_s` liczy się jako niedostępność."""
    _schema(conn)
    ts = [r[0] for r in conn.execute("SELECT ts FROM heartbeat WHERE component=? AND ts BETWEEN ? AND ? ORDER BY ts",
                                     (component, start, end))]
    if not ts:
        return {"coverage": 0.0, "down_s": end - start, "gaps": [(start, end)], "beats": 0}
    pts = [start] + ts + [end]
    gaps = [(a, b) for a, b in zip(pts, pts[1:]) if b - a > max_gap_s]
    down = sum(b - a for a, b in gaps)
    return {"coverage": 1 - down / (end - start) if end > start else 1.0, "down_s": down, "gaps": gaps[:20],
            "beats": len(ts)}


def latency(conn, hours: float = 24, now: float | None = None) -> dict:
    """Opóźnienia zapytań do dostawców (z dziennika pobrań) i wiek najnowszej świecy 1h."""
    now = now if now is not None else time.time()
    since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now - hours * 3600))
    out: dict = {"providers": {}}
    rows = conn.execute("SELECT provider, status, latency_ms FROM fetch_log WHERE ts >= ?", (since,)).fetchall()
    by: dict = {}
    for p, st, ms in rows:
        by.setdefault(p, []).append((st, ms))
    for p, v in by.items():
        ms = np.array([m for s, m in v if m is not None and s == "ok"], dtype=float)
        out["providers"][p] = {"requests": len(v), "errors": sum(1 for s, _ in v if s != "ok"),
                               "p50_ms": float(np.percentile(ms, 50)) if len(ms) else None,
                               "p95_ms": float(np.percentile(ms, 95)) if len(ms) else None,
                               "max_ms": float(ms.max()) if len(ms) else None}
    last = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
    # świeca z ts = t zamyka się o t + 1h; wiek liczony od zamknięcia
    out["last_bar_close_age_s"] = None if last is None else now - (last + 3600)
    return out


# ----------------------------------------------------------------------------------------- odzyskiwanie

def _integrity_ok(path: Path) -> tuple[bool, str]:
    try:
        c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
        try:
            r = c.execute("PRAGMA integrity_check").fetchone()[0]
            c.execute("SELECT COUNT(*) FROM strategies").fetchone()
        finally:
            c.close()
        return r == "ok", r
    except sqlite3.DatabaseError as e:
        return False, f"{type(e).__name__}: {e}"


def startup_recovery(paths: Paths, now: float | None = None) -> dict:
    """Integralność bazy przy starcie; przy uszkodzeniu odtworzenie z najnowszej poprawnej kopii.
    Uszkodzony plik zostaje zachowany jako `lab.sqlite.corrupt-<czas>` (do analizy, nic nie jest kasowane)."""
    paths.ensure()
    now = now if now is not None else time.time()
    out: dict = {"db_exists": paths.db.exists()}
    if not paths.db.exists():
        out["action"] = "none"
        return out
    ok, msg = _integrity_ok(paths.db)
    out["integrity"] = msg
    if ok:
        out["action"] = "none"
    else:
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(now))
        kept = paths.db.with_name(f"lab.sqlite.corrupt-{stamp}")
        paths.db.rename(kept)
        for suf in ("-wal", "-shm"):
            side = paths.db.with_name(paths.db.name + suf)
            if side.exists():
                side.rename(kept.with_name(kept.name + suf))
        out["corrupt_kept_as"] = kept.name
        restored = None
        for gz in sorted(paths.backups.glob("*.sqlite.gz"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                v = health.verify_backup(gz)
            except (OSError, EOFError, ValueError, KeyError, sqlite3.DatabaseError) as e:  # manifest, gzip
                v = {"ok": False, "error": str(e)}
            out.setdefault("checked_backups", []).append({"file": gz.name, "ok": v.get("ok")})
            if v.get("ok"):
                health.restore(gz, paths.db)
                restored = gz.name
                break
        out["restored_from"] = restored
        out["action"] = "restored" if restored else "no_valid_backup"
        conn = db.connect(paths.db)
        db.incident(conn, "db_corrupt", "high", {"integrity": msg, "kept": kept.name, "restored_from": restored},
                    cause="uszkodzona baza przy starcie usługi",
                    resolution=("odtworzenie z kopii" if restored else "brak poprawnej kopii — nowa pusta baza")
                    + "; handel wstrzymany do decyzji człowieka")
        # V2-I3: po odtworzeniu (utrata do 24 h dziennika) albo starcie od pustej bazy handel jest wstrzymany —
        # stan portfeli nie odpowiada historii; wznowienie wyłącznie przez człowieka (`resume`)
        db.set_control(conn, "halt", "1")
        db.set_control(conn, "halt_reason", "usługa: baza odtworzona z kopii" if restored else
                       "usługa: brak poprawnej kopii — nowa pusta baza")
        conn.close()
    conn = db.connect(paths.db)
    chain = auditor.check_chain(conn)
    out["hash_chain_ok"] = not chain
    if chain:
        db.set_control(conn, "halt", "1")
        db.set_control(conn, "halt_reason", "usługa: zerwany łańcuch skrótów przy starcie")
        db.incident(conn, "audit_hash_chain", "high", {"detail": chain[:5]}, cause="start usługi",
                    resolution="handel papierowy wstrzymany do wyjaśnienia")
    conn.close()
    return out


# ----------------------------------------------------------------------------------------- stan zdrowia

def health_report(paths: Paths, now: float | None = None, max_bar_age_h: float = 3.0,
                  max_heartbeat_age_s: float = 3 * HEARTBEAT_EVERY_S, require_service: bool = True) -> dict:
    now = now if now is not None else time.time()
    checks: dict = {}
    if not paths.db.exists():
        return {"ok": False, "checks": {"db": "brak bazy"}}
    ok_db, msg = _integrity_ok(paths.db)
    checks["db_integrity"] = msg
    conn = db.connect(paths.db, readonly=True)
    try:
        try:
            hb = heartbeat_status(conn, max_age_s=max_heartbeat_age_s, now=now)
        except sqlite3.OperationalError:
            hb = {"alive": False, "age_s": None, "status": None}
        checks["heartbeat"] = hb
        lat = latency(conn, hours=24, now=now)
        checks["last_bar_close_age_h"] = None if lat["last_bar_close_age_s"] is None else \
            round(lat["last_bar_close_age_s"] / 3600, 2)
        checks["halt"] = db.get_control(conn, "halt", "0")
        sm = health.system_metrics(paths.base)
        checks["disk_free_gb"] = sm.get("disk_free_gb")
    finally:
        conn.close()
    problems = []
    if not ok_db:
        problems.append("baza: " + msg)
    if require_service and not hb["alive"]:
        problems.append("brak pulsu usługi" if hb["age_s"] is None else f"puls sprzed {hb['age_s']:.0f} s")
    age = checks["last_bar_close_age_h"]
    if age is None or age > max_bar_age_h:
        problems.append(f"dane nieświeże: ostatnia świeca zamknięta {age} h temu")
    if checks["halt"] == "1":
        problems.append("handel papierowy wstrzymany przez audyt")
    if checks["disk_free_gb"] is not None and checks["disk_free_gb"] < 1:
        problems.append("mało miejsca na dysku")
    return {"ok": not problems, "problems": problems, "checks": checks}


# ----------------------------------------------------------------------------------------- pętla usługi

def subprocess_cycle(paths: Paths, timeout_s: float, args: list[str] | None = None,
                     cmd: list[str] | None = None) -> dict:
    """Cykl godzinowy w osobnym procesie. Po przekroczeniu limitu proces jest zabijany — w przeciwieństwie do
    wątku nie zostaje w tle i nie pisze równolegle do bazy z następnym cyklem."""
    cmd = cmd or [sys.executable, "-m", "quant_lab", "--home", str(paths.base), "hourly"] + \
        (args or ["--extras", "--news"])
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        raise health.TimeoutExpired(f"cykl przekroczył {timeout_s:.0f} s i został zatrzymany")
    if p.returncode != 0:
        raise RuntimeError(f"cykl zakończony kodem {p.returncode}: {p.stderr[-500:]}")
    return {"duration_s": time.time() - t0, "stdout_tail": p.stdout[-300:]}


def _safe(conn, fn, tries: int = 5, wait_s: float = 2.0) -> bool:
    """V2-I5: zapis diagnostyczny usługi (puls, przebieg, incydent) nie może jej zakończyć — chwilowa blokada
    SQLite (inny zapisujący) jest ponawiana, a trwały błąd zostaje w logu, bez przerwania pętli."""
    for k in range(tries):
        try:
            fn()
            return True
        except sqlite3.OperationalError as e:
            if conn.in_transaction:
                conn.rollback()
            if k == tries - 1:
                log.warning("zapis usługi nieudany po %d próbach: %s", tries, e)
                return False
            time.sleep(wait_s * (k + 1))
    return False


def _safe_beat(conn, component, status="ok", detail=None, now=None) -> bool:
    return _safe(conn, lambda: beat(conn, component, status, detail, now), wait_s=0.01)


def safe_restore(paths: Paths, gz: Path, now: float | None = None) -> dict:
    """V2-I2/I3: odtworzenie bazy z kopii. Odmowa, gdy usługa żyje (świeży puls bez „stop” albo trwający cykl
    `run.lock`) — działające połączenie pisałoby do usuniętego pliku. Kopia bezpieczeństwa bieżącej bazy przez
    API kopii SQLite (razem z zatwierdzonymi danymi z WAL). Po odtworzeniu handel wstrzymany."""
    now = now if now is not None else time.time()
    if (paths.base / "run.lock").exists():
        raise RuntimeError("trwa cykl (run.lock) — zatrzymaj usługę przed odtworzeniem")
    if paths.db.exists():
        c = db.connect(paths.db)
        try:
            hb = heartbeat_status(c, now=now)
        finally:
            c.close()
        if hb["alive"] and hb["status"] != "stop":
            raise RuntimeError(f"usługa działa (puls sprzed {hb['age_s']:.0f} s) — zatrzymaj ją przed odtworzeniem")
    res = health.restore(gz, paths.db)
    conn = db.connect(paths.db)
    db.set_control(conn, "halt", "1")
    db.set_control(conn, "halt_reason", f"usługa: baza odtworzona z kopii {Path(gz).name}")
    db.incident(conn, "db_restore", "high", {"backup": Path(gz).name, "safety_copy": res.get("safety_copy")},
                cause="ręczne odtworzenie z kopii", resolution="handel wstrzymany do decyzji człowieka (`resume`)")
    conn.close()
    return res


def next_run(now: float, interval_s: int, offset_s: int) -> float:
    base = (now - offset_s) // interval_s * interval_s + offset_s
    return base + interval_s if base <= now else base


def run(paths: Paths, interval_s: int = 3600, offset_s: int = 6 * 60, max_cycles: int | None = None,
        cycle=None, timeout_s: float = 50 * 60, backup_every_s: float = 24 * 3600,
        clock=time.time, sleep=time.sleep, stop: threading.Event | None = None, run_first_now: bool = True) -> dict:
    """Pętla usługi. `cycle(paths)` domyślnie uruchamia `hourly` w osobnym procesie."""
    stop = stop or threading.Event()
    cycle = cycle or (lambda p: subprocess_cycle(p, timeout_s))
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.set())
    rec = startup_recovery(paths, now=clock())
    conn = db.connect(paths.db)
    _schema(conn)
    _safe_beat(conn, "service", "start", {"pid": os.getpid(), "recovery": rec}, now=clock())
    cycles, failures, last_backup = 0, 0, 0.0
    due = clock() if run_first_now else next_run(clock(), interval_s, offset_s)
    stats = {"ok": 0, "error": 0, "recovery": rec}
    while not stop.is_set() and (max_cycles is None or cycles < max_cycles):
        now = clock()
        if now < due:
            _safe_beat(conn, "service", "idle", {"next_run_in_s": round(due - now)}, now=now)
            sleep(min(HEARTBEAT_EVERY_S, due - now))
            continue
        started = clock()
        _safe_beat(conn, "service", "cycle", {"cycle": cycles + 1}, now=started)
        try:
            res = cycle(paths)
            status, detail = "ok", {"duration_s": round(clock() - started, 2)}
            failures = 0
            stats["ok"] += 1
            if isinstance(res, dict):
                detail.update({k: v for k, v in res.items() if k in ("duration_s",)})
        except Exception as e:  # noqa: BLE001 - każdy błąd cyklu: incydent, odczekanie, kolejna próba
            failures += 1
            stats["error"] += 1
            status, detail = "error", {"error": f"{type(e).__name__}: {e}"[:500], "consecutive": failures}
            _safe(conn, lambda: db.incident(conn, "service_cycle_error", "high" if failures >= 3 else "medium",
                                            detail, cause=type(e).__name__, resolution="ponowienie po odczekaniu"))
        finished = clock()

        def _run_row():
            _schema(conn)
            conn.execute("INSERT INTO service_runs(started,finished,status,duration_s,detail) VALUES(?,?,?,?,?)",
                         (int(started), int(finished), status, finished - started, json.dumps(detail, default=str)))
            conn.commit()
        _safe(conn, _run_row)
        try:
            detail["latency"] = latency(conn, hours=1, now=finished)
        except sqlite3.Error as e:  # pragma: no cover - diagnostyka nie może zatrzymać usługi
            detail["latency_error"] = str(e)
        _safe_beat(conn, "service", status, detail, now=finished)
        cycles += 1
        if status == "ok":
            due = next_run(finished, interval_s, offset_s)
            if finished - last_backup >= backup_every_s:
                try:
                    b = health.backup(paths.db, paths.backups,
                                      label="service-" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(finished)))
                    v = health.verify_backup(paths.backups / b["file"])      # B18: kopia bez weryfikacji ≠ kopia
                    health.prune_backups(paths.backups)
                    last_backup = finished
                    beat(conn, "backup", "ok" if v["ok"] else "error", {"file": b["file"], "verify": v},
                         now=finished)
                    if not v["ok"]:
                        db.incident(conn, "backup_verify_failed", "high", v, cause="weryfikacja kopii",
                                    resolution="ponowienie przy kolejnym cyklu")
                        last_backup = 0.0
                except Exception as e:  # noqa: BLE001
                    db.incident(conn, "backup_error", "medium", {"error": str(e)[:300]}, cause=type(e).__name__,
                                resolution="ponowienie przy kolejnym cyklu")
        else:
            due = finished + min(interval_s, 60 * 2 ** min(failures, 6))
    beat(conn, "service", "stop", {"cycles": cycles}, now=clock())
    conn.close()
    stats["cycles"] = cycles
    return stats


def soak_report(conn, hours: float = 72, now: float | None = None, min_coverage: float = 0.99) -> dict:
    """Test ciągłego działania. Zaliczony WYŁĄCZNIE gdy od startu usługi rzeczywiście upłynęło `hours`
    godzin, puls pokrywa ≥ `min_coverage` okresu, żaden cykl nie zakończył się błędem i audyt jest czysty."""
    _schema(conn)
    now = now if now is not None else time.time()
    # V2-I4: próba zaczyna się od pierwszego startu usługi PO ostatnim cyklu z błędem — nieudana próba przekreśla
    # się sama, a nowa (nowe 72 h od nowego startu) może zostać zaliczona na tej samej bazie
    last_err = conn.execute("SELECT MAX(finished) FROM service_runs WHERE status='error'").fetchone()[0]
    first = conn.execute("SELECT MIN(ts) FROM heartbeat WHERE component='service' AND status='start' AND ts>?",
                         (last_err if last_err is not None else -1,)).fetchone()[0]
    if first is None:
        if last_err is not None:
            return {"passed": False, "hours_elapsed": 0.0, "hours_required": hours,
                    "status": "NIEZALICZONY: cykl zakończony błędem — wymagane nowe 72 h od nowego startu usługi"}
        return {"passed": False, "status": "nie rozpoczęty", "hours_elapsed": 0.0, "hours_required": hours}
    end = min(now, first + hours * 3600)
    elapsed_h = (now - first) / 3600
    up = uptime(conn, first, end)
    runs = conn.execute("SELECT status, COUNT(*) FROM service_runs WHERE started BETWEEN ? AND ? GROUP BY status",
                        (first, end)).fetchall()
    runs = {r[0]: r[1] for r in runs}
    restarts = conn.execute("SELECT COUNT(*) FROM heartbeat WHERE component='service' AND status='start' AND ts "
                            "BETWEEN ? AND ?", (first, end)).fetchone()[0] - 1
    # V2-I4: realna praca w oknie próby — udane cykle (≈ co godzinę), świeże świece, audyty w oknie i wszystkie czyste
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t))      # noqa: E731
    aud = conn.execute("SELECT COUNT(*), SUM(ok) FROM audit_runs WHERE ts>=? AND ts<=?",
                       (iso(first), iso(end) + "+99")).fetchone()
    n_aud, n_aud_ok = int(aud[0] or 0), int(aud[1] or 0)
    audit = conn.execute("SELECT ok FROM audit_runs WHERE ts>=? AND ts<=? ORDER BY id DESC LIMIT 1",
                         (iso(first), iso(end) + "+99")).fetchone()
    last_bar = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h' AND ts<=?", (end,)).fetchone()[0]
    bar_age_h = None if last_bar is None else (end - (last_bar + 3600)) / 3600
    min_cycles = int(math.floor(0.95 * hours))
    work = {"ok_cycles": runs.get("ok", 0), "min_ok_cycles": min_cycles, "audits_in_window": n_aud,
            "audits_failed": n_aud - n_aud_ok, "last_bar_age_h": None if bar_age_h is None else round(bar_age_h, 2)}
    work_ok = (runs.get("ok", 0) >= min_cycles and n_aud >= min_cycles and n_aud_ok == n_aud
               and bar_age_h is not None and bar_age_h <= 3.0)
    complete = elapsed_h >= hours
    ok = complete and up["coverage"] >= min_coverage and runs.get("error", 0) == 0 and bool(audit and audit[0]) \
        and work_ok
    # B19: przestój ponad limit całego okna albo cykl z błędem przesądza wynik przed końcem — nie „W TOKU”
    allowed_down = (1 - min_coverage) * hours * 3600
    doomed = up["down_s"] > allowed_down or runs.get("error", 0) > 0
    if complete:
        status = "ZALICZONY" if ok else "NIEZALICZONY"
    elif doomed:
        status = (f"NIEZALICZONY przed końcem: przestój {up['down_s']:.0f} s > dopuszczalne {allowed_down:.0f} s"
                  if up["down_s"] > allowed_down else "NIEZALICZONY przed końcem: cykl zakończony błędem") + \
                 " — wymagane nowe 72 h od nowego startu"
    else:
        status = f"W TOKU ({elapsed_h:.1f} z {hours:.0f} h) — nie może być uznany przed końcem"
    return {"passed": ok, "status": status, "started_ts": first, "hours_elapsed": round(elapsed_h, 2),
            "hours_required": hours, "coverage": up["coverage"], "down_s": up["down_s"], "gaps": up["gaps"],
            "cycles": runs, "restarts": restarts, "audit_ok": bool(audit and audit[0]), "work": work}
