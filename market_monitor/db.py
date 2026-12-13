"""Baza danych SQLite monitora rynku: notowania, sygnały, zlecenia, transakcje i saldo konta."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

DEFAULT_DB = Path(__file__).resolve().parent / "store" / "market.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS bars (
    symbol   TEXT NOT NULL,
    interval TEXT NOT NULL,
    ts       TEXT NOT NULL,          -- UTC ISO 8601
    open REAL, high REAL, low REAL, close REAL, volume REAL,
    PRIMARY KEY (symbol, interval, ts)
);
CREATE TABLE IF NOT EXISTS watchlist (
    symbol TEXT PRIMARY KEY,
    market TEXT NOT NULL,
    note   TEXT,
    added  TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS scans (
    ts      TEXT NOT NULL,
    symbol  TEXT NOT NULL,
    metrics TEXT NOT NULL,           -- JSON
    score   REAL,
    PRIMARY KEY (ts, symbol)
);
CREATE TABLE IF NOT EXISTS signals (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT NOT NULL,
    symbol  TEXT NOT NULL,
    kind    TEXT NOT NULL,
    ok      INTEGER NOT NULL,
    details TEXT                      -- JSON
);
CREATE TABLE IF NOT EXISTS orders (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    created   TEXT NOT NULL,          -- UTC, chwila decyzji
    symbol    TEXT NOT NULL,
    qty       INTEGER NOT NULL,
    trigger   REAL,                   -- kupno stop; NULL gdy wejście po rynku
    entry     REAL,                   -- cena wejścia po rynku albo rzeczywista cena kupna (already_filled=1)
    already_filled INTEGER NOT NULL DEFAULT 0 CHECK (already_filled IN (0, 1, 2)),
                                      -- 0 po rynku/trigger, 1 już kupione po entry, 2 zapis sprzed migracji
    stop      REAL NOT NULL,
    target1   REAL NOT NULL,
    target2   REAL NOT NULL,
    expires   TEXT,                   -- UTC, wygaśnięcie niewypełnionego zlecenia
    close_at  TEXT NOT NULL,          -- UTC, wymuszone zamknięcie
    fx        REAL NOT NULL DEFAULT 1.0,
    exit_fx   REAL,                   -- kurs USD/PLN użyty do zrealizowanego wyniku (1 dla GPW)
    risk_pln  REAL,                   -- zaplanowane 1R w PLN po kursie z wejścia
    r_multiple REAL,                  -- zrealizowany wynik w PLN / risk_pln
    parent_id INTEGER,                -- zlecenie warunkowe: tylko gdy rodzic skończył się stopem
    status    TEXT NOT NULL DEFAULT 'open',
    note      TEXT
);
CREATE TABLE IF NOT EXISTS fills (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    ts       TEXT NOT NULL,
    side     TEXT NOT NULL,           -- buy / sell
    qty      INTEGER NOT NULL,
    price    REAL NOT NULL,
    reason   TEXT NOT NULL,           -- entry / stop / target1 / target2 / breakeven / time
    fee      REAL NOT NULL            -- w walucie rynku
);
CREATE TABLE IF NOT EXISTS ledger (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ts       TEXT NOT NULL,
    order_id INTEGER,
    amount   REAL NOT NULL,           -- PLN, zmiana salda
    note     TEXT
);
CREATE TABLE IF NOT EXISTS news (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts     TEXT NOT NULL,
    symbol TEXT,
    title  TEXT NOT NULL,
    url    TEXT,
    source TEXT,
    UNIQUE (title, url)
);
CREATE TABLE IF NOT EXISTS journal (
    order_id       INTEGER PRIMARY KEY REFERENCES orders(id),
    rules_followed INTEGER,             -- 1 tak, 0 nie, NULL brak oceny
    emotion        TEXT,
    mistake        TEXT,
    note           TEXT,
    updated        TEXT
);
"""

START_CAPITAL = 10_000.0


def _migrate(conn: sqlite3.Connection) -> None:
    """Dopina kolumny zleceń w bazach założonych przed progiem rentowności i R."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(orders)")}
    for name, decl in (
        ("exit_fx", "REAL"),
        ("risk_pln", "REAL"),
        ("r_multiple", "REAL"),
        ("partial", "INTEGER DEFAULT 1"),
        ("variant", "TEXT"),
        ("volume_share", "REAL"),
        ("spread", "REAL NOT NULL DEFAULT 0"),
        ("delay_bars", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if name not in cols:
            conn.execute(f"ALTER TABLE orders ADD COLUMN {name} {decl}")
    if "already_filled" not in cols:
        # Migracja 2026-12-13: tryb wejścia. Stare zlecenia z `entry` liczyły wejście jako entry + poślizg
        # w chwili utworzenia — oznaczamy je trybem 2, żeby ich rozliczone wyniki się nie zmieniły.
        conn.execute("ALTER TABLE orders ADD COLUMN already_filled INTEGER NOT NULL DEFAULT 0 "
                     "CHECK (already_filled IN (0, 1, 2))")
        conn.execute("UPDATE orders SET already_filled = 2 WHERE entry IS NOT NULL")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS journal (
            order_id       INTEGER PRIMARY KEY REFERENCES orders(id),
            rules_followed INTEGER,
            emotion        TEXT,
            mistake        TEXT,
            note           TEXT,
            updated        TEXT
        );
        """
    )
    conn.commit()


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    p = Path(path) if path else DEFAULT_DB
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrate(conn)
    if conn.execute("SELECT COUNT(*) FROM ledger").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO ledger (ts, amount, note) VALUES (datetime('now'), ?, 'kapitał startowy')",
            (START_CAPITAL,),
        )
        conn.commit()
    return conn


def upsert_bars(conn: sqlite3.Connection, df: pd.DataFrame) -> int:
    """df: kolumny symbol, interval, ts, open, high, low, close, volume."""
    if df.empty:
        return 0
    rows = df[["symbol", "interval", "ts", "open", "high", "low", "close", "volume"]].itertuples(index=False)
    conn.executemany(
        "INSERT OR REPLACE INTO bars VALUES (?,?,?,?,?,?,?,?)", [tuple(r) for r in rows]
    )
    conn.commit()
    return len(df)


def load_bars(conn, symbol: str, interval: str, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    q = "SELECT ts, open, high, low, close, volume FROM bars WHERE symbol=? AND interval=?"
    args: list = [symbol, interval]
    if start:
        q += " AND ts>=?"
        args.append(start)
    if end:
        q += " AND ts<?"
        args.append(end)
    df = pd.read_sql_query(q + " ORDER BY ts", conn, params=args)
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    return df.set_index("ts")


def balance(conn) -> float:
    return float(conn.execute("SELECT COALESCE(SUM(amount),0) FROM ledger").fetchone()[0])


def upsert_journal(conn, order_id: int, **fields) -> None:
    """Zapisuje ocenę transakcji. Podane pola nadpisują, pozostałe zostają."""
    current = conn.execute("SELECT * FROM journal WHERE order_id=?", (order_id,)).fetchone()
    now = datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    if current is None:
        conn.execute(
            "INSERT INTO journal (order_id, rules_followed, emotion, mistake, note, updated) VALUES (?,?,?,?,?,?)",
            (
                order_id,
                fields.get("rules_followed"),
                fields.get("emotion"),
                fields.get("mistake"),
                fields.get("note"),
                now,
            ),
        )
    else:
        merged = {
            "rules_followed": current["rules_followed"],
            "emotion": current["emotion"],
            "mistake": current["mistake"],
            "note": current["note"],
        }
        merged.update(fields)
        conn.execute(
            "UPDATE journal SET rules_followed=?, emotion=?, mistake=?, note=?, updated=? WHERE order_id=?",
            (merged["rules_followed"], merged["emotion"], merged["mistake"], merged["note"], now, order_id),
        )
    conn.commit()


def add_signal(conn, ts: str, symbol: str, kind: str, ok: bool, details: dict) -> None:
    conn.execute(
        "INSERT INTO signals (ts, symbol, kind, ok, details) VALUES (?,?,?,?,?)",
        (ts, symbol, kind, int(ok), json.dumps(details, ensure_ascii=False, default=float)),
    )
    conn.commit()


def get_setting(conn, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return default if row is None else row[0]


def set_setting(conn, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))
    conn.commit()
