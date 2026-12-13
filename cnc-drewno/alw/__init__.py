"""Ustawienie Z na drewnie: krążek NC (proste Z), tryb płaski z blokadami i opcjonalna mapa
z testem lokalnej nierówności między węzłami.

Moduł NIE kopiuje autolevelu z wersji do betonu – importuje go (`../cnc-beton/autolevel`),
więc poprawki tam działają także tu, a wersja do betonu pozostaje nietknięta.
"""
from __future__ import annotations

import sys
from pathlib import Path

_BETON = Path(__file__).resolve().parents[2] / "cnc-beton"
if str(_BETON) not in sys.path:
    sys.path.append(str(_BETON))   # na końcu: lokalny parametry.py ma pierwszeństwo

import autolevel  # noqa: E402,F401  (wersja do betonu, PR #17)
from autolevel.config import Konfiguracja  # noqa: E402

__version__ = "1.0.0"


def cfg_drewno(**kw) -> Konfiguracja:
    """Konfiguracja autolevelu dla drewna. Zmiany względem betonu i dlaczego:

    * z_max 35 – Z0 jest na powierzchni materiału (nie na podłożu ramy), a nad materiałem
      zostaje tylko tyle skoku, ile pozwala grubość materiału + płyty ofiarnej (docs/03);
      musi być > wysokość krążka + 1, by pierwszy przejazd pliku minął zapomniany krążek;
    * max_zakres 5 – płyta drewniana nierówna o więcej niż 5 mm to nie zadanie na mapę;
    * tol_odstajacy 0,30 – drewno nie ma kruszywa ani pyłu betonowego pod sondą;
    * tol_interpolacja 0,05 – tolerancja Z dla V-carve (parametry.TOL_Z / 2).
    """
    d = dict(z_max=35.0, z_min=-20.0, max_glebokosc=20.0, z_przejazd_sondy=20.0, max_zakres=5.0, tol_odstajacy=0.30,
             tol_interpolacja=0.05, tol_weryfikacja=0.05, tol_powtarzalnosc=0.03)
    d.update(kw)
    return Konfiguracja(**d)
