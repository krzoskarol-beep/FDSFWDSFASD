"""AUDIT V2, etap 6: brakujące punkty odniesienia (pkt 25) i nowy, nietknięty zbiór końcowy (pkt 24)."""
import dataclasses
import json
import sqlite3
import types

import numpy as np
import pytest

from quant_lab import context, db, holdout, validation as V
from quant_lab.execution import CostModel
from quant_lab.tests.fixtures import synthetic_panel


@pytest.fixture(scope="module")
def cx():
    return context.build(synthetic_panel(2400, seed=5))


def test_benchmark_weights_are_past_only_and_have_the_declared_shape(cx):
    W = V.benchmark_weights(cx)
    bal, tr = W["balanced"], W["trend_sma"]
    crypto = [s for s in cx.symbols if s not in V.STABLE]
    g = bal[crypto].sum(axis=1)
    assert np.allclose(g[g > 0], 0.5)                                   # połowa w gotówce
    assert (tr.iloc[:V.TREND_SMA_H - 1] == 0).all().all()               # brak średniej → brak pozycji
    assert tr.sum(axis=1).max() <= 1 + 1e-9
    # zmiana przyszłych cen nie zmienia wcześniejszych wag
    c2 = cx.close.copy()
    c2.iloc[1800:] *= 3.0
    cx2 = dataclasses.replace(cx, close=c2)
    W2 = V.benchmark_weights(cx2)
    for k in W:
        assert W[k].iloc[:1800].equals(W2[k].iloc[:1800])


def test_benchmarks_v2_use_the_same_cost_model_and_include_all_five(cx):
    b1 = V.benchmarks_v2(cx, 300, len(cx.index), CostModel())
    b3 = V.benchmarks_v2(cx, 300, len(cx.index), CostModel(multiplier=3.0))
    assert {"cash", "BTC", "ETH", "equal_weight", "balanced", "trend_sma"} <= set(b1)
    assert b1["balanced"]["fees"] > 0 and b1["trend_sma"]["fees"] > 0
    assert b3["trend_sma"]["fees"] > 2.5 * b1["trend_sma"]["fees"] * 0.9   # koszty ×3 dotyczą też odniesień
    assert b1["cash"]["net_return"] == 0.0


def _specs():
    from quant_lab import strategies as S
    return [S.Spec("H1", 1, "trend", 1, {"fast": 24, "slow": 120}, {}),
            S.Spec("H2", 2, "trend", 1, {"fast": 12, "slow": 96}, {})]


def test_holdout_must_start_after_known_data_and_cannot_be_overwritten(tmp_path):
    p = tmp_path / "seal.json"
    with pytest.raises(ValueError):
        holdout.seal(p, _specs(), last_data_ts=1000, boundary_ts=1000, now=0)
    holdout.seal(p, _specs(), last_data_ts=1000, boundary_ts=3600, now=0)
    with pytest.raises(FileExistsError):
        holdout.seal(p, _specs(), last_data_ts=1000, boundary_ts=7200, now=0)
    body = json.loads(p.read_text())
    body["boundary_ts"] = 0                                              # próba przesunięcia granicy
    p.write_text(json.dumps(body))
    with pytest.raises(ValueError):
        holdout.load(p)


def test_holdout_is_refused_until_ready_evaluated_once_and_skips_changed_configs(tmp_path, cx):
    idx = cx.index.to_numpy()
    p = tmp_path / "seal.json"
    holdout.seal(p, _specs(), last_data_ts=int(idx[1999]), boundary_ts=int(idx[2000]), min_bars=300,
                 now=int(idx[1999]))
    c = db.connect(tmp_path / "h.sqlite")
    seen = []

    def run(sp, a, b):
        seen.append((sp.strategy_id, a, b))
        return {"bars": b - a}
    short = types.SimpleNamespace(index=cx.index[:2299])      # 299 świec po granicy
    with pytest.raises(holdout.HoldoutNotReady):
        holdout.evaluate(c, p, short, _specs(), run)
    assert seen == []                                                    # nic nie zostało obejrzane
    from quant_lab import strategies as S
    changed = [_specs()[0], S.Spec("H2", 2, "trend", 1, {"fast": 12, "slow": 97}, {})]
    out = holdout.evaluate(c, p, cx, changed, run)
    assert out["H1"] == {"bars": 400} and "excluded" in out["H2"] and seen == [("H1", 2000, 2400)]
    with pytest.raises(holdout.HoldoutSpent):
        holdout.evaluate(c, p, cx, _specs(), run)
    with pytest.raises(sqlite3.DatabaseError):
        c.execute("DELETE FROM holdout_access")


def test_dashboard_v2_sections_render_and_show_missing_data_as_missing(tmp_path):
    import re
    from quant_lab import dashboard
    c = db.connect(tmp_path / "d.sqlite")
    h = dashboard.build(c, tmp_path / "i.html").read_text()
    for sid in ("skutecznosc", "prognozy", "dane", "uczenie", "odniesienia", "inwestorzy"):
        assert f'<section id="{sid}"' in h and f'href="#{sid}"' in h
    txt = re.sub(r"<[^>]+>", " ", h)
    assert "brak zamkniętych pozycji" in txt and "brak rozliczonych decyzji" in txt
    assert "ranking jeszcze nie był liczony" in txt and "brak okresu na żywo" in txt
    # wyniki audytu są oznaczone jako backtest, a model bez championa jest opisany wprost
    assert "Backtest (audyt)" in txt and "żaden model nie przeszedł kryteriów" in txt
    assert "Zbiór końcowy (zapieczętowany): 0 z 720" in txt
