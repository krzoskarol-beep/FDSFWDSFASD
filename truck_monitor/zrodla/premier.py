"""Premier Truck Group — kilkanaście oddziałów w USA.

Serwis udostępnia wersje markdown stron (`inventory.md`, `/inventory/<slug>.md`),
więc nie trzeba parsować HTML. Lista nie ma cen — cena, przebieg, przełożenie
i APU są na stronie szczegółów, którą pobieramy dla każdej oferty.
"""

from __future__ import annotations

import json
import logging
import re
from urllib.parse import urlencode

from truck_monitor.model import Filtr, Oferta, Skan, liczba, rodzaj_apu, wyciagnij_przelozenie
from truck_monitor.zrodla import wspolne

log = logging.getLogger(__name__)

BAZA = "https://premiertruck.com"
MAX_STRON = 15

_WIERSZ = re.compile(r"^\|[^|]*\|[^|]*\|[^|]*\|\s*(/inventory/\S+\.md)\s*\|", re.M)
_NASTEPNA = re.compile(r"·\s*next\s+(/inventory\.md\?\S+)")
_JSON = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)


def url_listy(filtr: Filtr) -> str:
    parametry = {"condition": "Used", "make": "FREIGHTLINER", "model": "Cascadia",
                 "price_max": filtr.max_cena, "sort": "price_asc"}
    return f"{BAZA}/inventory.md?{urlencode(parametry)}"


def parsuj_liste(md: str) -> tuple[list[str], str | None]:
    sciezki = _WIERSZ.findall(md)
    m = _NASTEPNA.search(md)
    return sciezki, (BAZA + m.group(1)) if m else None


def _specyfikacja(md: str) -> dict[str, str]:
    sekcja = md.split("## Specifications", 1)[-1].split("\n## ", 1)[0]
    return {k.strip(): v.strip() for k, v in re.findall(r"^- ([^:\n]+):\s*(.+)$", sekcja, re.M)}


def _pojazd_json(md: str) -> dict:
    for blok in _JSON.findall(md):
        try:
            dane = json.loads(blok)
        except ValueError:
            continue
        if dane.get("@type") == "Vehicle":
            return dane
    return {}


def parsuj_szczegoly(md: str, url: str) -> Oferta | None:
    spec = _specyfikacja(md)
    if "sleeper" not in spec.get("Body Type", "").lower():
        return None
    pojazd = _pojazd_json(md)
    oferta_json = pojazd.get("offers", {})
    sprzedawca = oferta_json.get("seller", {})
    adres = sprzedawca.get("address", {})
    opis = md.split("## Description", 1)[-1].split("\n## Dealer Info", 1)[0]

    naglowek = re.search(r"VIN:\s*(\w+)\s*·\s*Stock:\s*(\w+)", md)
    vin = pojazd.get("vehicleIdentificationNumber") or (naglowek.group(1) if naglowek else "")
    vin_ok = vin.upper() if wspolne.poprawny_vin(vin) else wspolne.vin(md)
    tytul_m = re.search(r"^# (.+)$", md, re.M)
    cena = oferta_json.get("price")
    if cena is None:
        cena = liczba(re.search(r"Our Price:\s*(.+)", md).group(1)) if "Our Price:" in md else None
    km = liczba(spec.get("Horsepower")) or wspolne.km(opis)
    silnik = spec.get("Engine", "")
    if spec.get("Engine Make") and silnik:
        silnik = f"{spec['Engine Make']} {silnik}"
    lokalizacja = ", ".join(x for x in (adres.get("addressLocality"), adres.get("addressRegion")) if x)

    return Oferta(
        zrodlo="premier",
        id=vin or (naglowek.group(2) if naglowek else url),
        tytul=tytul_m.group(1).strip() if tytul_m else "",
        rok=pojazd.get("vehicleModelDate") or wspolne.rok(tytul_m.group(1) if tytul_m else ""),
        cena=int(cena) if cena else None,
        przebieg=liczba(spec.get("Miles")) or (pojazd.get("mileageFromOdometer") or {}).get("value"),
        silnik=silnik,
        km=km,
        skrzynia=spec.get("Transmission Model") or spec.get("Transmission Type", ""),
        przelozenie=liczba_float(spec.get("Rear Axle Ratio")) or wyciagnij_przelozenie(opis),
        apu=rodzaj_apu(opis),
        dealer=sprzedawca.get("name", "Premier Truck Group"),
        lokalizacja=lokalizacja,
        telefon=sprzedawca.get("telephone", ""),
        link=url[:-3] if url.endswith(".md") else url,
        vin=vin_ok,
        opis=" ".join(opis.split())[:600],
    )


def liczba_float(tekst: str | None) -> float | None:
    m = re.search(r"\d+\.\d+", tekst or "")
    return float(m.group()) if m else None


def pobierz(klient, filtr: Filtr) -> Skan:
    """Błąd 1. strony listy = wyjątek (skan nieudany); każdy późniejszy błąd = skan częściowy."""
    skan = Skan()
    url: str | None = url_listy(filtr)
    strona = 0
    while url:
        if strona >= MAX_STRON:
            skan.problemy.append(f"limit {MAX_STRON} stron listy — dalsze strony pominięte")
            break
        strona += 1
        try:
            sciezki, url = parsuj_liste(klient.tekst(url))
        except Exception as e:
            if strona == 1:
                raise
            skan.problemy.append(f"strona listy {strona}: {type(e).__name__}: {e}"[:200])
            break
        for sciezka in sciezki:
            adres = BAZA + sciezka
            try:
                o = parsuj_szczegoly(klient.tekst(adres), adres)
            except Exception as e:  # pojedyncza zła strona nie przerywa skanu, ale skan nie jest pełny
                log.warning("premier: pomijam %s: %s", adres, e)
                skan.problemy.append(f"{sciezka}: {type(e).__name__}: {e}"[:200])
                continue
            if o:
                skan.oferty.append(o)
    return skan
