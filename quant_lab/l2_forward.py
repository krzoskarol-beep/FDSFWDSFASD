"""Tryb forward na żywych księgach L2 (AUDIT V2 pkt 6) — wyłącznie PAPER, bez żadnego zlecenia na giełdzie.

Każde wykonanie modelu (MODEL_HIST, świece) strategii głównych, które powstało PO włączeniu trybu, jest
lustrzanie składane w `l2.PaperExchange` na osobnym koncie i w osobnej puli płynności (`L2-<strategia>`):
- realizacja na pierwszej prawdziwej księdze zebranej po decyzji (opóźnienie = rzeczywisty czas, po którym
  cykl zobaczył decyzję i pobrał księgę; zapisywane),
- VWAP po poziomach, głębokość, prowizja taker giełdy, minimalne wielkości, częściowe wykonania, odrzucenia
  (brak księgi, brak gotówki, za mało, płynność zużyta, wyłącznik awaryjny) — z dziennika `paper_orders`,
- wielkość: udział kapitału jak w modelu (ilość modelu × kapitał L2 / kapitał modelu); pełne wyjście modelu =
  sprzedaż całej pozycji L2.
Historia sprzed włączenia nie jest odtwarzana (brak ksiąg z przeszłości — bez dosztukowywania).
"""
from __future__ import annotations

import json
import time

from . import db, l2

PREFIX = "L2-"
META_START = "l2_forward_start_seq"


def _account(sid: str) -> str:
    return PREFIX + sid


def start(conn) -> int:
    """Włącza tryb (idempotentnie). Lustrzane są tylko wykonania o seq większym niż w chwili włączenia."""
    cur = db.get_meta(conn, META_START)
    if cur is not None:
        return int(cur)
    seq = conn.execute("SELECT COALESCE(MAX(seq), 0) FROM fills").fetchone()[0]
    db.set_meta(conn, META_START, int(seq))
    conn.commit()
    return int(seq)


def _mid(conn, venue: str, symbol: str, at_ms: int | None = None) -> float | None:
    """Środek najnowszej księgi; z `at_ms` — najnowszej nie późniejszej niż ta chwila (V2-E7)."""
    if at_ms is None:
        r = conn.execute("SELECT bids, asks FROM l2_snapshots WHERE venue=? AND symbol=? ORDER BY ts_ms DESC LIMIT 1",
                         (venue, symbol)).fetchone()
    else:
        r = conn.execute("SELECT bids, asks FROM l2_snapshots WHERE venue=? AND symbol=? AND ts_ms<=? "
                         "ORDER BY ts_ms DESC LIMIT 1", (venue, symbol, int(at_ms))).fetchone()
    if not r:
        return None
    b, a = json.loads(r["bids"]), json.loads(r["asks"])
    return (b[0][0] + a[0][0]) / 2 if b and a else None


def l2_equity(conn, account: str, venue: str, at_ms: int | None = None) -> tuple[float | None, list[str]]:
    """Wartość konta L2 po ostatnich połowach spreadu; brak księgi dla pozycji = wartość nieznana (None)."""
    ex = l2.PaperExchange(conn)
    a = ex.account(account)
    if a is None:
        return None, []
    eq, missing = a["cash"], []
    for s, p in a["positions"].items():
        m = _mid(conn, venue, s, at_ms)
        if m is None:
            missing.append(s)
        else:
            eq += p["qty"] * m
    return (None if missing else eq), missing


def mirror(conn, kinds=("main",), venue: str = "binance", latency_ms: int = 250,
           max_wait_ms: int = 2 * 3600 * 1000, now_ms: int | None = None) -> dict:
    """Składa na księgach L2 wykonania modelu powstałe po włączeniu trybu. Idempotentne (klucz = fill_id)."""
    start_seq = start(conn)
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    ex = l2.PaperExchange(conn, max_book_wait_ms=max_wait_ms)
    sids = [r[0] for r in conn.execute(f"SELECT strategy_id FROM strategies WHERE kind IN ({','.join('?' * len(kinds))})",
                                       kinds)]
    out = {"submitted": 0, "deferred": 0, "duplicates": 0, "status": {}, "reject_reasons": {}, "start_seq": start_seq}
    for sid in sids:
        cap = conn.execute("SELECT capital FROM strategies WHERE strategy_id=?", (sid,)).fetchone()[0]
        acc = _account(sid)
        ex.open_account(acc, cap, pool=acc)                      # osobna pula: niezależny eksperyment
        rows = conn.execute("SELECT f.* FROM fills f WHERE f.strategy_id=? AND f.seq>? AND NOT EXISTS "
                            "(SELECT 1 FROM paper_orders o WHERE o.idempotency_key='l2fwd-'||f.fill_id) "
                            "ORDER BY f.seq", (sid, start_seq)).fetchall()
        for f in rows:
            decision_ms = _decision_ms(conn, f, venue, latency_ms)
            exec_ms = decision_ms + latency_ms
            has_book = conn.execute("SELECT 1 FROM l2_snapshots WHERE venue=? AND symbol=? AND ts_ms>=? AND ts_ms<=?",
                                    (venue, f["symbol"], exec_ms, exec_ms + max_wait_ms)).fetchone()
            if has_book is None and now_ms < exec_ms + max_wait_ms:
                out["deferred"] += 1                             # księga może jeszcze nadejść — bez odrzucenia
                continue
            qty = _mirror_qty(conn, ex, acc, sid, f, venue, exec_ms)
            if qty <= 0:                                         # np. sprzedaż modelu, gdy zakup L2 odrzucono
                res = ex.record_rejection(acc, venue, f["symbol"], f["side"], f["qty"], f"l2fwd-{f['fill_id']}",
                                          "no_l2_position", decision_ms, latency_ms)
            else:
                res = ex.submit_market(acc, venue, f["symbol"], f["side"], qty, f"l2fwd-{f['fill_id']}",
                                       decision_ms, latency_ms)
            if res.get("duplicate"):
                out["duplicates"] += 1
                continue
            out["submitted"] += 1
            st = res.get("status", "?")
            out["status"][st] = out["status"].get(st, 0) + 1
            if st == "rejected":
                rr = res.get("reject_reason")
                out["reject_reasons"][rr] = out["reject_reasons"].get(rr, 0) + 1
    conn.commit()
    return out


def _decision_ms(conn, f, venue: str, latency_ms: int) -> int:
    """Chwila decyzji dla lustra L2. Zlecenia z zamknięcia t-1 — otwarcie świecy t. V2-E5: stop/trailing stop
    wyzwala się w trakcie świecy (LOW ≤ poziom), więc księga z jej początku (sprzed spadku) dałaby wykonanie
    lepsze niż możliwe: bierzemy pierwszą księgę świecy z najlepszym bidem ≤ ceną odniesienia stopu, a gdy
    takiej nie ma — chwilę zamknięcia świecy (księga po wyzwoleniu)."""
    t = int(f["ts"]) * 1000
    if f["reason"] not in ("stop", "trailing_stop"):
        return t
    end = t + 3600 * 1000
    ref = f["ref_price"]
    for r in conn.execute("SELECT ts_ms, bids FROM l2_snapshots WHERE venue=? AND symbol=? AND ts_ms>=? AND ts_ms<? "
                          "ORDER BY ts_ms", (venue, f["symbol"], t, end)):
        b = json.loads(r["bids"])
        if ref is not None and b and b[0][0] <= ref:
            return int(r["ts_ms"]) - latency_ms             # wykonanie na księdze wyzwolenia
    return end


def _mirror_qty(conn, ex, acc, sid, f, venue, at_ms: int | None = None) -> float:
    """Ilość L2 odpowiadająca wykonaniu modelu: ten sam udział kapitału. Sprzedaż do zera w modelu = całość."""
    a = ex.account(acc)
    held = a["positions"].get(f["symbol"], {}).get("qty", 0.0)
    if f["side"] == "sell":
        model_left = conn.execute("SELECT COALESCE(SUM(CASE side WHEN 'buy' THEN qty ELSE -qty END), 0) FROM fills "
                                  "WHERE strategy_id=? AND symbol=? AND seq<=?", (sid, f["symbol"], f["seq"])).fetchone()[0]
        if held <= 0:
            return 0.0
        if model_left <= 1e-12:
            return held
    # V2-E7: kapitał modelu znany przed wykonaniem (wycena z zamknięcia świecy t-1; wiersz ts=t to zamknięcie t)
    # i ceny L2 nie późniejsze niż chwila wykonania
    model_eq = conn.execute("SELECT equity FROM equity WHERE strategy_id=? AND ts<? ORDER BY ts DESC LIMIT 1",
                            (sid, f["ts"])).fetchone()
    eq, _missing = l2_equity(conn, acc, venue, at_ms)
    if not model_eq or not model_eq[0] or eq is None:
        return f["qty"] if f["side"] == "buy" else min(f["qty"], held)
    q = f["qty"] * eq / model_eq[0]
    return min(q, held) if f["side"] == "sell" else q


def summary(conn, kinds=("main",), venue: str = "binance") -> list[dict]:
    """MODEL_HIST vs L2_REAL dla każdej strategii od włączenia trybu: kapitał, wykonania, odrzucenia, opóźnienie."""
    rows = []
    start_seq = db.get_meta(conn, META_START)
    if start_seq is None:
        return rows
    for (sid,) in conn.execute(f"SELECT strategy_id FROM strategies WHERE kind IN ({','.join('?' * len(kinds))}) "
                               "ORDER BY strategy_id", kinds).fetchall():
        acc = _account(sid)
        o = conn.execute("SELECT COUNT(*) n, SUM(status='filled') f, SUM(status='partially_filled') p, "
                         "SUM(status='rejected') r, AVG(CASE WHEN snapshot_id IS NOT NULL THEN "
                         "(SELECT ts_ms FROM l2_snapshots s WHERE s.id=snapshot_id) - decision_ms END) lat, "
                         "SUM(fee) fee FROM paper_orders WHERE account=?", (acc,)).fetchone()
        eq, missing = l2_equity(conn, acc, venue)
        meq = conn.execute("SELECT equity FROM equity WHERE strategy_id=? ORDER BY ts DESC LIMIT 1", (sid,)).fetchone()
        a = conn.execute("SELECT initial FROM paper_accounts WHERE account=?", (acc,)).fetchone()
        rows.append({"strategy_id": sid, "orders": o["n"] or 0, "filled": o["f"] or 0, "partial": o["p"] or 0,
                     "rejected": o["r"] or 0, "avg_latency_s": round(o["lat"] / 1000, 1) if o["lat"] else None,
                     "fees_l2": round(o["fee"] or 0.0, 4), "equity_l2": round(eq, 2) if eq is not None else None,
                     "equity_model": round(meq[0], 2) if meq else None,
                     "initial": a["initial"] if a else None, "unpriced": missing})
    return rows
