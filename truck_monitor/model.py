"""Model oferty i wspólne funkcje: wyciąganie danych z tekstu, filtr, ocena punktowa."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

APU_BATERIE = "baterie"
APU_SPALINOWE = "spalinowe"
APU_TAK = "tak"
APU_BRAK = "brak/nieznane"


@dataclass
class Oferta:
    zrodlo: str
    id: str
    tytul: str = ""
    rok: int | None = None
    cena: int | None = None
    przebieg: int | None = None
    silnik: str = ""
    km: int | None = None
    skrzynia: str = ""
    przelozenie: float | None = None
    apu: str = APU_BRAK
    dealer: str = ""
    lokalizacja: str = ""
    telefon: str = ""
    link: str = ""
    opis: str = field(default="", repr=False)

    @property
    def klucz(self) -> str:
        return f"{self.zrodlo}:{self.id}"

    def jako_slownik(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Filtr:
    max_cena: int = 60000
    max_przelozenie: float = 2.41
    nieznane_przelozenie_ok: bool = True


_LICZBA = re.compile(r"\d[\d,]*(?:\.\d+)?")


def liczba(tekst: str | None) -> int | None:
    """Pierwsza liczba z tekstu ("$53,999" -> 53999), albo None."""
    if not tekst:
        return None
    m = _LICZBA.search(tekst)
    if not m:
        return None
    return int(float(m.group().replace(",", "")))


_PRZELOZENIE_PRZED = re.compile(r"(\d\.\d{2})\s*(?:rear\s+(?:axle\s+|end\s+)?)?ratio", re.I)
_PRZELOZENIE_PO = re.compile(r"ratio\s*(?:of\s*)?[:\-]?\s*(\d\.\d{2})", re.I)


def wyciagnij_przelozenie(tekst: str | None) -> float | None:
    """Przełożenie mostu (np. 2.28) z opisu w stylu „2.28 Ratio” albo „Rear Axle Ratio: 2.15”."""
    if not tekst:
        return None
    for wzor in (_PRZELOZENIE_PO, _PRZELOZENIE_PRZED):
        for m in wzor.finditer(tekst):
            wartosc = float(m.group(1))
            if 1.9 <= wartosc <= 6.5:
                return wartosc
    return None


_APU_SPALINOWE = re.compile(
    r"thermo\s*-?king|tri\s*-?pac|carrier\s+apu|comfort\s*pro|rig\s*master|"
    r"diesel\s+apu|apu\s*[:\-]\s*diesel", re.I)
_APU_BATERIE = re.compile(
    r"park\s*smart|dometic|e-apu|"
    r"(?:electric|battery|batt)[\s-]+(?:powered\s+)?(?:apu|a/?c|hvac|bunk)|"
    r"apu\s*[:\-]\s*(?:battery|electric)", re.I)
_APU = re.compile(r"\bapu\b", re.I)


def rodzaj_apu(tekst: str | None) -> str:
    """Rozpoznaje rodzaj APU. Najpierw spalinowe (marki), potem na baterie, potem samo „APU”."""
    if not tekst:
        return APU_BRAK
    if _APU_SPALINOWE.search(tekst):
        return APU_SPALINOWE
    if _APU_BATERIE.search(tekst):
        return APU_BATERIE
    if _APU.search(tekst):
        return APU_TAK
    return APU_BRAK


def pasuje(o: Oferta, f: Filtr) -> bool:
    """Brak ceny („Call for price”) nie odrzuca oferty — lepiej zadzwonić niż przegapić."""
    if o.cena is not None and o.cena > f.max_cena:
        return False
    if o.przelozenie is None:
        return f.nieznane_przelozenie_ok
    return o.przelozenie <= f.max_przelozenie


_PUNKTY_APU = {APU_BATERIE: 30, APU_SPALINOWE: 20, APU_TAK: 15, APU_BRAK: 0}


def _punkty_przelozenie(p: float | None) -> float:
    if p is None:
        return 8
    if p <= 2.28:
        return 25
    if p <= 2.41:
        return 18
    if p <= 2.64:
        return 5
    return 0


def ocena(o: Oferta) -> int:
    """0–100: APU 30, przełożenie 25, rocznik 20, cena 15, przebieg 10."""
    punkty = _PUNKTY_APU.get(o.apu, 0) + _punkty_przelozenie(o.przelozenie)
    if o.rok:
        punkty += max(0, min(20, (o.rok - 2016) * 3))
    if o.cena:
        punkty += max(0, min(15, (65000 - o.cena) / 2000))
    if o.przebieg:
        punkty += max(0, min(10, (900000 - o.przebieg) / 40000))
    return int(round(punkty))
