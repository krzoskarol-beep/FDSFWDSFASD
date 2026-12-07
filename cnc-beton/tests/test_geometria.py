"""Jedno źródło wymiarów (przegląd: rozstaw podpór śruby Y 760 mm w obliczeniach vs 890 mm w CAD).

Część bez CadQuery (CI, job „testy"): obliczenia biorą rozpiętości z geometria.py i nie mają wpisanych liczb.
Część z CadQuery (CI, job „cad"): rozpiętości zmierzone na modelu 3D = te z geometria.py = te w obliczeniach.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "calc"))

import geometria as G  # noqa: E402
import parametry as P  # noqa: E402


def test_rozpietosci_z_geometrii():
    assert G.ROZPIETOSC_SRUBY_Y == pytest.approx(2 * G.KP08_Y)
    assert G.ROZPIETOSC_SRUBY_Y == pytest.approx(890.0, abs=0.01)       # osie łożysk KP08 w CAD
    assert G.ROZPIETOSC_SRUBY_X == pytest.approx(700.65, abs=0.01)


@pytest.mark.parametrize("plik", ["calc/mechanika.py", "calc/weryfikacja.py"])
def test_obliczenia_bez_wpisanych_rozpietosci(plik):
    """Dawne 760 / 720 mm wpisane na sztywno – żadnych liczb długości śrub w kodzie obliczeń."""
    kod = (ROOT / plik).read_text(encoding="utf-8")
    kod = re.sub(r"#.*", "", kod)                                   # komentarze
    kod = re.sub(r'(""".*?"""|"[^"\n]*"|\'[^\'\n]*\')', "", kod, flags=re.S)   # napisy
    for liczba in ("760", "720", "890", "700.65"):
        assert not re.search(rf"(?<![\d.]){re.escape(liczba)}(?![\d])", kod), f"{plik}: wpisane {liczba}"


def test_obliczenia_uzywaja_geometrii():
    import mechanika as M
    import weryfikacja as W
    assert dict(W.elementy_napedu("Y", W.REK))["rdzeń śruby Tr8"] == pytest.approx(
        P.E_STAL * 3.141592653589793 * P.SRUBA_D_RDZEN**2 / 4 / G.ROZPIETOSC_SRUBY_Y)
    nc = M.predkosc_krytyczna_sruby(P.SRUBA_D_RDZEN, G.ROZPIETOSC_SRUBY_Y)
    assert 0.8 * nc * P.SRUBA_SKOK_XY > 3000.0                           # $110/$111 poniżej 80 % n_kr
    assert W.REK.tor == P.TOR_X_PROFIL == "2080" and W.REK.stopki_srodkowe == P.STOPKI_SRODKOWE is True


def test_zapas_y_max_co_najmniej_luz_min():
    """W1: płyta wózka Y przy Y max ≥ LUZ_MIN od poprzeczki tylnej (było ~1,2 mm po przekątnej)."""
    assert G.LUZ_Y_MAX_TYL >= P.LUZ_MIN


def test_dlugosci_srub_w_liscie_ciecia():
    """docs/08 (lista cięcia) ma długości śrub i rozpiętość podpór z geometria.py."""
    t = (ROOT / "docs" / "08_lista_ciecia.md").read_text(encoding="utf-8")
    assert f"| śruba Y | Tr8x8 | {G.SRUBA_Y_L:.0f} | 2 |" in t
    assert f"| śruba X | Tr8x8 | {G.SRUBA_X_L:.0f} | 1 |" in t
    assert f"podpory KP08 oś–oś {G.ROZPIETOSC_SRUBY_Y:.0f} mm" in t


# ------------------------------------------------------------------ pomiar na modelu 3D
def _model():
    pytest.importorskip("cadquery")
    import importlib.util
    spec = importlib.util.spec_from_file_location("model_test_geom", ROOT / "cad" / "model.py")
    M = importlib.util.module_from_spec(spec)
    sys.modules["model_test_geom"] = M
    spec.loader.exec_module(M)
    return M


def _bb(cz):
    b = cz.bryla.val().BoundingBox()
    return b


def test_cad_rozpietosc_y_zmierzona():
    M = _model()
    cz = {c.nazwa: c for c in M.rama()}
    ys = sorted((_bb(c).ymin + _bb(c).ymax) / 2 for n, c in cz.items() if n.startswith("lozysko_KP08_+1"))
    assert len(ys) == 2
    assert ys[1] - ys[0] == pytest.approx(G.ROZPIETOSC_SRUBY_Y, abs=0.05)


def test_cad_sruba_y_dlugosc_zmierzona():
    M = _model()
    s = next(c for c in M.rama() if c.nazwa.startswith("sruba_Y"))
    assert _bb(s).ylen == pytest.approx(G.SRUBA_Y_L, abs=0.05)


def test_cad_tor_x_2080_i_stopki():
    M = _model()
    rama = {c.nazwa for c in M.rama()}
    brama = {c.nazwa: c for c in M.brama(0.0)}
    assert {"stopka_srodkowa_+1", "stopka_srodkowa_-1"} <= rama
    tor = brama[f"tor_X_{P.TOR_X_PROFIL}"]
    assert _bb(tor).zlen == pytest.approx(80.0, abs=0.01)
    assert _bb(tor).xlen == pytest.approx(P.TOR_X_L, abs=0.01)


def test_akcesoria_pomiarowe_bilans_i_zgodnosc():
    """Czujnik długości, podkładka i wzorzec poślizgu (docs/16): zapasy z wymiarów ≥ LUZ_MIN (styk kopułki na skosie
    ≥ 1 mm – tolerancja położenia wzorca), a programy używają tych samych wymiarów co CAD."""
    import geometria as G
    import parametry as P
    from autolevel.dlugosc_frezu import Stanowisko
    from nadzor.scenariusze import WzorzecPosadzki
    b = G.akcesoria_bilans()
    for k, v in b.items():
        assert v >= (1.0 if k == "wzorzec_styk_na_skosie" else P.LUZ_MIN), (k, v)
    st = Stanowisko()
    assert (st.x, st.y) == G.CZUJNIK_DL_G54
    zakres = st.sprawdz()
    assert zakres < st.skok_tloczka - 1.0
    assert G.CZUJNIK_DL_H - st.skok_tloczka > G.CZUJNIK_DL_WSP_Z[0]      # twardy opór nad wspornikiem, nie posadzka
    polka, szer, pion, blacha = G.czujnik_wspornik()
    assert polka > 20 and szer == 20 and pion > 40 and blacha == G.WSP_T
    assert G.CZUJNIK_KAPTUREK_H < G.CZUJNIK_DL_H - G.CZUJNIK_DL_WSP_Z[1]
    w = WzorzecPosadzki()
    assert (w.pol, w.skos, w.h) == G.WZORZEC_WYM
