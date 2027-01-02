"""Model oferty i wspólne funkcje: wyciąganie danych z tekstu, filtr, ocena punktowa."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

APU_BATERIE = "baterie"
APU_SPALINOWE = "spalinowe"
APU_TAK = "tak"
APU_NIE = "brak"  # ogłoszenie wprost mówi, że APU nie ma („No APU”)
APU_BRAK = "brak/nieznane"  # ogłoszenie nic nie mówi o APU

# Status skanu źródła. Tylko pełny skan pozwala uznać, że oferta zniknęła.
SKAN_PELNY = "pełny"
SKAN_CZESCIOWY = "częściowy"
SKAN_NIEUDANY = "nieudany"
SKAN_WYLACZONY = "wyłączony"

# Jedna wartość dla kodu, CI (.github/workflows/ciezarowki.yml) i README — pilnuje tego test.
DOMYSLNA_MAX_CENA = 70000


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
    vin: str = ""
    opis: str = field(default="", repr=False)
    # Wymagane cechy, których ogłoszenie nie podaje — oferta trafia do „wymaga weryfikacji”.
    braki: list[str] = field(default_factory=list)

    @property
    def klucz(self) -> str:
        return f"{self.zrodlo}:{self.id}"

    def jako_slownik(self) -> dict:
        return asdict(self)


@dataclass
class Skan:
    """Wynik jednego źródła. `problemy` niepuste = skan częściowy (np. padła 2. strona listy)."""
    oferty: list[Oferta] = field(default_factory=list)
    problemy: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Filtr:
    max_cena: int = DOMYSLNA_MAX_CENA
    max_przelozenie: float = 2.41
    nieznane_przelozenie_ok: bool = True
    min_rok: int = 2021
    max_rok: int | None = None
    model: str = "126"  # wariant Cascadii (126 / 116); "" = dowolny
    silnik: str = "DD15"  # "" = dowolny
    skrzynia: str = "DT12"  # "" = dowolna
    min_km: int = 400
    max_km: int | None = None


@dataclass
class Werdykt:
    odrzucona: bool = False
    powody: list[str] = field(default_factory=list)  # dlaczego odrzucona
    braki: list[str] = field(default_factory=list)  # czego brakuje do potwierdzenia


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


# „No APU”, „without APU”, „APU: None” — wprost brak. Wycinane z tekstu przed dalszym rozpoznaniem.
_APU_NIE = re.compile(
    r"\b(?:no|without|w/o|non)[\s-]+apu\b|\bapu\s*[:\-]?\s*(?:no|none|n/?a)\b(?!\s*-?\s*idle)", re.I)
# Marki/modele, które są elektryczne, choć zawierają nazwę producenta APU spalinowych
# (TriPac EV to elektryczny Thermo King) — sprawdzane przed markami spalinowymi.
_APU_ELEKTRYCZNE_MARKI = re.compile(
    r"tri\s*-?\s*pac\s*-?\s*(?:ev|e-?series|electric)\b|"
    r"bergstrom|\bnite\b|park\s*smart|dometic|xrgy|volta\s*air|"
    r"\be-?apu\b|\bepu\b|all[\s-]+electric\s+(?:apu|hvac|a/?c)", re.I)
_APU_SPALINOWE = re.compile(
    r"thermo\s*-?\s*king|tri\s*-?\s*pac|carrier\s+apu|comfort\s*pro|rig\s*master|green\s*apu|"
    r"diesel\s+apu|apu\s*[:\-]\s*diesel", re.I)
_APU_BATERIE = re.compile(
    r"(?:electric|battery|batt)[\s-]+(?:powered\s+)?(?:apu|a/?c|hvac|bunk)|"
    r"apu\s*[:\-]\s*(?:battery|electric)", re.I)
_APU = re.compile(r"\bapu\b", re.I)


def rodzaj_apu(tekst: str | None) -> str:
    """Rozpoznaje rodzaj APU.

    Kolejność: wprost „brak APU” (wycinane z tekstu) → elektryczne marki (TriPac EV, Bergstrom NITE,
    ParkSmart, EPU) → marki spalinowe → ogólne „electric/battery APU” → samo „APU”.
    """
    if not tekst:
        return APU_BRAK
    reszta, ile_nie = _APU_NIE.subn(" ", tekst)
    if _APU_ELEKTRYCZNE_MARKI.search(reszta):
        return APU_BATERIE
    if _APU_SPALINOWE.search(reszta):
        return APU_SPALINOWE
    if _APU_BATERIE.search(reszta):
        return APU_BATERIE
    if _APU.search(reszta):
        return APU_TAK
    return APU_NIE if ile_nie else APU_BRAK


# --- Filtr ------------------------------------------------------------------

_MODEL = re.compile(
    r"cascadia\s*-?\s*(1[12]6)\b|\bca\s*-?\s*(1[12]6)\b|\bp[a-z](1[12]6)[a-z]*\b", re.I)
_INNE_SILNIKI = re.compile(r"\b(?:DD1[346]|X1[25]|ISX|MX-?1[13]|cummins|paccar)\b", re.I)
_INNE_SKRZYNIE = re.compile(
    r"\b(?:endurant|allison|eaton|fuller|ultrashift|manual|\d{1,2}[\s-]*(?:spd|speed))\b", re.I)


def wariant_modelu(tekst: str | None) -> str:
    """„126” / „116” z „Cascadia 126”, „CA126”, „PT126SLP”; "" gdy brak lub sprzeczne dane."""
    warianty = {next(g for g in m.groups() if g) for m in _MODEL.finditer(tekst or "")}
    return warianty.pop() if len(warianty) == 1 else ""


def _bez_spacji(tekst: str) -> str:
    return re.sub(r"[\s-]", "", tekst or "").upper()


def klasyfikuj(o: Oferta, f: Filtr) -> Werdykt:
    """Trzy wyniki: odrzucona (znana wartość łamie filtr), do weryfikacji (brak danych), potwierdzona.

    Brak danych nigdy nie odrzuca oferty — trafia do osobnej kategorii, żeby zadzwonić i dopytać.
    """
    w = Werdykt()

    def odrzuc(powod: str) -> None:
        w.odrzucona = True
        w.powody.append(powod)

    if o.cena is None:
        w.braki.append("cena")
    elif o.cena > f.max_cena:
        odrzuc(f"cena {o.cena} > {f.max_cena}")

    if o.przelozenie is None:
        if f.nieznane_przelozenie_ok:
            w.braki.append("przełożenie")
        else:
            odrzuc("brak przełożenia")
    elif o.przelozenie > f.max_przelozenie:
        odrzuc(f"przełożenie {o.przelozenie} > {f.max_przelozenie}")

    if o.rok is None:
        w.braki.append("rocznik")
    elif o.rok < f.min_rok or (f.max_rok and o.rok > f.max_rok):
        odrzuc(f"rocznik {o.rok}")

    if f.model:
        wariant = wariant_modelu(f"{o.tytul} {o.opis}")
        if not wariant:
            w.braki.append("model")
        elif wariant != f.model:
            odrzuc(f"Cascadia {wariant}")

    if f.silnik:
        if _bez_spacji(f.silnik) in _bez_spacji(o.silnik) or re.search(rf"\b{re.escape(f.silnik)}\b", o.opis, re.I):
            pass
        elif o.silnik and _INNE_SILNIKI.search(o.silnik):
            odrzuc(f"silnik {o.silnik}")
        else:
            w.braki.append("silnik")

    if f.skrzynia:
        if re.search(rf"\b{re.escape(f.skrzynia)}\b", f"{o.skrzynia} {o.opis}", re.I):
            pass
        elif o.skrzynia and _INNE_SKRZYNIE.search(o.skrzynia):
            odrzuc(f"skrzynia {o.skrzynia}")
        else:
            w.braki.append("skrzynia")

    if o.km is None:
        w.braki.append("moc")
    elif o.km < f.min_km or (f.max_km and o.km > f.max_km):
        odrzuc(f"moc {o.km} HP")

    return w


def pasuje(o: Oferta, f: Filtr) -> bool:
    """Nie odrzucona. Brak danych (np. „Call for price”) nie odrzuca — patrz `klasyfikuj`."""
    return not klasyfikuj(o, f).odrzucona


_PUNKTY_APU = {APU_BATERIE: 30, APU_SPALINOWE: 20, APU_TAK: 15, APU_NIE: 0, APU_BRAK: 0}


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
        punkty += max(0, min(15, (75000 - o.cena) / 2000))
    if o.przebieg:
        punkty += max(0, min(10, (900000 - o.przebieg) / 40000))
    return int(round(punkty))
