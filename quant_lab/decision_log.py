"""Dziennik decyzji z wynikami (AUDIT V2 pkt 14) i pamięć błędów/sukcesów (pkt 16).

pkt 14 — dla każdej decyzji kupna/sprzedaży z tabeli `decisions` (która już zawiera migawkę informacji z sumą
kontrolną, wersję modelu i konfiguracji):
- `decision_context`: prawdopodobieństwo ML (ostatnia prognoza championa dla instrumentu nie starsza niż 2 h
  i nie późniejsza niż decyzja) oraz oczekiwany zwrot = średni wynik 24 h wcześniejszych decyzji tej samej
  strategii i strony, których wynik był ZNANY przed decyzją (bez przyszłości, także gdy liczone później);
- `decision_outcomes`: wynik po 1 h / 4 h / 12 h / 24 h / 48 h / 7 d, MFE i MAE (najlepsze i najgorsze
  odchylenie w oknie, z high/low), koszty wykonania w bps (z dziennika wykonań). Liczone dopiero, gdy horyzont
  minął; brak świecy dokładnie w t + h → status `missing_price`, bez przybliżania. Tabele tylko do dopisywania.

Kierunek: kupno — zysk, gdy cena potem rośnie; sprzedaż — „zysk” (uniknięta strata), gdy cena potem spada.

pkt 16 — `learning_log`: problem → hipoteza → eksperyment → wynik → niezależna walidacja. Każda zmiana statusu
to nowy wiersz (historia nieudanych hipotez zostaje). Status `confirmed` wymaga walidacji na danych rozłącznych
z danymi eksperymentu (sprawdzane w kodzie), w przeciwnym razie wpis jest odrzucany.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import db

HORIZONS = {"1h": 1, "4h": 4, "12h": 12, "24h": 24, "48h": 48, "7d": 168}
BAR = 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS decision_outcomes(
  decision_id TEXT, horizon TEXT, ts_end INTEGER, side TEXT, ref_price REAL, ret REAL, mfe REAL, mae REAL,
  cost_bps REAL, status TEXT, computed_at TEXT, PRIMARY KEY(decision_id, horizon));
CREATE TABLE IF NOT EXISTS decision_context(
  decision_id TEXT PRIMARY KEY, proba REAL, proba_model TEXT, proba_ts INTEGER, expected_ret REAL,
  expected_n INTEGER, computed_at TEXT);
CREATE TABLE IF NOT EXISTS learning_log(
  id INTEGER PRIMARY KEY, key TEXT, ts TEXT, status TEXT, problem TEXT, hypothesis TEXT, experiment TEXT,
  result TEXT, validation TEXT, refs TEXT);
"""
APPEND_ONLY = ["decision_outcomes", "decision_context", "learning_log"]
STATUSES = ("open", "tested", "confirmed", "rejected")


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    for t in APPEND_ONLY:
        for op in ("UPDATE", "DELETE"):
            conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_{op.lower()} BEFORE {op} ON {t} "
                         f"BEGIN SELECT RAISE(ABORT, 'dziennik {t} jest tylko do dopisywania'); END;")
    conn.commit()


def _bars(conn, symbol: str, t0: int, t1: int) -> pd.DataFrame:
    return pd.read_sql_query("SELECT ts, high, low, close FROM bars WHERE symbol=? AND interval='1h' AND ts BETWEEN ? "
                             "AND ? ORDER BY ts", conn, params=[symbol, int(t0), int(t1)]).set_index("ts")


def _ref_and_cost(conn, d) -> tuple[float | None, float | None]:
    f = conn.execute("SELECT SUM(qty*price), SUM(qty), SUM(fee+slippage_cost) FROM fills WHERE decision_id=?",
                     (d["decision_id"],)).fetchone()
    if f[1]:
        notional = f[0]
        return f[0] / f[1], (f[2] / notional * 1e4) if notional else None
    return None, None


def resolve(conn, now_ts: int | None = None, limit: int = 20000) -> dict:
    """Uzupełnia wyniki decyzji, których horyzont już minął. Idempotentne."""
    ensure_schema(conn)
    last = conn.execute("SELECT MAX(ts) FROM bars WHERE interval='1h'").fetchone()[0]
    if last is None:
        return {"resolved": 0}
    now_ts = min(int(now_ts), int(last)) if now_ts is not None else int(last)
    rows = conn.execute("SELECT d.* FROM decisions d WHERE lower(d.action) IN ('buy','sell') AND d.ts <= ? AND "
                        "(SELECT COUNT(*) FROM decision_outcomes o WHERE o.decision_id=d.decision_id) < ? "
                        "ORDER BY d.ts LIMIT ?", (now_ts - BAR, len(HORIZONS), limit)).fetchall()
    n, miss = 0, 0
    for d in rows:
        done = {r[0] for r in conn.execute("SELECT horizon FROM decision_outcomes WHERE decision_id=?",
                                           (d["decision_id"],))}
        side = d["action"].lower()
        ref, cost = _ref_and_cost(conn, d)
        t = int(d["ts"])
        b = _bars(conn, d["symbol"], t, t + max(HORIZONS.values()) * BAR)
        if ref is None:
            ref = float(b["close"].get(t, np.nan)) if len(b) else np.nan
        for name, h in HORIZONS.items():
            end = t + h * BAR
            if name in done or end > now_ts:
                continue
            w = b.loc[(b.index > t) & (b.index <= end)]
            if end not in b.index or not np.isfinite(ref) or ref <= 0:
                vals = (None, None, None, "missing_price")
                miss += 1
            else:
                c_end = float(b.at[end, "close"])
                hi, lo = float(w["high"].max()), float(w["low"].min())
                vals = (*side_outcome(side, ref, c_end, hi, lo), "ok")
            conn.execute("INSERT OR IGNORE INTO decision_outcomes VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                         (d["decision_id"], name, end, side, ref if np.isfinite(ref) else None, *vals[:3], cost,
                          vals[3], db.now_iso()))
            n += 1
    conn.commit()
    return {"resolved": n, "missing_price": miss, "decisions_scanned": len(rows)}


def context(conn, limit: int = 20000) -> int:
    """Kontekst decyzji (prawdopodobieństwo ML, oczekiwany zwrot) — tylko z informacji sprzed decyzji."""
    ensure_schema(conn)
    has_pred = conn.execute("SELECT 1 FROM sqlite_master WHERE name='ml_predictions'").fetchone() is not None
    rows = conn.execute("SELECT * FROM decisions d WHERE lower(action) IN ('buy','sell') AND NOT EXISTS "
                        "(SELECT 1 FROM decision_context c WHERE c.decision_id=d.decision_id) ORDER BY ts LIMIT ?",
                        (limit,)).fetchall()
    for d in rows:
        t = int(d["ts"])
        p = conn.execute("SELECT proba, name, ts FROM ml_predictions WHERE symbol=? AND ts<=? AND ts>=? "
                         "ORDER BY ts DESC LIMIT 1", (d["symbol"], t, t - 2 * BAR)).fetchone() if has_pred else None
        e = conn.execute("SELECT AVG(o.ret), COUNT(o.ret) FROM decision_outcomes o JOIN decisions x USING(decision_id) "
                         "WHERE x.strategy_id=? AND lower(x.action)=? AND o.horizon='24h' AND o.status='ok' "
                         "AND o.ts_end <= ?", (d["strategy_id"], d["action"].lower(), t)).fetchone()
        conn.execute("INSERT OR IGNORE INTO decision_context VALUES(?,?,?,?,?,?,?)",
                     (d["decision_id"], p[0] if p else None, p[1] if p else None, p[2] if p else None,
                      e[0], int(e[1] or 0), db.now_iso()))
    conn.commit()
    return len(rows)


def report(conn) -> dict:
    """Podsumowanie: na horyzont — liczba, średni wynik, odsetek trafnych, MFE/MAE, koszt; oraz trafność
    oczekiwań (korelacja oczekiwanego i zrealizowanego wyniku 24 h)."""
    ensure_schema(conn)
    df = pd.read_sql_query("SELECT o.*, d.strategy_id FROM decision_outcomes o JOIN decisions d USING(decision_id) "
                           "WHERE o.status='ok'", conn)
    out = {"by_horizon": {}, "missing_price": conn.execute(
        "SELECT COUNT(*) FROM decision_outcomes WHERE status='missing_price'").fetchone()[0]}
    for h in HORIZONS:
        x = df[df["horizon"] == h]
        if len(x):
            out["by_horizon"][h] = {"n": int(len(x)), "mean_ret_bps": round(float(x["ret"].mean() * 1e4), 1),
                                    "hit_rate": round(float((x["ret"] > 0).mean()), 3),
                                    "mean_mfe_bps": round(float(x["mfe"].mean() * 1e4), 1),
                                    "mean_mae_bps": round(float(x["mae"].mean() * 1e4), 1),
                                    "mean_cost_bps": round(float(x["cost_bps"].mean()), 1)
                                    if x["cost_bps"].notna().any() else None}
    c = pd.read_sql_query("SELECT c.expected_ret, o.ret FROM decision_context c JOIN decision_outcomes o "
                          "USING(decision_id) WHERE o.horizon='24h' AND o.status='ok' AND c.expected_n >= 20", conn)
    out["expectation_vs_realized_24h"] = {"n": int(len(c)), "corr": round(float(c.corr().iloc[0, 1]), 3)
                                          if len(c) > 30 else None}
    return out


# ------------------------------------------------------------------ pkt 16: pamięć błędów i sukcesów
def _windows_disjoint(a, b) -> bool:
    return a[1] < b[0] or b[1] < a[0]


def side_outcome(side: str, ref: float, c_end: float, hi: float, lo: float) -> tuple[float, float, float]:
    """(wynik, MFE, MAE) decyzji względem ceny odniesienia. V2-M5: sprzedaż liczona symetrycznie do kupna
    (1 − c/ref), nie ref/c − 1 — ta postać jest wypukła i na martyngale zawyża średni wynik sprzedaży o ≈ σ²h."""
    if str(side).lower() == "buy":
        return c_end / ref - 1, hi / ref - 1, lo / ref - 1
    return 1 - c_end / ref, 1 - lo / ref, 1 - hi / ref


def learn(conn, key: str, status: str, problem: str, hypothesis: str, experiment: dict | None = None,
          result: dict | None = None, validation: dict | None = None, refs: list | None = None) -> int:
    """Dopisuje etap wpisu. `confirmed` tylko z walidacją na oknie danych rozłącznym z oknem eksperymentu
    (`experiment["data_window"]`, `validation["data_window"]` = [od_ts, do_ts]) i z wynikiem walidacji."""
    ensure_schema(conn)
    if status not in STATUSES:
        raise ValueError(f"nieznany status {status}")
    if status == "confirmed":
        ew = (experiment or {}).get("data_window")
        vw = (validation or {}).get("data_window")
        if not ew or not vw or not _windows_disjoint(ew, vw):
            raise ValueError("potwierdzenie wymaga niezależnej walidacji na danych rozłącznych z eksperymentem")
        if "passed" not in (validation or {}):
            raise ValueError("walidacja musi zawierać wynik (passed)")
        if not validation["passed"]:
            raise ValueError("walidacja nie przeszła — status to 'rejected', nie 'confirmed'")
    cur = conn.execute("INSERT INTO learning_log(key,ts,status,problem,hypothesis,experiment,result,validation,refs) "
                       "VALUES(?,?,?,?,?,?,?,?,?)",
                       (key, db.now_iso(), status, problem, hypothesis, json.dumps(experiment or {}, default=str),
                        json.dumps(result or {}, default=str), json.dumps(validation or {}, default=str),
                        json.dumps(refs or [])))
    conn.commit()
    return int(cur.lastrowid)


def learning_state(conn) -> pd.DataFrame:
    """Bieżący stan każdego wpisu (ostatni wiersz) z pełną historią liczby etapów."""
    ensure_schema(conn)
    return pd.read_sql_query("SELECT l.key, l.status, l.ts, l.problem, l.hypothesis, l.result, l.validation, "
                             "(SELECT COUNT(*) FROM learning_log x WHERE x.key=l.key) AS steps FROM learning_log l "
                             "WHERE l.id = (SELECT MAX(id) FROM learning_log y WHERE y.key=l.key) ORDER BY l.ts", conn)


def seed(conn, path) -> int:
    """Wczytuje wpisy z pliku (lista etapów w kolejności). Dopisuje tylko etapy (key, status), których jeszcze nie
    ma — idempotentne, nie zmienia istniejących wierszy."""
    import pathlib
    p = pathlib.Path(path)
    if not p.exists():
        return 0
    ensure_schema(conn)
    n = 0
    for e in json.loads(p.read_text(encoding="utf-8")):
        if conn.execute("SELECT 1 FROM learning_log WHERE key=? AND status=?", (e["key"], e["status"])).fetchone():
            continue
        learn(conn, e["key"], e["status"], e["problem"], e["hypothesis"], e.get("experiment"), e.get("result"),
              e.get("validation"), e.get("refs"))
        n += 1
    return n
