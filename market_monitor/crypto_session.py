"""Durable single-writer checkpoint for the paper session (no broker access)."""
from contextlib import contextmanager, closing
import json
import sqlite3


@contextmanager
def session_store(folder):
    """A separate SQLite write lock is released by the OS even after a crash."""
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / "session-lock.sqlite", timeout=0)) as lock:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            raise RuntimeError("Sesja PAPER jest już uruchomiona lub blokada jest niedostępna") from exc
        try:
            with closing(sqlite3.connect(folder / "session-state.sqlite")) as db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("CREATE TABLE IF NOT EXISTS checkpoint (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)")
                db.commit()
                yield SessionStore(db)
        except sqlite3.Error as exc:
            raise RuntimeError("Błąd bazy stanu PAPER; nie zeruję kapitału") from exc
        finally:
            lock.rollback()


class SessionStore:
    def __init__(self, db):
        self.db = db

    def load(self):
        row = self.db.execute("SELECT payload FROM checkpoint WHERE id=1").fetchone()
        if row is None:
            return None
        try:
            return json.loads(row[0])
        except (ValueError, TypeError) as exc:
            raise RuntimeError("Uszkodzony stan PAPER. Nie zeruję kapitału.") from exc

    def save(self, payload):
        try:
            encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False)
            with self.db:
                self.db.execute("INSERT INTO checkpoint VALUES(1, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload", (encoded,))
        except (sqlite3.Error, ValueError, TypeError) as exc:
            raise RuntimeError("Nie zapisano checkpointu PAPER; sesja zatrzymana") from exc
