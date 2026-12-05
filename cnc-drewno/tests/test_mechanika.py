"""Spójność obliczeń wariantu do drewna (docs/02) z parametrami i z wersją do betonu."""
import pytest

import parametry as P
from calc import mechanika_drewno as M


def test_zachowane_parametry_identyczne_z_betonem():
    for n in P.ZACHOWANE:
        assert getattr(P, n) == getattr(P.B, n), n


def test_sily_drewna_mniejsze_niz_beton_i_uporzadkowane():
    a, b, c = (w.fxy for w in M.WARIANTY)
    assert a < b < c
    assert 5 < b < 30 and b < 30.0          # nominał betonu 30 N


def test_decyzja_zgodna_z_rekomendacja():
    wyn, wybor = M.decyzja()
    assert wybor is not None and wybor["naped"] == M.REK and wybor["naped_x"] is None
    pasek = next(o for o in wyn if o["naped"] == "pasek10" and o["naped_x"] is None)
    assert not pasek["ugiecie_ok"] and wybor["koszt"] > pasek["koszt"]


def test_pasek10_sztywniejszy_od_petli_6mm_ale_slabszy_od_sruby():
    for os_ in "XY":
        assert M.k_napedu("pasek6", os_) < M.k_napedu("pasek10", os_) < M.k_napedu("sruba", os_)


def test_lancuch_to_suma_podatnosci():
    d, k, el = M.ugiecie_konca("Y", M.WB, naped="sruba")
    assert d == pytest.approx(M.WB.fxy * sum(1 / q for _, q in el))
    assert all(q > 0 for _, q in el)


def test_tor_2080_i_stopki_poprawiaja_koniec_frezu():
    o0 = M.ocena("sruba", None, tor="2040", stopki=False)
    o1 = M.ocena("sruba", None, tor="2080", stopki=True)
    assert o1["dx"] < o0["dx"] and o1["dy"] < o0["dy"] and o1["dz"] < o0["dz"]


def test_stopki_srodkowe_potrzebne_do_plaskiego_z():
    z = M.zwis_bez_mapy()
    assert z["razem_ze"] < P.TOL_Z < z["razem_bez"]


def test_podpora_sprezysta_zero_to_belka_swobodna():
    F, L, EI = 10.0, 900.0, 1e9
    assert M.ugiecie_pod_sila_z_podpora(F, L, EI, 0.0) == pytest.approx(F * L**3 / (48 * EI), rel=1e-3)


def test_przyczepnosc_b_bezpieczna_c_nie():
    prz, _ = M.przyczepnosc()
    mi_min = [r for r in prz if r["mi"] == P.MI_PODKLADKA[0]]
    assert next(r for r in mi_min if r["wariant"].startswith("B"))["SF"] >= 2
    assert next(r for r in mi_min if r["wariant"].startswith("C"))["SF"] < 1


def test_raport_generuje_sie():
    t = M.raport()
    assert "Wynik: śruba Tr8x8" in t and "koniec frezu" in t
