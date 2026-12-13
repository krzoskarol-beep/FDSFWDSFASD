"""Trwały dziennik obserwacji przebiegów papierowych (tylko dopisywanie, łańcuch skrótów SHA-256). Bez zleceń.

Baza SQLite (`observations.sqlite`) jest roboczą kopią i nie trafia do repozytorium (.gitignore, razem z plikami
-wal i -shm). Niezależne archiwum to plik tekstowy JSONL (`obserwacje.jsonl`) zapisywany w repozytorium po każdym
przebiegu: jedna linia na zdarzenie, z tym samym łańcuchem skrótów. Plik da się sprawdzić bez bazy
(`verify_jsonl`), a gdy baza zginie (np. wyczyszczony cache GitHub Actions), odtworzyć ją z archiwum
(`restore_from_jsonl`) — łańcuch biegnie dalej bez przerwy.
"""
import hashlib
import json
import os
from contextlib import closing
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SELECT_ROWS = "SELECT seq,event_id,ts,kind,payload,prev_hash,digest FROM audit ORDER BY seq"
GENESIS = "0" * 64


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


class AuditLedger:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS audit (
              seq INTEGER PRIMARY KEY, event_id TEXT UNIQUE NOT NULL,
              ts TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL,
              prev_hash TEXT NOT NULL, digest TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
              BEGIN SELECT RAISE(ABORT, 'tylko dopisywanie'); END;
            CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
              BEGIN SELECT RAISE(ABORT, 'tylko dopisywanie'); END;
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
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT kind,payload,digest FROM audit WHERE event_id=?", (event_id,)).fetchone()
            if row:
                if row[:2] != (kind, payload):
                    raise ValueError("Sprzeczne zdarzenie o tym samym identyfikatorze")
                return row[2]
            previous = db.execute("SELECT digest FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            previous = previous[0] if previous else GENESIS
            ts = datetime.now(timezone.utc).isoformat()
            digest = self.digest(event_id, ts, kind, payload, previous)
            db.execute("INSERT INTO audit(event_id,ts,kind,payload,prev_hash,digest) VALUES(?,?,?,?,?,?)",
                       (event_id, ts, kind, payload, previous, digest))
            return digest

    def rows(self):
        with closing(self.connect()) as db:
            return db.execute(SELECT_ROWS).fetchall()

    @staticmethod
    def verify_file(path):
        """Panel nie zakłada tabel, nie naprawia bazy i nie zmienia trybu dziennika SQLite."""
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return _verify_rows(db.execute(SELECT_ROWS).fetchall())

    def verify(self):
        return _verify_rows(self.rows())

    # ------------------------------------------------------------ niezależne archiwum (JSONL w repozytorium)

    def export_jsonl(self, path) -> int:
        """Dopisuje do archiwum zdarzenia, których jeszcze w nim nie ma. Zwraca liczbę dopisanych linii.
        Archiwum i baza muszą mieć wspólny początek łańcucha — inaczej błąd (nic nie jest nadpisywane)."""
        path = Path(path)
        # Tylko jeden eksporter do tego samego archiwum naraz, także przy dwóch procesach.
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            archived = read_jsonl(path)
            _verify_rows(archived)
            rows = db.execute(SELECT_ROWS).fetchall()
            _verify_rows(rows)
            if len(archived) > len(rows):
                raise ValueError("Archiwum ma więcej zdarzeń niż baza — odtwórz bazę z archiwum")
            for a, r in zip(archived, rows):
                if a["digest"] != r[6]:
                    raise ValueError(f"Archiwum i baza rozjeżdżają się przy zdarzeniu {a['seq']}")
            new = rows[len(archived):]
            if new:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a+b") as f:
                    if f.tell():
                        f.seek(-1, os.SEEK_END)
                        if f.read(1) != b"\n":
                            f.write(b"\n")
                    for r in new:
                        f.write((canonical(_row_dict(r)) + "\n").encode("utf-8"))
                    f.flush()
                    os.fsync(f.fileno())
            return len(new)

    @classmethod
    def restore_from_jsonl(cls, jsonl, db_path) -> "AuditLedger":
        """Odtwarza bazę z archiwum (tylko gdy bazy nie ma albo jest pusta). Sprawdza łańcuch przed zapisem."""
        events = read_jsonl(jsonl)
        _verify_rows(events)
        ledger = cls(db_path)
        with closing(ledger.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM audit LIMIT 1").fetchone():
                raise ValueError("Baza nie jest pusta — odtwarzanie przerwane")
            db.executemany(
                "INSERT INTO audit(seq,event_id,ts,kind,payload,prev_hash,digest) VALUES(?,?,?,?,?,?,?)",
                [(e["seq"], e["event_id"], e["ts"], e["kind"], e["payload"], e["prev_hash"], e["digest"])
                 for e in events])
        ledger.verify()
        return ledger


def _row_dict(r):
    return dict(zip(("seq", "event_id", "ts", "kind", "payload", "prev_hash", "digest"), r))


def _verify_rows(rows):
    previous = GENESIS
    seen = set()
    for i, r in enumerate(rows, 1):
        e = _row_dict(r) if isinstance(r, tuple) else r
        if not isinstance(e, dict) or type(e.get("seq")) is not int or e["seq"] != i:
            raise ValueError(f"Luka w numeracji dziennika przy linii {i}")
        if not all(isinstance(e.get(k), str) for k in ("event_id", "ts", "kind", "payload", "prev_hash", "digest")):
            raise ValueError(f"Nieprawidłowa struktura zdarzenia {i}")
        if e["event_id"] in seen:
            raise ValueError(f"Powtórzony identyfikator zdarzenia {i}")
        seen.add(e["event_id"])
        if e["prev_hash"] != previous or AuditLedger.digest(
                e["event_id"], e["ts"], e["kind"], e["payload"], e["prev_hash"]) != e["digest"]:
            raise ValueError(f"Łańcuch dziennika przerwany przy zdarzeniu {e['seq']}")
        previous = e["digest"]
    return {"events": len(rows), "head": previous}


def read_jsonl(path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def verify_jsonl(path):
    """Sprawdza archiwum bez bazy: kolejne numery i łańcuch skrótów."""
    if not Path(path).is_file():
        raise ValueError(f"Brak archiwum {path}")
    return _verify_rows(read_jsonl(path))


def sync_archive(db_path, jsonl) -> dict:
    """Odtwórz pusty dziennik bez usuwania pliku bazy lub jego pozostałych tabel."""
    ledger = AuditLedger(db_path)
    if not ledger.rows() and Path(jsonl).is_file():
        ledger = AuditLedger.restore_from_jsonl(jsonl, db_path)
    added = ledger.export_jsonl(jsonl)
    return {**ledger.verify(), "added": added}


if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "paper-trading/forward/obserwacje.jsonl"
    print(verify_jsonl(target))
