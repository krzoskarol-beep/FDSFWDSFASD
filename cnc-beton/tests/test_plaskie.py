"""Płaskie części (przegląd W4/W5): DXF do cięcia, szablon PDF w skali 1:1, DFM, prześwity modelu.

Wymaga cadquery (cad/plaskie.py liczy z cad/model.py) – w CI job „cad"; lokalnie pomijane bez cadquery.
"""
import importlib.util
import math
import re
import sys
from pathlib import Path

import pytest

import ezdxf

# skipif zamiast importorskip na poziomie modułu: testy są zbierane zawsze, więc liczba testów
# w README (test_raporty) nie zależy od tego, czy cadquery jest zainstalowane
pytestmark = pytest.mark.skipif(importlib.util.find_spec("cadquery") is None, reason="wymaga cadquery")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "cad"))


def _laduj(nazwa, plik):
    spec = importlib.util.spec_from_file_location(nazwa, plik)
    m = importlib.util.module_from_spec(spec)
    sys.modules[nazwa] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def PL():
    import model  # noqa: F401  (plaskie.py robi `import model`)
    return _laduj("plaskie_test", ROOT / "cad" / "plaskie.py")


@pytest.fixture(scope="module")
def dxfy(PL, tmp_path_factory):
    d = tmp_path_factory.mktemp("dxf")
    return {c.nazwa: (c, ezdxf.readfile(PL.dxf_ciecie(c, d / f"{c.nazwa}.dxf").filename)) for c in PL.CZESCI_BETON}


def test_dxf_mm_i_tylko_warstwy_ciecia(dxfy):
    for n, (c, doc) in dxfy.items():
        assert doc.header["$INSUNITS"] == 4, n                           # mm
        warstwy = {e.dxf.layer for e in doc.modelspace()}
        assert warstwy <= {"OBRYS", "OTWORY"}, (n, warstwy)
        typy = {e.dxftype() for e in doc.modelspace()}
        assert typy <= {"LWPOLYLINE", "CIRCLE"}, (n, typy)               # bez wymiarów, tekstu, linii pomocniczych


def test_dxf_zamkniete_kontury_i_obrys(dxfy):
    for n, (c, doc) in dxfy.items():
        obrys = [e for e in doc.modelspace() if e.dxf.layer == "OBRYS"]
        assert len(obrys) == 1 and obrys[0].closed, n
        xs = [p[0] for p in obrys[0].get_points("xy")]
        ys = [p[1] for p in obrys[0].get_points("xy")]
        assert max(xs) - min(xs) == pytest.approx(c.w) and max(ys) - min(ys) == pytest.approx(c.h), n
        for e in doc.modelspace():
            if e.dxftype() == "LWPOLYLINE":
                assert e.closed, n


def test_dxf_liczba_otworow(dxfy):
    for n, (c, doc) in dxfy.items():
        otw = [e for e in doc.modelspace() if e.dxf.layer == "OTWORY"]
        assert len(otw) == sum(not o.trasuj for o in c.otwory), n
        assert len(otw) > 0, n


def test_dxf_otwory_wewnatrz_obrysu(dxfy):
    for n, (c, doc) in dxfy.items():
        for e in doc.modelspace():
            if e.dxftype() == "CIRCLE":
                x, y, r = e.dxf.center.x, e.dxf.center.y, e.dxf.radius
                assert r <= x <= c.w - r and r <= y <= c.h - r, (n, x, y, r)


def test_dxf_powtarzalny(PL, tmp_path):
    """Stałe metadane (bez daty i losowych uchwytów) – ten sam DXF przy każdym uruchomieniu."""
    c = PL.CZESCI_BETON[0]
    a = PL.dxf_ciecie(c, tmp_path / "a.dxf")
    b = PL.dxf_ciecie(c, tmp_path / "b.dxf")
    assert (tmp_path / "a.dxf").read_bytes() == (tmp_path / "b.dxf").read_bytes()
    del a, b


def test_dfm_mostki(PL):
    for c in PL.CZESCI_BETON:
        assert PL.sprawdz(c) == [], c.nazwa


def test_dfm_wykrywa_za_maly_mostek(PL):
    c = PL.Czesc("proba", 20, 20, 1, PL.AL)
    c.otwory.append(PL.Otwor(2.5, 10, 3.4, "za blisko krawędzi"))
    assert PL.sprawdz(c)


def test_szablon_pdf_skala_100mm(PL):
    import matplotlib.pyplot as plt
    fig, ax = PL.strona_szablonu(PL.CZESCI_BETON[0])
    linia = next(ln for ln in ax.lines if ln.get_gid() == "skala_100mm")
    (x0, y0), (x1, y1) = ax.transData.transform(list(zip(*linia.get_data())))
    dl_mm = math.hypot(x1 - x0, y1 - y0) / fig.dpi * 25.4
    plt.close(fig)
    assert dl_mm == pytest.approx(PL.SKALA_MM, abs=0.01)


def test_szablon_pdf_rozmiar_strony(PL, tmp_path):
    p = tmp_path / "s.pdf"
    PL.szablony_pdf(PL.CZESCI_BETON[:2], p)
    boxy = re.findall(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", p.read_bytes())
    assert len(boxy) == 2
    for w, h in boxy:
        assert float(w) == pytest.approx(PL._PDF_STRONA_CALE[0] * 72, abs=0.5)
        assert float(h) == pytest.approx(PL._PDF_STRONA_CALE[1] * 72, abs=0.5)


# ------------------------------------------------------------------ prześwity modelu (W2)
@pytest.fixture(scope="module")
def M():
    import model
    return model


def test_prześwity_w_polozeniach_skrajnych(M):
    """Brak kolizji i par ruchomych bliżej niż LUZ_MIN (poza jawną listą LUZY_PONIZEJ_MIN z dolną granicą)."""
    for (opis, x, y, z, s) in M.polozenia_skrajne()[:4]:
        cz = M.zloz(x, y, z, s)
        wyn = M.analiza_par(cz)
        zle = [r for r in wyn if not r["ok"]]
        assert not zle, (opis, zle[:3])
        for r in wyn:
            if r["typ"] == "luz":
                dop = M._w_liscie(r["a"], r["b"], M.LUZY_PONIZEJ_MIN)
                assert r["wartosc"] >= (dop[0] if dop else M.P.LUZ_MIN) - 1e-6, r


def test_styki_maja_limit_i_opis(M):
    for k, (g, opis) in M.STYKI.items():
        assert g >= 0 and opis, k


@pytest.mark.parametrize("wariant,liczba", [("beton", 11), ("drewno", 8)])
def test_luzy_zlacznych_na_brylach(M, wariant, liczba):
    """Nie maskuj błędu eksportu siatki przez zmianę listy wyjątków."""
    import json
    import subprocess

    # W obu projektach moduł ustawień nazywa się parametry.
    kod = ("import json, kontrola_luzow as k, sys; "
           "print(json.dumps(list(k.pomiary(sys.argv[1]))))")
    pary = json.loads(subprocess.check_output(
        [sys.executable, "-c", kod, wariant], cwd=ROOT / "cad", text=True))
    assert len(pary) == liczba
    for a, b, y, odstep in pary:
        assert odstep >= M.P.LUZ_MIN, (a, b, y, odstep)
