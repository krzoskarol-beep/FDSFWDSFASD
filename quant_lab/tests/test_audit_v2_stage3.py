"""AUDIT V2, etap 3: atrybucja, ablacje, reżimy, nowe rodziny, NO TRADE."""
import dataclasses

import numpy as np
import pandas as pd
import pytest

from quant_lab import attribution as A, context, regimes
from quant_lab.execution import CostModel, Risk
from quant_lab.tests.fixtures import synthetic_panel


@pytest.fixture(scope="module")
def cx():
    return context.build(synthetic_panel(3000, seed=11))


def _trend_w(c):
    f, s = c.close.ewm(span=24).mean(), c.close.ewm(span=120).mean()
    return (f > s).astype(float) * 0.3


def test_attribution_components_are_consistent(cx):
    W = _trend_w(cx)
    r = A.attribute("t", W, cx, CostModel(), Risk(), start=300)
    assert r["fees"] > 0 and r["spread"] > 0 and r["slippage_impact"] >= -1e-6
    assert r["gross"] > r["net"]                                   # koszty obniżają wynik
    # tożsamość księgowa na rzeczywistych wykonaniach: brutto = netto + prowizje + spread + wpływ na rynek
    assert abs(r["gross"] - r["fees"] - r["spread"] - r["slippage_impact"] - r["net"]) < 0.05
    # prowizja = 10 bps obrotu (model kosztów), spread = 2 bps obrotu po cenie odniesienia
    assert abs(r["fees"] / (r["turnover_x"] * 6000) - 0.001) < 2e-5
    assert r["fills"] > 10 and r["turnover_x"] > 0
    assert set(r["timing"]) == {"entries", "exits"} and r["timing"]["entries"]["n"] > 0


def test_sample_every_uses_only_past_decisions(cx):
    W = _trend_w(cx)
    S = A.sample_every(W, 24)
    assert (S.iloc[0:24] == W.iloc[0]).all().all()
    W2 = W.copy()
    W2.iloc[30:] = 0.123                                           # zmiana przyszłości
    S2 = A.sample_every(W2, 24)
    pd.testing.assert_frame_equal(S.iloc[:30], S2.iloc[:30])


def test_ablation_variants_change_only_their_component(cx):
    out = A.ablate("t", _trend_w, cx, CostModel(), Risk(), {
        "bazowy": (None, None, None, None),
        "bez wiadomości": (A.without_news, None, None, None),
        "bez stopów": (None, None, lambda r: dataclasses.replace(r, stop_pct=None, trail_pct=None), None),
        "co 24 h": (None, lambda W: A.sample_every(W, 24), None, None)}, start=300)
    assert out["bazowy"] == out["bez wiadomości"]                  # strategia trendu nie używa wiadomości
    assert out["co 24 h"]["fills"] < out["bazowy"]["fills"]
    c = A.without_whale(cx)
    assert float(c.opp_components["taker_imbalance"].stack().max()) == 0.5


def test_regime_labels_do_not_use_future(cx):
    lab0 = regimes.label(cx)
    k = 2200
    c2 = dataclasses.replace(cx, close=cx.close.copy(), high=cx.high.copy(), low=cx.low.copy(),
                             volume=cx.volume.copy())
    for fr in (c2.close, c2.high, c2.low):
        fr.iloc[k:] *= 0.4                                         # krach w przyszłości
    c2.volume.iloc[k:] *= 0.05
    lab1 = regimes.label(c2)
    pd.testing.assert_frame_equal(lab0.iloc[:k], lab1.iloc[:k])
    assert lab1["panika"].iloc[k:k + 30].any()                     # krach rozpoznany po fakcie
    assert set(lab0.columns) == {"hossa", "bessa", "boczny", "wysoka_zmiennosc", "niska_zmiennosc", "panika",
                                 "akumulacja", "dystrybucja", "kryzys_plynnosci", "przejscie"}


def test_regime_performance_table(cx):
    lab = regimes.label(cx)
    eq = pd.Series(6000 * np.exp(np.cumsum(np.full(len(cx.index), 1e-4))), index=cx.index)
    t = regimes.performance(eq, lab, bench=eq)
    assert len(t) == 10 and (t["godziny"] >= 0).all()
    row = t[t["godziny"] > 0].iloc[0]
    assert row["zwrot_lacznie_pct"] == row["benchmark_zwrot_lacznie_pct"]


# ------------------------------------------------------------------ pkt 12: nowe rodziny
from quant_lab import no_trade  # noqa: E402
from quant_lab.strategies.families_v2 import FAMILIES_V2  # noqa: E402


def _future_changed(c, k):
    c2 = dataclasses.replace(c, close=c.close.copy(), high=c.high.copy(), low=c.low.copy(), open=c.open.copy(),
                             volume=c.volume.copy(), taker_buy=c.taker_buy.copy())
    for fr in (c2.close, c2.high, c2.low, c2.open):
        fr.iloc[k:] *= 1.7
    c2.volume.iloc[k:] *= 3
    c2.taker_buy.iloc[k:] *= 0.2
    c2.cache = {}
    return c2


@pytest.mark.parametrize("fam", sorted(FAMILIES_V2))
def test_new_family_weights_use_only_past(cx, fam):
    f, p = FAMILIES_V2[fam]
    k = 2400
    W0, W1 = f(cx, p), f(_future_changed(cx, k), p)
    assert W0.shape == (len(cx.index), len(cx.symbols)) and (W0.to_numpy() >= 0).all()
    assert float(W0.sum(axis=1).max()) <= 1.0 + 1e-9
    pd.testing.assert_frame_equal(W0.iloc[:k], W1.iloc[:k])
    assert W0.iloc[1000:].to_numpy().sum() > 0, "rodzina nigdy nie zajmuje pozycji"


def test_new_families_are_not_copies_of_each_other(cx):
    Ws = {k: f(cx, p).iloc[1000:] for k, (f, p) in FAMILIES_V2.items()}
    names = sorted(Ws)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not np.allclose(Ws[a].to_numpy(), Ws[b].to_numpy()), (a, b)


# ------------------------------------------------------------------ pkt 13: NO TRADE
def test_no_trade_edge_known_only_after_label_end(cx):
    W = _trend_w(cx)
    e0, n0 = no_trade.edge(W, cx.close, 24)
    k = 2000
    c2 = cx.close.copy()
    c2.iloc[k:] *= 3
    e1, _ = no_trade.edge(W, c2, 24)
    # przewaga w t wykorzystuje etykiety kończące się ≤ t: zmiana cen od k nie wpływa na nic przed k
    pd.testing.assert_frame_equal(e0.iloc[:k], e1.iloc[:k])
    assert (n0.diff().iloc[1:] >= 0).all().all()


def test_no_trade_blocks_when_edge_below_costs(cx):
    W = _trend_w(cx)
    W2, st = no_trade.apply(W, cx.close, cost_roundtrip=1.0)          # koszt 100% — nic nie przechodzi
    assert float(W2.to_numpy().sum()) == 0.0 and st["blocked_share"] == 1.0
    W3, st3 = no_trade.apply(W, cx.close, cost_roundtrip=-1.0, min_obs=0)   # bez kosztów i bez progu próbek
    assert st3["hours_after_filter"] > 0
    assert (W3.to_numpy() <= W.to_numpy() + 1e-12).all()             # filtr tylko zmniejsza ekspozycję
