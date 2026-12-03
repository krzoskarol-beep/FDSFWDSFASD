"""Kalibracja Z narzędzia względem mapy (po każdej wymianie/przesunięciu frezu w tulejce).

Metoda „z mapy”: frez dotyka betonu (próba bibułki/szczelinomierza o grubości f)
w punkcie P wewnątrz mapy; operator odczytuje Z narzędzia (G54) z DRO.
    powierzchnia w P dla tego frezu = z_narz - f
    oz = z_interp_mapy(P) - (z_narz - f)
    h(x, y) = z_wyzw(x, y) - oz         (Z powierzchni w układzie narzędzia)

Zalety: nie wymaga ponownego rozkładania sondy (powtarzalność rozkładania nie
wchodzi w głębokość), a stały offset mapy (np. import z ioSender) się znosi.
Wada: chropowatość betonu pod ostrzem vs pod stopką sondy Ø10 – dlatego
zalecane 3 punkty na gładkim miejscu i kontrola rozrzutu.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from .config import Konfiguracja
from .gcode import fmt
from .heightmap import Mapa


class BladKalibracji(Exception):
    pass


TOL_ROZRZUT = 0.10  # mm, rozrzut oz z kilku punktów


def program_kalibracji(mapa: Mapa, punkty, cfg: Konfiguracja, zapas: float = 5.0) -> list[str]:
    """Podjazd frezem nad punkty kalibracji i pauza M0 na ręczne dosunięcie (jog)."""
    for (x, y) in punkty:
        if not mapa.wewnatrz(x, y):
            raise BladKalibracji(f"punkt kalibracji ({x},{y}) poza mapą")
    z_est_max = max(mapa.wartosci()) - abs(cfg.sonda_dz_nom)  # szacunkowe Z powierzchni
    wy = ["(ALCNC-TOOLCAL - frezarka WYLACZONA, sonda SCHOWANA)",
          "G21 G90 G17 G94", "G49", "G54", "M5"]
    zb = min(cfg.z_max, z_est_max + abs(cfg.sonda_dz_tolerancja) + zapas)
    wy.append(f"G0 Z{fmt(zb)}")
    for k, (x, y) in enumerate(punkty, 1):
        wy += [f"G0 X{fmt(x)} Y{fmt(y)}",
               f"(punkt {k}: dosun frez joggiem do bibulki/szczelinomierza, zapisz Z z DRO, potem Start)",
               "M0",
               f"G0 Z{fmt(zb)}"]
    wy.append("M30")
    return wy


def kalibruj(mapa: Mapa, pomiary, szczelinomierz: float, cfg: Konfiguracja, narzedzie: str = "") -> dict:
    """pomiary: [(x, y, z_narzedzia_G54), ...] – Z odczytane przy dotyku przez szczelinomierz."""
    if not pomiary:
        raise BladKalibracji("brak pomiarów")
    oz = []
    for (x, y, zn) in pomiary:
        if not mapa.wewnatrz(x, y):
            raise BladKalibracji(f"punkt ({x},{y}) poza mapą – kalibracja tylko wewnątrz zmierzonego obszaru")
        oz.append(mapa.z_interp(x, y) - (zn - szczelinomierz))
    rozrzut = max(oz) - min(oz)
    if rozrzut > TOL_ROZRZUT:
        raise BladKalibracji(f"rozrzut kalibracji {rozrzut:.3f} mm > {TOL_ROZRZUT} – chropowate miejsce, "
                             "luz frezu w tulejce albo rama przesunięta od skanu")
    wynik = mean(oz)
    dz = -wynik
    if abs(dz - cfg.sonda_dz_nom) > cfg.sonda_dz_tolerancja:
        raise BladKalibracji(f"przesunięcie sonda–frez {dz:.2f} mm, oczekiwano {cfg.sonda_dz_nom}±"
                             f"{cfg.sonda_dz_tolerancja} – zły frez, zła mapa albo pomyłka w odczycie")
    return {"format": "alcnc-toolcal/1", "oz": round(wynik, 4), "rozrzut": round(rozrzut, 4),
            "punkty": [list(p) for p in pomiary], "szczelinomierz": szczelinomierz,
            "mapa": mapa.skrot(), "narzedzie": narzedzie,
            "utworzono": datetime.now(timezone.utc).isoformat()}


def zapisz(kal: dict, sciezka) -> None:
    Path(sciezka).write_text(json.dumps(kal, indent=1, ensure_ascii=False), encoding="utf-8")


def wczytaj(sciezka, mapa: Mapa) -> dict:
    kal = json.loads(Path(sciezka).read_text(encoding="utf-8"))
    if kal.get("format") != "alcnc-toolcal/1":
        raise BladKalibracji("to nie jest plik kalibracji narzędzia")
    if kal.get("mapa") != mapa.skrot():
        raise BladKalibracji("kalibracja wykonana dla innej mapy – po nowym skanie skalibruj frez ponownie")
    return kal
