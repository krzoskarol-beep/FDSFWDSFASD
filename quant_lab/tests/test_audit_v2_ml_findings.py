"""AUDIT V2 pkt 28 — niezależny audyt ML (V2-M1…V2-M6). Każdy test odtwarza błąd znaleziony przez audytora;
przed poprawką kończył się niepowodzeniem."""
import dataclasses
import json
import time

import numpy as np
import pandas as pd
import pytest

from quant_lab import db, decision_log, holdout, metrics, ml_ops, validation as V
from quant_lab import strategies as S
from quant_lab.tests.test_stage5_validation import TREND, vrun  # noqa: F401 — fikstura modułu


def test_v2m1_dsr_variance_never_from_correlated_neighbours():
    """V2-M1: wariancja Sharpe'ów prób liczona z ≤12 silnie skorelowanych sąsiadów parametrów była ~40× za mała,
    więc próg E[max SR] zaniżony i DSR zawyżony (0,995 zamiast 0,54 dla strategii bez przewagi)."""
    T = 10_000
    srs = [0.010, 0.0101, 0.0099, 0.0102, 0.0098]                     # sąsiedzi: prawie ta sama strategia
    v = V.dsr_trials_variance(srs, T)
    assert v >= 1.0 / (T - 1)
    rng = np.random.default_rng(0)
    r = rng.normal(0, 0.01, T)
    sr_max = metrics.expected_max_sr(300, 1.0 / (T - 1))
    r = r - r.mean() + sr_max * r.std(ddof=1)                           # SR = oczekiwane maksimum z 300 prób bez przewagi
    assert metrics.deflated_sharpe(r, 300, v)["dsr"] < 0.95


def test_v2m2_frozen_preview_is_logged_and_reuse_is_per_strategy(vrun):  # noqa: F811
    """V2-M2: record=False liczył wynik na zbiorze zamrożonym bez śladu w frozen_access, a ponowne użycie wykrywano
    tylko po (strategia, skrót konfiguracji) — każda zmiana parametru dawała „pierwszą” ocenę."""
    conn = vrun["conn"]
    n0 = conn.execute("SELECT COUNT(*) FROM frozen_access").fetchone()[0]
    other = dataclasses.replace(TREND, params={**TREND.params, "fast": 24})
    rep = V.validate(conn, other, vrun["ctx"], max_neighbors=2, n_boot=200, n_mc=200, seed=1, record=False)
    assert rep["frozen"]["reused"] is True
    assert conn.execute("SELECT COUNT(*) FROM frozen_access").fetchone()[0] == n0 + 1


def _specs():
    return [S.Spec("H1", 1, "trend", 1, {"fast": 12, "slow": 96}, {})]


def test_v2m3_holdout_boundary_must_be_in_the_future_at_sealing(tmp_path):
    """V2-M3: pieczęć przyjmowała granicę wewnątrz istniejących danych (ufała `last_data_ts` wywołującego);
    prawdziwa pieczęć powstała godzinę po zamknięciu pierwszej świecy zbioru."""
    now = 1_800_000_000
    with pytest.raises(ValueError):
        holdout.seal(tmp_path / "a.json", _specs(), last_data_ts=now - 7200, boundary_ts=now - 3600, now=now)
    holdout.seal(tmp_path / "b.json", _specs(), last_data_ts=now - 7200, boundary_ts=now + 3600, now=now)


def test_v2m3_holdout_access_is_recorded_before_results_and_in_repo_ledger(tmp_path):
    """V2-M3: dostęp zapisywano dopiero po obliczeniu (wyjątek po obejrzeniu = brak śladu), a jednorazowość tylko
    w bazie (nowa baza = druga ocena)."""
    import types
    idx = pd.Index(1_700_000_000 + 3600 * np.arange(400))
    ctx = types.SimpleNamespace(index=idx)
    p = tmp_path / "seal.json"
    holdout.seal(p, _specs(), last_data_ts=int(idx[99]), boundary_ts=int(idx[100]), min_bars=200, now=int(idx[99]))

    def boom(sp, a, b):
        raise RuntimeError("awaria po obejrzeniu wyniku")
    c1 = db.connect(tmp_path / "a.sqlite")
    with pytest.raises(RuntimeError):
        holdout.evaluate(c1, p, ctx, _specs(), boom)
    with pytest.raises(holdout.HoldoutSpent):
        holdout.evaluate(c1, p, ctx, _specs(), lambda *a: {})
    c2 = db.connect(tmp_path / "b.sqlite")                              # nowa, pusta baza
    with pytest.raises(holdout.HoldoutSpent):
        holdout.evaluate(c2, p, ctx, _specs(), lambda *a: {})


def test_v2m3_config_hash_covers_version():
    a = S.Spec("H1", 1, "trend", 1, {"fast": 12}, {})
    b = dataclasses.replace(a, version=8)
    assert V.config_hash(a) != V.config_hash(b)


def _champion(conn, auc_oos=0.6):
    ml_ops.ensure_schema(conn)
    conn.execute("INSERT INTO models(model_id, name, version, created_at, train_end, metrics, status, path) "
                 "VALUES('m1','sig',1,?,0,?,'champion',NULL)",
                 (db.now_iso(), json.dumps({"auc_oos": auc_oos})))
    conn.commit()


def test_v2m4_champion_losing_after_costs_is_retired_even_with_auc_above_half(tmp_path):
    """V2-M4: wycofanie wymagało straty I AUC < 0,5 — przy jednoklasowych etykietach AUC ustawiano na 0,5, a przy
    dobrym rankingu i stracie po kosztach (−57 bps) model zostawał."""
    conn = db.connect(tmp_path / "m.sqlite")
    _champion(conn)
    rows, fwd = [], {}
    for k in range(24 * 40):                                          # 40 rozłącznych transakcji 24 h
        ts = 1_800_000_000 + 3600 * k
        for j, s in enumerate(("BTC", "ETH")):
            p = 0.9 if j == 0 else 0.1
            rows.append((ts, "sig", "m1", s, p, 24, db.now_iso()))
            fwd[(ts, s)] = -0.004 if j == 0 else -0.010                 # zawsze strata po kosztach
    conn.executemany("INSERT INTO ml_predictions VALUES(?,?,?,?,?,?,?)", rows)
    conn.commit()
    realized = pd.Series(fwd)
    realized.index = pd.MultiIndex.from_tuples(realized.index, names=["ts", "symbol"])
    out = ml_ops.monitor_and_rollback(conn, "sig", realized, cost=0.0024, horizon=24)
    assert out["degraded"] is True, out


def test_v2m5_sell_outcome_is_not_convex():
    """V2-M5: wynik sprzedaży liczony jako ref/c_end − 1 jest wypukły (na martyngale kupno + sprzedaż ≈ +σ²h > 0)."""
    ref, c_end, hi, lo = 100.0, 80.0, 101.0, 79.0
    ret, mfe, mae = decision_log.side_outcome("SELL", ref, c_end, hi, lo)
    assert ret == pytest.approx(0.20) and mfe == pytest.approx(0.21) and mae == pytest.approx(-0.01)
    b = decision_log.side_outcome("BUY", ref, c_end, hi, lo)
    assert b[0] + ret == pytest.approx(0.0)
