"""Automatyczna diagnostyka i naprawa (rozdz. 35).

- monitorowanie CPU, RAM, dysku i wzrostu pamięci procesu (wykrywanie wycieków),
- strażnik (watchdog): zadanie z limitem czasu jest przerywane i uruchamiane ponownie,
- kopie zapasowe SQLite (API backup), weryfikacja (integrity_check, skrót, liczby wierszy) i próba odtworzenia,
- ponowne połączenia i przełączanie źródeł danych: market_data (ponawianie z opóźnieniem, failover),
- uzupełnianie brakujących świec i kolejność danych: market_data.sync, trades_to_bars,
- wykrywanie zmian formatów API: market_data.SchemaChanged,
- rollback modelu: ml.rollback.
Naprawy operacyjne są automatyczne. Zmiany KODU proponowane przez AI wymagają osobnej gałęzi, testów,
audytu i akceptacji człowieka (GUARDRAILS.md); limitów ryzyka nie wolno luzować (guard.py).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import time
from pathlib import Path

from . import db


def system_metrics(path: str | Path = ".") -> dict:
    out = {}
    try:
        with open("/proc/loadavg") as f:
            out["load1"] = float(f.read().split()[0])
        out["cpus"] = os.cpu_count()
        mem = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":")
                mem[k] = int(v.split()[0]) * 1024
        out["ram_total_mb"] = mem["MemTotal"] / 2 ** 20
        out["ram_available_mb"] = mem.get("MemAvailable", mem["MemFree"]) / 2 ** 20
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS"):
                    out["process_rss_mb"] = int(line.split()[1]) / 1024
    except OSError:
        pass
    du = shutil.disk_usage(path)
    out["disk_free_gb"] = du.free / 2 ** 30
    out["disk_used_pct"] = 100 * du.used / du.total
    return out


def check_resources(conn, base: Path, rss_growth_mb: float = 500) -> dict:
    m = system_metrics(base)
    issues = []
    if m.get("ram_available_mb", 1e9) < 300:
        issues.append("mało wolnej pamięci RAM")
    if m["disk_free_gb"] < 1:
        issues.append("mało miejsca na dysku")
    if m.get("load1", 0) > 4 * (m.get("cpus") or 1):
        issues.append("przeciążony procesor")
    prev = [json.loads(r[0]).get("process_rss_mb") for r in conn.execute(
        "SELECT detail FROM health WHERE component='resources' ORDER BY id DESC LIMIT 10")]
    prev = [p for p in prev if p]
    if prev and m.get("process_rss_mb") and m["process_rss_mb"] - min(prev) > rss_growth_mb:
        issues.append("możliwy wyciek pamięci: RSS rośnie między przebiegami")
    m["issues"] = issues
    db.health(conn, "resources", "ok" if not issues else "warning", m)
    return m


class TimeoutExpired(RuntimeError):
    pass


def watchdog(fn, timeout_s: float, retries: int = 1, conn=None, name: str = "task", *args, **kwargs):
    """Uruchamia zadanie w wątku z limitem czasu; zawieszone zadanie jest porzucane i uruchamiane ponownie."""
    last = None
    for attempt in range(retries + 1):
        box: dict = {}

        def target():
            try:
                box["result"] = fn(*args, **kwargs)
            except Exception as e:  # noqa: BLE001
                box["error"] = e
        th = threading.Thread(target=target, daemon=True)
        th.start()
        th.join(timeout_s)
        if th.is_alive():
            last = TimeoutExpired(f"{name}: przekroczony limit {timeout_s}s (próba {attempt + 1})")
            if conn is not None:
                db.incident(conn, "hung_task", "medium", {"task": name, "attempt": attempt + 1},
                            cause="zadanie zawieszone", resolution="restart zadania")
            continue
        if "error" in box:
            last = box["error"]
            if conn is not None:
                db.incident(conn, "task_error", "medium", {"task": name, "error": str(last)[:300]},
                            cause=type(last).__name__, resolution="ponowienie")
            continue
        return box.get("result")
    raise last  # type: ignore[misc]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def table_counts(path: Path) -> dict:
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
           for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    c.close()
    return out


def backup(src: Path, dest_dir: Path, label: str | None = None) -> dict:
    dest_dir.mkdir(parents=True, exist_ok=True)
    label = label or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    dst = dest_dir / f"{src.stem}-{label}.sqlite"
    s = sqlite3.connect(src)
    d = sqlite3.connect(dst)
    s.backup(d)
    d.close()
    s.close()
    gz = dst.with_suffix(".sqlite.gz")
    with open(dst, "rb") as fi, gzip.open(gz, "wb", compresslevel=6) as fo:
        shutil.copyfileobj(fi, fo)
    manifest = {"source": str(src), "file": gz.name, "sha256_gz": sha256_file(gz), "sha256_db": sha256_file(dst),
                "counts": table_counts(dst), "created": db.now_iso()}
    dst.unlink()
    (dest_dir / (gz.name + ".json")).write_text(json.dumps(manifest, indent=1))
    return manifest


def verify_backup(gz: Path, restore_to: Path | None = None) -> dict:
    """Weryfikacja kopii: skrót pliku, rozpakowanie, PRAGMA integrity_check, zgodność liczby wierszy."""
    man = json.loads((gz.parent / (gz.name + ".json")).read_text())
    res = {"file": gz.name, "sha256_ok": sha256_file(gz) == man["sha256_gz"]}
    tmp = restore_to or gz.with_suffix("").with_suffix(".restore-test.sqlite")
    with gzip.open(gz, "rb") as fi, open(tmp, "wb") as fo:
        shutil.copyfileobj(fi, fo)
    res["db_sha256_ok"] = sha256_file(tmp) == man["sha256_db"]
    c = sqlite3.connect(tmp)
    res["integrity"] = c.execute("PRAGMA integrity_check").fetchone()[0]
    c.close()
    counts = table_counts(tmp)
    res["counts_ok"] = counts == man["counts"]
    res["rows"] = sum(counts.values())
    res["ok"] = res["sha256_ok"] and res["db_sha256_ok"] and res["integrity"] == "ok" and res["counts_ok"]
    if restore_to is None:
        tmp.unlink()
    return res


def restore(gz: Path, target: Path) -> dict:
    """Odtworzenie bazy z kopii (po weryfikacji). Bieżący plik zachowany jako .before-restore — przez API kopii
    SQLite, więc z zatwierdzonymi danymi z pliku WAL (V2-I2; samo kopiowanie pliku głównego je gubiło)."""
    safety = None
    if target.exists():
        safety = target.with_suffix(".before-restore.sqlite")
        s, d = sqlite3.connect(target), sqlite3.connect(safety)
        try:
            s.backup(d)
        finally:
            d.close()
            s.close()
    tmp = target.with_suffix(".restoring.sqlite")
    res = verify_backup(gz, restore_to=tmp)
    if not res["ok"]:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"kopia nie przeszła weryfikacji: {res}")
    for ext in ("-wal", "-shm"):
        Path(str(target) + ext).unlink(missing_ok=True)
    os.replace(tmp, target)
    return res | {"safety_copy": str(safety) if safety else None}


def prune_backups(dest_dir: Path, keep: int = 14) -> int:
    files = sorted(dest_dir.glob("*.sqlite.gz"))
    n = 0
    for f in files[:-keep]:
        f.unlink()
        Path(str(f) + ".json").unlink(missing_ok=True)
        n += 1
    return n


def provider_health(conn, hours: int = 24) -> dict:
    rows = conn.execute("SELECT provider, status, COUNT(*) n, AVG(latency_ms) lat FROM fetch_log WHERE ts >= "
                        "datetime('now', ?) GROUP BY provider, status", (f"-{hours} hours",)).fetchall()
    out: dict = {}
    for r in rows:
        out.setdefault(r["provider"], {})[r["status"]] = {"n": r["n"], "avg_latency_ms": round(r["lat"] or 0, 1)}
    return out
