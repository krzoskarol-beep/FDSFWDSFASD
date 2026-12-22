"""Autonomiczny audytor systemu (rozdz. 34) — uruchamiany co godzinę.

Niezależnie przelicza każdy portfel z dziennika wykonań (gotówka, liczba jednostek, prowizje, wynik,
wartość) i porównuje ze stanem zapisanym. Sprawdza łańcuch skrótów, duplikaty, nieprawidłowe transakcje,
kompletność i opóźnienie danych, rozbieżności wycen, błędy modeli oraz naruszenia limitów ryzyka.

Przy rozbieżności: 1) wstrzymanie nowych transakcji papierowych (control.halt=1), 2) zapis incydentu,
3) identyfikacja przyczyny, 4) odtworzenie stanu z dziennika, 5) test spójności, 6) wznowienie dopiero po
poprawnej kontroli. Historia nie jest nadpisywana: dziennik jest tylko do dopisywania, incydenty też.
"""
from __future__ import annotations

import json
import math
import time

import numpy as np
import pandas as pd

from . import db, guard
from .config import load_research_config
from .simulator import SimState

TOL = 1e-6
# V2-K1: jedynie rozjazd stanu pochodnego (accounts/positions/stan) przy czystym dzienniku można naprawić
# automatycznie odtworzeniem z dziennika; naruszenie limitów to alarm wynikający z cen (jak dotąd). Duplikaty,
# złe prowizje, nieprawidłowe transakcje i zerwany łańcuch oznaczają, że podejrzany jest SAM dziennik — wtedy
# nie przepisujemy z niego kont i nie wznawiamy handlu automatycznie (decyzja człowieka).
AUTO_RECOVERABLE = {"audit_portfolio_mismatch", "audit_risk_limits"}


def replay(conn, sid: str, capital: float) -> dict:
    """Stan portfela odtworzony wyłącznie z dziennika wykonań."""
    cash, fees, units, avg = capital, 0.0, {}, {}
    for f in conn.execute("SELECT * FROM fills WHERE strategy_id=? ORDER BY seq", (sid,)):
        notional = f["qty"] * f["price"]
        if f["side"] == "buy":
            q = units.get(f["symbol"], 0.0)
            avg[f["symbol"]] = (avg.get(f["symbol"], 0.0) * q + notional) / (q + f["qty"])
            units[f["symbol"]] = q + f["qty"]
            cash -= notional + f["fee"]
        else:
            units[f["symbol"]] = units.get(f["symbol"], 0.0) - f["qty"]
            cash += notional - f["fee"]
        fees += f["fee"]
    return {"cash": cash, "fees": fees, "units": {k: v for k, v in units.items() if abs(v) > 1e-12}, "avg": avg}


def last_prices(conn, interval: str = "1h") -> dict[str, float]:
    rows = conn.execute("SELECT b.symbol, b.close FROM bars b JOIN (SELECT symbol, MAX(ts) m FROM bars WHERE interval=? "
                        "GROUP BY symbol) x ON b.symbol=x.symbol AND b.ts=x.m AND b.interval=?",
                        (interval, interval)).fetchall()
    return {r[0]: r[1] for r in rows}


def check_chain(conn) -> list[str]:
    errs, prev = [], "GENESIS"
    for f in conn.execute("SELECT * FROM fills ORDER BY seq"):
        fields = {k: f[k] for k in db.HASH_FIELDS}
        fields["order_id"] = f["order_id"]
        if f["prev_hash"] != prev:
            errs.append(f"seq {f['seq']}: zerwany łańcuch (prev_hash)")
        if db.fill_hash(prev, fields) != f["hash"]:
            errs.append(f"seq {f['seq']}: skrót nie zgadza się z treścią")
        prev = f["hash"]
    return errs


def run(conn, fee_bps: float | None = None, max_data_delay_h: float = 3.0) -> dict:
    t0 = time.time()
    cfg = load_research_config()
    fee_bps = fee_bps if fee_bps is not None else cfg["costs"]["crypto"]["fee_bps"]
    limits = guard.load_limits()
    checks: dict = {}
    problems: list[dict] = []
    # łańcuch skrótów i duplikaty
    chain = check_chain(conn) + check_anchor(conn)
    checks["hash_chain"] = "ok" if not chain else chain[:5]
    seq, h = db.last_fill(conn)
    checks["anchor"] = {"seq": seq, "hash": h}
    dups = conn.execute("SELECT fill_id, COUNT(*) c FROM fills GROUP BY fill_id HAVING c>1").fetchall()
    dup_seq = conn.execute("SELECT strategy_id, ts, symbol, side, qty, price, COUNT(*) c FROM fills GROUP BY "
                           "strategy_id, ts, symbol, side, qty, price, reason HAVING c>1").fetchall()
    checks["duplicates"] = len(dups) + len(dup_seq)
    if chain:
        problems.append({"kind": "audit_hash_chain", "detail": chain[:5]})
    if dups or dup_seq:
        problems.append({"kind": "audit_duplicates", "detail": [dict(r) for r in dup_seq][:5]})
    # nieprawidłowe transakcje: ilość ≤ 0, cena poza zakresem świecy, prowizja niezgodna z modelem
    bad, fee_bad = [], []
    for f in conn.execute("SELECT f.*, b.low, b.high FROM fills f LEFT JOIN bars b ON b.symbol=f.symbol AND "
                          "b.interval='1h' AND b.ts=f.ts"):
        if f["qty"] <= 0 or f["price"] <= 0:
            bad.append(f["fill_id"])
        if f["low"] is not None and f["reason"] not in ("stop", "trailing_stop") and \
                not (f["low"] * 0.98 <= f["price"] <= f["high"] * 1.02):
            bad.append(f["fill_id"])
        exp = f["qty"] * f["price"] * fee_bps / 1e4
        if abs(f["fee"] - exp) > max(1e-6, 1e-6 * exp):
            fee_bad.append({"fill": f["fill_id"], "fee": f["fee"], "expected": exp})
    checks["invalid_trades"] = len(bad)
    checks["fee_mismatches"] = len(fee_bad)
    if bad:
        problems.append({"kind": "audit_invalid_trades", "detail": bad[:10]})
    if fee_bad:
        problems.append({"kind": "audit_fees", "detail": fee_bad[:10]})
    # niezależne przeliczenie portfeli
    prices = last_prices(conn)
    mism = []
    risk_breaches = []
    for a in conn.execute("SELECT * FROM accounts"):
        sid = a["strategy_id"]
        rp = replay(conn, sid, a["initial"])
        pos = {r["symbol"]: r["qty"] for r in conn.execute("SELECT symbol, qty FROM positions WHERE strategy_id=?",
                                                           (sid,))}
        if abs(rp["cash"] - a["cash"]) > 1e-4 + 1e-9 * abs(a["cash"]):
            mism.append({"strategy": sid, "field": "cash", "journal": rp["cash"], "stored": a["cash"]})
        if abs(rp["fees"] - a["fees"]) > 1e-4:
            mism.append({"strategy": sid, "field": "fees", "journal": rp["fees"], "stored": a["fees"]})
        for s in set(rp["units"]) | set(pos):
            if abs(rp["units"].get(s, 0.0) - pos.get(s, 0.0)) > 1e-9:
                mism.append({"strategy": sid, "field": f"units:{s}", "journal": rp["units"].get(s, 0.0),
                             "stored": pos.get(s, 0.0)})
        priced = all(s in prices for s in rp["units"])
        value = rp["cash"] + sum(q * prices.get(s, 0.0) for s, q in rp["units"].items())
        eq_row = conn.execute("SELECT * FROM equity WHERE strategy_id=? ORDER BY ts DESC LIMIT 1",
                              (sid,)).fetchone()
        last_bar = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
        # V2-K3: porównanie tylko z pełną wyceną (COMPLETE) i gdy każda pozycja ma cenę — przy STALE kapitał
        # trzyma ostatnią pełną wycenę, a podstawianie ceny zakupu dawało fałszywe rozbieżności
        complete = eq_row is not None and ("valuation_status" not in eq_row.keys()
                                           or (eq_row["valuation_status"] or "COMPLETE") == "COMPLETE")
        if eq_row and last_bar and complete and priced and eq_row["ts"] == last_bar \
                and abs(value - eq_row["equity"]) > 1e-3 + 1e-7 * value:
            mism.append({"strategy": sid, "field": "valuation", "journal": value, "stored": eq_row["equity"]})
        if value > 0:
            for s, q in rp["units"].items():
                w = q * prices.get(s, 0.0) / value
                if w > limits["max_position_weight"] * 1.25:  # tolerancja na dryf ceny między rebalansami
                    risk_breaches.append({"strategy": sid, "symbol": s, "weight": round(w, 4)})
            if any(q < -1e-9 for q in rp["units"].values()):
                risk_breaches.append({"strategy": sid, "short": True})
        st_raw = db.get_meta(conn, f"state:{sid}")
        if st_raw:
            st = SimState.from_json(st_raw)
            if abs(st.book.cash - rp["cash"]) > 1e-4:
                mism.append({"strategy": sid, "field": "state.cash", "journal": rp["cash"], "stored": st.book.cash})
    checks["portfolio_mismatches"] = len(mism)
    checks["risk_limit_breaches"] = len(risk_breaches)
    if mism:
        problems.append({"kind": "audit_portfolio_mismatch", "detail": mism[:20]})
    if risk_breaches:
        problems.append({"kind": "audit_risk_limits", "detail": risk_breaches[:20]})
    # kompletność i opóźnienie danych
    now = time.time()
    data = {}
    for r in conn.execute("SELECT symbol, interval, MAX(ts) m, COUNT(*) n, MIN(ts) a FROM bars GROUP BY symbol, interval"):
        step = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "1d": 86400}.get(r["interval"], 3600)
        expected = (r["m"] - r["a"]) / step + 1
        data[f"{r['symbol']}:{r['interval']}"] = {"delay_h": round((now - r["m"] - step) / 3600, 2),
                                                  "completeness": round(r["n"] / expected, 4) if expected else 1.0}
    stale = {k: v for k, v in data.items() if k.endswith(":1h") and v["delay_h"] > max_data_delay_h
             and k.split(":")[0] in {"BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "LTC"}}
    incomplete = {k: v for k, v in data.items() if k.endswith(":1h") and v["completeness"] < 0.97
                  and k.split(":")[0] in {"BTC", "ETH", "SOL"}}
    checks["stale_data"] = stale
    checks["incomplete_data"] = incomplete
    # rozbieżność wycen między źródłami (ta sama świeca z dwóch źródeł nie jest przechowywana — kontrola skoków)
    jumps = []
    for s in ("BTC", "ETH"):
        f = pd.read_sql_query("SELECT ts, close FROM bars WHERE symbol=? AND interval='1h' ORDER BY ts DESC LIMIT 500",
                              conn, params=[s])
        if len(f) > 10:
            r = np.log(f["close"]).diff().abs()
            if (r > 0.25).any():
                jumps.append({"symbol": s, "max_abs_logret": float(r.max())})
    checks["valuation_jumps"] = jumps
    # błędy modeli
    checks["model_errors"] = [dict(r) for r in conn.execute(
        "SELECT model_id, status FROM models WHERE status LIKE 'error%'")]
    ok = not problems
    result = {"ok": ok, "checks": checks, "problems": problems}
    if not ok:
        handle_discrepancy(conn, problems)
        result["after_recovery"] = recovery_check(conn)
    elif db.get_control(conn, "halt", "0") == "1" and db.get_control(conn, "halt_reason", "").startswith("audyt"):
        db.set_control(conn, "halt", "0")
        db.set_control(conn, "halt_reason", "")
        db.incident(conn, "audit_resume", "info", {"checks": "ok"}, resolution="wznowiono po poprawnej kontroli")
        result["resumed"] = True
    conn.execute("INSERT INTO audit_runs(ts,ok,checks,duration_ms) VALUES(?,?,?,?)",
                 (db.now_iso(), int(ok), json.dumps(result, default=str), (time.time() - t0) * 1000))
    conn.commit()
    return result


def _cause(problem: dict) -> str:
    k = problem["kind"]
    return {"audit_hash_chain": "modyfikacja dziennika poza aplikacją lub uszkodzenie pliku",
            "audit_duplicates": "ponowne przetworzenie tej samej świecy (restart w trakcie zapisu)",
            "audit_invalid_trades": "błąd danych cenowych lub logiki wykonania",
            "audit_fees": "zmiana modelu kosztów bez nowej wersji lub błąd obliczeń",
            "audit_portfolio_mismatch": "stan pochodny (accounts/positions/state) rozjechał się z dziennikiem",
            "audit_risk_limits": "dryf wag lub błąd wymuszania limitu"}.get(k, "nieznana")


def check_anchor(conn) -> list[str]:
    """V2-K2: kotwica z poprzedniego audytu (seq, skrót ostatniego wykonania). Łańcuch można przeliczyć po zmianie
    historii; kotwica zapisana w dzienniku audytów (tylko do dopisywania) wykrywa zmianę lub obcięcie dziennika
    sprzed poprzedniej kontroli."""
    r = conn.execute("SELECT checks FROM audit_runs ORDER BY id DESC LIMIT 1").fetchone()
    if not r:
        return []
    try:
        a = json.loads(r[0]).get("checks", {}).get("anchor")
    except (TypeError, ValueError):
        return []
    if not a or not a.get("seq"):
        return []
    row = conn.execute("SELECT hash FROM fills WHERE seq=?", (a["seq"],)).fetchone()
    if row is None:
        return [f"kotwica seq {a['seq']}: wykonanie zniknęło z dziennika (obcięcie)"]
    if row[0] != a["hash"]:
        return [f"kotwica seq {a['seq']}: skrót inny niż przy poprzednim audycie (zmiana historii)"]
    return []


def handle_discrepancy(conn, problems: list[dict]) -> None:
    db.set_control(conn, "halt", "1")                                       # 1. wstrzymanie
    db.set_control(conn, "halt_reason", "audyt: " + ", ".join(p["kind"] for p in problems))
    auto = all(p["kind"] in AUTO_RECOVERABLE for p in problems)
    for p in problems:                                                      # 2. incydent + 3. przyczyna
        db.incident(conn, p["kind"], "high", p["detail"], cause=_cause(p),
                    resolution="odtworzenie z dziennika" if auto else
                    "wstrzymanie do decyzji człowieka (dziennik podejrzany — bez automatycznej odbudowy)")
    if auto and any(p["kind"] == "audit_portfolio_mismatch" for p in problems):   # 4. odtworzenie z dziennika
        rebuild_from_journal(conn)


def rebuild_from_journal(conn) -> int:
    """Stan pochodny (accounts, positions, stan symulatora) z dziennika wykonań. Nie zmienia dziennika."""
    n = 0
    for a in conn.execute("SELECT * FROM accounts").fetchall():
        sid = a["strategy_id"]
        rp = replay(conn, sid, a["initial"])
        conn.execute("UPDATE accounts SET cash=?, fees=? WHERE strategy_id=?", (rp["cash"], rp["fees"], sid))
        conn.execute("DELETE FROM positions WHERE strategy_id=?", (sid,))
        for s, q in rp["units"].items():
            conn.execute("INSERT INTO positions(strategy_id,symbol,qty,avg_price) VALUES(?,?,?,?)",
                         (sid, s, q, rp["avg"].get(s)))
        raw = db.get_meta(conn, f"state:{sid}")
        if raw:
            st = SimState.from_json(raw)
            st.book.cash, st.book.fees = rp["cash"], rp["fees"]
            for s in list(st.book.positions):
                if s not in rp["units"]:
                    del st.book.positions[s]
            for s, q in rp["units"].items():
                from .execution import Position
                p = st.book.positions.setdefault(s, Position())
                p.qty, p.avg = q, rp["avg"].get(s, p.avg)
            db.set_meta(conn, f"state:{sid}", st.to_json())
        n += 1
    conn.commit()
    return n


def recovery_check(conn) -> dict:
    """5. test spójności po odtworzeniu; 6. wznowienie tylko przy pozytywnym wyniku."""
    mism = 0
    for a in conn.execute("SELECT * FROM accounts"):
        rp = replay(conn, a["strategy_id"], a["initial"])
        if abs(rp["cash"] - a["cash"]) > 1e-4:
            mism += 1
    chain_ok = not check_chain(conn)
    ok = mism == 0 and chain_ok
    reason = db.get_control(conn, "halt_reason", "") or ""
    kinds = {k.strip() for k in reason.removeprefix("audyt:").split(",") if k.strip()}
    if ok and reason.startswith("audyt") and kinds and kinds <= AUTO_RECOVERABLE:     # V2-K1: lista dozwolonych
        db.set_control(conn, "halt", "0")
        db.set_control(conn, "halt_reason", "")
        db.incident(conn, "audit_resume", "info", {"mismatches": 0}, resolution="wznowiono po teście spójności")
    return {"consistent": ok, "mismatches": mism, "chain_ok": chain_ok,
            "halted": db.get_control(conn, "halt", "0") == "1"}
