"""Tryb płaski: plik zadania z Z0 z krążka, z tymi samymi blokadami co plik z mapą.

Mapa płaska (h = 0) na cały zakres narzędzia przepuszcza plik przez Korektor z wersji do
betonu, więc dostajemy bez nowego kodu: znacznik (brak podwójnej obróbki), G49, test G38.5
przed startem i każdym M3/M4 (wpięty krążek lub rozłożona sonda = ALARM 4), kontrolę kodów
zabronionych i przejazdów. Dochodzi ograniczenie głębokości, które chroni blat.
"""
from __future__ import annotations

from autolevel.config import Konfiguracja
from autolevel.correct import BladKorekcji, koryguj, obszar_skrawania
from autolevel.gcode import slowa
from autolevel.heightmap import Mapa


class BladPrzygotowania(Exception):
    pass


def glebokosc_max(linie) -> float:
    """Największa głębokość (−Z) w pliku CAM, Z = 0 na powierzchni materiału."""
    z = None
    zmin = 0.0
    for linia in linie:
        for lit, v in slowa(linia):
            if lit == "Z":
                z = v
                zmin = min(zmin, z)
    return -zmin


def limit_glebokosci(grubosc: float, podklad: bool, zapas_blat: float = 1.0,
                     w_podklad: float = 0.5) -> float:
    """Bez płyty ofiarnej: zostaw zapas_blat drewna nad blatem. Z płytą: można przeciąć materiał
    i wejść w_podklad mm w MDF."""
    return grubosc + w_podklad if podklad else grubosc - zapas_blat


def mapa_plaska(cfg: Konfiguracja) -> Mapa:
    m = Mapa.siatka(cfg.x_min, cfg.x_max, 2, cfg.y_min, cfg.y_max, 2, sonda_dx=0.0, sonda_dy=0.0,
                    zrodlo="tryb plaski (Z0 z krazka)", etykieta="plaski")
    m.z_wyzw = [[0.0, 0.0], [0.0, 0.0]]
    return m


def przygotuj(linie, cfg: Konfiguracja, grubosc: float, podklad: bool, zapas_blat: float = 1.0):
    """Zwraca (linie_wyjściowe, raport). Błąd, jeśli zadanie zagraża blatowi lub wychodzi poza zakres."""
    if grubosc <= 0:
        raise BladPrzygotowania("podaj grubość materiału (> 0)")
    try:
        x0, x1, y0, y1 = obszar_skrawania(linie)
    except BladKorekcji as e:
        raise BladPrzygotowania(str(e)) from e
    if not (cfg.osiagalny_dla_narzedzia(x0, y0) and cfg.osiagalny_dla_narzedzia(x1, y1)):
        raise BladPrzygotowania(f"zadanie X[{x0:.1f}..{x1:.1f}] Y[{y0:.1f}..{y1:.1f}] poza zakresem narzędzia "
                                f"X[{cfg.x_min}..{cfg.x_max}] Y[{cfg.y_min}..{cfg.y_max}]")
    gl = glebokosc_max(linie)
    lim = limit_glebokosci(grubosc, podklad, zapas_blat)
    if gl > lim + 1e-9:
        raise BladPrzygotowania(
            f"głębokość {gl:.2f} mm > dopuszczalna {lim:.2f} mm (materiał {grubosc} mm, "
            + ("płyta ofiarna" if podklad else f"BEZ płyty ofiarnej – zostaje {zapas_blat} mm nad blatem")
            + ") – popraw CAM albo podłóż płytę ofiarną")
    try:
        wy, r = koryguj(linie, mapa_plaska(cfg), 0.0, cfg, opis_kal="Z0=krazek", weryfikacja="plaski")
    except BladKorekcji as e:
        raise BladPrzygotowania(str(e)) from e
    r.ostrzezenia = [o for o in r.ostrzezenia if "bez zapisanego G54" not in o]
    r.ostrzezenia.append("tryb płaski: Z0 z krążka – nie zmieniaj Z0 po teście płaskości")
    return wy, {"glebokosc_max": gl, "limit": lim, "obszar": (x0, x1, y0, y1), "raport": r}
