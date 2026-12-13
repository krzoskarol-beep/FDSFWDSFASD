"""Opcjonalna mapa do płyt nierównych + test lokalnej nierówności między węzłami."""
import pytest

from alw import miedzywezly as MW
from alw.przebieg_drewno import graweruj_mapa, kalibruj, skanuj, sonduj_punkty, zadanie
from alw.sim_drewno import garb, plyta
from autolevel.correct import obszar_skrawania

import parametry as P

GL = 1.0


def blad(g):
    return max(abs(d - GL) for d in g)


def _graweruj(m, pw, sm, cfg, punkty):
    kal = kalibruj(m, pw, cfg, punkty=punkty)
    _, _, g = graweruj_mapa(m, kal["oz"], sm, cfg, zadanie(GL), GL)
    assert len(g) > 1000
    return g


def test_punkty_testowe_liczba():
    from autolevel.heightmap import Mapa
    m = Mapa.siatka(0, 400, 5, 0, 600, 7)
    assert len(MW.punkty_testowe(m, "srodki")) == 4 * 6
    assert len(MW.punkty_testowe(m, "srodki+krawedzie")) == 24 + 4 * 7 + 5 * 6


def test_garb_miedzy_wezlami_wykryty_i_usuniety(cfg):
    """Ten sam problem co w wersji do betonu (0,515 mm przy siatce 100): tu test go wykrywa."""
    pw = garb(plyta(ax=0.002), 250.0, 150.0, 25.0, 0.4)
    m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX)
    m.waliduj(cfg)                                    # walidacja węzłów NIE widzi garbu
    pk = ((60, 520), (70, 530), (80, 520))
    assert blad(_graweruj(m, pw, sm, cfg, pk)) > 0.2  # bez testu: błąd ponad TOL_Z

    son = lambda pts: sonduj_punkty(sm, pts, cfg)    # noqa: E731
    m2, hist = MW.przebieg(m, son, P.TOL_MIEDZYWEZLY)
    assert hist[0]["zle"] >= 1 and hist[-1]["zle"] == 0
    assert m2.nx * m2.ny > m.nx * m.ny
    m2.waliduj(cfg)
    assert blad(_graweruj(m2, pw, sm, cfg, pk)) <= P.TOL_Z


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_plaska_z_szumem_bez_falszywego_alarmu(cfg, seed):
    pw = plyta(ax=0.003, ay=-0.002)
    m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX, szum_sondy=0.01, seed=seed)
    son = lambda pts: sonduj_punkty(sm, pts, cfg)    # noqa: E731
    m2, hist = MW.przebieg(m, son, P.TOL_MIEDZYWEZLY)
    assert len(hist) == 1 and hist[0]["zle"] == 0 and m2 is m


def test_wygieta_plyta_bez_garbu_bez_alarmu(cfg):
    """Łagodne wygięcie 0,3 mm/600 mm interpoluje się dobrze – test nie każe zagęszczać."""
    pw = plyta(bow=0.3)
    m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX)
    son = lambda pts: sonduj_punkty(sm, pts, cfg)    # noqa: E731
    m2, hist = MW.przebieg(m, son, P.TOL_MIEDZYWEZLY)
    assert hist[0]["zle"] == 0
    assert blad(_graweruj(m2, pw, sm, cfg, ((60, 520), (70, 530), (80, 520)))) <= 0.03


def test_test_ograniczony_do_obszaru_zadania(cfg):
    from autolevel.heightmap import Mapa
    m = Mapa.siatka(0, 400, 5, 0, 600, 7)
    x0, x1, y0, y1 = obszar_skrawania(zadanie(GL))
    pts = MW.punkty_testowe(m, "srodki", obszar=(x0, x1, y0, y1))
    assert 0 < len(pts) < 24
    assert all(x0 - 100 <= p.x <= x1 + 100 and y0 - 100 <= p.y <= y1 + 100 for p in pts)


def test_wior_pod_sonda_nie_powoduje_zageszczenia(cfg):
    """Zakłócenie widoczne tylko w pierwszym pomiarze (wiór zdmuchnięty przez odciąg)."""
    pw = plyta(ax=0.002)
    m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX)
    pw.zaklocenia[(250.0, 150.0)] = (1.0, 0.5)
    wywolania = []

    def son(pts):
        z = sonduj_punkty(sm, pts, cfg)
        wywolania.append(len(pts))
        pw.oczysc()
        return z
    m2, hist = MW.przebieg(m, son, P.TOL_MIEDZYWEZLY)
    assert m2 is m and hist[0]["zle"] == 0 and len(wywolania) == 2   # test + jeden ponowny pomiar
