import sqlite3
import pytest
from market_monitor.audit_ledger import AuditLedger

def test_restart_and_duplicate(tmp_path):
    path = tmp_path / "audit.sqlite"
    a = AuditLedger(path)
    first = a.append("1", "run", {"value": 1})
    b = AuditLedger(path)
    assert b.append("1", "run", {"value": 1}) == first
    b.append("2", "run", {"value": 2})
    assert b.verify()["events"] == 2
    with pytest.raises(ValueError):
        b.append("1", "run", {"value": 3})

def test_no_mutation(tmp_path):
    a = AuditLedger(tmp_path / "audit.sqlite")
    a.append("1", "run", {})
    with a.connect() as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM audit")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE audit SET kind='other'")
    assert a.verify()["events"] == 1
