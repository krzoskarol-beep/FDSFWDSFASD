"""Rejestr prób i Deflated Sharpe Ratio (Bailey i López de Prado 2014) — bez sieci."""
from __future__ import annotations

import json
import math
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from market_monitor import proby

N = NormalDist()


def test_registry_in_repo_is_consistent():
    reg = proby.load()
    ids = [e["id"] for e in reg]
    assert len(ids) == len(set(ids))
    for e in reg:
        assert e["konfiguracje"] >= 1 and e["zrodlo"] and e["wynik"]
    assert proby.liczba_prob(reg) >= 48                  # stan na 8.12.2026, tylko rośnie


def test_add_is_idempotent_and_counts(tmp_path):
    path = tmp_path / "r.json"
    path.write_text("[]")
    proby.dodaj("h1", "test", 3, "odrzucona", "raport.md", path=path)
    proby.dodaj("h1", "test", 3, "odrzucona", "raport.md", path=path)
    proby.dodaj("h2", "test", 1, "odrzucona", "raport.md", path=path)
    reg = json.loads(path.read_text())
    assert [e["id"] for e in reg] == ["h1", "h2"]
    assert proby.liczba_prob(reg) == 4


def test_expected_max_sharpe_grows_with_trials():
    a = proby.expected_max_sr(1, 4000)
    b = proby.expected_max_sr(50, 4000)
    c = proby.expected_max_sr(500, 4000)
    assert a == 0.0 and 0 < b < c


def test_dsr_matches_formula_by_hand():
    rng = np.random.default_rng(1)
    r = pd.Series(rng.normal(0.0008, 0.01, 3000))
    out = proby.deflated_sharpe(r, n_trials=49)
    sr = r.mean() / r.std(ddof=1)
    t = len(r)
    g = 0.5772156649015329
    sr0 = math.sqrt(1 / (t - 1)) * ((1 - g) * N.inv_cdf(1 - 1 / 49) + g * N.inv_cdf(1 - 1 / (49 * math.e)))
    sk = float(((r - r.mean()) ** 3).mean() / r.std(ddof=0) ** 3)
    ku = float(((r - r.mean()) ** 4).mean() / r.std(ddof=0) ** 4)
    z = (sr - sr0) * math.sqrt(t - 1) / math.sqrt(1 - sk * sr + (ku - 1) / 4 * sr ** 2)
    assert out["sr0"] == pytest.approx(sr0)
    assert out["dsr"] == pytest.approx(N.cdf(z))
    assert out["sr_annual"] == pytest.approx(sr * math.sqrt(252))


def test_dsr_noise_fails_and_strong_edge_passes():
    rng = np.random.default_rng(7)
    noise = pd.Series(rng.normal(0.0, 0.01, 4000))
    edge = pd.Series(rng.normal(0.002, 0.01, 4000))            # Sharpe ok. 3 rocznie
    assert proby.deflated_sharpe(noise, 49)["dsr"] < 0.95
    assert proby.deflated_sharpe(edge, 49)["dsr"] > 0.99


def test_more_trials_lower_dsr():
    rng = np.random.default_rng(3)
    r = pd.Series(rng.normal(0.0006, 0.01, 4000))
    assert proby.deflated_sharpe(r, 500)["dsr"] < proby.deflated_sharpe(r, 10)["dsr"]


def test_dsr_from_equity_and_short_series():
    eq = pd.Series(np.linspace(100, 200, 300), index=pd.bdate_range("2020-01-01", periods=300))
    assert proby.dsr_from_equity(eq, 10)["dsr"] > 0.99
    assert proby.dsr_from_equity(eq.iloc[:20], 10) is None    # za krótko na ocenę
    flat = pd.Series(100.0, index=eq.index)
    assert proby.dsr_from_equity(flat, 10) is None             # brak zmienności = brak oceny
