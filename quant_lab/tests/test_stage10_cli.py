"""Etap 10: polecenia CLI wykonane w tym samym procesie na laboratorium testowym (bez sieci).

Sprawdza, że każde polecenie operatora działa od początku do końca na tej samej bazie i zwraca wynik zgodny ze
stanem dziennika: init → forward → audit → portfolios → status → dashboard → evidence → backup → restore."""
import json
import time

import pytest

from quant_lab import cli, db
from quant_lab.tests.fixtures import synthetic_panel
from quant_lab.tests.test_stage7_portfolios import N, _new_lab


def run(capsys, home, *args):
    rc = cli.main(["--home", str(home), *args])
    out = capsys.readouterr().out
    return rc, out


def js(out):
    return json.loads(out)


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    h = tmp_path_factory.mktemp("cli")
    now = int(time.time()) // 3600 * 3600
    conn = _new_lab(h / "lab.sqlite", synthetic_panel(N, seed=11, start=now - N * 3600))
    conn.close()
    return h


def test_cli_init_is_idempotent(capsys, home):
    rc, out = run(capsys, home, "init")
    assert rc == 0 and js(out)["added"] == 0            # laboratorium już istnieje: nic nie dopisano, nic nie skasowano


def test_cli_forward_audit_portfolios_status(capsys, home):
    rc, out = run(capsys, home, "forward")
    assert rc == 0
    fw = js(out)
    assert fw
    rc, out = run(capsys, home, "audit")
    aud = js(out)
    assert rc == 0 and aud["ok"], aud
    rc, out = run(capsys, home, "portfolios")
    ps = js(out)
    assert ps["ok"] and ps["active"] == {"main": 12, "lab": 100} and ps["initial_total"] == 672_000
    rc, out = run(capsys, home, "status")
    st = js(out)
    assert st["strategies"]["main:active"] == 12 and st["strategies"]["lab:active"] == 100
    assert st["fills"] > 0 and st["halt"] == "0"
    conn = db.connect(home / "lab.sqlite")
    assert st["fills"] == conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]


def test_cli_dashboard_and_evidence_from_real_journal(capsys, home):
    rc, out = run(capsys, home, "dashboard")
    assert rc == 0 and out.strip().endswith("dashboard.html")
    assert 'id="ranking"' in (home / "dashboard.html").read_text(encoding="utf-8")
    rc, out = run(capsys, home, "evidence", "--out", str(home / "dowody.md"))
    text = (home / "dowody.md").read_text(encoding="utf-8")
    assert rc == 0 and "Dowody działania" in text
    conn = db.connect(home / "lab.sqlite")
    n_fills = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    assert str(n_fills) in text                          # liczby pochodzą z zapytań na bazie


def test_evidence_says_missing_instead_of_inventing(tmp_path):
    from quant_lab import evidence
    conn = db.connect(tmp_path / "e.sqlite")
    text = evidence.export(conn, tmp_path / "d.md").read_text(encoding="utf-8")
    assert "BRAK zapisów." in text


def test_cli_backup_restore_roundtrip(capsys, home):
    rc, out = run(capsys, home, "backup")
    rep = js(out)
    assert rc == 0 and rep["verify"]["ok"], rep
    conn = db.connect(home / "lab.sqlite")
    before = conn.execute("SELECT COUNT(*), MAX(seq) FROM fills").fetchone()
    conn.close()
    rc, out = run(capsys, home, "restore", str(home / "backups" / rep["manifest"]["file"]))
    assert rc == 0
    conn = db.connect(home / "lab.sqlite")
    assert conn.execute("SELECT COUNT(*), MAX(seq) FROM fills").fetchone() == before
    assert not __import__("quant_lab").auditor.check_chain(conn)


def test_cli_soak_and_readiness(capsys, home):
    rc, out = run(capsys, home, "soak")
    assert rc == 0 and js(out)["passed"] is False
    rc, out = run(capsys, home, "readiness", "--limit", "5")
    assert rc == 0 and len(js(out)) == 5


def test_cli_healthcheck_fails_without_service(capsys, home):
    rc, out = run(capsys, home, "healthcheck")
    assert rc == 1 and js(out)["ok"] is False
