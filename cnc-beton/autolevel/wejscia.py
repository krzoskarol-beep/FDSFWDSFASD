"""Garb pod frezem (pkt 2 zlecenia): sonda boczna mierzy dokładnie punkty, w których frez wchodzi w materiał.

Mapa (siatka 25 mm nad zadaniem) interpoluje między węzłami; garb lub dołek mniejszy niż oczko siatki może leżeć
dokładnie pod punktem wejścia frezu i nie trafić w żaden węzeł. Sonda stoi obok frezu (offset dx, dy), więc nie
widzi tego, co jest pod ostrzem w danej chwili – ale może zmierzyć to samo miejsce na posadzce zanim frez tam
przyjedzie. Przed zadaniem: program sondy w punktach wejścia (`program_wejsc`), porównanie z mapą
(`sprawdz_wejscia`); |Δ| > tol_interpolacja -> zadanie zablokowane, zagęszczenie siatki wokół punktu.

Ruchy przejazdowe G0 są sprawdzane osobno w `correct.py` (min_wysokosc_przejazdu nad mapą); ten moduł dodaje
zapas na nieznany garb między węzłami: `zapas_przejazdu` = max_nachylenie × oczko / 2.
"""
from __future__ import annotations

import math

from .config import Konfiguracja
from .gcode import slowa
from .heightmap import Mapa
from .probe_program import program_punktow


def punkty_wejscia(linie, z_prog: float = 0.0, scal_mm: float = 2.0):
    """(x, y) każdego ruchu, który przechodzi z Z > z_prog na Z ≤ z_prog (wejście frezu w posadzkę)."""
    x = y = z = None
    pkt = []
    for ln in linie:
        sl = dict(slowa(ln))
        if "G" in sl and sl["G"] in (90.0, 91.0, 21.0, 54.0):   # modalne bez ruchu – G91 nieobsługiwane niżej
            if sl["G"] == 91.0:
                raise ValueError("G91 w pliku zadania – punkty wejścia liczone tylko dla G90")
        nx, ny, nz = sl.get("X", x), sl.get("Y", y), sl.get("Z", z)
        if z is not None and nz is not None and z > z_prog >= nz:
            if nx is None or ny is None:
                raise ValueError(f"wejście w materiał bez znanego XY: {ln!r}")
            if not any(math.hypot(nx - px, ny - py) <= scal_mm for px, py in pkt):
                pkt.append((nx, ny))
        x, y, z = nx, ny, nz
    return pkt


def program_wejsc(linie, cfg: Konfiguracja):
    pkt = punkty_wejscia(linie)
    return program_punktow(pkt, cfg, f"punkty wejscia frezu ({len(pkt)})"), pkt


def sprawdz_wejscia(mapa: Mapa, punkty, z_zmierzone, cfg: Konfiguracja) -> dict:
    """Δ = pomiar sondą w punkcie wejścia − interpolacja mapy. Nie rzuca – zwraca 'ok' i listę złych punktów."""
    if len(punkty) != len(z_zmierzone):
        raise ValueError("liczba pomiarów ≠ liczba punktów wejścia")
    zle, wszystkie = [], []
    for (x, y), z in zip(punkty, z_zmierzone):
        if z is None:
            zle.append({"x": x, "y": y, "delta": None, "powod": "brak dotknięcia"})
            continue
        d = z - mapa.z_interp(x, y)
        wszystkie.append(d)
        if abs(d) > cfg.tol_interpolacja:
            zle.append({"x": x, "y": y, "delta": round(d, 4),
                        "powod": "garb" if d > 0 else "dołek / pęknięcie"})
    return {"format": "alcnc-wejscia/1", "ok": not zle, "punktow": len(punkty),
            "max_abs_delta": round(max((abs(d) for d in wszystkie), default=0.0), 4),
            "tol": cfg.tol_interpolacja, "mapa": mapa.skrot(), "zle": zle}


def zapas_przejazdu(oczko_mm: float, cfg: Konfiguracja) -> float:
    """Najwyższy garb między węzłami, którego walidacja mapy (max_nachylenie) nie wyklucza."""
    return cfg.max_nachylenie * oczko_mm / 2
