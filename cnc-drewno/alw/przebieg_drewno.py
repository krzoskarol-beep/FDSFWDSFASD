"""Przebiegi na symulatorze dla drewna (używane przez testy i scripts/sim_drewno.py)."""
from __future__ import annotations

from autolevel import sim as S
from autolevel.przebieg import kalibruj, skanuj, sonduj_punkty  # noqa: F401 – reeksport

from autolevel.correct import koryguj

from . import krazek as K
from .plaski import przygotuj
from .sim_drewno import SimDrewno

GLEBOKOSC = 1.0     # V-carve / napis
X_ZAD, Y_ZAD = 50.0, 120.0


def zadanie(glebokosc=GLEBOKOSC, tekst="DREWNO"):
    return S.zadanie_tekstowe(tekst=tekst, x0=X_ZAD, y0=Y_ZAD, wysokosc=45.0, glebokosc=glebokosc,
                              okrag=(200.0, 420.0, 70.0), z_bezp=5.0, posuw=1500.0, posuw_wglebny=300.0)


def maszyna_z_krazkiem(pw, k: K.Krazek, **kw):
    """Krążek wpięty w gniazdo (dx = dy = 0, wyzwolenie h nad powierzchnią)."""
    return SimDrewno(pw, sonda_dx=0.0, sonda_dy=0.0, sonda_dz=-k.h, sonda_rozlozona=True, krazek=True, **kw)


def z0_krazkiem(sm: SimDrewno, k: K.Krazek, x=200.0, y=300.0, nad=4.0):
    """Operator: frez nad punkt, ~nad mm nad krążkiem, uruchamia makro Z0."""
    z_pow = sm.pow.z(x, y)
    sm.wykonaj([f"G90 G0 Z{z_pow + k.h + 20:.3f}", f"G0 X{x} Y{y}", f"G0 Z{z_pow + k.h + nad:.3f}"])
    sm.wykonaj(K.program_z0(k))
    return sm


def plaskosc(sm: SimDrewno, k: K.Krazek, tol, obszar=(30.0, 400.0, 100.0, 500.0)):
    pkt = K.punkty_plaskosci(*obszar)
    sm.log.clear()
    sm.raport_hash()
    sm.wykonaj(K.program_plaskosci(pkt, k))
    return K.ocen_plaskosc(sm.tekst_logu(), pkt, k, tol)


def graweruj_plasko(sm: SimDrewno, cfg, grubosc=19.0, podklad=True, zad=None, glebokosc=GLEBOKOSC):
    zad = zad or zadanie(glebokosc)
    wy, info = przygotuj(zad, cfg, grubosc, podklad)
    sm.sonda_rozlozona = False        # krążek wyjęty, wtyk pracy wpięty
    sm.log.clear()
    sm.ciecia.clear()
    sm.wykonaj(wy)
    g = [d for (_, _, d) in S.glebokosci(sm, lambda x, y: 0.0, glebokosc)]
    return wy, info, g


def graweruj_mapa(m, oz, sm, cfg, zad=None, glebokosc=GLEBOKOSC):
    """Plik skorygowany mapą (sonda schowana), głębokość względem prawdziwej powierzchni."""
    zad = zad or zadanie(glebokosc)
    wy, r = koryguj(zad, m, oz, cfg)
    sm.sonda_rozlozona = False
    sm.log.clear()
    sm.ciecia.clear()
    sm.wykonaj(wy)
    h = lambda x, y: m.z_interp(x, y) - oz  # noqa: E731
    return wy, r, [d for (_, _, d) in S.glebokosci(sm, h, glebokosc)]
