"""Kontrola wzorów i decyzji z calc/mechanika.py (wyniki obliczeń, nie pomiary)."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "calc"))
import mechanika as M  # noqa: E402
import parametry as P  # noqa: E402


def test_wzory_belki():
    # belka swobodnie podparta: siła w środku, wzór ogólny dla a = L/2 = wzór środkowy
    assert M.ugiecie_belki_x(100, 1000, 70e3, 1e5, 500) == pytest.approx(M.ugiecie_belki_srodek(100, 1000, 70e3, 1e5))
    assert M.ugiecie_belki_srodek(100, 1000, 70e3, 1e5) == pytest.approx(100 * 1e9 / (48 * 70e3 * 1e5))


def test_rura_przekroj():
    # 25,4 x 50,8 x 2,1: pole, I i J (Bredt) w rozsądnym zakresie dla rury 1x2" 14ga
    A = M.pole_rury(25.4, 50.8, 2.1)
    assert A == pytest.approx(25.4 * 50.8 - 21.2 * 46.6, rel=1e-9)
    assert 295 < A < 310
    assert M.i_rury(25.4, 50.8, 2.1) == pytest.approx((25.4 * 50.8**3 - 21.2 * 46.6**3) / 12)
    J = M.j_rury_cienkosciennej(25.4, 50.8, 2.1)
    assert 6e4 < J < 9e4                     # Bredt: 4·Am²·t/s ≈ 7,5e4 mm⁴


def test_sruba_moment_i_sila_odwrotne():
    T = M.moment_sruby(50, 8, 0.55)
    assert M.sila_ze_sruby(T, 8, 0.55) == pytest.approx(50)
    assert T == pytest.approx(50 * 8 / (2 * math.pi * 0.55))


def test_krzywa_momentu_silnika_maleje():
    assert M.moment_silnika_dostepny(0) == pytest.approx(0.85 * P.SILNIK_T_TRZYM)
    assert M.moment_silnika_dostepny(600) == pytest.approx(0.85 * P.SILNIK_T_TRZYM / 2)


def test_wybrana_belka_najsztywniejsza_i_ponizej_0_1mm():
    wyn, _ = M.warianty_belki()
    sumy = {w["belka"]: w["suma"] for w in wyn}
    wybrana = sumy["rura stal 1x2 14ga + 2080 (baza)"]           # K1: tor 2080 w bazie
    assert wybrana == min(sumy.values()) and wybrana < 0.1
    assert sumy["rura stal 1x2 14ga + 2040"] > wybrana
    assert sumy["2040 sama"] > 0.5            # sam profil nie spełnia budżetu


def test_sruba_sztywniejsza_od_paska():
    for r in M.pasek_vs_sruba():
        assert r["sruba_d"] < r["pasek_d"] / 5


def test_silniki_zapas_w_wariancie_ciezkim():
    out, por = M.momenty_silnikow()
    for r in out:
        if r["wariant"] == "C ciężki":
            assert r["SF"] >= 2.0, r
    assert por["SF"] < 2.0                    # NEMA17 z paskiem w Y – mniejszy zapas


def test_predkosc_krytyczna_sruby_ponad_posuw_szybki():
    n_kr = M.predkosc_krytyczna_sruby(P.SRUBA_D_RDZEN, P.SZYNA_Y_L - 100)
    assert n_kr > 3000 / P.SRUBA_SKOK_XY * 2  # > 2x obroty przy 3000 mm/min


def test_przyczepnosc_z_balastem_i_regula_pradu():
    out, wym, reg = M.przyczepnosc()
    c = [r for r in out if r["balast"] > 0 and r["posadzka"] == "zapylona" and r["wariant"] == "C ciężki"][0]
    assert c["SF"] > 1.3
    bez = [r for r in out if r["balast"] == 0 and r["posadzka"] == "zapylona" and r["wariant"] == "C ciężki"][0]
    assert bez["SF"] < 1.0                    # bez balastu rama ślizga się w wariancie C
    # przy ograniczonym prądzie silniki Y „utkną” przed poślizgiem ramy – także przy postoju (moment
    # trzymający, docs/09 rozdz. 4) – a B ma zapas momentu ~2 (było > 2 przy regule tylko dynamicznej)
    assert reg["F_Y_pelny_prad"] >= reg["F_Y_dyn"]
    assert reg["F_Y_ograniczony"] <= 0.8 * reg["F_slizg"] + 1e-9 and reg["SF_B"] > 1.9


def test_zakres_sondy_bezpieczny():
    assert P.SONDA_ZAKRES_SZUKANIA <= abs(P.SONDA_DZ_NOM) - 1
    assert P.SONDA_ZAKRES_SZUKANIA < P.SONDA_NADSKOK


def test_opadanie_z_wymaga_przeciwwagi_i_ja_ma():
    """W6: sam hamulec (B, C) > 0,1 mm, więc baza ma przeciwwagę D; trym mieści się dla całej tolerancji sprężyny."""
    from parametry import OPADANIE_Z_MAX, PRZECIWWAGA_TOL, TRYM_MAKS_KG, WYWAZENIE_TOL_N
    r = M.opadanie_z()
    assert r["A_opada"] and r["hamulec_potrzebny"]
    assert r["sB"] > OPADANIE_Z_MAX and r["sC"] > OPADANIE_Z_MAX and not r["C_ok"]
    assert r["D_ok"] and r["sD"] <= OPADANIE_Z_MAX
    assert r["F_min"] == pytest.approx(r["F_max"] * (1 - PRZECIWWAGA_TOL) / (1 + PRZECIWWAGA_TOL))
    assert r["W"] + TRYM_MAKS_KG * 9.81 >= r["F_max"]                      # najsilniejsza sprężyna: trym wystarcza
    assert r["trym_ok"] and r["trym_kg"] <= TRYM_MAKS_KG
    # najsłabsza sprężyna < ciężar: masy nie ujmiemy – D liczone z resztą W − F_min, nie z tolerancją wyważenia
    assert r["dF_po"] == pytest.approx(max(WYWAZENIE_TOL_N, r["W"] - r["F_min"]))
    assert r["sD"] >= r["sD_trym"] and r["F_zaczep_min"] > r["dF_po"]
    assert r["podnosi_bez_frezarki"] > 0                                  # ostrzeżenie serwisowe w docs/02
