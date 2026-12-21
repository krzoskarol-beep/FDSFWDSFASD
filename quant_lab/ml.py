"""Uczenie maszynowe walk-forward (rozdz. 23 rodzina 71–80, agent 09, rozdz. 35 rollback).

Cechy są liczone z danych do świecy t. Etykieta (zwrot w horyzoncie h po kosztach) jest znana dopiero
w t+h, więc model trenowany w punkcie k widzi tylko próbki z t ≤ k − h. Każdy model ma wersję w rejestrze;
nowa wersja gorsza na walidacji od poprzedniej albo z błędem jest wycofywana (rollback).
"""
from __future__ import annotations

import json
from pathlib import Path
import pickle
import uuid
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import db
from . import indicators as ind

from .timegrid import forward_returns, grid  # noqa: E402  (AUDIT V2 P0-3)

FEATURES = ["r1", "r6", "r24", "r72", "vol24", "volz", "rsi14", "dsma50", "dsma200", "imb", "mkt24", "xrank24"]


def features(close: pd.DataFrame, volume: pd.DataFrame, taker_buy: pd.DataFrame | None = None,
             market: str = "BTC") -> dict[str, pd.DataFrame]:
    """Cechy liczone na regularnej siatce czasowej (AUDIT V2 P0-3): „r24” to zawsze 24 h wstecz, a okno kroczące
    obejmujące lukę daje NaN zamiast łączyć odległe w czasie świece. Wynik na indeksie wejścia."""
    base = close.index
    close, volume = grid(close), grid(volume)
    taker_buy = grid(taker_buy) if taker_buy is not None else None
    f = _features(close, volume, taker_buy, market)
    return {k: v.reindex(base) for k, v in f.items()}


def _features(close, volume, taker_buy, market):
    f = {
        "r1": ind.returns(close, 1), "r6": ind.returns(close, 6), "r24": ind.returns(close, 24),
        "r72": ind.returns(close, 72), "vol24": ind.vol(close, 24),
        "volz": ind.zscore(np.log1p(volume), 72), "rsi14": ind.rsi(close, 14) / 100 - 0.5,
        "dsma50": close / ind.sma(close, 50) - 1, "dsma200": close / ind.sma(close, 200) - 1,
    }
    if taker_buy is not None and taker_buy.notna().any().any():
        f["imb"] = (taker_buy / volume.replace(0, np.nan) - 0.5).fillna(0.0)
    else:
        f["imb"] = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    mk = close[market] if market in close else close.iloc[:, 0]
    f["mkt24"] = pd.DataFrame({c: (mk / mk.shift(24) - 1) for c in close.columns})
    f["xrank24"] = f["r24"].rank(axis=1, pct=True) - 0.5
    return f


def stack(feats: dict[str, pd.DataFrame], cols: list[str]) -> pd.DataFrame:
    parts = {k: feats[k][cols].stack(future_stack=True) for k in FEATURES}
    return pd.DataFrame(parts)


@dataclass
class WFResult:
    proba: pd.DataFrame
    models: list[dict]
    final_model: object = None


class ModelUnavailable(RuntimeError):
    """Biblioteka modelu nie jest zainstalowana — model oznaczany jako niedostępny, nigdy nie podmieniany."""


MODEL_KINDS = ["logistic", "rf", "gbm", "xgboost", "lightgbm", "catboost", "ensemble"]
ENSEMBLE_MEMBERS = ["logistic", "rf", "xgboost", "lightgbm", "catboost"]


class SoftVoteEnsemble:
    """Średnia prawdopodobieństw dostępnych modeli składowych (miękkie głosowanie). Składowe, których
    biblioteki brakuje, są pomijane i wymienione w `skipped`."""

    def __init__(self, members=None, seed: int = 0):
        self.members = list(members or ENSEMBLE_MEMBERS)
        self.seed = seed
        self.models, self.skipped = [], []

    def fit(self, X, y):
        self.models, self.skipped = [], []
        for k in self.members:
            try:
                self.models.append((k, make_model(k, self.seed).fit(X, y)))
            except ModelUnavailable:
                self.skipped.append(k)
        if not self.models:
            raise ModelUnavailable("brak dostępnych modeli składowych")
        self.classes_ = np.array([0.0, 1.0])
        return self

    def predict_proba(self, X):
        p = np.mean([m.predict_proba(X)[:, 1] for _, m in self.models], axis=0)
        return np.column_stack([1 - p, p])


def make_model(kind: str, seed: int = 0):
    """Modele klasyfikacji kierunku: regresja logistyczna (punkt odniesienia), las losowy, boosting
    (sklearn, XGBoost, LightGBM, CatBoost) i zespół. Parametry celowo konserwatywne (płytkie drzewa,
    regularyzacja) — dane finansowe mają mały stosunek sygnału do szumu."""
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=300))
    if kind == "gbm":
        return HistGradientBoostingClassifier(max_depth=3, max_iter=80, learning_rate=0.05, l2_regularization=1.0,
                                              random_state=seed)
    if kind == "rf":
        from sklearn.ensemble import RandomForestClassifier
        return RandomForestClassifier(n_estimators=150, max_depth=6, min_samples_leaf=50, n_jobs=-1,
                                      random_state=seed)
    if kind == "xgboost":
        try:
            from xgboost import XGBClassifier
        except ImportError as e:
            raise ModelUnavailable(f"xgboost: {e}") from e
        return XGBClassifier(n_estimators=150, max_depth=3, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                             reg_lambda=1.0, eval_metric="logloss", n_jobs=2, random_state=seed)
    if kind == "lightgbm":
        try:
            from lightgbm import LGBMClassifier
        except ImportError as e:
            raise ModelUnavailable(f"lightgbm: {e}") from e
        return LGBMClassifier(n_estimators=150, num_leaves=15, max_depth=4, learning_rate=0.05, min_child_samples=50,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, n_jobs=2,
                              random_state=seed, verbose=-1)
    if kind == "catboost":
        try:
            from catboost import CatBoostClassifier
        except ImportError as e:
            raise ModelUnavailable(f"catboost: {e}") from e
        return CatBoostClassifier(iterations=150, depth=4, learning_rate=0.05, l2_leaf_reg=3.0, random_seed=seed,
                                  verbose=False, allow_writing_files=False, thread_count=2)
    if kind == "ensemble":
        return SoftVoteEnsemble(seed=seed)
    raise ValueError(kind)


def walk_forward(close: pd.DataFrame, volume: pd.DataFrame, taker_buy: pd.DataFrame | None, kind: str = "logistic",
                 horizon: int = 24, threshold: float = 0.004, retrain_every: int = 720, min_train: int = 2000,
                 conn=None, name: str | None = None) -> WFResult:
    feats = features(close, volume, taker_buy)
    cols = list(close.columns)
    X = stack(feats, cols)
    fwd = forward_returns(close, horizon)                    # czas rzeczywisty, nie wiersze (P0-3)
    y = (fwd.stack(future_stack=True) > threshold).astype(float).where(fwd.stack(future_stack=True).notna())
    idx = close.index
    proba = pd.DataFrame(np.nan, index=idx, columns=cols)
    models, prev = [], None
    pos = list(range(min_train // max(1, len(cols)) + horizon, len(idx), retrain_every))
    for k in pos:
        t_k = idx[k]
        train_end = int(idx[k]) - horizon * 3600       # etykiety (koniec t + horyzont) znane do t_k — czas, nie wiersze
        tr = X.loc[X.index.get_level_values(0) < train_end]
        yt = y.loc[tr.index]
        ok = tr.notna().all(axis=1) & yt.notna()
        tr, yt = tr[ok], yt[ok]
        if len(tr) < min_train or yt.nunique() < 2:
            continue
        n_val = max(200, len(tr) // 5)
        model = make_model(kind)
        status, auc = "active", None
        try:
            model.fit(tr.iloc[:-n_val], yt.iloc[:-n_val])
            pv = model.predict_proba(tr.iloc[-n_val:])[:, 1]
            auc = float(roc_auc_score(yt.iloc[-n_val:], pv)) if yt.iloc[-n_val:].nunique() > 1 else 0.5
            model.fit(tr, yt)
        except Exception as e:  # noqa: BLE001
            status = f"error: {e}"
        # Porównanie uczciwe: kandydat (AUC na odłożonej części) kontra obecny model oceniony na okresie, w którym
        # był faktycznie używany (poza jego próbą uczącą, etykiety już znane). Nie porównujemy ze starym,
        # jednorazowym AUC z chwili wdrożenia — to utrwalałoby szczęśliwy wynik.
        live_auc = None
        if prev is not None:
            seg = tr[tr.index.get_level_values(0) >= prev["since"]]
            ys = yt.loc[seg.index]
            if len(seg) >= 100 and ys.nunique() > 1:
                try:
                    live_auc = float(roc_auc_score(ys, prev["model"].predict_proba(seg)[:, 1]))
                except Exception:  # noqa: BLE001
                    live_auc = None
        bench = live_auc if live_auc is not None else (prev["auc"] if prev is not None else None)
        if prev is not None and (status != "active" or (auc is not None and auc < bench - 0.03)):
            meta = {"t": int(t_k), "auc": auc, "status": "rolled_back", "kept_version": prev["version"],
                    "kept_live_auc": live_auc}
            models.append(meta)
            model_use = prev["model"]
        else:
            ver = (prev["version"] + 1) if prev else 1
            prev = {"model": model, "auc": auc if auc is not None else 0.5, "version": ver, "since": t_k}
            models.append({"t": int(t_k), "auc": auc, "status": status, "version": ver, "n_train": len(tr),
                           "replaced_live_auc": live_auc})
            model_use = model
        end = idx[pos[pos.index(k) + 1]] if pos.index(k) + 1 < len(pos) else idx[-1] + 1
        te = X.loc[(X.index.get_level_values(0) >= t_k) & (X.index.get_level_values(0) < end)]
        te = te[te.notna().all(axis=1)]
        if len(te):
            p = model_use.predict_proba(te)[:, 1]
            s = pd.Series(p, index=te.index).unstack()
            proba.loc[s.index, s.columns] = s.values
    if conn is not None and name and prev is not None:
        register(conn, name, prev["version"], models[-1] if models else {}, prev["model"])
    return WFResult(proba, models, prev["model"] if prev else None)


def register_history(conn, name: str, res: WFResult, model_dir=None) -> int:
    """Zapisuje do rejestru każdą wersję z walk-forward (aktywne, wycofane, błędne). Identyfikator zawiera
    znacznik przebiegu, więc ponowny backtest dopisuje nowe wiersze zamiast nadpisywać historię.
    Ostatnia aktywna wersja zapisywana na dysk, jeśli podano katalog."""
    run = db.now_iso().replace(":", "").replace("-", "")[:15] + uuid.uuid4().hex[:4]
    n, last_ver = 0, max((m.get("version", 0) for m in res.models), default=0)
    for i, m in enumerate(res.models):
        meta = dict(m, run=run)
        if m.get("status") == "rolled_back":
            conn.execute("INSERT INTO models VALUES(?,?,?,?,?,?,?,?)",
                         (f"{name}-r{run}-{i}", name, m.get("kept_version"), db.now_iso(), m.get("t"),
                          json.dumps(meta, default=str), "rolled_back", None))
            n += 1
            continue
        path = None
        if model_dir is not None and m.get("version") == last_ver and res.final_model is not None:
            Path(model_dir).mkdir(parents=True, exist_ok=True)
            path = Path(model_dir) / f"{name}-v{last_ver}-{run}.pkl"
        register(conn, name, m["version"], meta, res.final_model if path else None, path,
                 model_id=f"{name}-v{m['version']}-{run}-{i}")
        n += 1
    conn.commit()
    return n


def register(conn, name: str, version: int, metrics: dict, model=None, path=None, model_id: str | None = None) -> str:
    mid = model_id or f"{name}-v{version}"
    blob_path = None
    if model is not None and path is not None:
        blob_path = str(path)
        with open(path, "wb") as fh:
            pickle.dump(model, fh)
    conn.execute("INSERT OR REPLACE INTO models VALUES(?,?,?,?,?,?,?,?)",
                 (mid, name, version, db.now_iso(), metrics.get("t"), json.dumps(metrics, default=str),
                  metrics.get("status", "active"), blob_path))
    conn.commit()
    return mid


def rollback(conn, name: str) -> str | None:
    """Wycofuje najnowszą aktywną wersję modelu i przywraca poprzednią (rozdz. 35)."""
    rows = conn.execute("SELECT model_id, version, status FROM models WHERE name=? ORDER BY version DESC",
                        (name,)).fetchall()
    active = [r for r in rows if r["status"] == "active"]
    if len(active) < 2:
        return None
    conn.execute("UPDATE models SET status='rolled_back' WHERE model_id=?", (active[0]["model_id"],))
    conn.commit()
    db.incident(conn, "model_rollback", "medium", {"model": active[0]["model_id"], "restored": active[1]["model_id"]},
                cause="wadliwa wersja modelu", resolution=f"przywrócono {active[1]['model_id']}")
    return active[1]["model_id"]
