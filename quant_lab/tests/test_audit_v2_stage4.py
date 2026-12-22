"""AUDIT V2, etap 4: dziennik decyzji z wynikami, pamięć błędów/sukcesów, kalibracja, zależności i dryf."""
import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from quant_lab import calibration as cal, db, decision_log as dl, ml_ops
from quant_lab.tests.test_stage4_ml import panel

H = 3600
T0 = 1_760_000_000 // H * H


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "lab.sqlite")
    yield c
    c.close()


def _bars(conn, sym, closes, t0=T0, skip=()):
    for i, c in enumerate(closes):
        if i in skip:
            continue
        conn.execute("INSERT INTO bars VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     (sym, "1h", t0 + i * H, c, c * 1.01, c * 0.98, c, 100.0, 50.0, "test", "x"))
    conn.commit()


def _decision(conn, did, ts, sym, action, sid="S1"):
    conn.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                 (did, ts, "x", sid, sym, action, 0.3, "test", "{}", "h", None, "c"))
    conn.commit()


def test_outcomes_per_horizon_with_mfe_mae_and_direction(conn):
    closes = [100 + i for i in range(200)]                           # stały wzrost o 1 na godzinę
    _bars(conn, "BTC", closes)
    _decision(conn, "D1", T0 + 10 * H, "BTC", "BUY")
    _decision(conn, "D2", T0 + 10 * H, "BTC", "SELL")
    conn.execute("INSERT INTO fills(fill_id,seq,order_id,decision_id,strategy_id,ts,symbol,side,qty,price,ref_price,"
                 "fee,slippage_cost,partial,reason,prev_hash,hash,created_at) VALUES('F1',1,'O','D1','S1',?,"
                 "'BTC','buy',2,110,110,0.22,0.044,0,'x','','','x')", (T0 + 10 * H,))
    conn.commit()
    r = dl.resolve(conn)
    assert r["resolved"] == 12 and r["missing_price"] == 0
    o = {(d, h): (ret, mfe, mae, cost) for d, h, ret, mfe, mae, cost in conn.execute(
        "SELECT decision_id, horizon, ret, mfe, mae, cost_bps FROM decision_outcomes")}
    assert o[("D1", "24h")][0] == pytest.approx(134 / 110 - 1)       # cena wykonania z dziennika = 110
    assert o[("D1", "1h")][1] == pytest.approx(111 * 1.01 / 110 - 1)  # MFE z high
    assert o[("D1", "1h")][2] == pytest.approx(111 * 0.98 / 110 - 1)  # MAE z low
    assert o[("D1", "4h")][3] == pytest.approx((0.22 + 0.044) / 220 * 1e4)
    # sprzedaż przed wzrostem; V2-M5: wynik symetryczny do kupna (1 − c/ref), nie wypukłe ref/c − 1
    assert o[("D2", "24h")][0] == pytest.approx(1 - 134 / 110) and o[("D2", "24h")][0] < 0
    assert o[("D1", "24h")][0] + o[("D2", "24h")][0] == pytest.approx(0.0)
    assert dl.resolve(conn)["resolved"] == 0                         # idempotentne
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE decision_outcomes SET ret=1")
    rep = dl.report(conn)
    assert rep["by_horizon"]["24h"]["n"] == 2 and rep["missing_price"] == 0


def test_outcome_not_computed_before_horizon_and_missing_price_not_approximated(conn):
    _bars(conn, "ETH", [50.0] * 60, skip={34})                       # brak świecy dokładnie w t + 24 h
    _decision(conn, "D3", T0 + 10 * H, "ETH", "BUY")
    dl.resolve(conn, now_ts=T0 + 20 * H)                             # 24 h jeszcze nie minęło
    hs = {h for (h,) in conn.execute("SELECT horizon FROM decision_outcomes WHERE decision_id='D3'")}
    assert hs == {"1h", "4h"}
    dl.resolve(conn)
    st = dict(conn.execute("SELECT horizon, status FROM decision_outcomes WHERE decision_id='D3'").fetchall())
    assert st["24h"] == "missing_price" and st["12h"] == "ok" and "7d" not in st   # 7 d jeszcze nie minęło


def test_expected_return_uses_only_outcomes_known_before_decision(conn):
    _bars(conn, "SOL", [100 + (i % 7) for i in range(400)])
    for k in range(30):
        _decision(conn, f"A{k:02d}", T0 + (10 + 5 * k) * H, "SOL", "BUY")
    dl.resolve(conn)
    dl.context(conn)
    ctx = dict(conn.execute("SELECT decision_id, expected_n FROM decision_context").fetchall())
    ends = dict(conn.execute("SELECT decision_id, ts_end FROM decision_outcomes WHERE horizon='24h'").fetchall())
    ts = dict(conn.execute("SELECT decision_id, ts FROM decisions").fetchall())
    for did, n in ctx.items():
        assert n == sum(1 for d, e in ends.items() if e <= ts[did])  # tylko wyniki znane przed decyzją
    assert ctx["A00"] == 0 and ctx["A29"] > 0


def test_learning_log_requires_independent_validation_and_keeps_history(conn):
    exp = {"data_window": [100, 200]}
    dl.learn(conn, "h1", "open", "M01 nie używa ML", "agent ML poprawi M01")
    dl.learn(conn, "h1", "tested", "M01 nie używa ML", "agent ML poprawi M01", exp, {"delta_net_pct": 1.0})
    with pytest.raises(ValueError):                                  # walidacja na tych samych danych
        dl.learn(conn, "h1", "confirmed", "p", "h", exp, {}, {"data_window": [150, 300], "passed": True})
    with pytest.raises(ValueError):                                  # nieudana walidacja to nie potwierdzenie
        dl.learn(conn, "h1", "confirmed", "p", "h", exp, {}, {"data_window": [300, 400], "passed": False})
    dl.learn(conn, "h1", "rejected", "p", "h", exp, {}, {"data_window": [300, 400], "passed": False})
    st = dl.learning_state(conn)
    assert st.iloc[0]["status"] == "rejected" and st.iloc[0]["steps"] == 3
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM learning_log")


def test_calibration_metrics_detect_overconfidence():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.05, 0.95, 20000)
    y = (rng.uniform(size=p.size) < p).astype(float)                 # idealnie skalibrowane
    good = cal.report(p, y, base_rate=0.5)
    assert good["ece"] < 0.02 and good["well_calibrated"] and good["beats_naive"] and good["brier_skill"] > 0.2
    over = np.clip(0.5 + (p - 0.5) * 2.5, 0.001, 0.999)              # zbyt pewne siebie
    bad = cal.report(over, y, base_rate=0.5)
    assert bad["ece"] > 0.1 and bad["logloss"] > good["logloss"] and not bad["well_calibrated"]
    noise = cal.report(np.full(p.size, 0.5) + rng.normal(0, 0.01, p.size), y, base_rate=0.5)
    assert noise["brier_skill"] < 0.01                               # brak informacji ≈ prognoza naiwna
    rel = good["reliability"]
    assert len(rel) == 10 and sum(r["n"] for r in rel) == p.size
    assert all(r["ci_low"] <= r["freq"] <= r["ci_high"] for r in rel if r["n"])


def test_dependency_change_blocks_predictions_and_rolls_back(conn, tmp_path):
    X, y, fwd, now = panel(4000, kind="linear")
    ml_ops.champion_challenger(conn, "dep", X, y, fwd, now - 2000 * H, 24, 0.0024, kinds=["logistic"],
                               model_dir=tmp_path)
    first = ml_ops.champion(conn, "dep")["model_id"]
    ml_ops.champion_challenger(conn, "dep", X, y, fwd, now, 24, 0.0024, kinds=["rf"], model_dir=tmp_path,
                               margin=-1.0)
    second = ml_ops.champion(conn, "dep")["model_id"]
    assert second != first
    t = X.index.get_level_values(0)
    assert ml_ops.log_predictions(conn, "dep", X[t == t[-1]], int(t[-1]), 24) > 0
    # inna wersja biblioteki w środowisku niż przy treningu drugiego modelu
    m = json.loads(conn.execute("SELECT metrics FROM models WHERE model_id=?", (second,)).fetchone()[0])
    m["env"]["sklearn"] = "0.0.1"
    conn.execute("UPDATE models SET metrics=? WHERE model_id=?", (json.dumps(m), second))
    conn.commit()
    assert ml_ops.dependency_check(ml_ops.champion(conn, "dep"))["changed"]
    assert ml_ops.log_predictions(conn, "dep", X[t == t[-2]], int(t[-2]), 24) == 0
    out = ml_ops.monitor_and_rollback(conn, "dep", fwd, 0.0024, 24)
    assert out["dependency_changed"] and out["rolled_back"] == second and out["restored"] == first
    assert ml_ops.champion(conn, "dep")["model_id"] == first
    assert conn.execute("SELECT COUNT(*) FROM incidents WHERE kind='model_rollback'").fetchone()[0] == 1


def test_concept_drift_alarm_when_live_auc_drops(conn, tmp_path):
    X, y, fwd, now = panel(4000, kind="linear")
    ml_ops.champion_challenger(conn, "cd", X, y, fwd, now - 1000 * H, 24, 0.0024, kinds=["logistic"],
                               model_dir=tmp_path)
    t = X.index.get_level_values(0)
    for ts in np.unique(t)[-600:]:
        ml_ops.log_predictions(conn, "cd", X[t == ts], int(ts), 24)
    noise = pd.Series(np.random.default_rng(5).normal(0, 0.01, len(fwd)), index=fwd.index)
    out = ml_ops.monitor_and_rollback(conn, "cd", noise, 0.0024, 24)
    assert out["concept_drift"]["alarm"] and out["concept_drift"]["auc_live"] < out["concept_drift"]["auc_oos"]


def test_learning_seed_from_repo_is_idempotent_and_valid(conn):
    from pathlib import Path
    path = Path(dl.__file__).parent / "audit" / "v2" / "learning_log_seed.json"
    n = dl.seed(conn, path)
    assert n == len(json.loads(path.read_text(encoding="utf-8")))
    assert dl.seed(conn, path) == 0
    st = dict(dl.learning_state(conn)[["key", "status"]].itertuples(index=False))
    assert st["v2-ml-in-m01"] == "rejected" and st["v2-no-trade"] == "tested"
    assert "confirmed" not in st.values()          # nic nie jest potwierdzone bez niezależnej walidacji
