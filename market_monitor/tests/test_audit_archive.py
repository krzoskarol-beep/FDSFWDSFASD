"""Niezależne archiwum dziennika obserwacji (JSONL w repozytorium). Bez sieci."""
import json
import subprocess
from pathlib import Path

import pytest

from market_monitor import forward
from market_monitor.audit_ledger import AuditLedger, read_jsonl, sync_archive, verify_jsonl

ROOT = Path(__file__).resolve().parents[2]


def _ledger(tmp_path, n=3):
    led = AuditLedger(tmp_path / "observations.sqlite")
    for i in range(n):
        led.append(str(i), "run", {"i": i})
    return led


def test_export_is_incremental_and_verifiable(tmp_path):
    led = _ledger(tmp_path)
    arch = tmp_path / "obserwacje.jsonl"
    assert led.export_jsonl(arch) == 3
    assert led.export_jsonl(arch) == 0                    # nic nowego — nic nie dopisane
    led.append("3", "run", {"i": 3})
    assert led.export_jsonl(arch) == 1
    assert verify_jsonl(arch) == led.verify()


def test_tampered_archive_detected(tmp_path):
    led = _ledger(tmp_path)
    arch = tmp_path / "obserwacje.jsonl"
    led.export_jsonl(arch)
    lines = arch.read_text().splitlines()
    e = json.loads(lines[1])
    e["payload"] = json.dumps({"i": 999})
    lines[1] = json.dumps(e)
    arch.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError):
        verify_jsonl(arch)
    with pytest.raises(ValueError):
        led.export_jsonl(arch)                            # rozjazd z bazą też wykryty


def test_restore_after_lost_database(tmp_path):
    led = _ledger(tmp_path)
    arch = tmp_path / "obserwacje.jsonl"
    led.export_jsonl(arch)
    head = led.verify()["head"]
    for p in tmp_path.glob("observations.sqlite*"):
        p.unlink()                                       # np. wyczyszczony cache CI
    info = sync_archive(tmp_path / "observations.sqlite", arch)
    assert info["head"] == head and info["events"] == 3
    restored = AuditLedger(tmp_path / "observations.sqlite")
    restored.append("4", "run", {"i": 4})                 # łańcuch biegnie dalej
    sync_archive(tmp_path / "observations.sqlite", arch)
    assert verify_jsonl(arch)["events"] == 4
    assert read_jsonl(arch)[-1]["prev_hash"] == head


def test_diverged_streams_fail_closed(tmp_path):
    arch = tmp_path / "obserwacje.jsonl"
    _ledger(tmp_path / "a").export_jsonl(arch)
    other = AuditLedger(tmp_path / "b" / "observations.sqlite")
    other.append("x", "run", {"inny": True})
    with pytest.raises(ValueError):
        other.export_jsonl(arch)


def test_ci_stream_uses_separate_files(monkeypatch, tmp_path):
    paths = {"journal": tmp_path / "journal.sqlite"}
    monkeypatch.delenv("FORWARD_AUDIT_STREAM", raising=False)
    assert [p.name for p in forward.observation_paths(paths)] == ["observations.sqlite", "obserwacje.jsonl"]
    monkeypatch.setenv("FORWARD_AUDIT_STREAM", "ci")
    assert [p.name for p in forward.observation_paths(paths)] == ["observations-ci.sqlite", "obserwacje-ci.jsonl"]


@pytest.mark.parametrize("name", ["observations.sqlite", "observations.sqlite-wal", "observations.sqlite-shm",
                                  "observations-ci.sqlite", "obserwacje-ci.jsonl"])
def test_working_files_are_gitignored(name):
    path = f"paper-trading/forward/{name}"
    r = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT)
    assert r.returncode == 0, f"{path} nie jest w .gitignore"


def test_archive_itself_is_not_ignored():
    r = subprocess.run(["git", "check-ignore", "-q", "paper-trading/forward/obserwacje.jsonl"], cwd=ROOT)
    assert r.returncode == 1


def test_control_center_reports_archive_integrity(tmp_path):
    from market_monitor import control_center
    from market_monitor.audit_ledger import AuditLedger

    led = AuditLedger(tmp_path / "observations.sqlite")
    led.append("a1", "obserwacja", {"x": 1})
    led.append("a2", "obserwacja", {"x": 2})
    led.export_jsonl(tmp_path / "obserwacje.jsonl")
    st = control_center.status(tmp_path)
    assert st["live_ready"] is False and st["mode"] == "PAPER"
    assert st["audit"]["events"] == 2 and st["archiwum"]["events"] == 2
    assert st["audit"]["head"] == st["archiwum"]["head"]
    arch = tmp_path / "obserwacje.jsonl"
    lines = [json.loads(x) for x in arch.read_text(encoding="utf-8").splitlines()]
    lines[1]["payload"] = '{"x":3}'
    arch.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    assert control_center.status(tmp_path)["archiwum"]["ok"] is False   # podmiana wykryta, panel nie ukrywa


def test_sync_empty_database_preserves_other_tables(tmp_path):
    led = _ledger(tmp_path / "source")
    archive = tmp_path / "log.jsonl"
    led.export_jsonl(archive)
    copy = AuditLedger(tmp_path / "copy.sqlite")
    with copy.connect() as conn:
        conn.execute("CREATE TABLE unrelated(n)")
        conn.execute("INSERT INTO unrelated VALUES (4)")
    sync_archive(copy.path, archive)
    with copy.connect() as conn:
        assert conn.execute("SELECT n FROM unrelated").fetchone()[0] == 4
    assert copy.verify() == led.verify()


def test_archive_accepts_missing_final_newline_and_unicode(tmp_path):
    led = _ledger(tmp_path)
    archive = tmp_path / "log.jsonl"
    led.export_jsonl(archive)
    archive.write_bytes(archive.read_bytes().rstrip(b"\n"))
    led.append("more", "run", {"note": "linia\u2028druga"})
    led.export_jsonl(archive)
    assert verify_jsonl(archive) == led.verify()


def test_panel_reports_corrupt_files_without_mutating_them(tmp_path):
    from market_monitor import control_center
    for name in ("observations.sqlite", "obserwacje.jsonl", "state.json"):
        (tmp_path / name).write_bytes(b"{}\n" if name.endswith("jsonl") else b"BAD")
    status = control_center.status(tmp_path)
    for key in ("audit", "archiwum", "forward"):
        assert status[key]["ok"] is False
    assert (tmp_path / "observations.sqlite").read_bytes() == b"BAD"


def test_database_sequence_is_checked(tmp_path):
    led = _ledger(tmp_path)
    with led.connect() as conn:
        conn.execute("DROP TRIGGER audit_no_update")
        conn.execute("UPDATE audit SET seq=7 WHERE seq=3")
    with pytest.raises(ValueError, match="numeracji"):
        led.verify()
