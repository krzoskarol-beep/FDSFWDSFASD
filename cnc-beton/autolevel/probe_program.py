"""Generowanie programu sondowania siatki (G38.2, sonda przesunięta o dx/dy od frezu).

Program zakłada:
* wrzeciono WYŁĄCZONE (M5 w nagłówku; przekaźnik frezarki i tak jest odcięty,
  gdy sonda nie jest schowana – łańcuch sprzętowy, docs/05),
* G49 (brak offsetu długości) i G92.1 – mapa jest w czystym G54,
* sondowanie dwustopniowe: szybko F150 do dotyku, odskok 1 mm, wolno F25,
* zakres szukania <= |dz| - 1 mm (i < nadskok sondy): jeśli sonda się zatnie i nie
  wyzwoli, frez zatrzyma się nad betonem, a grblHAL zgłosi ALARM 5 (brak kontaktu),
* powtórny pomiar pierwszego punktu na końcu (dryft / przesunięcie ramy).
"""
from __future__ import annotations

from .config import Konfiguracja
from .gcode import fmt
from .heightmap import Mapa


class BladProgramu(Exception):
    pass


def sprawdz_bezpieczenstwo(cfg: Konfiguracja) -> None:
    granica = abs(cfg.sonda_dz_nom) - 1.0
    if cfg.zakres_szukania > granica + 1e-9:
        raise BladProgramu(f"zakres szukania {cfg.zakres_szukania} mm > |dz|-1 = {granica} mm – zacięta sonda "
                           "pozwoliłaby wjechać frezem w beton")
    if cfg.posuw_wolny > 50:
        raise BladProgramu("posuw pomiarowy > 50 mm/min – za szybko dla powtarzalności 0,05 mm")


def sekwencja_punktu(x, y, cfg: Konfiguracja, zp: float) -> list[str]:
    tx, ty = x - cfg.sonda_dx, y - cfg.sonda_dy
    if not cfg.osiagalny_dla_narzedzia(tx, ty):
        raise BladProgramu(f"punkt ({x:.1f},{y:.1f}) nieosiągalny dla sondy (narzędzie musiałoby "
                           f"stanąć w ({tx:.1f},{ty:.1f}), zakres X[{cfg.x_min}..{cfg.x_max}] "
                           f"Y[{cfg.y_min}..{cfg.y_max}])")
    return [
        f"G0 X{fmt(tx)} Y{fmt(ty)}",
        f"G38.2 Z{fmt(zp - cfg.zakres_szukania)} F{fmt(cfg.posuw_szybki)}",
        f"G91 G0 Z{fmt(cfg.odskok)}",
        f"G38.2 Z{fmt(-2 * cfg.odskok)} F{fmt(cfg.posuw_wolny)}",
        f"G90 G0 Z{fmt(zp)}",
    ]


def naglowek(cfg: Konfiguracja, opis: str, zp: float, pierwszy=None) -> list[str]:
    """pierwszy: (x, y) pierwszego punktu sondy. Zjazd na zp dopiero nad nim: najpierw Z w górę do z_max, przejazd,
    potem zp. Nagłówek nie wie, gdzie stoi maszyna – zjazd na zp w bieżącym XY mógłby postawić stopkę na
    podkładce odniesienia albo wzorcu (wyższych niż zp − |dz|), np. zaraz po ich dotyku (scripts/symulacja_cyklu.py)."""
    wy = [
        f"(ALCNC-PROBE {opis} dx={fmt(cfg.sonda_dx)} dy={fmt(cfg.sonda_dy)})",
        "(PRZED: sonda ROZLOZONA, frezarka wylaczona, przed startem wyslij $# do logu)",
        "G21 G90 G17 G94",
        "G49",
        "G92.1",
        "G54",
        "M5",
    ]
    if pierwszy is not None:
        wy += [f"G0 Z{fmt(max(zp, cfg.z_max))}",
               f"G0 X{fmt(pierwszy[0] - cfg.sonda_dx)} Y{fmt(pierwszy[1] - cfg.sonda_dy)}"]
    return wy + [f"G0 Z{fmt(zp)}"]


def program_sondy(mapa: Mapa, cfg: Konfiguracja, zp: float | None = None) -> list[str]:
    """Program sondowania wszystkich punktów mapy (kolejność wężowa + powtórka 1. punktu)."""
    sprawdz_bezpieczenstwo(cfg)
    zp = cfg.z_przejazd_sondy if zp is None else zp
    pkt = [(x, y) for (_, _, x, y) in mapa.punkty()]
    wy = naglowek(cfg, f"siatka {mapa.nx}x{mapa.ny} pkt={len(pkt)}+1", zp, pkt[0])
    for (x, y) in pkt + [pkt[0]]:
        wy += sekwencja_punktu(x, y, cfg, zp)
    wy += ["G0 X0 Y0", "M30"]
    return wy


def program_punktow(punkty, cfg: Konfiguracja, opis: str, zp: float | None = None) -> list[str]:
    """Program dla dowolnej listy punktów (weryfikacja, zgrubne poziomowanie, ponowny pomiar)."""
    sprawdz_bezpieczenstwo(cfg)
    zp = cfg.z_przejazd_sondy if zp is None else zp
    punkty = list(punkty)
    wy = naglowek(cfg, opis, zp, punkty[0] if punkty else None)
    for (x, y) in punkty:
        wy += sekwencja_punktu(x, y, cfg, zp)
    wy += ["M30"]
    return wy


def siatka_dla_obszaru(x0, x1, y0, y1, krok: float, cfg: Konfiguracja, **kw) -> Mapa:
    """Siatka co ~krok mm, przycięta do obszaru, który sonda realnie może zmierzyć."""
    mx0, mx1, my0, my1 = cfg.obszar_mierzalny()
    if x0 < mx0 - 1e-6 or x1 > mx1 + 1e-6 or y0 < my0 - 1e-6 or y1 > my1 + 1e-6:
        raise BladProgramu(f"obszar X[{x0}..{x1}] Y[{y0}..{y1}] wykracza poza obszar mierzalny sondą "
                           f"X[{mx0}..{mx1}] Y[{my0}..{my1}] (przesunięcie sondy dx={cfg.sonda_dx})")
    import math
    nx = max(2, int(math.ceil((x1 - x0) / krok - 1e-9)) + 1)
    ny = max(2, int(math.ceil((y1 - y0) / krok - 1e-9)) + 1)
    return Mapa.siatka(x0, x1, nx, y0, y1, ny, sonda_dx=cfg.sonda_dx, sonda_dy=cfg.sonda_dy, **kw)


def punkty_kontrolne(mapa: Mapa, wsuniecie: float = 20.0):
    x0, x1, y0, y1 = mapa.granice()
    w = min(wsuniecie, (x1 - x0) / 4, (y1 - y0) / 4)
    return [(x0 + w, y0 + w), (x1 - w, y0 + w), (x1 - w, y1 - w), (x0 + w, y1 - w),
            ((x0 + x1) / 2, (y0 + y1) / 2)]
