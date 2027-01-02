"""Etap 4 audytu: modele ML, dryf, zmiana reżimu, champion/challenger, wersjonowanie, wycofanie.

Dane syntetyczne sprawdzają wyłącznie mechanikę (np. że lepszy model wygrywa, a przegrywający po kosztach
nie jest wdrażany) — nie są dowodem skuteczności modeli na rynku.
"""
import builtins
import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from quant_lab import db, ml, ml_ops

H = 3600


def panel(n_bars=4000, syms=("A", "B", "C", "D", "E", "F"), kind="nonlinear", seed=0, start=1_700_000_000 // H * H):
    """Cechy i etykiety z kontrolowaną zależnością: y zależy od |f0| (nieliniowo) albo od f0 (liniowo)."""
    rng = np.random.default_rng(seed)
    ts = start + np.arange(n_bars) * H
    idx = pd.MultiIndex.from_product([ts, list(syms)])
    n = len(idx)
    X = pd.DataFrame(rng.normal(size=(n, 4)), index=idx, columns=["f0", "f1", "f2", "f3"])
    if kind == "nonlinear":
        sig = (X["f0"].abs() > 1.0).astype(float) * 2 - 1
    elif kind == "linear":
        sig = np.sign(X["f0"])
    else:
        sig = pd.Series(0.0, index=idx)
    fwd = 0.01 * sig + rng.normal(0, 0.004, n)
    fwd = pd.Series(fwd, index=idx)
    y = (fwd > 0.0024).astype(float)
    return X, y, fwd, int(ts[-1])


@pytest.fixture()
def conn(tmp_path):
    return db.connect(tmp_path / "ml.sqlite")


def test_all_model_kinds_train_and_predict():
    X, y, _, _ = panel(400, kind="linear")
    for k in ml.MODEL_KINDS:
        m = ml.make_model(k).fit(X.iloc[:1800], y.iloc[:1800])
        p = m.predict_proba(X.iloc[1800:])[:, 1]
        assert p.shape == (600,) and np.all((p >= 0) & (p <= 1))
        assert ((p > 0.5) == y.iloc[1800:].to_numpy()).mean() > 0.8, k


def test_missing_library_is_reported_not_substituted(monkeypatch):
    real = builtins.__import__

    def fake(name, *a, **k):
        if name.startswith("catboost"):
            raise ImportError("brak pakietu (test)")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake)
    with pytest.raises(ml.ModelUnavailable):
        ml.make_model("catboost")
    X, y, _, _ = panel(300, kind="linear")
    e = ml.make_model("ensemble").fit(X, y)
    assert "catboost" in e.skipped and "catboost" not in [k for k, _ in e.models]
    r = ml_ops.evaluate_kind("catboost", X, y, X, y.to_numpy(), y.to_numpy(), X.index.get_level_values(0), 0.0, 24)
    assert r["status"] == "unavailable"


def test_ensemble_is_average_of_members():
    X, y, _, _ = panel(300, kind="linear")
    e = ml.make_model("ensemble").fit(X, y)
    ps = np.mean([m.predict_proba(X)[:, 1] for _, m in e.models], axis=0)
    assert np.allclose(e.predict_proba(X)[:, 1], ps) and len(e.models) == len(ml.ENSEMBLE_MEMBERS)


def test_psi_detects_feature_drift():
    rng = np.random.default_rng(0)
    a = rng.normal(size=5000)
    assert ml_ops.psi(a, rng.normal(size=5000)) < 0.05
    assert ml_ops.psi(a, rng.normal(1.0, 1.0, 5000)) > 0.25
    d = ml_ops.feature_drift(pd.DataFrame({"x": a, "z": a}), pd.DataFrame({"x": rng.normal(2, 1, 5000),
                                                                            "z": rng.normal(size=5000)}))
    assert d["alarm"] and d["worst"] == "x"


def test_regime_change_detects_volatility_shift_only_when_present():
    rng = np.random.default_rng(1)
    calm = pd.Series(rng.normal(0, 0.01, 2000))
    assert not ml_ops.regime_change(calm)["changed"]
    shock = pd.concat([calm, pd.Series(rng.normal(0, 0.03, 168))], ignore_index=True)
    r = ml_ops.regime_change(shock)
    assert r["changed"] and r["vol_ratio"] > 2


def test_dataset_version_is_deterministic_and_sensitive():
    X, y, _, _ = panel(200)
    a, b = ml_ops.dataset_version(X, y, "l"), ml_ops.dataset_version(X.copy(), y.copy(), "l")
    assert a["sha256"] == b["sha256"]
    X2 = X.copy()
    X2.iloc[5, 0] += 1e-9
    assert ml_ops.dataset_version(X2, y, "l")["sha256"] != a["sha256"]


def test_challenger_promoted_only_with_out_of_sample_after_cost_edge(conn, tmp_path):
    X, y, fwd, now = panel(4000, kind="nonlinear")
    r1 = ml_ops.champion_challenger(conn, "t", X, y, fwd, now, 24, 0.0024, kinds=["logistic"], model_dir=tmp_path)
    assert r1["decision"] in ("promote", "no_model")
    # logistyczna nie uchwyci |f0| > 1 → strata po kosztach poza próbą → nie wdrażamy
    assert r1["decision"] == "no_model", r1["reasons"]
    r2 = ml_ops.champion_challenger(conn, "t", X, y, fwd, now, 24, 0.0024, kinds=["logistic", "xgboost", "rf"],
                                    model_dir=tmp_path)
    assert r2["decision"] == "promote" and r2["model_id"]
    ch = ml_ops.champion(conn, "t")
    meta = json.loads(ch["metrics"])
    assert meta["kind"] in ("xgboost", "rf") and meta["econ_oos"]["mean_net"] > 0 and meta["dataset_id"]
    # purge: trening kończy się horyzont przed oknem oceny, a okno kończy się, gdy etykiety są znane
    assert r2["train"][1] == r2["eval"][0] - 24 * H and r2["eval"][1] == now - 24 * H
    # ten sam champion vs te same kandydaty → brak zmiany (przewaga musi przekroczyć margines)
    r3 = ml_ops.champion_challenger(conn, "t", X, y, fwd, now, 24, 0.0024, kinds=["logistic"], model_dir=tmp_path)
    assert r3["decision"] == "keep" and ml_ops.champion(conn, "t")["model_id"] == ch["model_id"]
    dec = conn.execute("SELECT decision FROM ml_decisions WHERE name='t' ORDER BY id").fetchall()
    assert [d[0] for d in dec] == ["no_model", "promote", "keep"]


def test_no_signal_data_never_deploys_a_model(conn, tmp_path):
    X, y, fwd, now = panel(3000, kind="none", seed=3)
    r = ml_ops.champion_challenger(conn, "n", X, y, fwd, now, 24, 0.0024, kinds=["logistic", "rf", "lightgbm"],
                                   model_dir=tmp_path)
    assert r["decision"] == "no_model" and ml_ops.champion(conn, "n") is None


def test_live_degradation_rolls_back_to_previous_champion(conn, tmp_path):
    X, y, fwd, now = panel(4000, kind="linear")
    ml_ops.champion_challenger(conn, "r", X, y, fwd, now - 2000 * H, 24, 0.0024, kinds=["logistic"],
                               model_dir=tmp_path)
    first = ml_ops.champion(conn, "r")["model_id"]
    Xn, yn, fn, _ = panel(4000, kind="nonlinear", seed=1)
    ml_ops.champion_challenger(conn, "r", Xn, yn, fn, now, 24, 0.0024, kinds=["xgboost"], model_dir=tmp_path,
                               margin=-1.0)                         # wymuszona zmiana do testu wycofania
    second = ml_ops.champion(conn, "r")["model_id"]
    assert second != first
    # zależność odwraca się: prognozy drugiego modelu (zapisywane co godzinę) przestają się sprawdzać
    t = Xn.index.get_level_values(0)
    for ts in np.unique(t)[-720:]:
        ml_ops.log_predictions(conn, "r", Xn[t == ts], int(ts), 24)
    out = ml_ops.monitor_and_rollback(conn, "r", -fn, 0.0024, 24)
    assert out["live_auc"] < 0.5 and out["live_econ"]["n"] >= 30
    assert out["degraded"] and out["rolled_back"] == second and out["restored"] == first
    assert ml_ops.champion(conn, "r")["model_id"] == first
    inc = conn.execute("SELECT kind FROM incidents WHERE kind='model_rollback'").fetchall()
    assert inc
    statuses = dict(conn.execute("SELECT model_id, status FROM models WHERE name='r'").fetchall())
    assert statuses[second] == "rolled_back"                         # historia zostaje, nic nie skasowane


def test_feature_drift_triggers_rollback(conn, tmp_path):
    X, y, fwd, now = panel(4000, kind="linear")
    ml_ops.champion_challenger(conn, "d", X, y, fwd, now, 24, 0.0024, kinds=["logistic"], model_dir=tmp_path)
    cur = X.iloc[-3000:].copy()
    cur["f1"] += 3.0
    out = ml_ops.monitor_and_rollback(conn, "d", fwd, 0.0024, 24, X.iloc[:6000], cur)
    assert out["drifted"] and out["drift"]["worst"] == "f1" and out["restored"] is None
    assert ml_ops.champion(conn, "d") is None                        # bez poprzednika → brak sygnału ML


def test_ml_tables_are_append_only(conn):
    ml_ops.ensure_schema(conn)
    conn.execute("INSERT INTO ml_decisions(ts,name,decision) VALUES(1,'x','keep')")
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE ml_decisions SET decision='promote'")
    X, y, _, _ = panel(50)
    ml_ops.save_dataset(conn, ml_ops.dataset_version(X, y, "l"))
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM datasets")


def test_hourly_ml_on_context_runs_and_skips_without_new_data(conn, ctx, tmp_path):
    out = ml_ops.hourly_ml(conn, ctx, tmp_path, kinds=["logistic", "lightgbm"])
    assert out["round"]["decision"] in ("promote", "no_model", "keep")
    assert set(out["round"]["scores"]) >= {"logistic", "lightgbm"}
    again = ml_ops.hourly_ml(conn, ctx, tmp_path, kinds=["logistic", "lightgbm"])
    assert again["round"]["decision"] == "skipped" or out["regime"]["changed"]
    X, _, _ = ml_ops.build_xy(ctx)
    t = X.index.get_level_values(0)
    assert t.max() == int(ctx.index[-1])                             # cechy do bieżącej świecy, bez przyszłości


def test_single_lucky_window_or_insignificant_edge_is_not_promoted():
    base = {"auc": 0.56, "status": "ok"}
    lucky = dict(base, econ={"n": 60, "mean_net": 0.004, "t": 2.5},
                 windows=[{"n": 20, "mean_net": -0.002}, {"n": 20, "mean_net": -0.001}, {"n": 20, "mean_net": 0.015}])
    ok, why = ml_ops._beats(lucky, None, 0.0005, 30, 0.005)
    assert not ok and "okien" in why
    one = dict(base, econ={"n": 40, "mean_net": 0.004, "t": 3.0},
               windows=[{"n": 0, "mean_net": 0.0}, {"n": 2, "mean_net": 0.01}, {"n": 38, "mean_net": 0.004}])
    assert not ml_ops._beats(one, None, 0.0005, 30, 0.005)[0]
    weak = dict(base, econ={"n": 90, "mean_net": 0.001, "t": 1.1},
                windows=[{"n": 30, "mean_net": 0.001}] * 3)
    ok, why = ml_ops._beats(weak, None, 0.0005, 30, 0.005)
    assert not ok and "istotna" in why
    good = dict(base, econ={"n": 90, "mean_net": 0.003, "t": 2.6}, windows=[{"n": 30, "mean_net": 0.003}] * 3)
    assert ml_ops._beats(good, None, 0.0005, 30, 0.005)[0]
