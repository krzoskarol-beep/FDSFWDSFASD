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
