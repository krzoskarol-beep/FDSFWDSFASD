"""Papierowy handel swing: osobna pula 10 000 zł, ten sam silnik co backtest, zapis w market.db.

Każde uruchomienie:
1. bierze świece dzienne zakończonych sesji (sesja + 10 minut zapasu), których jeszcze nie przetworzono;
2. przechodzi po nich dzień po dniu silnikiem SwingEngine — wejścia, stopy i wyjścia działają tylko na sesjach,
   które zaczęły się po zapisaniu decyzji (bez wpisywania wstecz);
3. zapisuje nowe sygnały z ostatniej zakończonej sesji jako zlecenia kupna na następnym otwarciu.
Ceny są surowe (bez korekty o dywidendy), tak jak na rachunku.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import pandas as pd

from . import db, killswitch
from .markets import market_of
from .swing import SwingConfig, SwingEngine, load_daily, prepare, swing_variant

STATE_KEY = "swing_state"
VARIANT_KEY = "swing_variant"
DEFAULT_VARIANT = "trend+wybicie20"
SWING_CAPITAL = 10_000.0
CLOSE_BUFFER_MIN = 10
SWING_KILL_DD_PCT = 15.0
SWING_KILL_STREAK = 8

SCHEMA = """
CREATE TABLE IF NOT EXISTS swing_trades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol      TEXT NOT NULL,
    variant     TEXT,
    decided_at  TEXT,
    entry_date  TEXT NOT NULL,
    entry       REAL NOT NULL,
    qty         INTEGER NOT NULL,
    stop0       REAL NOT NULL,
    risk_pln    REAL NOT NULL,
    exit_date   TEXT NOT NULL,
    exit        REAL NOT NULL,
    reason      TEXT NOT NULL,
    pnl_pln     REAL NOT NULL,
    r_multiple  REAL,
    recorded    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS swing_equity (
    day      TEXT PRIMARY KEY,
    equity   REAL NOT NULL,
    cash     REAL NOT NULL,
    invested REAL NOT NULL,
    positions INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS swing_events (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    ts   TEXT NOT NULL,
    text TEXT NOT NULL
);
"""


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def current_variant(conn) -> SwingConfig:
    return swing_variant(db.get_setting(conn, VARIANT_KEY, DEFAULT_VARIANT))


def session_complete(symbol: str, day, now: datetime) -> bool:
    _, end = market_of(symbol).session_bounds(day)
    return now >= end + timedelta(minutes=CLOSE_BUFFER_MIN)


def next_session_not_started(symbol: str, day, now: datetime) -> bool:
    """Czy następna sesja po `day` jeszcze się nie zaczęła (sygnał z tej świecy zdąży na jej otwarcie).

    Święta nie są znane: dzień roboczy po `day` traktujemy jak sesję, więc w razie wątpliwości sygnał przepada.
    """
    nxt = pd.Timestamp(day) + pd.offsets.BDay(1)
    start, _ = market_of(symbol).session_bounds(nxt.date())
    return now < start


def load_engine(conn, cfg: SwingConfig, fx: pd.Series | None) -> tuple[SwingEngine, dict]:
    raw = db.get_setting(conn, STATE_KEY)
    if not raw:
        return SwingEngine(cfg, SWING_CAPITAL, fx), {"last_done": {}}
    state = json.loads(raw)
    return SwingEngine.from_state(state, cfg, fx), state


def save_engine(conn, eng: SwingEngine, last_done: dict) -> None:
    state = eng.to_state()
    state["last_done"] = last_done
    db.set_setting(conn, STATE_KEY, json.dumps(state, ensure_ascii=False, default=str))


def closed_trades(conn) -> list[dict]:
    ensure_schema(conn)
    return [dict(r) for r in conn.execute("SELECT * FROM swing_trades ORDER BY id")]


def kill_state(conn) -> killswitch.KillState:
    pnls = [t["pnl_pln"] for t in closed_trades(conn)]
    return killswitch.evaluate(pnls, SWING_CAPITAL, SWING_KILL_DD_PCT, SWING_KILL_STREAK)


@dataclass
class RunReport:
    processed_days: list[str] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    new_trades: int = 0
    equity: float = SWING_CAPITAL
    cash: float = SWING_CAPITAL
    positions: dict = field(default_factory=dict)
    pending: list = field(default_factory=list)
    variant: str = DEFAULT_VARIANT
    risk_mult: float = 1.0
    halted: bool = False


def run(conn, symbols: list[str], now: datetime | None = None,
        data: dict[str, pd.DataFrame] | None = None, fx: pd.Series | None = None,
        risk_mult: float | None = None) -> RunReport:
    """Jeden przebieg handlu papierowego swing. `data`/`fx` podstawia test; normalnie pobiera świeże świece."""
    ensure_schema(conn)
    now = now or datetime.now(timezone.utc)
    now_s = iso(now)
    cfg = current_variant(conn)
    from .rules import ACTIVE_MARKETS

    # Tylko aktywne rynki dla nowych wejść; otwarte pozycje z innych rynków dalej rozliczane do wyjścia.
    raw_state = db.get_setting(conn, STATE_KEY)
    held = list(json.loads(raw_state).get("positions", {})) if raw_state else []
    symbols = list(dict.fromkeys([s for s in symbols if market_of(s).code in ACTIVE_MARKETS] + held))
    data_errors: list[str] = []
    if data is None:
        from . import datastore

        with datastore.connect() as cache:
            loaded = load_daily(list(dict.fromkeys(symbols + ["PLN=X"])), refresh=True, adjusted=False, conn=cache)
            data, issues = datastore.screen(loaded, cache)
        missing = [s for s in symbols if s not in loaded]
        data_errors = [f"{i.symbol}: błąd danych ({i.message}) — brak handlu tą spółką"
                       for i in issues if i.severity == datastore.ERROR]
        data_errors += [f"{s}: brak danych — brak handlu tą spółką" for s in missing]
        fx = data.pop("PLN=X")["close"] if "PLN=X" in data else None
    eng, state = load_engine(conn, cfg, fx)
    last_done: dict = state.get("last_done", {})
    if risk_mult is not None:
        eng.risk_mult = risk_mult
    ks = kill_state(conn)
    eng.halted = ks.halted

    # Zasada nadrzędna: nowe wejścia tylko dla strategii dopuszczonej przez bramkę badania („trend” na rynku).
    from .research import is_approved

    def gate_ok(code: str) -> bool:
        return is_approved(conn, "trend", code)

    # zlecenia kupna z wyłączonych rynków albo bez dopuszczenia anulowane przed wykonaniem
    cancelled = [p for p in eng.pending if market_of(p["symbol"]).code not in ACTIVE_MARKETS
                 or not gate_ok(market_of(p["symbol"]).code)]
    eng.pending = [p for p in eng.pending if p not in cancelled]

    # Stop obowiązujący przed tym uruchomieniem: działa na wszystkich sesjach przetwarzanych teraz.
    for pos in eng.positions.values():
        pos.stop_prev = pos.stop

    prepared = {s: prepare(df, cfg) for s, df in data.items() if s in symbols and len(df)}
    rows: dict[str, dict] = {}
    latest: dict[str, pd.Timestamp] = {}
    for sym, frame in prepared.items():
        done = last_done.get(market_of(sym).code)
        keep = [ts for ts in frame.index if session_complete(sym, ts.date(), now)]
        if not keep:
            continue
        latest[sym] = keep[-1]
        if done is None:
            # Pierwsze uruchomienie: bez historii pozycji; świece do wczoraj tylko ustawiają ostatni kurs.
            keep = keep[-1:]
        else:
            keep = [ts for ts in keep if str(ts.date()) > done]
        rows[sym] = {ts: frame.loc[ts].to_dict() for ts in keep}

    report = RunReport(variant=cfg.name)
    report.events += data_errors
    report.events += [f"{p['symbol']}: zlecenie kupna anulowane przed otwarciem (rynek wyłączony albo strategia "
                      f"bez dopuszczenia bramki)" for p in cancelled]
    days = sorted({ts for r in rows.values() for ts in r})
    before = len(eng.trades)
    for ts in days:
        today = {s: r[ts] for s, r in rows.items() if ts in r}
        report.events += eng.step(ts, today, now=now_s, may_signal=lambda s, t: latest.get(s) == t
                                  and next_session_not_started(s, t.date(), now) and gate_ok(market_of(s).code))
        report.processed_days.append(str(ts.date()))
        for sym in today:
            code = market_of(sym).code
            last_done[code] = max(last_done.get(code, ""), str(ts.date()))
        inv = eng.invested(ts.date())
        conn.execute("INSERT OR REPLACE INTO swing_equity VALUES (?,?,?,?,?)",
                     (str(ts.date()), eng.cash + inv, eng.cash, inv, len(eng.positions)))

    for t in eng.trades[before:]:
        conn.execute(
            """INSERT INTO swing_trades (symbol, variant, decided_at, entry_date, entry, qty, stop0, risk_pln,
               exit_date, exit, reason, pnl_pln, r_multiple, recorded) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (t.symbol, cfg.name, t.decided_at, str(t.entry_date), t.entry, t.qty, t.stop0, t.risk_pln,
             str(t.exit_date), t.exit, t.reason, t.pnl_pln, t.r_multiple, now_s),
        )
    report.new_trades = len(eng.trades) - before
    eng.trades = []                      # zamknięte są już w tabeli; stan trzyma tylko otwarte
    for text in report.events:
        conn.execute("INSERT INTO swing_events (ts, text) VALUES (?,?)", (now_s, text))
    save_engine(conn, eng, last_done)
    conn.commit()

    ref_day = days[-1].date() if days else now.date()
    report.cash = eng.cash
    report.equity = eng.cash + eng.invested(ref_day)
    report.positions = {
        s: {"qty": p.trade.qty, "entry": p.trade.entry, "entry_date": str(p.trade.entry_date),
            "stop": round(p.stop, 2), "last": eng.last_close.get(s), "exit_next_open": p.exit_next_open}
        for s, p in eng.positions.items()
    }
    report.pending = [{"symbol": p["symbol"], "signal_date": p.get("signal_date"), "atr": round(p["atr"], 3)}
                      for p in eng.pending]
    report.risk_mult = eng.risk_mult
    report.halted = eng.halted
    return report


def status(conn) -> dict:
    ensure_schema(conn)
    raw = db.get_setting(conn, STATE_KEY)
    state = json.loads(raw) if raw else {}
    trades = closed_trades(conn)
    eq = conn.execute("SELECT day, equity FROM swing_equity ORDER BY day DESC LIMIT 1").fetchone()
    return {
        "variant": db.get_setting(conn, VARIANT_KEY, DEFAULT_VARIANT),
        "equity": eq["equity"] if eq else SWING_CAPITAL,
        "equity_day": eq["day"] if eq else None,
        "cash": state.get("cash", SWING_CAPITAL),
        "positions": state.get("positions", {}),
        "pending": state.get("pending", []),
        "risk_mult": state.get("risk_mult", 1.0),
        "trades": trades,
        "kill": kill_state(conn),
    }
