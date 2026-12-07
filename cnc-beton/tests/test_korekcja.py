"""Reguły korekcji Z (autolevel.correct) na sztucznych mapach – bez symulatora."""
import re

import pytest

from autolevel import MARKER
from autolevel.correct import BladKorekcji, Korektor, PodwojnaKorekta, koryguj, obszar_skrawania
from autolevel.gcode import slowa
from autolevel.heightmap import Mapa

OZ = 15.0


def mapa(f, x1=400, y1=600, nx=5, ny=7):
    m = Mapa.siatka(0, x1, nx, 0, y1, ny, sonda_dx=60, wco_g54=[100, 50, -80])
    for i, j, x, y in m.punkty():
        m.z_wyzw[j][i] = OZ + f(x, y)
    return m


PLASKA = lambda x, y: 0.0            # noqa: E731
POCHYLONA = lambda x, y: 0.01 * x - 0.005 * y + 1.0  # noqa: E731
NIEROWNA = lambda x, y: 0.3 * ((x - 200) / 200) ** 2 - 0.2 * (y / 600) + 0.0004 * x * y / 100  # noqa: E731

ZADANIE = ["G21 G90 G17", "G0 Z5", "G0 X50 Y50", "M3 S20000", "G1 Z-0.8 F100",
           "G1 X350 Y50 F600", "G1 X350 Y550", "G2 X250 Y450 I-100 J0", "G1 X50 Y550 Z-1.2",
           "G0 Z5", "M5", "M30"]


def ruchy(wy):
    """(G, X, Y, Z) każdego ruchu wyjścia z pełną pozycją. Test sondy (G91 … G90: +1 mm i powrót) pominięty."""
    x = y = z = None
    out = []
    przyrostowo = False
    for l in wy:
        if l.startswith("G91"):
            przyrostowo = True
        elif l.startswith("G90"):
            przyrostowo = False
        ws = dict(slowa(l)) if slowa(l) else {}
        if przyrostowo:
            continue
        if "G" in ws and ws["G"] in (0, 1) and ("X" in ws or "Y" in ws or "Z" in ws):
            x, y, z = ws.get("X", x), ws.get("Y", y), ws.get("Z", z)
            out.append((int(ws["G"]), x, y, z))
    return out


@pytest.mark.parametrize("f", [PLASKA, POCHYLONA, NIEROWNA], ids=["plaska", "pochylona", "nierowna"])
def test_glebokosc_wzgledem_mapy_stala(f, cfg):
    m = mapa(f)
    wy, r = koryguj(ZADANIE, m, OZ, cfg)
    ciecia = [(x, y, z) for g, x, y, z in ruchy(wy) if g == 1]
    assert ciecia, "brak ruchów G1"
    for x, y, z in ciecia:
        zin = z - (m.z_interp(x, y) - OZ)   # głębokość względem MAPY (błąd mapy vs beton: test_symulacja)
        assert -1.2 - 1e-3 <= zin <= -0.8 + 1e-3 or zin > 0, (x, y, zin)
    assert r.ruchy_skrawania > 100      # segmentacja co 3 mm
    # segmenty G1 nie dłuższe niż dlugosc_segmentu
    pop = None
    for g, x, y, z in ruchy(wy):
        if g == 1 and pop:
            assert ((x - pop[0]) ** 2 + (y - pop[1]) ** 2) ** 0.5 <= cfg.dlugosc_segmentu + 1e-6
        pop = (x, y)


def test_przejazdy_g0_nad_maksimum_mapy(cfg):
    m = mapa(POCHYLONA)
    wy, r = koryguj(ZADANIE, m, OZ, cfg)
    h_max = max(m.wartosci()) - OZ
    poprz = None
    for g, x, y, z in ruchy(wy):
        if g == 0 and poprz and (x, y) != poprz[:2]:
            assert z >= h_max + cfg.min_wysokosc_przejazdu - 1e-9
            assert poprz[2] >= h_max + cfg.min_wysokosc_przejazdu - 1e-9, "podniesienie przed ruchem w bok"
        poprz = (x, y, z)


def test_przejazd_ponizej_min_wysokosci_to_blad(cfg):
    with pytest.raises(BladKorekcji, match="przejazd G0"):
        koryguj(["G0 Z5", "G0 X10 Y10", "G0 Z1", "G0 X20 Y20"], mapa(PLASKA), OZ, cfg)
    with pytest.raises(BladKorekcji, match="niski Z"):
        koryguj(["G0 Z1"], mapa(PLASKA), OZ, cfg)
    with pytest.raises(BladKorekcji, match="G0 w materiał"):
        koryguj(["G0 Z5", "G0 X10 Y10", "G0 Z-0.5"], mapa(PLASKA), OZ, cfg)


def test_ciecie_poza_mapa_blad_przejazd_poza_mapa_ok(cfg):
    m = mapa(POCHYLONA)
    with pytest.raises(BladKorekcji, match="poza mapą"):
        koryguj(["G0 Z5", "G0 X390 Y10", "G1 Z-0.5 F100", "G1 X420 Y10"], m, OZ, cfg)
    wy, _ = koryguj(["G0 Z5", "G0 X-20 Y-20", "G0 Z3", "G0 X10 Y10"], m, OZ, cfg)
    poza = [z for g, x, y, z in ruchy(wy) if x is not None and x < 0]
    assert poza and all(z == cfg.z_max for z in poza)


def test_podwojna_korekta_odrzucona(cfg):
    wy, _ = koryguj(ZADANIE, mapa(PLASKA), OZ, cfg)
    assert MARKER in wy[0]
    with pytest.raises(PodwojnaKorekta):
        koryguj(wy, mapa(PLASKA), OZ, cfg)


def test_naglowek_kasuje_offsety_i_przywraca_g54(cfg):
    wy, _ = koryguj(ZADANIE, mapa(PLASKA), OZ, cfg)
    glowa = "\n".join(wy[:10])
    assert "G49" in glowa and "G10 L2 P1 X100 Y50 Z-80" in glowa and "M5" in glowa


def test_blokada_sondy_przed_kazdym_m3_m4(cfg):
    zad = ["G0 Z5", "G0 X10 Y10", "M3 S10000", "G1 Z-0.5 F100", "G0 Z5", "M5", "M4", "G1 Z-0.5", "M30"]
    wy, r = koryguj(zad, mapa(PLASKA), OZ, cfg)
    assert r.blokady_sondy == 3          # start pliku + 2x wrzeciono
    for k, l in enumerate(wy):
        if re.match(r"^M[34](\s|$)", l):
            assert wy[k - 3].startswith("G91 G38.5 Z1") and wy[k - 2] == "G90" and wy[k - 1].startswith("G0 Z")
            assert wy[k + 1].startswith("G4 P")
    # F z blokady nie może zostać jako posuw skrawania: kolejny G1 musi mieć własne F
    pierwszy_g1 = next(l for l in wy if re.match(r"^G1\s", l))
    assert " F" in pierwszy_g1


@pytest.mark.parametrize("kod", ["G20", "G91", "G92 X0", "G10 L20 P1 Z0", "G28", "G30", "G53 G0 Z0",
                                 "G43 H1", "G43.1 Z1", "G38.2 Z-5", "G18", "G19", "G55", "G59", "G93",
                                 "G81 Z-1 R1", "M6 T2", "M98", "G1 X1 K2", "$H", "G64.1"])
def test_kody_zabronione(kod, cfg):
    with pytest.raises(BladKorekcji):
        koryguj(["G0 Z5", "G0 X10 Y10", kod], mapa(PLASKA), OZ, cfg)


def test_ruch_roboczy_przed_pozycjonowaniem(cfg):
    with pytest.raises(BladKorekcji, match="przed ustaleniem"):
        koryguj(["G1 X10 Y10 Z-1 F100"], mapa(PLASKA), OZ, cfg)


def test_brak_zjazdu_w_nieznanym_xy(cfg):
    """„G0 Z5” przed pierwszym XY nie może zjechać tam, gdzie frez stoi (np. nad czujnikiem długości po pomiarze,
    wierzch 12 mm): zjazd dopiero nad pierwszym punktem z programu (wykryte w scripts/symulacja_cyklu.py)."""
    wy, _ = koryguj(ZADANIE, mapa(POCHYLONA), OZ, cfg)
    r = ruchy(wy)
    i_xy = next(i for i, (_, x, y, _) in enumerate(r) if x is not None)
    assert all(z >= cfg.z_max - 1 for _, _, _, z in r[:i_xy + 1])        # do pierwszego XY tylko wysoko
    assert r[i_xy][1:3] == (50, 50) and r[i_xy + 1][1:3] == (50, 50) and r[i_xy + 1][3] < r[i_xy][3]   # zjazd nad (50, 50)


def test_z_max(cfg):
    m = mapa(lambda x, y: 50.0)
    with pytest.raises(BladKorekcji, match="z_max"):
        koryguj(["G0 Z15", "G0 X10 Y10"], m, OZ, cfg)


def test_luk_skorygowany_segmentami(cfg):
    m = mapa(POCHYLONA)
    wy, _ = koryguj(["G0 Z5", "G0 X300 Y300", "G1 Z-1 F100", "G2 X300 Y300 I-50 J0"], m, OZ, cfg)
    assert not any(re.match(r"^G[23](\s|$)", l) for l in wy)
    for g, x, y, z in ruchy(wy)[-50:]:
        if g == 1:
            assert z - POCHYLONA(x, y) == pytest.approx(-1.0, abs=1e-4)  # zaokrąglenie wyjścia 0,0001 mm
            assert ((x - 250) ** 2 + (y - 300) ** 2) ** 0.5 == pytest.approx(50, abs=0.011)


def test_mapa_niekompletna(cfg):
    m = mapa(PLASKA)
    m.z_wyzw[0][0] = None
    with pytest.raises(BladKorekcji, match="niekompletna"):
        Korektor(m, OZ, cfg)


def test_obszar_skrawania():
    assert obszar_skrawania(ZADANIE) == pytest.approx((50, 350, 50, 550))


# ------------------------------------------------------------------ przegląd 2: ruchy poza mapą, F, S, kolejność z CAM
def _mala_mapa(f):
    m = Mapa.siatka(240, 380, 5, 390, 470, 5, sonda_dx=60, wco_g54=[100, 50, -80])
    for i, j, x, y in m.punkty():
        m.z_wyzw[j][i] = OZ + f(x, y)
    return m


def test_przejazd_poza_mapa_na_z_max_nie_wjezdza_w_posadzke(cfg):
    """Mapa tylko wokół napisu, posadzka wznosi się 3 % w stronę X0 (walidacja dopuszcza 5 %): końcowe „G0 X0 Y0”
    z CAM na Z 5 szło na h_max + 5 = 6,8 mm przy posadzce na +9 mm. Teraz poza mapą frez jedzie na z_max."""
    from autolevel import sim as S

    f = lambda x, y: -0.03 * (x - 300)       # noqa: E731
    m = _mala_mapa(f)
    m.waliduj(cfg)
    zad = ["G21 G90", "G0 Z5", "G0 X250 Y400", "M3 S25000", "G1 Z-0.8 F100", "G1 X370 Y460 F600", "G0 Z5", "M5",
           "G0 X0 Y0", "M30"]
    wy, r = koryguj(zad, m, OZ, cfg)
    assert r.ruchy_poza_mapa == 1 and any("poza mapą" in o for o in r.ostrzezenia)
    koniec = [(g, x, y, z) for g, x, y, z in ruchy(wy)][-2:]
    assert koniec[0][3] == cfg.z_max and koniec[1] == (0, 0, 0, cfg.z_max)     # najpierw w górę, potem w bok
    sm = S.SimMaszyna(S.Powierzchnia(f))
    sm.w = [0.0, 0.0, cfg.z_max]
    sm.wykonaj(wy)                            # Naruszenie = frez w betonie
    assert sm.w[:2] == [0, 0] and sm.w[2] - f(0, 0) > 40.0


def test_powrot_z_poza_mapy_zjezdza_dopiero_nad_mapa(cfg):
    wy, _ = koryguj(["G0 Z5", "G0 X10 Y10", "G0 X-30 Y10", "G0 X20 Y20"], mapa(POCHYLONA), OZ, cfg)
    r = ruchy(wy)
    assert r[-3][1:] == (-30, 10, cfg.z_max) and r[-2][1:] == (20, 20, cfg.z_max)
    assert r[-1][1:3] == (20, 20) and r[-1][3] < cfg.z_max


def test_ruch_roboczy_bez_f_to_blad(cfg):
    with pytest.raises(BladKorekcji, match="bez posuwu F"):
        koryguj(["G0 Z5", "G0 X50 Y50", "M3 S25000", "G1 Z-0.8", "G1 X350 Y50"], mapa(PLASKA), OZ, cfg)
    with pytest.raises(BladKorekcji, match="bez posuwu F"):
        koryguj(["G0 Z5", "G0 X50 Y50", "M3 S25000", "G1 Z-0.8 F0"], mapa(PLASKA), OZ, cfg)


def test_obroty_s_wymagane_i_modalne(cfg):
    with pytest.raises(BladKorekcji, match="bez obrotów S"):
        koryguj(["G0 Z5", "G0 X50 Y50", "M3", "G1 Z-0.8 F100"], mapa(PLASKA), OZ, cfg)
    with pytest.raises(BladKorekcji, match="bez obrotów S"):
        koryguj(["G0 Z5", "G0 X50 Y50", "M3 S0", "G1 Z-0.8 F100"], mapa(PLASKA), OZ, cfg)
    wy, _ = koryguj(["S25000", "G0 Z5", "G0 X50 Y50", "M3", "G1 Z-0.8 F100", "S18000", "G0 Z5", "M5"],
                    mapa(PLASKA), OZ, cfg)
    assert "M3 S25000" in wy and "S18000" in wy
    assert wy.index("S25000") < wy.index("M3 S25000") < wy.index("S18000")


@pytest.mark.parametrize("poczatek", [
    ["G21 G90", "S25000 M3", "G0 X50 Y50", "G0 Z5"],                 # wrzeciono i XY przed pierwszym Z
    ["G21 G90", "G0 Z5", "M3 S25000", "G0 X50 Y50"],                 # wrzeciono między Z a XY
    ["G21 G90", "G0 X50 Y50", "G0 Z5", "M3 S25000"],                 # XY przed Z
], ids=["m3_xy_z", "z_m3_xy", "xy_z_m3"])
def test_kolejnosc_poczatku_z_roznych_postprocesorow(poczatek, cfg):
    m = mapa(POCHYLONA)
    wy, r = koryguj(poczatek + ["G1 Z-0.5 F100", "G1 X60 F600", "G0 Z5", "M5", "M30"], m, OZ, cfg)
    assert r.z_out_max <= cfg.z_max
    rr = ruchy(wy)
    i_xy = next(i for i, (_, x, _, _) in enumerate(rr) if x is not None)
    assert all(z >= cfg.z_max - 1 for _, _, _, z in rr[:i_xy + 1])            # do pierwszego XY tylko wysoko
    assert rr[i_xy][1:3] == (50, 50)
    ciecia = [(x, y, z) for g, x, y, z in rr if g == 1 and z < POCHYLONA(x, y)]
    assert ciecia and all(z - POCHYLONA(x, y) == pytest.approx(-0.5, abs=1e-4) for x, y, z in ciecia)


def test_wiele_m3_nie_podnosi_z_ponad_z_max(cfg):
    zad = ["G0 Z5", "G0 X50 Y50"] + ["M3 S25000", "M5"] * 4 + ["M3 S25000", "G1 Z-0.5 F100", "G0 Z5", "M5"]
    wy, r = koryguj(zad, mapa(PLASKA), OZ, cfg)
    assert r.blokady_sondy == 6 and r.z_out_max <= cfg.z_max
    powroty = [wy[i + 2] for i, l in enumerate(wy) if l.startswith("G91 G38.5")]
    assert len(powroty) == 6 and all(re.match(r"^G0 Z\d", z) for z in powroty)   # bezwzględnie, nie „G0 Z-1”


def test_powrot_po_tescie_sondy_bezwzgledny(cfg):
    """G38.5 może skończyć się przed 1 mm (styk zmieni stan w trakcie) – powrót musi iść na wysokość sprzed testu
    w G90, inaczej frez zjechałby poniżej niej."""
    wy, _ = koryguj(["G0 Z5", "G0 X50 Y50", "M3 S25000", "G1 Z-0.5 F100", "G0 Z5", "M5"], mapa(PLASKA), OZ, cfg)
    for i, l in enumerate(wy):
        if l.startswith("G91 G38.5"):
            z_przed = next(float(re.search(r"Z(-?[\d.]+)", x).group(1)) for x in reversed(wy[:i])
                           if re.match(r"^G[01]\b.*Z", x))
            assert wy[i + 1] == "G90" and float(wy[i + 2].split("Z")[1]) == pytest.approx(z_przed)
