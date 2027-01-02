"""Baza laboratorium (SQLite). Dzienniki (decyzje, zlecenia, wykonania, incydenty, zmiany parametrów)
są tylko do dopisywania: wyzwalacze odrzucają UPDATE i DELETE, a każdy wpis wykonania ma skrót łańcucha
SHA-256 poprzedniego wpisu. Tabele stanu (pozycje, kapitał) są pochodne i można je odtworzyć z dziennika.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS bars(
  symbol TEXT, interval TEXT, ts INTEGER, open REAL, high REAL, low REAL, close REAL, volume REAL,
  taker_buy REAL, source TEXT, ingested_at TEXT, PRIMARY KEY(symbol, interval, ts));
CREATE TABLE IF NOT EXISTS fetch_log(
  id INTEGER PRIMARY KEY, ts TEXT, provider TEXT, symbol TEXT, interval TEXT, rows INTEGER, status TEXT,
  latency_ms REAL, message TEXT);
CREATE TABLE IF NOT EXISTS ws_messages(
  id INTEGER PRIMARY KEY, received_at TEXT, provider TEXT, stream TEXT, event_ts INTEGER, payload TEXT);
CREATE TABLE IF NOT EXISTS book_snapshots(
  id INTEGER PRIMARY KEY, ts INTEGER, symbol TEXT, source TEXT, bid REAL, ask REAL,
  bid_depth_usd REAL, ask_depth_usd REAL, levels INTEGER);
CREATE TABLE IF NOT EXISTS derivatives(
  ts INTEGER, symbol TEXT, source TEXT, funding_rate REAL, open_interest REAL, long_liq_usd REAL,
  short_liq_usd REAL, PRIMARY KEY(ts, symbol, source));

CREATE TABLE IF NOT EXISTS strategies(
  strategy_id TEXT PRIMARY KEY, slot INTEGER, family TEXT, version INTEGER, parent_ids TEXT, origin TEXT,
  params TEXT, risk TEXT, created_at TEXT, status TEXT, level INTEGER DEFAULT 0, retired_at TEXT,
  capital REAL, generation INTEGER DEFAULT 0, kind TEXT DEFAULT 'lab');
CREATE TABLE IF NOT EXISTS param_changes(
  id INTEGER PRIMARY KEY, ts TEXT, strategy_id TEXT, parent_id TEXT, operation TEXT, field TEXT,
  old_value TEXT, new_value TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS decisions(
  decision_id TEXT PRIMARY KEY, ts INTEGER, created_at TEXT, strategy_id TEXT, symbol TEXT, action TEXT,
  target_weight REAL, reason TEXT, snapshot TEXT, snapshot_sha256 TEXT, model_version TEXT, config_sha256 TEXT);
CREATE TABLE IF NOT EXISTS orders(
  order_id TEXT PRIMARY KEY, decision_id TEXT, strategy_id TEXT, ts INTEGER, symbol TEXT, side TEXT,
  qty REAL, kind TEXT, limit_price REAL, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS fills(
  fill_id TEXT PRIMARY KEY, seq INTEGER UNIQUE, order_id TEXT, decision_id TEXT, strategy_id TEXT, ts INTEGER,
  symbol TEXT, side TEXT, qty REAL, price REAL, ref_price REAL, fee REAL, slippage_cost REAL, partial INTEGER,
  reason TEXT, prev_hash TEXT, hash TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS positions(
  strategy_id TEXT, symbol TEXT, qty REAL, avg_price REAL, stop REAL, trail_high REAL, opened_ts INTEGER,
  PRIMARY KEY(strategy_id, symbol));
CREATE TABLE IF NOT EXISTS accounts(
  strategy_id TEXT PRIMARY KEY, cash REAL, initial REAL, fees REAL, slippage REAL, equity REAL,
  peak_equity REAL, last_ts INTEGER, halted INTEGER DEFAULT 0, stress_equity REAL);
CREATE TABLE IF NOT EXISTS equity(
  strategy_id TEXT, ts INTEGER, equity REAL, cash REAL, exposure REAL, stress_equity REAL,
  PRIMARY KEY(strategy_id, ts));
CREATE TABLE IF NOT EXISTS metrics(
  strategy_id TEXT, asof INTEGER, phase TEXT, data TEXT, PRIMARY KEY(strategy_id, asof, phase));
CREATE TABLE IF NOT EXISTS rankings(
  id INTEGER PRIMARY KEY, week TEXT, strategy_id TEXT, rank INTEGER, score REAL, components TEXT,
  eligible INTEGER, action TEXT, dsr REAL);
CREATE TABLE IF NOT EXISTS protection_state(
  portfolio_id TEXT, variant TEXT, cycle INTEGER, initial REAL, peak_profit REAL, threshold REAL,
  active INTEGER, exited INTEGER, last_ts INTEGER, PRIMARY KEY(portfolio_id, variant));
CREATE TABLE IF NOT EXISTS protection_events(
  id INTEGER PRIMARY KEY, ts INTEGER, portfolio_id TEXT, variant TEXT, event TEXT, equity REAL,
  threshold REAL, exec_equity REAL, detail TEXT);
CREATE TABLE IF NOT EXISTS opportunities(
  id INTEGER PRIMARY KEY, ts INTEGER, symbol TEXT, score REAL, components TEXT, sources TEXT,
  hist_hit_rate REAL, horizon TEXT, uncertainty REAL, false_signal_risk REAL, missing TEXT,
  outcome REAL, outcome_ts INTEGER);
CREATE TABLE IF NOT EXISTS risk_scores(
  id INTEGER PRIMARY KEY, ts INTEGER, symbol TEXT, score REAL, flags TEXT, missing TEXT);
CREATE TABLE IF NOT EXISTS crash_risk(
  ts INTEGER PRIMARY KEY, score REAL, level TEXT, components TEXT, missing TEXT);
CREATE TABLE IF NOT EXISTS macro_state(
  ts INTEGER PRIMARY KEY, regime TEXT, risk_appetite REAL, data TEXT);
CREATE TABLE IF NOT EXISTS news(
  news_id TEXT PRIMARY KEY, source TEXT, url TEXT, title TEXT, published_at TEXT, detected_at TEXT,
  credibility REAL, category TEXT, assets TEXT, sentiment REAL, novelty REAL, already_priced REAL);
CREATE TABLE IF NOT EXISTS news_impact(
  news_id TEXT, symbol TEXT, horizon TEXT, ret REAL, abnormal REAL, PRIMARY KEY(news_id, symbol, horizon));
CREATE TABLE IF NOT EXISTS agent_votes(
  id INTEGER PRIMARY KEY, ts INTEGER, symbol TEXT, agent TEXT, action TEXT, confidence REAL,
  evidence TEXT, sources TEXT, risks TEXT, invalidation TEXT, outcome REAL);
CREATE TABLE IF NOT EXISTS allocations(
  id INTEGER PRIMARY KEY, ts INTEGER, method TEXT, weights TEXT, cash REAL, enb REAL, turnover REAL,
  traded INTEGER, reason TEXT);
CREATE TABLE IF NOT EXISTS models(
  model_id TEXT PRIMARY KEY, name TEXT, version INTEGER, created_at TEXT, train_end INTEGER,
  metrics TEXT, status TEXT, path TEXT);
CREATE TABLE IF NOT EXISTS audit_runs(
  id INTEGER PRIMARY KEY, ts TEXT, ok INTEGER, checks TEXT, duration_ms REAL);
CREATE TABLE IF NOT EXISTS incidents(
  id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, severity TEXT, detail TEXT, cause TEXT, resolution TEXT);
CREATE TABLE IF NOT EXISTS control(key TEXT PRIMARY KEY, value TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS health(
  id INTEGER PRIMARY KEY, ts TEXT, component TEXT, status TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS readiness(
  id INTEGER PRIMARY KEY, ts TEXT, strategy_id TEXT, level INTEGER, evidence TEXT);
CREATE TABLE IF NOT EXISTS lessons(
  id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, text TEXT, evidence TEXT);
CREATE TABLE IF NOT EXISTS hypotheses(
  id INTEGER PRIMARY KEY, ts TEXT, name TEXT, status TEXT, evidence TEXT);
CREATE TABLE IF NOT EXISTS market_events(
  id INTEGER PRIMARY KEY, ts INTEGER, kind TEXT, symbol TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS reports(
  day TEXT PRIMARY KEY, created_at TEXT, path TEXT, sha256 TEXT);
"""

APPEND_ONLY = ["decisions", "orders", "fills", "param_changes", "incidents", "audit_runs", "rankings",
               "protection_events", "readiness", "news_impact", "equity"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


# Migracje schematu: (wersja, opis, polecenia). Stosowane raz, w kolejności, w transakcji; numer wersji
# w PRAGMA user_version. Istniejące dane zostają (tylko dodawanie kolumn/tabel).
MIGRATIONS: list[tuple[int, str, list[str]]] = [
    (1, "status wyceny w historii kapitału (COMPLETE/STALE/INCOMPLETE)",
     ["ALTER TABLE equity ADD COLUMN valuation_status TEXT DEFAULT 'COMPLETE'"]),
    (2, "jakość danych wykonania: MODEL_HIST (model na świecach) vs L2_REAL (prawdziwa księga, tabela paper_fills)",
     ["ALTER TABLE fills ADD COLUMN quality TEXT DEFAULT 'MODEL_HIST'"]),
]


def migrate(conn) -> list[int]:
    cur = conn.execute("PRAGMA user_version").fetchone()[0]
    done = []
    for ver, _desc, stmts in MIGRATIONS:
        if ver <= cur:
            continue
        with conn:
            for q in stmts:
                try:
                    conn.execute(q)
                except sqlite3.OperationalError as e:
                    if "duplicate column" not in str(e):
                        raise
            conn.execute(f"PRAGMA user_version={ver}")
        done.append(ver)
    return done


def connect(path: str | Path, readonly: bool = False) -> sqlite3.Connection:
    path = Path(path)
    if readonly:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    # V2-K2: INSERT OR REPLACE usuwa kolidujący wiersz; bez recursive_triggers to usunięcie pomija wyzwalacze
    # BEFORE DELETE i nadpisuje dziennik „tylko do dopisywania”. Z włączoną opcją REPLACE na dzienniku jest
    # odrzucany jak zwykły DELETE.
    conn.execute("PRAGMA recursive_triggers = ON")
    if not readonly:
        conn.executescript(SCHEMA)
        for t in APPEND_ONLY:
            conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_update BEFORE UPDATE ON {t} "
                         f"BEGIN SELECT RAISE(ABORT, 'dziennik {t} jest tylko do dopisywania'); END;")
            conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_delete BEFORE DELETE ON {t} "
                         f"BEGIN SELECT RAISE(ABORT, 'dziennik {t} jest tylko do dopisywania'); END;")
        conn.commit()
        migrate(conn)
    return conn


def set_meta(conn, key: str, value) -> None:
    conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, json.dumps(value)))


def get_meta(conn, key: str, default=None):
    r = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(r[0]) if r else default


def set_control(conn, key: str, value: str) -> None:
    conn.execute("INSERT OR REPLACE INTO control VALUES(?,?,?)", (key, value, now_iso()))
    conn.commit()


def get_control(conn, key: str, default: str | None = None) -> str | None:
    r = conn.execute("SELECT value FROM control WHERE key=?", (key,)).fetchone()
    return r[0] if r else default


class TradingHalted(RuntimeError):
    """Wyłącznik awaryjny włączony w trakcie przetwarzania — transakcja musi zostać wycofana."""


def trading_halt(conn) -> tuple[bool, str | None]:
    """Centralny wyłącznik awaryjny (AUDIT V2 P0-4), sprawdzany przez KAŻDĄ ścieżkę wykonania — także wewnątrz
    jej transakcji. Stan trwały w tabeli `control`, więc przeżywa restart. Zasada „fail closed”: wartość inna niż
    „0”/„1” albo błąd odczytu (uszkodzona/brakująca tabela) = handel wstrzymany. Brak wpisu = nowa baza, bez blokady."""
    try:
        r = conn.execute("SELECT value FROM control WHERE key='halt'").fetchone()
        reason = conn.execute("SELECT value FROM control WHERE key='halt_reason'").fetchone()
    except Exception as e:  # noqa: BLE001
        return True, f"stan bezpieczeństwa nieczytelny: {e}"
    if r is None or r[0] == "0":
        return False, None
    if r[0] == "1":
        return True, reason[0] if reason else "halt=1"
    return True, f"stan bezpieczeństwa nieczytelny: halt={r[0]!r}"


def fill_hash(prev_hash: str, fields: dict) -> str:
    body = json.dumps(fields, sort_keys=True, default=str)
    return hashlib.sha256((prev_hash + body).encode()).hexdigest()


HASH_FIELDS = ("fill_id", "seq", "order_id", "strategy_id", "ts", "symbol", "side", "qty", "price", "fee")


def last_fill(conn) -> tuple[int, str]:
    r = conn.execute("SELECT seq, hash FROM fills ORDER BY seq DESC LIMIT 1").fetchone()
    return (int(r[0]), r[1]) if r else (0, "GENESIS")


def incident(conn, kind: str, severity: str, detail, cause: str = "", resolution: str = "") -> int:
    cur = conn.execute("INSERT INTO incidents(ts,kind,severity,detail,cause,resolution) VALUES(?,?,?,?,?,?)",
                       (now_iso(), kind, severity, json.dumps(detail, default=str), cause, resolution))
    conn.commit()
    return int(cur.lastrowid)


def health(conn, component: str, status: str, detail="") -> None:
    conn.execute("INSERT INTO health(ts,component,status,detail) VALUES(?,?,?,?)",
                 (now_iso(), component, status, json.dumps(detail, default=str)))
    conn.commit()
