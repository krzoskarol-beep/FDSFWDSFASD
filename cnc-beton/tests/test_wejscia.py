"""Garb pod frezem między węzłami siatki: pomiar punktów wejścia sondą przed zadaniem."""
import math

import pytest

from autolevel import sim as S
from autolevel.config import Konfiguracja
from autolevel.probe_program import siatka_dla_obszaru
from autolevel.wejscia import program_wejsc, punkty_wejscia, sprawdz_wejscia, zapas_przejazdu


def test_punkty_wejscia_z_programu():
    prog = ["G21 G90", "G0 Z5", "G0 X10 Y20", "G1 Z-0.8 F100", "G1 X50", "G0 Z5", "G0 X10.5 Y20.5",
            "G1 Z-0.8", "G1 X60 Y80", "G0 Z5", "G0 X100 Y100", "G1 Z-1 F100"]
    assert punkty_wejscia(prog) == [(10.0, 20.0), (100.0, 100.0)]       # (10,5;20,5) scalone z (10;20)


def test_g91_odrzucone():
    with pytest.raises(ValueError):
        punkty_wejscia(["G91", "G0 Z5", "G1 Z-6"])


def _mapa(pw, cfg, krok=25.0):
    m = siatka_dla_obszaru(100, 300, 200, 400, krok, cfg)
    for i, j, x, y in m.brakujace():
        m.z_wyzw[j][i] = pw.z_dla_sondy(x, y) + cfg.sonda_dz_nom
    return m


def test_garb_miedzy_wezlami_wykryty_w_punkcie_wejscia():
    cfg = Konfiguracja()
    pw = S.plaska()
    garb = (212.5, 312.5)                       # środek oczka 25 mm – żaden węzeł go nie widzi
    pw.f = (lambda f: lambda x, y: f(x, y) + 0.6 * math.exp(-((x - garb[0])**2 + (y - garb[1])**2) / (2 * 4.0**2)))(pw.f)
    m = _mapa(pw, cfg)
    assert abs(m.z_interp(*garb) - cfg.sonda_dz_nom) < 0.01          # mapa garbu nie widzi
    prog = ["G21 G90", "M3 S1", "G0 Z5", f"G0 X{garb[0]} Y{garb[1]}", "G1 Z-0.8 F100", "G1 X250", "G0 Z5",
            "G0 X150 Y250", "G1 Z-0.8", "G1 X160", "G0 Z5", "M5"]
    nc, pkt = program_wejsc(prog, cfg)
    assert any(l.startswith("G38.2") for l in nc)
    zm = [pw.z_dla_sondy(x, y) + cfg.sonda_dz_nom for x, y in pkt]
    w = sprawdz_wejscia(m, pkt, zm, cfg)
    assert not w["ok"] and len(w["zle"]) == 1 and w["zle"][0]["powod"] == "garb"
    assert w["zle"][0]["delta"] == pytest.approx(0.6, abs=0.01)


def test_brak_dotkniecia_blokuje():
    cfg = Konfiguracja()
    m = _mapa(S.plaska(), cfg)
    w = sprawdz_wejscia(m, [(150, 250)], [None], cfg)
    assert not w["ok"] and w["zle"][0]["powod"] == "brak dotknięcia"


def test_zapas_przejazdu():
    assert zapas_przejazdu(25.0, Konfiguracja()) == pytest.approx(0.625)
