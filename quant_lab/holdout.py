"""AUDIT V2 pkt 24 — nowy, nietknięty zbiór końcowy (holdout w przód).

Dlaczego w przód: stary zbiór zamrożony (ostatnie 25% historii) był już oglądany. Oglądała go walidacja etapu 5
oraz atrybucja AUDIT V2 na całym okresie, więc nie jest już „nietknięty”. Jedyne dane, których na pewno nikt nie
widział przy projektowaniu strategii, to dane, które jeszcze nie istnieją.

Pieczęć (plik JSON w repozytorium, czas zapieczętowania potwierdza historia git) zawiera:
- granicę: pierwszą świecę należącą do zbioru, późniejszą niż ostatnia świeca w danych w chwili pieczętowania;
- minimalną długość zbioru przed oceną;
- skróty konfiguracji ocenianych strategii.

Ocena:
- jest odmawiana, dopóki po granicy nie ma `min_bars` świec;
- jest jednorazowa (zapis w `holdout_access`, tylko do dopisywania);
- strategia ze zmienioną konfiguracją nie jest oceniana — jej wynik nie byłby wynikiem zapieczętowanej wersji.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS holdout_access(
  seal_sha TEXT NOT NULL, ts INTEGER NOT NULL, boundary_ts INTEGER NOT NULL, end_ts INTEGER NOT NULL,
  bars INTEGER NOT NULL, result TEXT NOT NULL, PRIMARY KEY(seal_sha));
CREATE TRIGGER IF NOT EXISTS holdout_access_no_update BEFORE UPDATE ON holdout_access
BEGIN SELECT RAISE(ABORT, 'holdout_access: tylko do dopisywania'); END;
CREATE TRIGGER IF NOT EXISTS holdout_access_no_delete BEFORE DELETE ON holdout_access
BEGIN SELECT RAISE(ABORT, 'holdout_access: tylko do dopisywania'); END;
CREATE TABLE IF NOT EXISTS holdout_results(seal_sha TEXT PRIMARY KEY, ts INTEGER NOT NULL, result TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS holdout_results_no_update BEFORE UPDATE ON holdout_results
BEGIN SELECT RAISE(ABORT, 'holdout_results: tylko do dopisywania'); END;
CREATE TRIGGER IF NOT EXISTS holdout_results_no_delete BEFORE DELETE ON holdout_results
BEGIN SELECT RAISE(ABORT, 'holdout_results: tylko do dopisywania'); END;
"""


class HoldoutNotReady(RuntimeError):
    pass


class HoldoutSpent(RuntimeError):
    pass


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def seal(path: Path, specs, last_data_ts: int, boundary_ts: int, min_bars: int = 720, note: str = "",
         now: float | None = None) -> dict:
    """Zapisuje pieczęć. Granica musi być późniejsza niż ostatnia świeca znana w chwili pieczętowania ORAZ niż
    chwila pieczętowania (V2-M3: dane zbioru jeszcze nie istnieją — nie tylko w podanej bazie)."""
    from .validation import config_hash
    now = time.time() if now is None else now
    if boundary_ts <= last_data_ts:
        raise ValueError(f"granica {boundary_ts} nie jest późniejsza niż ostatnie znane dane {last_data_ts}")
    if boundary_ts <= now:
        raise ValueError(f"granica {boundary_ts} nie jest w przyszłości (teraz {int(now)}) — świece zbioru już istnieją")
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"pieczęć {path} już istnieje — nowej nie nadpisuje się")
    body = {"boundary_ts": int(boundary_ts), "last_data_ts_at_seal": int(last_data_ts), "min_bars": int(min_bars),
            "sealed_at": int(now), "configs": {sp.strategy_id: config_hash(sp) for sp in specs},
            "note": note}
    body["seal_sha"] = _sha({k: v for k, v in body.items() if k != "sealed_at"})
    path.write_text(json.dumps(body, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
    return body


def load(path: Path) -> dict:
    body = json.loads(Path(path).read_text())
    expect = _sha({k: v for k, v in body.items() if k not in ("seal_sha", "sealed_at")})
    if body.get("seal_sha") != expect:
        raise ValueError("pieczęć zmieniona po zapieczętowaniu (skrót się nie zgadza)")
    return body


def status(path: Path, ctx) -> dict:
    s = load(path)
    idx = ctx.index.to_numpy()
    bars = int((idx >= s["boundary_ts"]).sum())
    return {"boundary_ts": s["boundary_ts"], "bars": bars, "min_bars": s["min_bars"], "ready": bars >= s["min_bars"],
            "strategies": len(s["configs"])}


def ledger_path(path: Path) -> Path:
    return Path(path).with_name(Path(path).stem + "_access.jsonl")


def _ledger_has(path: Path, seal_sha: str) -> bool:
    lp = ledger_path(path)
    if not lp.exists():
        return False
    return any(json.loads(x).get("seal_sha") == seal_sha for x in lp.read_text().splitlines() if x.strip())


def evaluate(conn, path: Path, ctx, specs, run) -> dict:
    """run(spec, start_index, end_index) → dict metryk. Jednorazowo, po zebraniu min_bars świec po granicy.
    V2-M3: dostęp zapisany PRZED obliczeniem (w bazie i w rejestrze obok pieczęci, w repozytorium) — wyjątek po
    obejrzeniu wyniku albo nowa baza nie dają drugiej oceny."""
    from .validation import config_hash
    ensure_schema(conn)
    s = load(path)
    st = status(path, ctx)
    if not st["ready"]:
        raise HoldoutNotReady(f"po granicy jest {st['bars']} świec, wymagane {st['min_bars']}")
    if conn.execute("SELECT 1 FROM holdout_access WHERE seal_sha=?", (s["seal_sha"],)).fetchone() \
            or _ledger_has(path, s["seal_sha"]):
        raise HoldoutSpent("ten zbiór końcowy został już oceniony — ponowna ocena nie jest niezależna")
    idx = ctx.index.to_numpy()
    a = int((idx < s["boundary_ts"]).sum())
    entry = {"seal_sha": s["seal_sha"], "ts": int(time.time()), "boundary_ts": s["boundary_ts"],
             "end_ts": int(idx[-1]), "bars": len(idx) - a}
    with open(ledger_path(path), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    conn.execute("INSERT INTO holdout_access VALUES(?,?,?,?,?,?)",
                 (s["seal_sha"], entry["ts"], s["boundary_ts"], int(idx[-1]), len(idx) - a,
                  json.dumps({"status": "rozpoczęta"})))
    conn.commit()
    out = {}
    for sp in specs:
        want = s["configs"].get(sp.strategy_id)
        if want is None:
            continue
        if config_hash(sp) != want:
            out[sp.strategy_id] = {"excluded": "konfiguracja zmieniona po zapieczętowaniu"}
            continue
        out[sp.strategy_id] = run(sp, a, len(idx))
    conn.execute("INSERT INTO holdout_results VALUES(?,?,?)",
                 (s["seal_sha"], int(time.time()), json.dumps(out, sort_keys=True, default=str)))
    conn.commit()
    return out
