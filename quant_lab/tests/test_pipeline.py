"""Godzinny cykl bez sieci: odzysk po przerwanym przebiegu (blokada), detektory, forward, kontrfakty,
audyt, tygodniowa ewolucja, kopia zapasowa, raport, dashboard. Drugi przebieg nie dubluje wykonań."""
import json
import time

from quant_lab import db, lab, pipeline
from quant_lab.config import Paths
from quant_lab.tests.fixtures import synthetic_panel
from quant_lab.tests.test_integration import store


def test_hourly_cycle_offline_with_restart_recovery(tmp_path):
    paths = Paths(tmp_path).ensure()
    conn = db.connect(paths.db)
    lab.init_population(conn)
    now = int(time.time()) // 3600 * 3600
    store(conn, synthetic_panel(2600, seed=5, start=now - 2600 * 3600))
    (paths.base / "run.lock").write_text(json.dumps({"pid": 1, "started": "przerwany"}))
    s = pipeline.hourly(paths, sync=False, force_report=True)
    assert s["recovered_from"] and not (paths.base / "run.lock").exists()
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='restart_recovery'").fetchone()[0] == 1
    assert s["audit"]["ok"], s["audit"]
    assert s["weekly"]["created"] > 0 and s["backup"]["ok"]
    assert s["report"] and s["dashboard"]
    assert conn.execute("SELECT COUNT(*) FROM crash_risk").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM readiness").fetchone()[0] >= 112
    n = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    s2 = pipeline.hourly(paths, sync=False)
    assert "recovered_from" not in s2 and "weekly" not in s2
    assert conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == n  # brak nowych świec → brak nowych transakcji
    assert s2["audit"]["ok"]
