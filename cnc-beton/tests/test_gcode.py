import math

import pytest

from autolevel.gcode import BladGcode, fmt, punkty_luku, slowa


def test_slowa_i_komentarze():
    assert slowa("G1 X10.5 Y-2 Z-.8 F600 (komentarz) ; reszta") == [
        ("G", 1), ("X", 10.5), ("Y", -2), ("Z", -0.8), ("F", 600)]
    assert slowa("(tylko komentarz)") == []


@pytest.mark.parametrize("linia", ["$H", "%", "G1 X1 #5", "G1 X[1+2]"])
def test_odrzuca_nieczytelne_i_systemowe(linia):
    with pytest.raises(BladGcode):
        slowa(linia)


def test_fmt():
    assert fmt(1.23456) == "1.2346" and fmt(-0.00001) == "0" and fmt(5.0) == "5"


def test_luk_pelny_okrag_promien_i_kierunek():
    pts = punkty_luku(10, 0, 10, 0, i=-10, j=0, cw=True, tol=0.01)
    assert pts[-1] == (10, 0, 1.0)
    for x, y, _ in pts:
        assert math.isclose(math.hypot(x, y), 10, abs_tol=1e-9)
    # G2 = zgodnie z zegarem: pierwszy punkt z ujemnym Y
    assert pts[0][1] < 0
    # cięciwa: strzałka <= tolerancja
    kat = 2 * math.pi / len(pts)
    assert 10 * (1 - math.cos(kat / 2)) <= 0.01 + 1e-9


def test_luk_R_i_niespojny():
    pts = punkty_luku(0, 0, 10, 0, r=5, cw=False)
    assert all(y <= 1e-9 for _, y, _ in pts)        # G3 półokrąg od (0,0) do (10,0) idzie dołem
    with pytest.raises(BladGcode):
        punkty_luku(0, 0, 10, 0, i=3, j=0)          # promień startu 3, końca 7
    with pytest.raises(BladGcode):
        punkty_luku(0, 0, 10, 0, r=2)               # R za mały
