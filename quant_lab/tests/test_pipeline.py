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


def test_sync_data_watchdog_thread_uses_own_connection(tmp_path):
    from quant_lab.tests.test_data_engine import FakeProv, frame
    conn = db.connect(tmp_path / "s.sqlite")
    now = int(time.time()) // 3600 * 3600
    p = FakeProv("fake", {"BTC": frame(range(now - 48 * 3600, now, 3600))})
    out = pipeline.sync_data(conn, hourly_days=3, with_intraday=False, with_macro=False, symbols=["BTC"],
                             providers=[p])
    assert out["BTC:1h"]["provider"] == "fake" and out["_fetch_count"] == {"BTC:1h": 1}
    assert conn.execute("SELECT COUNT(*) FROM bars").fetchone()[0] == 48


def test_empty_database_is_reported_not_simulated(tmp_path):
    from quant_lab import report
    paths = Paths(tmp_path).ensure()
    s = pipeline.hourly(paths, sync=False)
    assert "error" in s and s["dashboard"]
    conn = db.connect(paths.db)
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='no_market_data'").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0] == 0
    txt = open(report.build(conn, base=tmp_path, record=False), encoding="utf-8").read()
    assert txt.count("\n## ") == 20 and "Brak danych forward" in txt
