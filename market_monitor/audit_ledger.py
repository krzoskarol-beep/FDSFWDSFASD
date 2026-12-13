"""Trwały dziennik obserwacji przebiegów papierowych (tylko dopisywanie, łańcuch skrótów SHA-256). Bez zleceń.

Baza SQLite (`observations.sqlite`) jest roboczą kopią i nie trafia do repozytorium (.gitignore, razem z plikami
-wal i -shm). Niezależne archiwum to plik tekstowy JSONL (`obserwacje.jsonl`) zapisywany w repozytorium po każdym
przebiegu: jedna linia na zdarzenie, z tym samym łańcuchem skrótów. Plik da się sprawdzić bez bazy
(`verify_jsonl`), a gdy baza zginie (np. wyczyszczony cache GitHub Actions), odtworzyć ją z archiwum
(`restore_from_jsonl`) — łańcuch biegnie dalej bez przerwy.
"""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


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
        with self.connect() as db:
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
        with self.connect() as db:
            return db.execute(
                "SELECT seq,event_id,ts,kind,payload,prev_hash,digest FROM audit ORDER BY seq").fetchall()

    def verify(self):
        return _verify_rows(self.rows())

    # ------------------------------------------------------------ niezależne archiwum (JSONL w repozytorium)

    def export_jsonl(self, path) -> int:
        """Dopisuje do archiwum zdarzenia, których jeszcze w nim nie ma. Zwraca liczbę dopisanych linii.
        Archiwum i baza muszą mieć wspólny początek łańcucha — inaczej błąd (nic nie jest nadpisywane)."""
        path = Path(path)
        archived = read_jsonl(path)
        verify_jsonl(path)                         # zmienione archiwum nie dostanie nowych linii
        rows = self.rows()
        _verify_rows(rows)
        if len(archived) > len(rows):
            raise ValueError("Archiwum ma więcej zdarzeń niż baza — odtwórz bazę z archiwum (restore_from_jsonl)")
        for a, r in zip(archived, rows):
            if (a["seq"], a["digest"]) != (r[0], r[6]):
                raise ValueError(f"Archiwum i baza rozjeżdżają się przy zdarzeniu {a['seq']}")
        new = rows[len(archived):]
        if new:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                for r in new:
                    f.write(canonical(_row_dict(r)) + "\n")
        return len(new)

    @classmethod
    def restore_from_jsonl(cls, jsonl, db_path) -> "AuditLedger":
        """Odtwarza bazę z archiwum (tylko gdy bazy nie ma albo jest pusta). Sprawdza łańcuch przed zapisem."""
        events = read_jsonl(jsonl)
        verify_jsonl(jsonl)
        ledger = cls(db_path)
        if ledger.rows():
            raise ValueError("Baza nie jest pusta — odtwarzanie przerwane")
        with ledger.connect() as db:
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
    for r in rows:
        e = _row_dict(r) if not isinstance(r, dict) else r
        if e["prev_hash"] != previous or AuditLedger.digest(
                e["event_id"], e["ts"], e["kind"], e["payload"], e["prev_hash"]) != e["digest"]:
            raise ValueError(f"Łańcuch dziennika przerwany przy zdarzeniu {e['seq']}")
        previous = e["digest"]
    return {"events": len(rows), "head": previous}


def read_jsonl(path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_jsonl(path):
    """Sprawdza archiwum bez bazy: kolejne numery i łańcuch skrótów."""
    events = read_jsonl(path)
    for i, e in enumerate(events, 1):
        if e["seq"] != i:
            raise ValueError(f"Luka w numeracji archiwum przy linii {i}")
    return _verify_rows(events)


def sync_archive(db_path, jsonl) -> dict:
    """Przed przebiegiem: gdy bazy brak, a archiwum jest — odtwórz. Po przebiegu: dopisz nowe zdarzenia."""
    db_path, jsonl = Path(db_path), Path(jsonl)
    if not db_path.exists() and read_jsonl(jsonl):
        AuditLedger.restore_from_jsonl(jsonl, db_path)
    ledger = AuditLedger(db_path)
    if read_jsonl(jsonl) and not ledger.rows():
        db_path.unlink()
        for suffix in ("-wal", "-shm"):
            Path(str(db_path) + suffix).unlink(missing_ok=True)
        ledger = AuditLedger.restore_from_jsonl(jsonl, db_path)
    added = ledger.export_jsonl(jsonl)
    return {**ledger.verify(), "added": added}


if __name__ == "__main__":
    import sys
    target = sys.argv[1] if len(sys.argv) > 1 else "paper-trading/forward/obserwacje.jsonl"
    print(verify_jsonl(target))
