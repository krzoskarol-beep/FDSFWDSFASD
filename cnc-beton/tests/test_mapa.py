import math

import pytest

from autolevel.heightmap import BladMapy, Mapa, PozaMapa


def mapa_z(f, nx=5, ny=7, x1=400, y1=600, powtorka=True):
    m = Mapa.siatka(0, x1, nx, 0, y1, ny, sonda_dx=60)
    for i, j, x, y in m.punkty():
        m.z_wyzw[j][i] = f(x, y)
    if powtorka:
        m.powtorka = {"x": 0, "y": 0, "z1": m.z_wyzw[0][0], "z2": m.z_wyzw[0][0] + 0.01}
    return m


def test_interpolacja_dokladna_dla_plaszczyzny_i_dwuliniowej():
    f = lambda x, y: 15 + 0.01 * x - 0.004 * y + 2e-6 * x * y  # noqa: E731
    m = mapa_z(f)
    for x, y in [(0, 0), (400, 600), (123.4, 456.7), (399.99, 0.01)]:
        assert m.z_interp(x, y) == pytest.approx(f(x, y), abs=1e-9)


@pytest.mark.parametrize("x,y", [(-0.1, 10), (400.1, 10), (10, -1), (10, 601)])
def test_brak_ekstrapolacji(x, y):
    with pytest.raises(PozaMapa):
        mapa_z(lambda x, y: 15).z_interp(x, y)


def test_brakujacy_punkt_i_nan(cfg):
    m = mapa_z(lambda x, y: 15)
    m.z_wyzw[3][2] = None
    with pytest.raises(BladMapy, match="brak pomiaru"):
        m.waliduj(cfg)
    with pytest.raises(BladMapy):
        m.z_interp(200, 300)
    m.z_wyzw[3][2] = float("nan")
    with pytest.raises(BladMapy):
        m.waliduj(cfg)


def test_powtorka_dryft(cfg):
    m = mapa_z(lambda x, y: 15)
    m.powtorka["z2"] = m.powtorka["z1"] + 0.2
    with pytest.raises(BladMapy, match="powtórka"):
        m.waliduj(cfg)
    m.powtorka = None
    assert any("dryftu" in o for o in m.waliduj(cfg))


def test_zakres_i_nachylenie(cfg):
    with pytest.raises(BladMapy, match="nachylenie"):
        mapa_z(lambda x, y: 15 + 0.06 * x).waliduj(cfg)
    with pytest.raises(BladMapy, match="zakres"):
        mapa_z(lambda x, y: 15 + 0.04 * x - 0.02 * y).waliduj(cfg)
    assert mapa_z(lambda x, y: 15 + 0.01 * x - 0.005 * y).waliduj(cfg) == []


def test_kamyk_wykryty_potem_zastapiony(cfg):
    m = mapa_z(lambda x, y: 15 + 0.01 * x)
    m.z_wyzw[3][2] += 1.2                                   # kamyk pod stopką w (200,300)
    with pytest.raises(BladMapy, match=r"odstający \(200,300\)"):
        m.waliduj(cfg)
    r = m.scal_ponowny_pomiar({(200, 300): 15 + 2.0}, 0.1)  # po oczyszczeniu: prawdziwa wartość
    assert len(r["zastapione"]) == 1 and m.waliduj(cfg) == []


def test_garb_potwierdzony_daje_ostrzezenie_i_zageszczenie(cfg):
    m = mapa_z(lambda x, y: 15 + (0.9 if (x, y) == (200, 300) else 0))
    with pytest.raises(BladMapy):
        m.waliduj(cfg)
    r = m.scal_ponowny_pomiar({(200, 300): 15.92}, 0.1)
    assert len(r["potwierdzone"]) == 1
    ostrz = m.waliduj(cfg)
    assert any("potwierdzona nierówność" in o for o in ostrz)
    nx, ny = m.propozycja_zageszczenia(cfg.tol_interpolacja)
    assert nx == [150, 250] and ny == [250, 350]
    g = m.zageszczona(nx, ny)
    assert (g.nx, g.ny) == (7, 9) and len(g.brakujace()) == 7 * 9 - 5 * 7
    assert g.z_wyzw[g.ys.index(300)][g.xs.index(200)] == pytest.approx(15.9)  # potwierdzony: zostaje 1. pomiar


def test_zageszczenie_na_siatce_nierownomiernej_nie_bierze_pochylenia_za_krzywizne(cfg):
    """Po dodaniu linii X 150 odstępy to 100/50 mm; samo pochylenie 4 % dawało wtedy propozycję 4 kolejnych linii."""
    f = lambda x, y: 15 + 0.04 * x - 0.01 * y        # noqa: E731
    m = mapa_z(f)
    assert m.propozycja_zageszczenia(cfg.tol_interpolacja) == ([], [])
    g = m.zageszczona([150.0], [75.0])
    for i, j, x, y in g.punkty():
        g.z_wyzw[j][i] = f(x, y)
    assert g.propozycja_zageszczenia(cfg.tol_interpolacja) == ([], [])


def test_zageszczenie_ocenia_kazdy_przedzial_jego_szerokoscia(cfg):
    """Krzywizna 2·10⁻⁴ 1/mm: błąd h²·f''/8 to 0,25 mm w oczku 100 mm (> 0,15) i 0,06 mm w oczku 50 mm."""
    f = lambda x, y: 15 + 1e-4 * (x - 200) ** 2      # noqa: E731
    m = mapa_z(f)
    assert m.propozycja_zageszczenia(cfg.tol_interpolacja) == ([50, 150, 250, 350], [])
    g = m.zageszczona([150.0], [])
    for i, j, x, y in g.punkty():
        g.z_wyzw[j][i] = f(x, y)
    assert g.propozycja_zageszczenia(cfg.tol_interpolacja) == ([50, 250, 350], [])


def test_zapis_odczyt_i_suma_kontrolna(tmp_path):
    m = mapa_z(lambda x, y: 15 + 0.001 * x)
    m.wco_g54 = [100, 50, -80]
    p = tmp_path / "m.json"
    m.zapisz(p)
    m2 = Mapa.wczytaj(p)
    assert m2.skrot() == m.skrot() and m2.z_interp(55, 66) == m.z_interp(55, 66)
    p.write_text(p.read_text().replace("15.1", "15.3", 1))
    with pytest.raises(BladMapy, match="suma kontrolna"):
        Mapa.wczytaj(p)


def test_niejednorodna_siatka_interpolacja():
    m = mapa_z(lambda x, y: 15 + 0.01 * x).zageszczona([50, 150], [])
    for i, j, x, y in m.brakujace():
        m.z_wyzw[j][i] = 15 + 0.01 * x
    assert m.z_interp(75, 333) == pytest.approx(15.75)
    assert math.isclose(m.z_interp(150, 0), 16.5)
