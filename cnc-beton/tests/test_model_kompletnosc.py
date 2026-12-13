"""Kompletność modelu: posadzka, balast i akcesoria w złożeniu, aktualna skrzynka (przegląd modelu).

Część bez CadQuery (job „testy"): bilans balastu z geometria.py. Część z CadQuery (job „cad"/„szczegoly"):
złożenie zawiera części otoczenia, a skrzynka ma wymiary i wyposażenie z BOM/docs/13.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import geometria as G  # noqa: E402
import parametry as P  # noqa: E402


def test_balast_poza_oknem_ruchu():
    bil = G.balast_bilans()
    assert bil["balast_od_oslony_przod"] >= P.LUZ_MIN
    assert bil["balast_od_toru_tyl"] >= P.LUZ_MIN
    # worek zaczyna się na zewnętrznej ścianie poprzeczki, nie na jej środku (kolizja z frezarką/torem X)
    assert G.BALAST_Y0 == pytest.approx(G.POP_Y + 20.0)
    # w X worek mieści się między stopkami kotwiącymi
    assert P.BALAST_WYM[0] / 2 < P.KOTWA_X - P.KOTWA_L / 2


def test_zloz_zawiera_otoczenie_i_akcesoria():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(ROOT / "cad"))
    import model as M
    nazwy = {c.nazwa for c in M.zloz(0.0, 0.0, 25.0, False)}
    for n in ("posadzka", "balast_P", "balast_T", "czujnik_dlugosci_korpus", "czujnik_dlugosci_wspornik",
              "podkladka_odniesienia", "wzorzec_poslizgu"):
        assert n in nazwy, n


def test_brak_kolizji_z_balastem_i_posadzka_w_skrajnym_polozeniu():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(ROOT / "cad"))
    import model as M
    assert M.kolizje(M.zloz(-240.0, -388.0, -3.0, False)) == []
    assert M.kolizje(M.zloz(240.0, 232.0, -3.0, False)) == []


def test_skrzynka_wg_bom_i_docs13():
    pytest.importorskip("cadquery")
    sys.path.insert(0, str(ROOT / "cad"))
    import szczegoly as S
    assert S.SKRZYNKA["wym"] == (300.0, 200.0, 130.0)          # BOM E14 (było 250×180×110)
    D = S.Detalizator(S.Projekt("beton"))
    det = D.skrzynka()
    nazwy = {d.nazwa for d in det}
    for n in ("skrzynka_K1_stycznik", "skrzynka_K1a_LADN11", "skrzynka_K2_przekaznik", "skrzynka_START",
              "skrzynka_STOP", "skrzynka_przelacznik_SA1", "skrzynka_gniazdo_Q1", "skrzynka_szyna_DIN"):
        assert n in nazwy, n
    korp = next(d for d in det if d.nazwa == "skrzynka_korpus")
    b = korp.bryla.val().BoundingBox()
    assert (b.xlen, b.ylen, b.zlen) == pytest.approx((300.0, 200.0, 125.0), abs=0.1)   # korpus bez pokrywy (5 mm)
    assert S.kontrola_montazowa(det) == []
