"""Wyciąganie silnika, mocy i skrzyni z opisów w różnych stylach."""

from __future__ import annotations

import re

_SILNIK = re.compile(r"\b(DD1[3-6]|X1[25]|ISX\s?15|MX-?13|PACCAR\s+MX-?13)\b", re.I)
_KM = re.compile(r"(\d{3})\s*-?\s*(?:HP|KM)\b", re.I)
_SKRZYNIA = re.compile(r"\b(DT12|Endurant|Eaton[- ]Fuller[^,.;]{0,20}|\d{2}[- ]?(?:spd|speed)\s+manual|manual)\b", re.I)


def silnik(tekst: str) -> str:
    m = _SILNIK.search(tekst or "")
    return m.group(1).upper().replace(" ", "") if m else ""


def km(tekst: str) -> int | None:
    m = _KM.search(tekst or "")
    return int(m.group(1)) if m else None


def skrzynia(tekst: str) -> str:
    m = _SKRZYNIA.search(tekst or "")
    return m.group(1).strip() if m else ""


def rok(tekst: str) -> int | None:
    m = re.search(r"\b(19[89]\d|20[0-4]\d)\b", tekst or "")
    return int(m.group(1)) if m else None


_VIN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
_VIN_WARTOSCI = {**{str(i): i for i in range(10)},
                 **dict(zip("ABCDEFGH", range(1, 9))), **dict(zip("JKLMN", range(1, 6))), "P": 7, "R": 9,
                 **dict(zip("STUVWXYZ", range(2, 10)))}
_VIN_WAGI = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


def poprawny_vin(vin: str) -> bool:
    """17 znaków, bez I/O/Q, zgodna cyfra kontrolna (pozycja 9, standard USA/Kanada)."""
    vin = (vin or "").upper()
    if not _VIN.fullmatch(vin):
        return False
    suma = sum(_VIN_WARTOSCI[z] * w for z, w in zip(vin, _VIN_WAGI))
    kontrolna = suma % 11
    return vin[8] == ("X" if kontrolna == 10 else str(kontrolna))


def vin(tekst: str | None) -> str:
    """Pierwszy poprawny VIN z tekstu (z cyfrą kontrolną — żeby nie łapać przypadkowych ciągów)."""
    for m in _VIN.finditer((tekst or "").upper()):
        if poprawny_vin(m.group()):
            return m.group()
    return ""
