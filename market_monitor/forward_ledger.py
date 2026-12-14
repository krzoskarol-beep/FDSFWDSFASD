"""Niezmienny zapis wykonań symulacji i kontrola rachunku po każdej sesji."""
import json
import math
import os
import tempfile
from contextlib import closing
from pathlib import Path

from .audit_ledger import AuditLedger, canonical, sync_archive


def write_json(path, state):
    body = json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with tmp:
            tmp.write(body + "\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)

def latest(db_path, archive):
    if not db_path.exists() and not archive.exists():
        return None
    sync_archive(db_path, archive)
    with closing(AuditLedger(db_path).connect()) as conn:
        row = conn.execute("SELECT payload FROM audit WHERE kind='forward_replay_observation' "
                           "ORDER BY seq DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None


def reconcile(snapshot):
    """Niezależny rachunek gotówki i liczby akcji na podstawie kupna i sprzedaży."""
    state = snapshot["state"]
    cash = state["capital_pln"]
    orders, held, daily = set(), {}, {}
    for f in snapshot["executions"]:
        key = f["id"]
        if key in orders or f["qty"] <= 0 or not math.isfinite(f["price"]) or f["price"] <= 0:
            raise ValueError(f"Nieprawidłowe wykonanie {key}")
        orders.add(key)
        daily.setdefault(f["day"], []).append(f)
    for day, equity, benchmark, expected_cash, n in snapshot["daily"]:
        for f in daily.pop(day, []):
            symbol = f["symbol"]
            if f["side"] == "buy" and symbol not in held and f["amount"] < 0:
                held[symbol] = f["qty"]
            elif f["side"] == "sell" and held.get(symbol) == f["qty"] and f["amount"] >= 0:
                del held[symbol]
            else:
                raise ValueError(f"Niespójne wykonanie {f['id']}")
            cash += f["amount"]
        if (not all(math.isfinite(v) for v in (cash, equity, benchmark, expected_cash))
                or abs(cash - expected_cash) > .005 or len(held) != n or cash < -.005):
            raise ValueError(f"Rozbieżność rachunku na {day}")
    total = cash + sum(p["value"] for p in state["positions"])
    if (daily or held != {p["symbol"]: p["qty"] for p in state["positions"]}
            or abs(total-state["equity_pln"]) > .005 or abs(cash-state["cash_pln"]) > .005
            or len(snapshot["trades"]) != state["trades"]):
        raise ValueError("Niezgodne saldo końcowe")


# Yahoo domyka dzienną świecę USD/PLN o północy UTC, a przebieg jest o 22:00 UTC, więc kurs dnia
# wykonania bywa jeszcze korygowany. Niezmienne jest samo wykonanie (strona, ilość, cena w USD);
# kwota w PLN może się zmienić tylko o tyle, ile mieści się w zwykłej korekcie kursu.
FX_REVISION = 0.01


def _check_same(new, old):
    """None, gdy wykonanie jest to samo; inaczej powód odrzucenia."""
    if {k: v for k, v in new.items() if k != "amount"} != {k: v for k, v in old.items() if k != "amount"}:
        return "Korekta zmienia historyczne wykonania. Sprawdź źródło przed nową próbą."
    a, b = float(new["amount"]), float(old["amount"])
    if (a < 0) != (b < 0) or abs(a - b) > max(.005, FX_REVISION * abs(b)):
        return (f"Korekta kursu USD/PLN zmienia kwotę {old['id']} o więcej niż {FX_REVISION:.0%}. "
                "Sprawdź źródło przed nową próbą.")
    return None


def record(conn, snapshot, previous):
    """Zaakceptowane wykonania pozostają niezmienne. Ponowny przebieg ma te same identyfikatory."""
    reconcile(snapshot)
    tx = snapshot["executions"]
    if previous and "executions" in previous:
        end = previous["state"]["period"]["end"]
        now = [f for f in tx if f["day"] <= end]
        if len(now) != len(previous["executions"]):
            raise RuntimeError("Korekta zmienia historyczne wykonania. Sprawdź źródło przed nową próbą.")
        for f, g in zip(now, previous["executions"]):
            why = _check_same(f, g)
            if why:
                raise RuntimeError(why)
    conn.execute("CREATE TABLE IF NOT EXISTS executions(id TEXT PRIMARY KEY, payload TEXT NOT NULL, first_seen TEXT NOT NULL)")
    for operation in ("UPDATE", "DELETE"):
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS no_execution_{operation} BEFORE {operation} ON executions "
                     "BEGIN SELECT RAISE(ABORT, 'tylko dopisywanie'); END")
    old = dict(conn.execute("SELECT id,payload FROM executions"))
    new = {f["id"]: canonical(f) for f in tx}
    current = {f["id"]: f for f in tx}
    for k, v in old.items():
        if k not in current or _check_same(current[k], json.loads(v)):
            raise RuntimeError("Niezgodność zapisanych wykonań z bieżącą symulacją")
    conn.executemany("INSERT INTO executions VALUES (?,?,?)",
                     [(k, v, snapshot["state"]["updated_at"]) for k, v in new.items() if k not in old])
