"""Durable, append-only audit log for observed paper/shadow runs. No order routing."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)

class AuditLedger:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS audit (
              seq INTEGER PRIMARY KEY, event_id TEXT UNIQUE NOT NULL,
              ts TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL,
              prev_hash TEXT NOT NULL, digest TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
              BEGIN SELECT RAISE(ABORT, 'append only'); END;
            CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
              BEGIN SELECT RAISE(ABORT, 'append only'); END;
            """)
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        return db
    @staticmethod
    def digest(event_id, ts, kind, payload, previous):
        return hashlib.sha256(canonical([event_id, ts, kind, payload, previous]).encode()).hexdigest()
    def append(self, event_id, kind, data):
        payload = canonical(data)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT kind,payload,digest FROM audit WHERE event_id=?", (event_id,)).fetchone()
            if row:
                if row[:2] != (kind, payload):
                    raise ValueError("Conflicting event ID")
                return row[2]
            previous = db.execute("SELECT digest FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            previous = previous[0] if previous else "0"*64
            ts = datetime.now(timezone.utc).isoformat()
            digest = self.digest(event_id, ts, kind, payload, previous)
            db.execute("INSERT INTO audit(event_id,ts,kind,payload,prev_hash,digest) VALUES(?,?,?,?,?,?)",
                       (event_id,ts,kind,payload,previous,digest))
            return digest
    def verify(self):
        previous = "0"*64
        count = 0
        with self.connect() as db:
            for eid,ts,kind,payload,prev,digest in db.execute("SELECT event_id,ts,kind,payload,prev_hash,digest FROM audit ORDER BY seq"):
                if prev != previous or self.digest(eid,ts,kind,payload,prev) != digest:
                    raise ValueError("Audit chain broken")
                previous = digest
                count += 1
        return {"events": count, "head": previous}
