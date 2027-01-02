"""Etap 5 audytu: walidacja przed awansem (walk-forward, purged CV z embargiem, DSR, PBO, Monte Carlo ≥ 10 000,
bootstrap blokowy, koszty ×2/×3/×5, odporność parametrów, zamrożony zbiór testowy, benchmarki).

Dane syntetyczne sprawdzają wyłącznie mechanikę i własności statystyczne metod — nie są dowodem rentowności.
"""
import json
import math
import sqlite3

import numpy as np
import pandas as pd
import pytest

from quant_lab import context, db, evolution, lab, validation as V
from quant_lab import strategies as S
from quant_lab.tests.fixtures import synthetic_panel


# ------------------------------------------------------------------------------------------- podziały
def test_purged_kfold_removes_purge_and_embargo_neighbourhood():
    splits = V.purged_kfold(1000, k=5, purge=24, embargo=12)
    covered = np.concatenate([te for _, te in splits])
    assert sorted(covered.tolist()) == list(range(1000))
    for tr, te in splits:
        a, b = te[0], te[-1]
        assert not np.intersect1d(tr, te).size
        assert not ((tr >= a - 24) & (tr <= b + 12)).any()
        if a >= 24:
            assert a - 25 in tr  # tuż za strefą purge obserwacje wracają
    with pytest.raises(ValueError):
        V.purged_kfold(5, k=5)


def test_walk_forward_trains_only_on_the_past_with_embargo():
    for tr, te in V.walk_forward_splits(1200, folds=5, embargo=24):
        assert len(te) and len(tr)
        assert tr.max() < te.min() - 24 + 1


# ------------------------------------------------------------------------------------------------ PBO
def test_pbo_noise_is_about_half_and_true_edge_is_low():
    # dla szumu ranga OOS najlepszej konfiguracji IS jest jednostajna → E[PBO] = 0,5; pojedyncza próbka ma
    # duży rozrzut (odch. std ≈ 0,19 przy 40 ziarnach), dlatego sprawdzamy średnią z wielu ziaren
    vals = [V.pbo_cscv(np.random.default_rng(s).normal(0, 0.01, (1600, 10)), 16)["pbo"] for s in range(30)]
    assert 0.4 < np.mean(vals) < 0.6
    rng = np.random.default_rng(1)
    noise = rng.normal(0, 0.01, (3200, 10))
    assert V.pbo_cscv(noise, 16)["combinations"] == 12870
    edge = noise.copy()
    edge[:, 3] += 0.004  # jedna konfiguracja ma trwałą przewagę
    assert V.pbo_cscv(edge, 16)["pbo"] < 0.05


def test_pbo_detects_overfit_selection():
    """Konfiguracje, których połowa danych jest „dopasowana” kosztem drugiej: najlepsza w IS przegrywa w OOS."""
    rng = np.random.default_rng(2)
    T, N, nb = 1600, 8, 8
    R = rng.normal(0, 0.01, (T, N))
    edges = np.linspace(0, T, nb + 1).astype(int)
    for j in range(N):
        good = rng.choice(nb, nb // 2, replace=False)
        for b in range(nb):
            R[edges[b]:edges[b + 1], j] += 0.004 if b in good else -0.004
    assert V.pbo_cscv(R, nb)["pbo"] > 0.5


# ------------------------------------------------------------------------------------- Monte Carlo
def test_monte_carlo_10000_paths_properties():
    pos = V.monte_carlo_trades([10.0] * 50, 6000, n=10_000)
    assert pos["n"] == 10_000 and pos["p_loss"] == 0.0 and pos["maxdd_p95"] == 0.0
    rng = np.random.default_rng(3)
    sym = rng.normal(0, 50, 200)
    sym -= sym.mean()
    r = V.monte_carlo_trades(sym, 6000, n=10_000, seed=1)
    assert 0.4 < r["p_loss"] < 0.6
    assert r["ret_p05"] < r["ret_p50"] < r["ret_p95"]
    assert r["maxdd_p50"] <= r["maxdd_p95"]
    assert r == V.monte_carlo_trades(sym, 6000, n=10_000, seed=1)  # odtwarzalność
    assert "note" in V.monte_carlo_trades([1.0] * 5, 6000)


def test_stationary_bootstrap_intervals():
    rng = np.random.default_rng(4)
    up = rng.normal(0.001, 0.005, 3000)
    b = V.stationary_bootstrap(up, n=2000, mean_block=48)
    assert b["sharpe_p05"] > 0 and b["p_loss"] < 0.01
    flat = rng.normal(0, 0.005, 3000)
    flat -= flat.mean()
    f = V.stationary_bootstrap(flat, n=2000, mean_block=48)
    assert 0.3 < f["p_sharpe_le_0"] < 0.7
    assert f["sharpe_p05"] < 0 < f["sharpe_p95"]


# ------------------------------------------------------------------------------------- benchmarki
def test_benchmarks_buy_and_hold_and_cash():
    panel = synthetic_panel(400, seed=5)
    ctx = context.build(panel)
    b = V.benchmarks(ctx, 100, 400, fee_bps=10)
    exp = ctx.close["BTC"].iloc[-1] / ctx.open["BTC"].iloc[100] * (1 - 0.001) ** 2 - 1
    assert b["BTC"]["net_return"] == pytest.approx(exp, rel=1e-9)
    assert b["cash"]["net_return"] == 0.0
    assert set(b) >= {"BTC", "ETH", "equal_weight", "cash"}
    assert "USDT" not in b["equal_weight"]["symbols"]


def test_neighbors_one_step_and_valid():
    sp = S.Spec("T", 11, "trend", 1, {"fast": 48, "slow": 96, "kind": "ema", "vol_target": 0.03}, {})
    nb = V.neighbors(sp, limit=50)
    assert nb and all(n.params["fast"] < n.params["slow"] for n in nb)
    for n in nb:
        diff = [k for k in sp.params if sp.params[k] != n.params[k]]
        assert len(diff) == 1
    assert V.neighbors(S.Spec("B", 0, "buyhold", 1, {}, {})) == []


# ------------------------------------------------------------------------------------------- bramka
def _good_report():
    return {"dev": {"dsr": 0.97}, "pbo": {"pbo": 0.2}, "walk_forward": {"positive_fraction": 0.8, "oos_net": 0.1},
            "purged_cv": {"mean_test_sharpe": 1.1}, "bootstrap": {"sharpe_p05": 0.3},
            "monte_carlo": {"p_loss": 0.03, "maxdd_p95": 0.2}, "costs": {"x2": {"net_return": 0.05}},
            "robustness": {"positive_fraction": 0.75},
            "frozen": {"reused": False, "strategy": {"net_return": 0.04, "sharpe": 1.5},
                       "benchmarks": {"equal_weight": {"sharpe": 0.9}}}}


@pytest.mark.parametrize("path,value,word", [
    (("dev", "dsr"), 0.9, "DSR"), (("pbo", "pbo"), 0.6, "PBO"), (("walk_forward", "positive_fraction"), 0.4,
                                                                  "walk-forward"),
    (("purged_cv", "mean_test_sharpe"), -0.1, "purged CV"), (("bootstrap", "sharpe_p05"), -0.2, "bootstrap"),
    (("monte_carlo", "p_loss"), 0.3, "P(straty)"), (("monte_carlo", "maxdd_p95"), 0.5, "obsunięcia"),
    (("robustness", "positive_fraction"), 0.3, "odporność"), (("frozen", "reused"), True, "już użyty"),
])
def test_gate_rejects_each_failed_condition(path, value, word):
    lim = {"strategy_max_drawdown_halt": 0.35}
    assert V.gate(_good_report(), lim) == []
    r = _good_report()
    r[path[0]][path[1]] = value
    f = V.gate(r, lim)
    assert len(f) == 1 and word in f[0]


def test_gate_ignores_roi_huge_return_does_not_pass():
    lim = {"strategy_max_drawdown_halt": 0.35}
    r = _good_report()
    r["dev"].update(dsr=0.5, net_return=25.0)  # 2500% ROI bez istotności statystycznej
    r["frozen"]["strategy"].update(net_return=3.0, sharpe=0.5)  # wysoki zwrot, gorszy Sharpe niż koszyk
    f = V.gate(r, lim)
    assert any("DSR" in x for x in f) and any("koszyka" in x for x in f)
    r2 = _good_report()
    r2["costs"]["x2"]["net_return"] = -0.01
    assert any("koszty x2" in x for x in V.gate(r2, lim))


# ----------------------------------------------------------------------------- zamrożony zbiór i pełny przebieg
def test_frozen_boundary_fixed_once_and_append_only(tmp_path):
    conn = db.connect(tmp_path / "v.sqlite")
    ctx1 = context.build(synthetic_panel(1000, seed=6))
    b1 = V.frozen_boundary(conn, ctx1, 0.25)
    ctx2 = context.build(synthetic_panel(1600, seed=6))
    assert V.frozen_boundary(conn, ctx2, 0.25) == b1  # nowe dane nie przesuwają granicy
    # wyzwalacze DELETE działają per wiersz — tabele muszą mieć wiersze, żeby test cokolwiek sprawdzał
    conn.execute("INSERT INTO frozen_access(strategy_id,config_hash,ts,boundary_ts,end_ts,result) "
                 "VALUES('x','h','t',1,2,'{}')")
    conn.execute("INSERT INTO validations(strategy_id,config_hash,ts,passed,failed,report) VALUES('x','h','t',0,'[]','{}')")
    conn.commit()
    for sql in ("UPDATE frozen_split SET boundary_ts=0", "DELETE FROM frozen_split",
                "DELETE FROM frozen_access", "DELETE FROM validations"):
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute(sql)
        conn.rollback()


TREND = S.Spec("V09", 11, "trend", 1, {"fast": 48, "slow": 240, "kind": "ema", "vol_target": 0.03},
               {"stop_pct": 0.12, "trail_pct": 0.08, "max_position": 0.35, "rebalance_band": 0.05,
                "defensive": True})


@pytest.fixture(scope="module")
def vrun(tmp_path_factory):
    d = tmp_path_factory.mktemp("val")
    conn = db.connect(d / "v.sqlite")
    lab.init_population(conn)
    panel = synthetic_panel(2400, seed=8)
    ctx = context.build(panel)
    rep = V.validate(conn, TREND, ctx, max_neighbors=6, n_boot=1000, seed=1)
    return {"conn": conn, "panel": panel, "ctx": ctx, "rep": rep, "d": d}


def test_validate_full_report(vrun):
    rep, conn = vrun["rep"], vrun["conn"]
    for k in ("dev", "pbo", "walk_forward", "purged_cv", "monte_carlo", "bootstrap", "costs", "robustness", "frozen"):
        assert k in rep, k
    assert rep["monte_carlo"].get("n") == 10_000
    assert rep["pbo"]["combinations"] == 12870 and rep["pbo"]["n_configs"] == 7
    assert rep["dev_range"][1] < rep["frozen_boundary_ts"] <= rep["frozen_range"][0]
    c = rep["costs"]
    assert set(c) >= {"x1", "x2", "x3", "x5"}
    assert c["x5"]["fees"] > c["x1"]["fees"] and c["x5"]["net_return"] < c["x1"]["net_return"]
    assert set(rep["frozen"]["benchmarks"]) >= {"BTC", "ETH", "equal_weight", "cash"}
    for f in rep["walk_forward"]["folds"]:
        assert f["test_to"] < rep["frozen_boundary_ts"]
    assert rep["passed"] == (rep["failed"] == [])
    assert conn.execute("SELECT COUNT(*) FROM frozen_access").fetchone()[0] == 1
    row = conn.execute("SELECT report FROM validations").fetchone()
    assert json.loads(row[0])["config_hash"] == V.config_hash(TREND)


def test_frozen_set_reuse_is_flagged_and_blocks_promotion(vrun):
    rep2 = V.validate(vrun["conn"], TREND, vrun["ctx"], max_neighbors=6, n_boot=500, seed=1)
    assert rep2["frozen"]["reused"] and not rep2["passed"]
    assert any("już użyty" in f for f in rep2["failed"])
    assert not V.passed(vrun["conn"], TREND)


def test_frozen_data_never_influences_development_results(vrun, tmp_path):
    """Manipulacja danymi po granicy zamrożonego zbioru nie może zmienić żadnego wyniku deweloperskiego."""
    panel = {k: v.copy() for k, v in vrun["panel"].items()}
    bts = vrun["rep"]["frozen_boundary_ts"]
    after = panel["close"].index >= bts
    for k in ("open", "high", "low", "close"):
        panel[k].loc[after] = panel[k].loc[after] * 3.0
    conn = db.connect(tmp_path / "w.sqlite")
    lab.init_population(conn)
    V.ensure_schema(conn)
    conn.execute("INSERT INTO frozen_split VALUES(1,?,?,?,?)", (bts, int(panel["close"].index[0]), 0.25, "t"))
    rep = V.validate(conn, TREND, context.build(panel), max_neighbors=6, n_boot=1000, seed=1)
    a, b = vrun["rep"], rep
    for k in ("dev", "pbo", "walk_forward", "purged_cv", "monte_carlo", "bootstrap", "costs", "robustness"):
        assert json.dumps(a[k], sort_keys=True, default=str) == json.dumps(b[k], sort_keys=True, default=str), k
    assert a["frozen"]["strategy"] != b["frozen"]["strategy"]  # zamrożony wynik oczywiście się zmienia


def test_evolution_candidate_requires_passed_validation(tmp_path, monkeypatch):
    conn = db.connect(tmp_path / "e.sqlite")
    lab.init_population(conn)
    specs = lab.load_specs(conn, "lab")
    rng = np.random.default_rng(0)
    rows = []
    for k, sp in enumerate(specs):
        m = {"net_return": 0.1 + 0.001 * k, "max_drawdown": 0.1, "sortino": 1.0, "sharpe": 1.0, "profit_factor": 1.5,
             "stability": 0.5, "stress_net_return": 0.05, "dsr": 0.99, "oos_return": 0.05, "n_trades": 60,
             "oos_trades": 30, "bars": 3000, "psr": 0.99}
        rows.append((sp.strategy_id, 1, "backtest", json.dumps(m)))
    conn.executemany("INSERT INTO metrics VALUES(?,?,?,?)", rows)
    conn.commit()
    res = evolution.evolve(conn, week="2026-W02", seed=1)
    acts = dict(conn.execute("SELECT strategy_id, action FROM rankings WHERE week='2026-W02'").fetchall())
    assert "candidate" not in acts.values()  # wysoki DSR bez zaliczonej walidacji → brak awansu
    pend = conn.execute("SELECT components FROM rankings WHERE week='2026-W02' AND action='keep'").fetchall()
    assert pend and all(json.loads(r[0]).get("validation") == "pending" for r in pend)
    assert res["actions"]["keep"] == len(pend)
    assert sorted(evolution.awaiting_validation(conn, "2026-W02")) == sorted(
        r[0] for r in conn.execute("SELECT strategy_id FROM rankings WHERE week='2026-W02' AND action='keep'"))
    keep_sid = conn.execute("SELECT strategy_id FROM rankings WHERE week='2026-W02' AND action='keep' LIMIT 1"
                            ).fetchone()[0]
    sp = next(s for s in specs if s.strategy_id == keep_sid)
    V.ensure_schema(conn)
    conn.execute("INSERT INTO validations(strategy_id,config_hash,ts,passed,failed,report) VALUES(?,?,?,?,?,?)",
                 (keep_sid, V.config_hash(sp), "t", 1, "[]", "{}"))
    conn.commit()
    evolution.evolve(conn, week="2026-W03", seed=1)
    a3 = dict(conn.execute("SELECT strategy_id, action FROM rankings WHERE week='2026-W03'").fetchall())
    assert a3.get(keep_sid) == "candidate"
    assert all(v != "candidate" or k == keep_sid for k, v in a3.items())
