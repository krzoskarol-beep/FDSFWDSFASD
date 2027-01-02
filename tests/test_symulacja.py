"""Testy symulacji Monte Carlo wyboru pistoletu (bez sieci, mała liczba losowań)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "symulacja"))

import monte_carlo as mc


def test_material_jest_filtrem_nie_losowaniem():
    verified, unverified = mc.split_by_material()
    names_v = {g[0] for g in verified}
    names_u = {g[0] for g in unverified}
    assert names_u == set(mc.MATERIAL_NIEZWERYFIKOWANY)
    assert not names_v & names_u
    assert len(verified) + len(unverified) == len(mc.GUNS)


def test_brak_losowej_kary_za_material():
    # Mnożnik z sample_scores może wynikać już tylko z ryzyka „bubla” (0,6 albo 1,0).
    rng = np.random.default_rng(0)
    budget = rng.lognormal(np.log(mc.BUDGET_MEDIAN), 0.4, 500)
    for g in mc.GUNS:
        _, mult = mc.sample_scores(rng, g, 500, budget)
        assert set(np.unique(mult)) <= {0.6, 1.0}


def test_wspolny_budzet_jest_wymagany_i_wspoldzielony():
    rng = np.random.default_rng(0)
    g = mc.GUNS[0]
    with pytest.raises(ValueError):
        mc.sample_scores(rng, g, 10, np.ones(5))  # zły kształt budżetu
    budget = np.full(200, 1300.0)
    s1, _ = mc.sample_scores(np.random.default_rng(1), g, 200, budget)
    s2, _ = mc.sample_scores(np.random.default_rng(2), g, 200, budget)
    cena = mc.CRIT.index("cena")
    # Przy tej samej cenie modelu i wspólnym budżecie ocena ceny nie zależy od losowań modelu.
    assert np.allclose(s1[:, cena], s2[:, cena])


def test_waga_ppks_po_korekcie():
    ppks = next(g for g in mc.GUNS if g[0] == "Walther PPK/S Stainless")
    assert ppks[2] == (666, 666)  # katalogowe 23,6 oz, nie 539-567 g


def test_symulacja_pomija_niezweryfikowane_i_jest_powtarzalna():
    a = mc.simulate(n=2000, seed=7)
    b = mc.simulate(n=2000, seed=7)
    assert a == b
    pom = {p["model"] for p in a["pominiete_niezweryfikowane"]}
    assert pom == set(mc.MATERIAL_NIEZWERYFIKOWANY)
    for rows in a["wyniki"].values():
        assert not pom & {r["model"] for r in rows}
        assert sum(r["p_najlepszy"] for r in rows) == pytest.approx(1.0)
        for r in rows:
            assert 0.0 <= r["p_najlepszy"] <= r["p_blisko_lidera"] <= 1.0
            assert r["p10"] <= r["srednie_zadowolenie"] <= r["p90"]


def test_brak_sciezki_z_innej_maszyny():
    zrodlo = (Path(mc.__file__)).read_text(encoding="utf-8")
    assert "/home/user" not in zrodlo
