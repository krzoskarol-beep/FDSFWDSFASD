"""Regresje na płaskiej mapie, bez połączenia ze sterownikiem."""
import pytest

from autolevel.correct import koryguj, BladKorekcji
from autolevel.heightmap import Mapa
from nadzor.strumien import Strumien


def program(cfg, blok, h=0.0):
    mapa = Mapa([0, 20], [0, 20], [[h, h], [h, h]])
    return koryguj(["G0 Z10", "G0 X10 Y10", "M3 S20000", blok], mapa, 0, cfg)[0]


@pytest.mark.parametrize("blok", [
    "G1 F100 Z-50", "G1 Z-0.5 Z-5 F100", "G1 X3 X4 F100", "G4 P1 M5",
    "G4 P1 G1 X5", "G4 P-1", "G4", "G1.01 Z-1 F100", "G1 G0 X7",
    "G0 X1000 Y10 Z10", "G0 Y-20", "G1 X411 F100", "G1 F100 Z-2.001",
    "G2 X11 Y10 I0.5 R1 F100", "M3 M5 S100", "G1 X2 F100 F50",
])
def test_odrzuca(cfg, blok):
    with pytest.raises(BladKorekcji):
        program(cfg, blok)


def test_po_korekcji(cfg):
    cfg.z_min = -2.5
    with pytest.raises(BladKorekcji, match="z_min"):
        program(cfg, "G1 F100 Z-2", -1)
    assert "Z-2.5" in program(cfg, "G1 F100 Z-2", -0.5)[-1]
    assert program(cfg, "N10 G4 P1")[-1] == "G4 P1"


def test_luk_poza_skokiem(cfg):
    cfg.x_max = 11
    with pytest.raises(BladKorekcji, match="zakresem"):
        program(cfg, "G2 X10 Y10 I2 J0 F100")


def test_bufor():
    dane = []

    class Port:
        def zapisz(self, b):
            dane.append(b)

    with pytest.raises(ValueError, match="RX"):
        Strumien(["M5", "G1 X123"], Port(), bufor=6)
    assert not dane
    s = Strumien(["G1 X123"], Port(), bufor=7)
    s.pompuj()
    assert dane == [b"G1X123\n"] and s.zajete == 7
    s.potwierdz("ok")
    assert s.skonczony
