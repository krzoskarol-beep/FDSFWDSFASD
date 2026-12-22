"""Eksploatacja modeli ML (etap 4): champion/challenger, dryf, zmiana reżimu, wersjonowanie, wycofanie.

Zasady:
- Porównanie konfiguracji modeli jest uczciwe: każdy kandydat (także obecny champion) jest trenowany na tych
  samych danych sprzed okna oceny (z przerwą równą horyzontowi etykiety — „purge”) i oceniany na tym samym
  oknie. Nie porównujemy modelu, który widział okno oceny, z modelem, który go nie widział.
- Zmiana modelu wymaga przewagi POZA PRÓBĄ i PO KOSZTACH: średni wynik netto na transakcję (po kosztach
  wejścia i wyjścia) lepszy o margines, przy minimalnej liczbie transakcji i AUC nie gorszym od championa.
  Model, który na oknie oceny traci po kosztach, nie zostaje wdrożony (brak modelu = brak sygnału).
- Każdy model ma wersję i skrót zbioru danych, na którym go wytrenowano (tabela `datasets`).
- Prognozy wdrożonego modelu są zapisywane w chwili ich wydania (`ml_predictions`); gdy etykiety stają się
  znane, liczona jest skuteczność na żywo. Pogorszenie (strata po kosztach i AUC < 0,5) albo silny dryf cech
  → automatyczne przywrócenie poprzedniego championa i incydent.
"""
from __future__ import annotations

import hashlib
import json
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from . import db, ml

log = logging.getLogger(__name__)

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS datasets(
         dataset_id TEXT PRIMARY KEY, sha256 TEXT, start_ts INTEGER, end_ts INTEGER, n_rows INTEGER,
         features TEXT, label TEXT, created_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS ml_decisions(
         id INTEGER PRIMARY KEY, ts INTEGER, name TEXT, decision TEXT, champion_kind TEXT, new_kind TEXT,
         reason TEXT, results TEXT, dataset_id TEXT, eval_start INTEGER, eval_end INTEGER, created_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS ml_predictions(
         ts INTEGER, name TEXT, model_id TEXT, symbol TEXT, proba REAL, horizon INTEGER, created_at TEXT,
         PRIMARY KEY(ts, name, symbol))""",
]
APPEND_ONLY = ["datasets", "ml_decisions", "ml_predictions"]


def ensure_schema(conn) -> None:
    for q in SCHEMA:
        conn.execute(q)
    for t in APPEND_ONLY:
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_update BEFORE UPDATE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, 'tabela {t} jest tylko do dopisywania'); END;")
        conn.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_delete BEFORE DELETE ON {t} "
                     f"BEGIN SELECT RAISE(ABORT, 'tabela {t} jest tylko do dopisywania'); END;")
    conn.commit()


# ------------------------------------------------------------------------------------------ wersjonowanie
def dataset_version(X: pd.DataFrame, y: pd.Series, label: str) -> dict:
    """Skrót zbioru uczącego: wartości cech, etykiet, nazw cech i znaczników czasu."""
    h = hashlib.sha256()
    h.update(json.dumps(list(X.columns)).encode())
    h.update(label.encode())
    h.update(np.ascontiguousarray(X.to_numpy(dtype=float)).tobytes())
    h.update(np.ascontiguousarray(y.to_numpy(dtype=float)).tobytes())
    t = X.index.get_level_values(0)
    h.update(np.asarray(t, dtype=np.int64).tobytes())
    sha = h.hexdigest()
    return {"dataset_id": "DS-" + sha[:16], "sha256": sha, "start_ts": int(t.min()), "end_ts": int(t.max()),
            "n_rows": int(len(X)), "features": list(X.columns), "label": label}


def save_dataset(conn, dv: dict) -> str:
    ensure_schema(conn)
    conn.execute("INSERT OR IGNORE INTO datasets VALUES(?,?,?,?,?,?,?,?)",
                 (dv["dataset_id"], dv["sha256"], dv["start_ts"], dv["end_ts"], dv["n_rows"],
                  json.dumps(dv["features"]), dv["label"], db.now_iso()))
    return dv["dataset_id"]


# ------------------------------------------------------------------------------------------ dryf i reżim
def psi(ref, cur, bins: int = 10) -> float:
    """Population Stability Index: < 0,1 stabilnie, 0,1–0,25 umiarkowany dryf, > 0,25 silny dryf."""
    ref = np.asarray(ref, dtype=float)
    cur = np.asarray(cur, dtype=float)
    ref, cur = ref[np.isfinite(ref)], cur[np.isfinite(cur)]
    if len(ref) < bins * 5 or len(cur) < bins * 5:
        return float("nan")
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    a = np.histogram(ref, edges)[0] / len(ref)
    b = np.histogram(cur, edges)[0] / len(cur)
    a, b = np.clip(a, 1e-4, None), np.clip(b, 1e-4, None)
    return float(np.sum((b - a) * np.log(b / a)))


def feature_drift(X_ref: pd.DataFrame, X_cur: pd.DataFrame, alarm: float = 0.25) -> dict:
    vals = {c: psi(X_ref[c], X_cur[c]) for c in X_ref.columns if c in X_cur}
    finite = {k: v for k, v in vals.items() if np.isfinite(v)}
    worst = max(finite, key=finite.get) if finite else None
    return {"psi": {k: round(v, 4) for k, v in finite.items()}, "max_psi": finite.get(worst, float("nan")),
            "worst": worst, "alarm": bool(worst is not None and finite[worst] > alarm)}


def regime_change(returns: pd.Series, recent: int = 168, reference: int = 720, vol_ratio_alarm: float = 2.0) -> dict:
    """Zmiana reżimu rynku: porównanie ostatnich `recent` świec z `reference` wcześniejszych — stosunek
    zmienności (alarm przy ≥ 2× lub ≤ 0,5×) i przesunięcie średniej (statystyka t Welcha, alarm |t| ≥ 3)."""
    r = pd.Series(returns).dropna().to_numpy(dtype=float)
    if len(r) < recent + reference:
        return {"changed": False, "reason": "za mało danych", "n": int(len(r))}
    cur, ref = r[-recent:], r[-recent - reference:-recent]
    sv, sr = cur.std(ddof=1), ref.std(ddof=1)
    ratio = float(sv / sr) if sr > 0 else float("inf")
    t = float((cur.mean() - ref.mean()) / np.sqrt(sv ** 2 / len(cur) + sr ** 2 / len(ref))) if sv + sr > 0 else 0.0
    changed = ratio >= vol_ratio_alarm or ratio <= 1 / vol_ratio_alarm or abs(t) >= 3.0
    return {"changed": bool(changed), "vol_ratio": round(ratio, 3), "t_mean": round(t, 3)}


# ------------------------------------------------------------------------------------------ ocena po kosztach
def econ_score(proba: np.ndarray, fwd: np.ndarray, times: np.ndarray, cost: float, horizon: int,
               threshold: float = 0.55, bar_seconds: int = 3600) -> dict:
    """Wynik ekonomiczny sygnału poza próbą: pozycja długa w instrumencie, gdy p > threshold, trzymana przez
    horyzont; liczone tylko co `horizon` świec (transakcje się nie nakładają). Wynik netto = zwrot − koszt
    wejścia i wyjścia."""
    proba, fwd, times = np.asarray(proba), np.asarray(fwd), np.asarray(times, dtype=np.int64)
    ok = np.isfinite(proba) & np.isfinite(fwd)
    step = (times // bar_seconds) % max(horizon, 1) == 0
    sel = ok & step & (proba > threshold)
    net = fwd[sel] - cost
    sd = float(net.std(ddof=1)) if len(net) > 1 else float("nan")
    return {"n": int(sel.sum()), "mean_net": float(net.mean()) if len(net) else 0.0,
            "total_net": float(net.sum()) if len(net) else 0.0,
            "hit": float((net > 0).mean()) if len(net) else float("nan"),
            "t": float(net.mean() / sd * np.sqrt(len(net))) if len(net) > 1 and sd > 0 else 0.0}


def evaluate_kind(kind: str, Xtr, ytr, Xev, yev, fwd_ev, times_ev, cost: float, horizon: int, seed: int = 0) -> dict:
    """Jedno okno: trening na (Xtr, ytr), ocena na oknie poza próbą."""
    return evaluate_windows(kind, [(Xtr, ytr, Xev, yev, fwd_ev, times_ev)], cost, horizon, seed)


def evaluate_windows(kind: str, windows: list, cost: float, horizon: int, seed: int = 0) -> dict:
    """Kolejne, rozłączne okna oceny; dla każdego model trenowany tylko na danych sprzed okna. Wynik łączny
    (wszystkie prognozy poza próbą razem) i wynik każdego okna osobno."""
    ps, fs, ts, ys, per = [], [], [], [], []
    for Xtr, ytr, Xev, yev, fwd_ev, times_ev in windows:
        try:
            m = ml.make_model(kind, seed).fit(Xtr, ytr)
        except ml.ModelUnavailable as e:
            return {"kind": kind, "status": "unavailable", "error": str(e)}
        except Exception as e:  # noqa: BLE001
            return {"kind": kind, "status": "error", "error": f"{type(e).__name__}: {e}"[:300]}
        p = m.predict_proba(Xev)[:, 1]
        e = econ_score(p, fwd_ev, times_ev, cost, horizon)
        per.append({"n": e["n"], "mean_net": round(e["mean_net"], 6)})
        ps.append(p), fs.append(np.asarray(fwd_ev)), ts.append(np.asarray(times_ev)), ys.append(np.asarray(yev))
    p, f, t, yv = (np.concatenate(a) for a in (ps, fs, ts, ys))
    auc = float(roc_auc_score(yv, p)) if len(np.unique(yv)) > 1 else 0.5
    return {"kind": kind, "status": "ok", "auc": round(auc, 4), "econ": econ_score(p, f, t, cost, horizon),
            "windows": per}


def _beats(ch: dict, champ: dict | None, margin: float, min_trades: int, auc_tol: float,
           min_t: float = 2.0, min_window_trades: int = 5) -> tuple[bool, str]:
    e = ch["econ"]
    if e["n"] < min_trades:
        return False, f"za mało transakcji poza próbą ({e['n']} < {min_trades})"
    if e["mean_net"] <= 0:
        return False, f"strata po kosztach poza próbą ({e['mean_net']:.5f} na transakcję)"
    win = [w for w in ch.get("windows", []) if w["n"] >= min_window_trades]
    if len(ch.get("windows", [])) > 1:
        if len(win) < 2:
            return False, "wynik tylko z jednego okna oceny — pojedynczy wynik nie wystarcza"
        bad = [w for w in win if w["mean_net"] <= 0]
        if bad:
            return False, f"strata po kosztach w {len(bad)} z {len(win)} okien oceny (niestabilne)"
    if e.get("t", 0.0) < min_t:
        return False, f"przewaga nieistotna statystycznie (t = {e.get('t', 0.0):.2f} < {min_t})"
    if champ is None or champ.get("status") != "ok":
        return True, "brak championa z wynikiem; dodatni wynik netto poza próbą"
    if ch["auc"] < champ["auc"] - auc_tol:
        return False, f"AUC {ch['auc']} gorsze od championa {champ['auc']}"
    if e["mean_net"] < champ["econ"]["mean_net"] + margin:
        return False, (f"przewaga po kosztach za mała ({e['mean_net']:.5f} vs {champ['econ']['mean_net']:.5f} "
                       f"+ margines {margin})")
    return True, f"lepszy po kosztach poza próbą ({e['mean_net']:.5f} vs {champ['econ']['mean_net']:.5f})"


# ------------------------------------------------------------------------------------------ rejestr
DEP_LIBS = ("numpy", "pandas", "sklearn", "xgboost", "lightgbm", "catboost")


def env_fingerprint() -> dict:
    """Wersje bibliotek, od których zależy model (AUDIT V2 pkt 19: zmiana zależności unieważnia model)."""
    import importlib
    import platform
    out = {"python": platform.python_version()}
    for lib in DEP_LIBS:
        try:
            out[lib] = importlib.import_module(lib).__version__
        except Exception:  # noqa: BLE001
            out[lib] = None
    return out


def dependency_check(row) -> dict:
    """Porównuje wersje bibliotek zapisane przy rejestracji modelu z bieżącymi. Model bez zapisu wersji
    (sprzed tej zmiany) jest oznaczany jako nieweryfikowalny, ale nie wycofywany automatycznie."""
    if row is None:
        return {"changed": False, "status": "no_model"}
    saved = json.loads(row["metrics"] or "{}").get("env")
    if not saved:
        return {"changed": False, "status": "unknown_env"}
    now = env_fingerprint()
    diff = {k: (saved.get(k), now.get(k)) for k in set(saved) | set(now) if saved.get(k) != now.get(k)}
    return {"changed": bool(diff), "status": "changed" if diff else "same", "diff": diff}


def champion(conn, name: str):
    return conn.execute("SELECT * FROM models WHERE name=? AND status='champion' ORDER BY created_at DESC, "
                        "version DESC LIMIT 1", (name,)).fetchone()


def _load(row):
    if row is None or not row["path"] or not Path(row["path"]).exists():
        return None
    with open(row["path"], "rb") as fh:
        return pickle.load(fh)


def _set_status(conn, model_id: str, status: str) -> None:
    conn.execute("UPDATE models SET status=? WHERE model_id=?", (status, model_id))


def champion_challenger(conn, name: str, X: pd.DataFrame, y: pd.Series, fwd: pd.Series, now_ts: int,
                        horizon: int, cost: float, kinds=None, eval_bars: int = 720, train_bars: int = 2160,
                        model_dir=None, margin: float = 0.0005, min_trades: int = 30, auc_tol: float = 0.005,
                        seed: int = 0, bar_seconds: int = 3600, n_windows: int = 3, min_t: float = 2.0) -> dict:
    """Jedna runda: kandydaci vs champion na tym samym oknie oceny; ewentualna zmiana championa."""
    ensure_schema(conn)
    kinds = list(kinds or ml.MODEL_KINDS)
    t = X.index.get_level_values(0).to_numpy(dtype=np.int64)
    known = now_ts - horizon * bar_seconds                 # etykiety znane tylko dla t ≤ known
    ok = X.notna().all(axis=1).to_numpy() & y.notna().to_numpy() & fwd.notna().to_numpy()
    # n_windows kolejnych, rozłącznych okien oceny kończących się w chwili `known`; każde z własnym treningiem
    # na danych sprzed okna (purge = horyzont). Ostatnie okno: [eval_start, eval_end].
    eval_end = known
    eval_start = eval_end - eval_bars * bar_seconds
    train_end = eval_start - horizon * bar_seconds         # purge: etykiety treningu kończą się przed oknem
    train_start = train_end - train_bars * bar_seconds
    windows, spans = [], []
    for w in range(n_windows - 1, -1, -1):
        we = eval_end - w * eval_bars * bar_seconds
        ws = we - eval_bars * bar_seconds
        te = ws - horizon * bar_seconds
        tr_w = ok & (t >= te - train_bars * bar_seconds) & (t < te)
        ev_w = ok & (t >= ws) & ((t < we) if w else (t <= we))
        if tr_w.sum() < 500 or ev_w.sum() < 200 or y[tr_w].nunique() < 2:
            continue
        windows.append((X[tr_w], y[tr_w], X[ev_w], y[ev_w].to_numpy(), fwd[ev_w].to_numpy(), t[ev_w]))
        spans.append([int(ws), int(we)])
    tr = ok & (t >= train_start) & (t < train_end)
    ev = ok & (t >= eval_start) & (t <= eval_end)
    res = {"name": name, "now_ts": int(now_ts), "train": [int(train_start), int(train_end)],
           "eval": [int(eval_start), int(eval_end)], "n_train": int(tr.sum()), "n_eval": int(ev.sum()),
           "windows": spans}
    if not windows or tr.sum() < 500 or ev.sum() < 200 or y[tr].nunique() < 2:
        res["decision"] = "skipped"
        res["reason"] = "za mało danych z znanymi etykietami"
        return res
    champ_row = champion(conn, name)
    champ_kind = json.loads(champ_row["metrics"]).get("kind") if champ_row is not None else None
    cand = kinds if champ_kind is None or champ_kind in kinds else kinds + [champ_kind]
    results = {k: evaluate_windows(k, windows, cost, horizon, seed) for k in cand}
    res["results"] = results
    champ_res = results.get(champ_kind) if champ_kind else None
    best, why = None, "żaden kandydat nie spełnił warunków"
    order = sorted((r for r in results.values() if r.get("status") == "ok" and r["kind"] != champ_kind),
                   key=lambda r: r["econ"]["mean_net"], reverse=True)
    reasons = {}
    for r in order:
        okk, why_k = _beats(r, champ_res, margin, min_trades, auc_tol, min_t)
        reasons[r["kind"]] = why_k
        if okk:
            best, why = r, why_k
            break
    res["reasons"] = reasons
    # zbiór do finalnego dopasowania: wszystkie dane z etykietą znaną w chwili now (bez okna oceny w purge)
    fin = ok & (t >= eval_end - train_bars * bar_seconds) & (t <= known)
    dv = dataset_version(X[fin], y[fin], f"fwd{horizon}>cost")
    ds_id = save_dataset(conn, dv)
    res["dataset_id"] = ds_id
    if best is None:
        decision = "keep" if champ_row is not None else "no_model"
        if champ_row is not None and champ_res is not None and champ_res.get("status") == "ok" \
                and champ_res["econ"]["n"] >= min_trades and champ_res["econ"]["mean_net"] <= 0:
            decision, why = "retire", (f"champion {champ_kind} traci po kosztach poza próbą "
                                       f"({champ_res['econ']['mean_net']:.5f}); brak lepszego kandydata")
            _set_status(conn, champ_row["model_id"], "retired")
    else:
        decision = "promote"
        model = ml.make_model(best["kind"], seed).fit(X[fin], y[fin])
        ver = (conn.execute("SELECT MAX(version) FROM models WHERE name=?", (name,)).fetchone()[0] or 0) + 1
        mid = f"{name}-v{ver}-{best['kind']}-{ds_id[3:11]}"
        path = None
        if model_dir is not None:
            Path(model_dir).mkdir(parents=True, exist_ok=True)
            path = Path(model_dir) / f"{mid}.pkl"
        if champ_row is not None:
            _set_status(conn, champ_row["model_id"], "retired")
        ml.register(conn, name, ver, {"t": int(known), "kind": best["kind"], "status": "champion",
                                      "dataset_id": ds_id, "auc_oos": best["auc"], "econ_oos": best["econ"],
                                      "eval": res["eval"], "previous": champ_row["model_id"] if champ_row else None,
                                      "reason": why, "env": env_fingerprint()}, model, path, model_id=mid)
        res["model_id"] = mid
    res["decision"], res["reason"] = decision, why
    conn.execute("INSERT INTO ml_decisions(ts,name,decision,champion_kind,new_kind,reason,results,dataset_id,"
                 "eval_start,eval_end,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                 (int(now_ts), name, decision, champ_kind, best["kind"] if best else None, why,
                  json.dumps(results, default=float), ds_id, int(eval_start), int(eval_end), db.now_iso()))
    conn.commit()
    return res


# ------------------------------------------------------------------------------------------ na żywo
def log_predictions(conn, name: str, X_now: pd.DataFrame, ts: int, horizon: int) -> int:
    """Zapisuje prognozy championa dla bieżącej świecy (przed poznaniem wyniku)."""
    ensure_schema(conn)
    row = champion(conn, name)
    if dependency_check(row)["changed"]:
        return 0                     # model z innymi wersjami bibliotek nie prognozuje (monitor go wycofa)
    model = _load(row)
    if model is None or X_now.empty:
        return 0
    Xn = X_now[X_now.notna().all(axis=1)]
    if Xn.empty:
        return 0
    p = model.predict_proba(Xn)[:, 1]
    syms = Xn.index.get_level_values(1) if Xn.index.nlevels > 1 else Xn.index
    for s, v in zip(syms, p):
        conn.execute("INSERT OR IGNORE INTO ml_predictions VALUES(?,?,?,?,?,?,?)",
                     (int(ts), name, row["model_id"], str(s), float(v), int(horizon), db.now_iso()))
    conn.commit()
    return len(p)


def monitor_and_rollback(conn, name: str, realized_fwd: pd.Series, cost: float, horizon: int,
                         X_ref: pd.DataFrame | None = None, X_cur: pd.DataFrame | None = None,
                         min_n: int = 30, bar_seconds: int = 3600) -> dict:
    """Skuteczność championa na żywo (prognozy zapisane wcześniej, etykiety już znane). Strata po kosztach
    przy AUC < 0,5, albo silny dryf cech → przywrócenie poprzedniego championa (jeśli istnieje)."""
    ensure_schema(conn)
    row = champion(conn, name)
    if row is None:
        return {"status": "no_champion"}
    pr = pd.read_sql_query("SELECT ts, symbol, proba FROM ml_predictions WHERE name=? AND model_id=?", conn,
                           params=[name, row["model_id"]])
    out = {"model_id": row["model_id"], "n_predictions": int(len(pr))}
    if len(pr):
        f = realized_fwd.rename("fwd").reset_index()
        f.columns = ["ts", "symbol", "fwd"]
        m = pr.merge(f, on=["ts", "symbol"], how="inner").dropna()
        out["n_known"] = int(len(m))
        if len(m) >= min_n:
            yb = (m["fwd"] > cost).astype(float)
            out["live_auc"] = float(roc_auc_score(yb, m["proba"])) if yb.nunique() > 1 else 0.5
            out["live_econ"] = econ_score(m["proba"].to_numpy(), m["fwd"].to_numpy(), m["ts"].to_numpy(), cost,
                                          horizon, bar_seconds=bar_seconds)
    if X_ref is not None and X_cur is not None:
        out["drift"] = feature_drift(X_ref, X_cur)
    # dryf koncepcji: zależność cecha → wynik się zmieniła (AUC na żywo wyraźnie niższe niż poza próbą przy
    # wyborze). Alarm informacyjny; samo w sobie nie wycofuje modelu (wycofuje strata po kosztach).
    auc_oos = json.loads(row["metrics"]).get("auc_oos")
    if "live_auc" in out and auc_oos is not None and out.get("n_known", 0) >= max(min_n, 200):
        out["concept_drift"] = {"auc_oos": auc_oos, "auc_live": out["live_auc"],
                                "alarm": bool(out["live_auc"] < auc_oos - 0.05)}
    out["dependencies"] = dependency_check(row)
    # V2-M4: sama strata po kosztach (n ≥ min_n) wycofuje championa — wcześniej wymagano też AUC < 0,5, a przy
    # jednoklasowych etykietach (wszystkie transakcje stratne) AUC ustawiano na 0,5, więc reguła nie działała
    degraded = ("live_econ" in out and out["live_econ"]["n"] >= min_n and out["live_econ"]["mean_net"] < 0)
    drifted = bool(out.get("drift", {}).get("alarm"))
    dep_changed = out["dependencies"]["changed"]
    out["degraded"], out["drifted"], out["dependency_changed"] = degraded, drifted, dep_changed
    if degraded or drifted or dep_changed:
        prev_id = json.loads(row["metrics"]).get("previous")
        _set_status(conn, row["model_id"], "rolled_back")
        restored = None
        prev = conn.execute("SELECT * FROM models WHERE model_id=?", (prev_id,)).fetchone() if prev_id else None
        if prev is not None and not dependency_check(prev)["changed"]:
            _set_status(conn, prev_id, "champion")
            restored = prev_id
        if degraded:
            cause = "pogorszenie na żywo (strata po kosztach)"
        elif drifted:
            cause = f"silny dryf cech (PSI {out['drift']['max_psi']:.2f} w {out['drift']['worst']})"
        else:
            cause = f"zmiana wersji bibliotek modelu {out['dependencies']['diff']}"
        db.incident(conn, "model_rollback", "medium", {"model": row["model_id"], "restored": restored, **{
            k: out[k] for k in ("live_auc", "live_econ") if k in out}}, cause=cause,
                    resolution=f"przywrócono {restored}" if restored else "brak poprzedniego modelu — bez sygnału ML")
        out["rolled_back"], out["restored"] = row["model_id"], restored
        conn.commit()
    return out


def build_xy(ctx, horizon: int = 24, cost: float = 0.0024):
    """Cechy (ml.features) i etykiety dla wszystkich instrumentów: y = 1, gdy zwrot w horyzoncie > koszt."""
    feats = ml.features(ctx.close, ctx.volume, ctx.taker_buy)
    cols = list(ctx.close.columns)
    X = ml.stack(feats, cols)
    fwd = ml.forward_returns(ctx.close, horizon).stack(future_stack=True).reindex(X.index)   # P0-3: czas, nie wiersze
    y = (fwd > cost).astype(float).where(fwd.notna())
    X.index = X.index.set_levels(X.index.levels[0].astype(np.int64), level=0)
    fwd.index, y.index = X.index, X.index
    return X, y, fwd


def hourly_ml(conn, ctx, model_dir=None, name: str = "cc-h24", horizon: int = 24, cost: float = 0.0024,
              min_new_bars: int = 24, kinds=None) -> dict:
    """Krok godzinowy: zapis prognoz championa; ocena na żywo i ewentualne wycofanie; nowa runda
    champion/challenger, gdy od poprzedniej przybyło co najmniej `min_new_bars` świec."""
    ensure_schema(conn)
    X, y, fwd = build_xy(ctx, horizon, cost)
    now = int(ctx.index[-1])
    out = {"now": now}
    t = X.index.get_level_values(0)
    out["predictions"] = log_predictions(conn, name, X[t == now], now, horizon)
    ref = X[(t < now - 720 * 3600) & (t >= now - 2880 * 3600)]
    cur = X[t >= now - 168 * 3600]
    out["monitor"] = monitor_and_rollback(conn, name, fwd, cost, horizon, ref, cur)
    mk = np.log(ctx.close.iloc[:, 0]).diff()
    out["regime"] = regime_change(mk)
    last = conn.execute("SELECT MAX(ts) FROM ml_decisions WHERE name=?", (name,)).fetchone()[0]
    if last is not None and now - int(last) < min_new_bars * 3600 and not out["regime"]["changed"]:
        out["round"] = {"decision": "skipped", "reason": f"za mało nowych danych od {last}"}
    else:
        r = champion_challenger(conn, name, X, y, fwd, now, horizon, cost, kinds=kinds, model_dir=model_dir)
        out["round"] = {k: r.get(k) for k in ("decision", "reason", "model_id", "dataset_id", "n_train", "n_eval")}
        out["round"]["scores"] = {k: (v.get("auc"), v.get("econ", {}).get("mean_net"), v.get("econ", {}).get("n"),
                                      v.get("status")) for k, v in (r.get("results") or {}).items()}
    return out
