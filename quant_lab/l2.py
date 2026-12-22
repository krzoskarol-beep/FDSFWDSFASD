"""Silnik realizacji PAPER na prawdziwych księgach zleceń L2 (etap 2 audytu).

Dwa rodzaje symulacji są rozdzielone i oznaczone:
- ``L2_REAL``  — realizacja po kolejnych poziomach prawdziwej księgi (Kraken, Coinbase, Binance), pobranej
  z publicznego API giełdy po upływie opóźnienia wykonania; VWAP, spread i wpływ na rynek wynikają z księgi.
- ``MODEL_HIST`` — backtest na świecach (``simulator.py``): koszt z modelu (połowa spreadu + wpływ ∝ zmienność
  × √udziału), bo historyczne księgi nie są dostępne za darmo.

Każde zlecenie ma unikalne ``order_id``, każde wykonanie ``fill_id`` (jedno na poziom księgi), a wywołujący
podaje ``idempotency_key``: ponowienie z tym samym kluczem zwraca istniejące zlecenie zamiast wykonać drugie.
Księgowanie (zlecenie, wykonania, saldo, pozycja) jest jedną transakcją SQLite (BEGIN IMMEDIATE) — awaria w
trakcie nie zostawia częściowego zapisu. ``reconcile`` niezależnie odtwarza saldo i pozycje z dziennika.

Nic tu nie wysyła zleceń do giełd: używane są wyłącznie publiczne, nieuwierzytelnione odczyty księgi i
parametrów instrumentów.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
from dataclasses import dataclass

from . import db
from .market_data import SchemaChanged, http_get_json

# Opłaty: publiczne cenniki giełd, najniższy próg obrotu (zlecenia rynkowe = taker). API publiczne nie podaje
# stawek konta, więc to konfiguracja — do przeglądu przy zmianie cenników.
FEES_BPS = {"kraken": {"maker": 25.0, "taker": 40.0},
            "coinbase": {"maker": 40.0, "taker": 60.0},
            "binance": {"maker": 10.0, "taker": 10.0}}

KRAKEN = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD", "ADA": "ADAUSD", "DOGE": "XDGUSD",
          "AVAX": "AVAXUSD", "LINK": "LINKUSD", "LTC": "LTCUSD"}
COINBASE = {s: f"{s}-USD" for s in ("BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "AVAX", "LINK", "LTC")}
BINANCE = {s: f"{s}USDT" for s in ("BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "LTC")}
BINANCE_BASE = "https://data-api.binance.vision"      # api.binance.com zwraca 451 w części regionów
VENUE_SYMBOLS = {"kraken": KRAKEN, "coinbase": COINBASE, "binance": BINANCE}
QUOTE = {"kraken": "USD", "coinbase": "USD", "binance": "USDT"}

SCHEMA_SQL = [
    """CREATE TABLE IF NOT EXISTS l2_snapshots(
         id INTEGER PRIMARY KEY, venue TEXT, symbol TEXT, ts_ms INTEGER, fetched_ms INTEGER,
         bids TEXT, asks TEXT, quality TEXT)""",
    "CREATE INDEX IF NOT EXISTS l2_snap_idx ON l2_snapshots(venue, symbol, ts_ms)",
    """CREATE TABLE IF NOT EXISTS instrument_specs(
         venue TEXT, symbol TEXT, venue_symbol TEXT, tick REAL, lot REAL, min_qty REAL, min_notional REAL,
         fetched_at TEXT, source TEXT, PRIMARY KEY(venue, symbol))""",
    """CREATE TABLE IF NOT EXISTS paper_accounts(
         account TEXT PRIMARY KEY, cash REAL, initial REAL, fees REAL DEFAULT 0, updated_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS paper_positions(
         account TEXT, symbol TEXT, qty REAL, avg REAL, entry_fees REAL, PRIMARY KEY(account, symbol))""",
    """CREATE TABLE IF NOT EXISTS paper_orders(
         order_id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE, account TEXT, venue TEXT, symbol TEXT, side TEXT,
         qty_requested REAL, qty_filled REAL, vwap REAL, mid REAL, spread_bps REAL, impact_bps REAL, fee REAL,
         status TEXT, reject_reason TEXT, decision_ms INTEGER, latency_ms INTEGER, snapshot_id INTEGER,
         quality TEXT, created_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS paper_fills(
         fill_id TEXT PRIMARY KEY, order_id TEXT, level INTEGER, price REAL, qty REAL, fee REAL, liquidity TEXT,
         ts_ms INTEGER)""",
    """CREATE TABLE IF NOT EXISTS l2_crosscheck(
         fill_id TEXT PRIMARY KEY, strategy_id TEXT, symbol TEXT, side TEXT, qty REAL, fill_ts INTEGER, venue TEXT,
         snapshot_id INTEGER, gap_s REAL, model_price REAL, model_slip_bps REAL, model_fee_bps REAL,
         l2_vwap REAL, l2_mid REAL, l2_slip_bps REAL, l2_fee_bps REAL, l2_unfilled REAL, created_at TEXT)""",
    # AUDIT V2 P0-5: płynność migawki zużyta przez zlecenia z tej samej puli (konkurujące o jedną księgę)
    """CREATE TABLE IF NOT EXISTS l2_consumed(
         pool TEXT, snapshot_id INTEGER, side TEXT, price REAL, qty REAL,
         PRIMARY KEY(pool, snapshot_id, side, price))""",
]
PAPER_APPEND_ONLY = ["paper_orders", "paper_fills", "l2_crosscheck"]


def ensure_schema(conn) -> None:
    for q in SCHEMA_SQL:
        conn.execute(q)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(paper_accounts)")}
    if "pool" not in cols:                                   # migracja istniejących baz (P0-5)
        conn.execute("ALTER TABLE paper_accounts ADD COLUMN pool TEXT DEFAULT 'shared'")
    for t in PAPER_APPEND_ONLY:
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_update BEFORE UPDATE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, 'dziennik {t} jest tylko do dopisywania'); END;")
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_delete BEFORE DELETE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, 'dziennik {t} jest tylko do dopisywania'); END;")
    conn.commit()


# ------------------------------------------------------------------------------------------- księgi L2
def _levels(raw) -> list[tuple[float, float]]:
    out = []
    for row in raw:
        p, q = float(row[0]), float(row[1])
        if p > 0 and q > 0 and math.isfinite(p) and math.isfinite(q):
            out.append((p, q))
    return out


def parse_book(venue: str, d) -> tuple[list, list, int | None]:
    """Zwraca (bids malejąco, asks rosnąco, czas giełdy w ms lub None)."""
    if venue == "kraken":
        if not isinstance(d, dict) or d.get("error") or "result" not in d:
            raise SchemaChanged(f"kraken depth: {d.get('error') if isinstance(d, dict) else type(d)}")
        book = next(iter(d["result"].values()))
        bids, asks = _levels(book["bids"]), _levels(book["asks"])
        ts = max((int(float(r[2]) * 1000) for r in book["bids"] + book["asks"]), default=None)
    elif venue in ("coinbase", "binance"):
        if not isinstance(d, dict) or "bids" not in d or "asks" not in d:
            raise SchemaChanged(f"{venue} book: brak bids/asks")
        bids, asks, ts = _levels(d["bids"]), _levels(d["asks"]), None
    else:
        raise ValueError(venue)
    bids.sort(key=lambda x: -x[0])
    asks.sort(key=lambda x: x[0])
    if not bids or not asks or bids[0][0] >= asks[0][0]:
        raise SchemaChanged(f"{venue}: pusta lub skrzyżowana księga")
    return bids, asks, ts


def fetch_book(venue: str, symbol: str, get=http_get_json, depth: int = 100) -> tuple[list, list, int | None]:
    vs = VENUE_SYMBOLS[venue].get(symbol)
    if not vs:
        raise KeyError(f"{venue}: brak instrumentu {symbol}")
    if venue == "kraken":
        d = get("https://api.kraken.com/0/public/Depth", {"pair": vs, "count": depth})
    elif venue == "coinbase":
        d = get(f"https://api.exchange.coinbase.com/products/{vs}/book", {"level": 2})
    else:
        d = get(f"{BINANCE_BASE}/api/v3/depth", {"symbol": vs, "limit": depth})
    return parse_book(venue, d)


def store_snapshot(conn, venue: str, symbol: str, bids, asks, ts_ms: int | None = None,
                   quality: str = "L2_REAL", max_levels: int = 200) -> int:
    ensure_schema(conn)
    now = int(time.time() * 1000)
    cur = conn.execute("INSERT INTO l2_snapshots(venue,symbol,ts_ms,fetched_ms,bids,asks,quality) "
                       "VALUES(?,?,?,?,?,?,?)", (venue, symbol, int(ts_ms or now), now,
                                                 json.dumps(bids[:max_levels]), json.dumps(asks[:max_levels]),
                                                 quality))
    conn.commit()
    return int(cur.lastrowid)


def collect_books(conn, symbols, venues=("kraken", "coinbase", "binance"), get=http_get_json) -> dict:
    """Pobiera księgi L2 i zapisuje je; awaria jednej giełdy nie przerywa reszty (jawnie w wyniku i health)."""
    ensure_schema(conn)
    out = {}
    for v in venues:
        for s in symbols:
            if s not in VENUE_SYMBOLS[v]:
                continue
            try:
                bids, asks, ts = fetch_book(v, s, get)
                sid = store_snapshot(conn, v, s, bids, asks, ts)
                out[f"{v}:{s}"] = {"snapshot": sid, "levels": len(bids) + len(asks),
                                   "spread_bps": round((asks[0][0] - bids[0][0]) / ((asks[0][0] + bids[0][0]) / 2) * 1e4, 3)}
            except Exception as e:  # noqa: BLE001
                out[f"{v}:{s}"] = {"error": f"{type(e).__name__}: {e}"[:200]}
        db.health(conn, f"l2:{v}", "ok" if any("error" not in x for k, x in out.items() if k.startswith(v)) else "error",
                  {k: x for k, x in out.items() if k.startswith(v)})
    return out


# ------------------------------------------------------------------------------------------- instrumenty
@dataclass
class Spec:
    venue: str
    symbol: str
    tick: float
    lot: float
    min_qty: float
    min_notional: float
    source: str


def parse_spec(venue: str, symbol: str, d) -> Spec:
    if venue == "kraken":
        r = next(iter(d["result"].values()))
        return Spec(venue, symbol, float(r["tick_size"]), 10 ** -int(r["lot_decimals"]), float(r["ordermin"]),
                    float(r.get("costmin") or 0.0), "api")
    if venue == "coinbase":
        return Spec(venue, symbol, float(d["quote_increment"]), float(d["base_increment"]),
                    float(d.get("base_min_size") or d["base_increment"]), float(d.get("min_market_funds") or 0.0), "api")
    if venue == "binance":
        f = {x["filterType"]: x for x in d["symbols"][0]["filters"]}
        notional = f.get("NOTIONAL") or f.get("MIN_NOTIONAL") or {}
        return Spec(venue, symbol, float(f["PRICE_FILTER"]["tickSize"]), float(f["LOT_SIZE"]["stepSize"]),
                    float(f["LOT_SIZE"]["minQty"]), float(notional.get("minNotional") or 0.0), "api")
    raise ValueError(venue)


def fetch_spec(venue: str, symbol: str, get=http_get_json) -> Spec:
    vs = VENUE_SYMBOLS[venue][symbol]
    if venue == "kraken":
        d = get("https://api.kraken.com/0/public/AssetPairs", {"pair": vs})
    elif venue == "coinbase":
        d = get(f"https://api.exchange.coinbase.com/products/{vs}")
    else:
        d = get(f"{BINANCE_BASE}/api/v3/exchangeInfo", {"symbol": vs})
    return parse_spec(venue, symbol, d)


def save_spec(conn, sp: Spec) -> None:
    conn.execute("INSERT OR REPLACE INTO instrument_specs VALUES(?,?,?,?,?,?,?,?,?)",
                 (sp.venue, sp.symbol, VENUE_SYMBOLS[sp.venue].get(sp.symbol), sp.tick, sp.lot, sp.min_qty,
                  sp.min_notional, db.now_iso(), sp.source))
    conn.commit()


def load_spec(conn, venue: str, symbol: str) -> Spec | None:
    r = conn.execute("SELECT * FROM instrument_specs WHERE venue=? AND symbol=?", (venue, symbol)).fetchone()
    return Spec(venue, symbol, r["tick"], r["lot"], r["min_qty"], r["min_notional"], r["source"]) if r else None


def refresh_specs(conn, symbols, venues=("kraken", "coinbase", "binance"), get=http_get_json) -> dict:
    ensure_schema(conn)
    out = {}
    for v in venues:
        for s in symbols:
            if s not in VENUE_SYMBOLS[v]:
                continue
            try:
                save_spec(conn, fetch_spec(v, s, get))
                out[f"{v}:{s}"] = "ok"
            except Exception as e:  # noqa: BLE001
                out[f"{v}:{s}"] = f"{type(e).__name__}: {e}"[:200]
    return out


def sell_qty(qty: float, held: float, lot: float) -> float:
    """V2-E8: ilość sprzedaży zaokrąglona w dół do lotu i nigdy większa niż posiadana (floor_to ma tolerancję
    1e-9 w górę, która przy pozycji tuż poniżej pełnego lotu dawała sprzedaż ponad stan)."""
    q = floor_to(min(qty, held), lot)
    while q > held + 1e-15 and lot > 0:
        q = round(q - lot, 12)
    return max(0.0, q)


def floor_to(x: float, step: float) -> float:
    if step <= 0:
        return x
    n = math.floor(x / step + 1e-9)
    return round(n * step, 12)


# ------------------------------------------------------------------------------------------- przejście księgi
@dataclass
class Walk:
    fills: list            # [(poziom, cena, ilość)]
    qty: float
    vwap: float
    mid: float
    spread_bps: float
    impact_bps: float      # VWAP względem najlepszej ceny (koszt głębokości)
    unfilled: float


def walk_book(bids, asks, side: str, qty: float) -> Walk:
    """Realizacja rynkowa po kolejnych poziomach: kupno zjada asks, sprzedaż bids."""
    levels = asks if side == "buy" else bids
    mid = (bids[0][0] + asks[0][0]) / 2
    spread = (asks[0][0] - bids[0][0]) / mid * 1e4
    left, fills = qty, []
    for i, (p, q) in enumerate(levels):
        if left <= 1e-15:
            break
        take = min(left, q)
        fills.append((i, p, take))
        left -= take
    done = qty - max(left, 0.0)
    vwap = sum(p * q for _, p, q in fills) / done if done > 0 else float("nan")
    best = levels[0][0]
    impact = (vwap / best - 1) * 1e4 * (1 if side == "buy" else -1) if done > 0 else float("nan")
    return Walk(fills, done, vwap, mid, spread, impact, max(left, 0.0))


# ------------------------------------------------------------------------------------------- giełda papierowa
def affordable_qty(asks, cash, fee_rate):
    """Największa ilość, którą da się kupić za `cash` (z prowizją taker), idąc po kolejnych poziomach asks."""
    left, q = max(cash, 0.0), 0.0
    for p, avail in asks:
        unit = p * (1 + fee_rate)
        take = min(avail, left / unit)
        q += take
        left -= take * unit
        if take < avail or left <= 1e-12:
            break
    return q


class PaperExchange:
    """Konto papierowe z atomowym księgowaniem i ochroną przed podwójnym wykonaniem."""

    def __init__(self, conn, max_book_wait_ms: int = 120_000):
        self.conn = conn
        self.max_book_wait_ms = max_book_wait_ms
        ensure_schema(conn)

    # --- konta
    def open_account(self, account: str, capital: float, pool: str = "shared") -> None:
        """`pool` = pula płynności. Konta z tej samej puli konkurują o tę samą płynność każdej migawki L2
        (jedno zużycie poziomu); niezależne eksperymenty portfelowe dostają osobne pule (AUDIT V2 P0-5)."""
        self.conn.execute("INSERT OR IGNORE INTO paper_accounts(account,cash,initial,fees,updated_at,pool) "
                          "VALUES(?,?,?,0,?,?)", (account, capital, capital, db.now_iso(), pool))
        self.conn.commit()

    def account(self, account: str) -> dict:
        a = self.conn.execute("SELECT * FROM paper_accounts WHERE account=?", (account,)).fetchone()
        if a is None:
            return None
        pos = {r["symbol"]: dict(r) for r in self.conn.execute("SELECT * FROM paper_positions WHERE account=?",
                                                                (account,))}
        return {"cash": a["cash"], "initial": a["initial"], "fees": a["fees"], "positions": pos}

    # --- księgi
    def book_after(self, venue: str, symbol: str, t_ms: int):
        """Pierwsza zapisana księga nie wcześniejsza niż chwila wykonania (decyzja + opóźnienie)."""
        return self.conn.execute("SELECT * FROM l2_snapshots WHERE venue=? AND symbol=? AND ts_ms>=? AND ts_ms<=? "
                                 "ORDER BY ts_ms LIMIT 1", (venue, symbol, t_ms, t_ms + self.max_book_wait_ms)
                                 ).fetchone()

    # --- zlecenie rynkowe
    def submit_market(self, account: str, venue: str, symbol: str, side: str, qty: float, idempotency_key: str,
                      decision_ms: int, latency_ms: int = 250, fail_after_fills: int | None = None) -> dict:
        """Zlecenie rynkowe PAPER. `fail_after_fills` służy wyłącznie testom (awaria w trakcie księgowania)."""
        if side not in ("buy", "sell") or not (qty > 0 and math.isfinite(qty)):
            raise ValueError("niepoprawne zlecenie")
        conn = self.conn
        if conn.in_transaction:
            conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        try:
            prev = conn.execute("SELECT * FROM paper_orders WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            if prev is not None:                                  # ponowienie: bez drugiego wykonania
                conn.execute("ROLLBACK")
                return dict(prev) | {"duplicate": True}
            res = self._execute(account, venue, symbol, side, qty, idempotency_key, decision_ms, latency_ms,
                                fail_after_fills)
            conn.execute("COMMIT")
            return res
        except Exception:
            conn.execute("ROLLBACK")
            raise

    def record_rejection(self, account, venue, symbol, side, qty, key, reason, decision_ms, latency_ms) -> dict:
        """Zapis odrzucenia bez prób wykonania (np. brak pozycji do sprzedaży w trybie lustrzanym); idempotentny."""
        conn = self.conn
        if conn.in_transaction:
            conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        try:
            prev = conn.execute("SELECT * FROM paper_orders WHERE idempotency_key=?", (key,)).fetchone()
            if prev is not None:
                conn.execute("ROLLBACK")
                return dict(prev) | {"duplicate": True}
            r = self._reject(db.new_id("PO"), key, account, venue, symbol, side, qty, reason, decision_ms, latency_ms)
            conn.execute("COMMIT")
            return r
        except Exception:
            conn.execute("ROLLBACK")
            raise

    def _reject(self, oid, key, account, venue, symbol, side, qty, reason, decision_ms, latency_ms, snap=None,
                quality=None) -> dict:
        row = (oid, key, account, venue, symbol, side, qty, 0.0, None, None, None, None, 0.0, "rejected", reason,
               decision_ms, latency_ms, snap, quality, db.now_iso())
        self.conn.execute("INSERT INTO paper_orders VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
        return {"order_id": oid, "status": "rejected", "reject_reason": reason, "qty_filled": 0.0}

    def _execute(self, account, venue, symbol, side, qty, key, decision_ms, latency_ms, fail_after_fills):
        conn = self.conn
        oid = db.new_id("PO")
        # AUDIT V2 P0-4: wyłącznik awaryjny sprawdzany wewnątrz transakcji wykonania (BEGIN IMMEDIATE), więc
        # nie ma okna między sprawdzeniem a zaksięgowaniem; nieczytelny stan blokuje wykonanie
        halted, why = db.trading_halt(conn)
        if halted:
            # V2-E6: odrzucenie z powodu wyłącznika jest zapisane (dowód), ale NIE zajmuje klucza idempotencji —
            # inaczej ponowienie po zdjęciu wyłącznika byłoby „duplikatem” i konto (np. lustro L2) rozjechałoby się
            # z modelem na stałe
            r = self._reject(oid, f"{key}#halt#{oid}", account, venue, symbol, side, qty, "emergency_halt",
                             decision_ms, latency_ms)
            return r | {"halt_reason": why}
        acct = conn.execute("SELECT * FROM paper_accounts WHERE account=?", (account,)).fetchone()
        if acct is None:
            return self._reject(oid, key, account, venue, symbol, side, qty, "unknown_account", decision_ms, latency_ms)
        snap = self.book_after(venue, symbol, decision_ms + latency_ms)
        if snap is None:
            return self._reject(oid, key, account, venue, symbol, side, qty, "no_book_after_latency", decision_ms,
                                latency_ms)
        bids, asks = json.loads(snap["bids"]), json.loads(snap["asks"])
        pool = acct["pool"] or "shared"
        used = {r["price"]: r["qty"] for r in conn.execute(
            "SELECT price, qty FROM l2_consumed WHERE pool=? AND snapshot_id=? AND side=?", (pool, snap["id"], side))}
        if used:                                             # odejmij płynność zużytą wcześniej z tej migawki
            lv = asks if side == "buy" else bids
            lv = [[p, a - used.get(p, 0.0)] for p, a in lv if a - used.get(p, 0.0) > 1e-15]
            if not lv:
                return self._reject(oid, key, account, venue, symbol, side, qty, "liquidity_consumed", decision_ms,
                                    latency_ms, snap["id"], snap["quality"])
            if side == "buy":
                asks = lv
            else:
                bids = lv
        spec = load_spec(conn, venue, symbol)
        lot, min_qty, min_notional = (spec.lot, spec.min_qty, spec.min_notional) if spec else (1e-8, 0.0, 1.0)
        pos = conn.execute("SELECT * FROM paper_positions WHERE account=? AND symbol=?", (account, symbol)).fetchone()
        held = pos["qty"] if pos else 0.0
        fee_rate = FEES_BPS[venue]["taker"] / 1e4
        if side == "sell":
            if held <= 0:
                return self._reject(oid, key, account, venue, symbol, side, qty, "insufficient_position", decision_ms,
                                    latency_ms, snap["id"], snap["quality"])
        q = sell_qty(qty, held, lot) if side == "sell" else floor_to(qty, lot)
        w = walk_book(bids, asks, side, q)
        if side == "buy":                                    # nie więcej niż pozwala gotówka (z prowizją)
            cap = floor_to(affordable_qty(asks, acct["cash"], fee_rate), lot)
            if cap < q:
                q = cap
                w = walk_book(bids, asks, side, q)
            if w.qty > 0 and w.qty * w.vwap * (1 + fee_rate) > acct["cash"] + 1e-9:
                return self._reject(oid, key, account, venue, symbol, side, qty, "insufficient_cash", decision_ms,
                                    latency_ms, snap["id"], snap["quality"])
        q_done = floor_to(w.qty, lot) if w.qty < q else w.qty
        if q_done <= 0 or q_done < min_qty or q_done * w.vwap < min_notional:
            return self._reject(oid, key, account, venue, symbol, side, qty, "below_minimum", decision_ms, latency_ms,
                                snap["id"], snap["quality"])
        fills, total, fee_total, now_ms = [], 0.0, 0.0, int(snap["ts_ms"])
        for lvl, p, take in w.fills:
            take = min(take, q_done - total)
            if take <= 1e-15:
                break
            fee = p * take * fee_rate
            fills.append((db.new_id("PF"), oid, lvl, p, take, fee, "taker", now_ms))
            total += take
            fee_total += fee
        notional = sum(p * t for _, _, _, p, t, _, _, _ in fills)
        vwap = notional / total
        status = "filled" if total + 1e-12 >= qty else "partially_filled"
        conn.execute("INSERT INTO paper_orders VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (oid, key, account, venue, symbol, side, qty, total, vwap, w.mid, w.spread_bps,
                      (vwap / (asks[0][0] if side == "buy" else bids[0][0]) - 1) * 1e4 * (1 if side == "buy" else -1),
                      fee_total, status, None, decision_ms, latency_ms, snap["id"], snap["quality"], db.now_iso()))
        for n, f in enumerate(fills):
            if fail_after_fills is not None and n >= fail_after_fills:
                raise RuntimeError("symulowana awaria w trakcie księgowania")
            conn.execute("INSERT INTO paper_fills VALUES(?,?,?,?,?,?,?,?)", f)
            conn.execute("INSERT INTO l2_consumed VALUES(?,?,?,?,?) ON CONFLICT(pool, snapshot_id, side, price) "
                         "DO UPDATE SET qty=qty+excluded.qty", (pool, snap["id"], side, f[3], f[4]))
        if side == "buy":
            new_qty = held + total
            avg = ((pos["avg"] * held if pos else 0.0) + notional) / new_qty
            ef = (pos["entry_fees"] if pos else 0.0) + fee_total
            conn.execute("INSERT OR REPLACE INTO paper_positions VALUES(?,?,?,?,?)", (account, symbol, new_qty, avg, ef))
            conn.execute("UPDATE paper_accounts SET cash=cash-?, fees=fees+?, updated_at=? WHERE account=?",
                         (notional + fee_total, fee_total, db.now_iso(), account))
        else:
            alloc = pos["entry_fees"] * total / held
            left = held - total
            if left <= 1e-12:
                conn.execute("DELETE FROM paper_positions WHERE account=? AND symbol=?", (account, symbol))
            else:
                conn.execute("UPDATE paper_positions SET qty=?, entry_fees=? WHERE account=? AND symbol=?",
                             (left, pos["entry_fees"] - alloc, account, symbol))
            conn.execute("UPDATE paper_accounts SET cash=cash+?, fees=fees+?, updated_at=? WHERE account=?",
                         (notional - fee_total, fee_total, db.now_iso(), account))
        return {"order_id": oid, "status": status, "qty_filled": total, "vwap": vwap, "fee": fee_total,
                "levels": len(fills), "spread_bps": w.spread_bps, "mid": w.mid, "quality": snap["quality"],
                "snapshot_id": snap["id"]}

    # --- uzgadnianie
    def reconcile(self, account: str) -> dict:
        """Niezależne odtworzenie salda i pozycji wyłącznie z dziennika zleceń i wykonań."""
        a = self.conn.execute("SELECT initial, cash FROM paper_accounts WHERE account=?", (account,)).fetchone()
        cash, units = a["initial"], {}
        for o in self.conn.execute("SELECT order_id, symbol, side FROM paper_orders WHERE account=? AND status!='rejected' "
                                   "ORDER BY rowid", (account,)):
            for f in self.conn.execute("SELECT price, qty, fee FROM paper_fills WHERE order_id=?", (o["order_id"],)):
                sgn = 1 if o["side"] == "buy" else -1
                cash -= sgn * f["price"] * f["qty"] + f["fee"]
                units[o["symbol"]] = units.get(o["symbol"], 0.0) + sgn * f["qty"]
        stored = {r["symbol"]: r["qty"] for r in self.conn.execute("SELECT symbol, qty FROM paper_positions WHERE account=?",
                                                                     (account,))}
        problems = []
        if abs(cash - a["cash"]) > 1e-6:
            problems.append(f"saldo: dziennik {cash:.6f} ≠ konto {a['cash']:.6f}")
        for s in set(units) | set(stored):
            if abs(units.get(s, 0.0) - stored.get(s, 0.0)) > 1e-9:
                problems.append(f"{s}: dziennik {units.get(s, 0.0)} ≠ pozycja {stored.get(s, 0.0)}")
        return {"ok": not problems, "problems": problems, "cash_from_journal": cash}


def crosscheck_fills(conn, max_gap_s: int = 1800, venues=("kraken", "coinbase", "binance")) -> dict:
    """Porównuje wykonania modelu na świecach (fills, MODEL_HIST) z prawdziwą księgą L2 z tej samej chwili.

    Dla każdego jeszcze nieporównanego wykonania szuka migawki księgi (dowolnej giełdy, w kolejności `venues`)
    nie dalej niż `max_gap_s` od czasu wykonania i liczy, ile kosztowałoby to samo zlecenie na tej księdze.
    Wykonania bez migawki w tym oknie pozostają nieporównane (brak danych — nie są zgadywane).
    """
    ensure_schema(conn)
    rows = conn.execute("SELECT f.* FROM fills f LEFT JOIN l2_crosscheck c ON c.fill_id=f.fill_id "
                        "WHERE c.fill_id IS NULL ORDER BY f.seq").fetchall()
    done, missing = 0, 0
    for f in rows:
        snap = None
        for v in venues:
            snap = conn.execute("SELECT * FROM l2_snapshots WHERE venue=? AND symbol=? AND ABS(ts_ms/1000.0-?)<=? "
                                "ORDER BY ABS(ts_ms/1000.0-?) LIMIT 1",
                                (v, f["symbol"], f["ts"], max_gap_s, f["ts"])).fetchone()
            if snap:
                break
        if snap is None:
            missing += 1
            continue
        w = walk_book(json.loads(snap["bids"]), json.loads(snap["asks"]), f["side"], f["qty"])
        sign = 1 if f["side"] == "buy" else -1
        ref = f["ref_price"] or f["price"]
        conn.execute("INSERT INTO l2_crosscheck VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (f["fill_id"], f["strategy_id"], f["symbol"], f["side"], f["qty"], f["ts"], snap["venue"],
                      snap["id"], abs(snap["ts_ms"] / 1000 - f["ts"]), f["price"],
                      sign * (f["price"] / ref - 1) * 1e4, f["fee"] / (f["price"] * f["qty"]) * 1e4,
                      w.vwap, w.mid, sign * (w.vwap / w.mid - 1) * 1e4 if w.qty else None,
                      FEES_BPS[snap["venue"]]["taker"], w.unfilled, db.now_iso()))
        done += 1
    conn.commit()
    return {"compared": done, "no_snapshot_within_window": missing}


def coverage(conn, max_gap_s: int = 1800) -> dict:
    """Odsetek wykonań MODEL_HIST zweryfikowanych prawdziwą księgą L2 i przyczyny braków (AUDIT V2 pkt 7).
    Braki nie są uzupełniane — to stan danych, raportowany jawnie:
    - `no_book_for_symbol`: dla instrumentu nie zebrano żadnej migawki,
    - `before_first_snapshot`: wykonanie wcześniejsze niż pierwsza migawka instrumentu (historia sprzed zbierania),
    - `gap_over_window`: migawki istnieją, ale najbliższa jest dalej niż `max_gap_s` od wykonania."""
    ensure_schema(conn)
    total = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    done = conn.execute("SELECT COUNT(*) FROM l2_crosscheck").fetchone()[0]
    first = {r[0]: r[1] / 1000 for r in conn.execute("SELECT symbol, MIN(ts_ms) FROM l2_snapshots GROUP BY symbol")}
    causes = {"no_book_for_symbol": 0, "before_first_snapshot": 0, "gap_over_window": 0}
    by_symbol: dict[str, dict] = {}
    for r in conn.execute("SELECT f.symbol, f.ts FROM fills f LEFT JOIN l2_crosscheck c ON c.fill_id=f.fill_id "
                          "WHERE c.fill_id IS NULL"):
        s, ts = r[0], r[1]
        k = ("no_book_for_symbol" if s not in first else
             "before_first_snapshot" if ts < first[s] - max_gap_s else "gap_over_window")
        causes[k] += 1
        by_symbol.setdefault(s, {}).setdefault(k, 0)
        by_symbol[s][k] += 1
    return {"fills": total, "verified_l2": done, "verified_pct": round(100 * done / total, 2) if total else None,
            "unverified": total - done, "causes": causes, "by_symbol": by_symbol, "max_gap_s": max_gap_s}


def open_connection(path) -> sqlite3.Connection:
    """Osobne połączenie (np. dla wątku) z czekaniem na blokadę zapisu."""
    conn = sqlite3.connect(path, timeout=60, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA recursive_triggers = ON")       # V2-K2: REPLACE nie omija wyzwalaczy tylko-do-dopisywania
    return conn
