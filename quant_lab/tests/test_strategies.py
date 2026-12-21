import re

import numpy as np
import pandas as pd
import pytest

from quant_lab import context
from quant_lab import strategies as S

SPECS = S.seed_population()


def test_population_100_variants_10_per_family():
    assert len(SPECS) == 100
    fam = pd.Series([s.family for s in SPECS]).value_counts()
    assert set(fam) == {10} and len(fam) == 10
    assert len({s.strategy_id for s in SPECS}) == 100
    assert all(re.fullmatch(r"S\d{3}-v1-[0-9a-f]{6}", s.strategy_id) for s in SPECS)
    assert sorted(s.slot for s in SPECS) == list(range(1, 101))
    for fam_, slots in S.FAMILY_SLOTS.items():
        assert {s.slot for s in SPECS if s.family == fam_} == set(slots)
    assert [s.strategy_id for s in S.seed_population()] == [s.strategy_id for s in SPECS]  # deterministyczna


def test_risk_limits_clamp():
    sp = SPECS[0]
    sp2 = S.Spec("x", 1, sp.family, 1, sp.params, {**sp.risk, "max_position": 0.9, "stop_pct": 0.5})
    r = sp2.risk_obj({"max_position_weight": 0.35, "stop_loss_max_pct": 0.15, "max_participation": 0.1})
    assert r.max_position == 0.35 and r.stop_pct == 0.15 and r.max_participation == 0.1


def test_main_portfolios_12():
    m = S.main_portfolios()
    assert [s.strategy_id for s in m] == [f"M{i:02d}" for i in range(1, 13)]


def one_per_family():
    seen, out = set(), []
    for s in SPECS:
        if s.family not in seen and s.family != "copy":
            seen.add(s.family)
            out.append(s)
    return out


@pytest.mark.parametrize("sp", one_per_family() + S.main_portfolios()[8:12], ids=lambda s: s.family + s.strategy_id)
def test_signals_are_causal(ctx, sp):
    """Wagi w chwili t policzone na pełnych danych == policzone wyłącznie z danych do t (brak wycieku)."""
    W = S.weights(sp, ctx, {})
    assert W.shape == ctx.close.shape and np.isfinite(W.to_numpy()).all()
    assert (W.to_numpy() >= -1e-12).all()  # tylko pozycje długie (spot)
    for k in (1900, 2300):
        part = context.rebuild_truncated(ctx, k)
        Wk = S.weights(sp, part, {})
        assert np.allclose(Wk.iloc[-1].to_numpy(), W.iloc[k - 1].to_numpy(), atol=1e-9), sp.family


def test_copy_needs_leaders_and_lags(ctx):
    cp = next(s for s in SPECS if s.family == "copy")
    with pytest.raises(ValueError):
        S.weights(cp, ctx, {})
    src = next(s for s in SPECS if s.family == "momentum")
    W = S.weights(src, ctx, {})
    eq = pd.Series(np.linspace(1, 2, len(ctx.index)), index=ctx.index)
    out = S.weights(cp, ctx, {}, leaders={src.strategy_id: ("momentum", W, eq)})
    assert out.to_numpy().sum() > 0
