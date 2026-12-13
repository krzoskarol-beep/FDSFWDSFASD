"""Krążek NC (tool setter) na wejściu sondy: Z0 na powierzchni i test płaskości 5 punktów.

Obwód (docs/04): jedno gniazdo czujnika GX16 na wózku. Piny 1-2 – wejście sondy grblHAL
(`$6=1`: obwód otwarty = wyzwolona), piny 3-4 – pętla zezwolenia przekaźnika frezarki.
* krążek: 1-2 = styk NC krążka, 3-4 rozwarte -> przy wpiętym krążku frezarka NIE ruszy (sprzęt);
* sonda wychylna: 1-2 = trzpień NC + S_dep, 3-4 = S_stow (jak w PR #17);
* wtyk pracy: 1-2 rozwarte (wyzwolona), 3-4 zwarte.
Pusty gniazdo/zerwany przewód = obwód otwarty = wyzwolona -> G38.2 kończy się ALARMEM 4
zamiast wjazdu frezem; wpięty krążek przy pliku zadania -> G38.5 w nagłówku = ALARM 4.
"""
from __future__ import annotations

from dataclasses import dataclass

from autolevel.config import Konfiguracja
from autolevel.gcode import fmt
from autolevel.probe_log import punkty_z_logu

from . import cfg_drewno


class BladKrazka(Exception):
    pass


@dataclass
class Krazek:
    h: float = 25.0              # wysokość krążka w stanie wyzwolenia (kalibracja K-1)
    zakres: float = 10.0         # mm szukania G38.2
    posuw_szybki: float = 150.0
    posuw_wolny: float = 25.0
    odskok: float = 1.0
    odjazd: float = 5.0          # podniesienie po ustawieniu Z0

    def sprawdz(self):
        """Brak krążka pod frezem nie może skończyć się frezem w materiale.

        Frez startuje nad krążkiem (>= 0 mm nad jego górą), więc najniżej dojedzie na
        h - zakres nad powierzchnią. Warunek: h - zakres >= 1 mm."""
        if self.zakres > self.h - 1.0 + 1e-9:
            raise BladKrazka(f"zakres szukania {self.zakres} mm > wysokość krążka {self.h} - 1 mm: "
                             "bez krążka pod frezem frez dotknąłby materiału")
        if self.posuw_wolny > 50:
            raise BladKrazka("posuw pomiarowy > 50 mm/min")


def program_z0(k: Krazek) -> list[str]:
    """Makro: Z0 G54 na powierzchni materiału z krążkiem leżącym na materiale pod frezem."""
    k.sprawdz()
    return [
        f"(ALCNC-KRAZEK Z0 h={fmt(k.h)} zakres={fmt(k.zakres)})",
        "(PRZED: krazek wpiety w gniazdo czujnika, lezy na materiale pod frezem,)",
        f"(frez 2..{fmt(min(8.0, k.zakres - 2))} mm nad krazkiem, frezarka WYLACZONA)",
        "G21 G90 G17 G94", "M5", "G49", "G54",
        "G91",
        f"G38.2 Z{fmt(-k.zakres)} F{fmt(k.posuw_szybki)}",
        f"G0 Z{fmt(k.odskok)}",
        f"G38.2 Z{fmt(-2 * k.odskok)} F{fmt(k.posuw_wolny)}",
        "G90",
        f"G10 L20 P1 Z{fmt(k.h)}",
        f"G91 G0 Z{fmt(k.odjazd)}",
        "G90",
        "(WYJMIJ krazek z gniazda i wepnij wtyk pracy - bez niego frezarka nie ruszy)",
        "M0",
    ]


def punkty_plaskosci(x0, x1, y0, y1, wsuniecie=20.0):
    """4 narożniki obszaru zadania (wsunięte) + środek."""
    w = min(wsuniecie, (x1 - x0) / 4, (y1 - y0) / 4)
    return [(x0 + w, y0 + w), (x1 - w, y0 + w), (x1 - w, y1 - w), (x0 + w, y1 - w),
            ((x0 + x1) / 2, (y0 + y1) / 2)]


def program_plaskosci(punkty, k: Krazek, z_bezp: float | None = None) -> list[str]:
    """Po ustawieniu Z0: krążek przekładany ręcznie pod frez w każdym punkcie (M0).

    Szukanie do Z = h - 3 (G54): bez krążka frez zatrzyma się 3 mm nad powierzchnią."""
    k.sprawdz()
    zb = k.h + 5.0 if z_bezp is None else z_bezp
    wy = [f"(ALCNC-PLASKOSC h={fmt(k.h)} pkt={len(punkty)} - po makrze Z0, krazek wpiety)",
          "(PRZED startem wyslij $# do logu)", "G21 G90 G17 G94", "M5", "G49", "G54",
          f"G0 Z{fmt(zb)}"]
    for n, (x, y) in enumerate(punkty, 1):
        wy += [f"G0 X{fmt(x)} Y{fmt(y)}",
               f"(punkt {n}: poloz krazek pod frezem, Start)", "M0",
               f"G38.2 Z{fmt(k.h - 3.0)} F{fmt(k.posuw_szybki)}",
               f"G91 G0 Z{fmt(k.odskok)}",
               f"G38.2 Z{fmt(-2 * k.odskok)} F{fmt(k.posuw_wolny)}",
               f"G90 G0 Z{fmt(zb)}"]
    wy += ["(WYJMIJ krazek z gniazda i wepnij wtyk pracy)", "M30"]
    return wy


def ocen_plaskosc(tekst_logu: str, punkty, k: Krazek, tol: float, wco=None,
                  cfg: Konfiguracja | None = None) -> dict:
    """Wysokości powierzchni w punktach (G54) z logu; decyzja: jedno Z0 czy mapa."""
    cfg0 = cfg or cfg_drewno(sonda_dx=0.0, sonda_dy=0.0)
    zs, wco = punkty_z_logu(tekst_logu, punkty, cfg0, wco)
    pow_z = [z - k.h for z in zs]
    rozrzut = max(pow_z) - min(pow_z)
    return {"format": "alcnc-plaskosc/1", "punkty": [list(p) for p in punkty],
            "z_powierzchni": [round(z, 4) for z in pow_z], "rozrzut": round(rozrzut, 4), "tol": tol,
            "ok": rozrzut <= tol,
            "decyzja": ("jedno Z0 wystarcza (tryb płaski)" if rozrzut <= tol else
                        "rozrzut ponad tolerancję – użyj mapy wysokości (sonda wychylna) "
                        "albo wyrównaj/przestaw materiał")}
