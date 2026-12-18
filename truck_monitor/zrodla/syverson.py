"""Dave Syverson Truck Centers (Albert Lea / Rochester, MN) — lista HTML z pełnym opisem."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from truck_monitor.model import Filtr, Oferta, Skan, liczba, rodzaj_apu, wyciagnij_przelozenie
from truck_monitor.zrodla import wspolne

URL = "https://www.syversontruck.com/freightliner/used-trucks-for-sale.aspx"
DEALER = "Dave Syverson Truck Centers"
LOKALIZACJA = "Albert Lea / Rochester, MN"
MAX_STRON = 5


def _jest_cascadia_sleeper(tytul: str) -> bool:
    t = tytul.lower()
    return ("cascadia" in t or re.search(r"\bca1\d\d\b", t) is not None) and "sleeper" in t and "non-sleeper" not in t


def parsuj_liste(html: str, url: str = URL) -> list[Oferta]:
    """`url` — adres tej strony; linki względne są zamieniane na pełne adresy (urljoin)."""
    soup = BeautifulSoup(html, "html.parser")
    oferty = []
    for naglowek in soup.select("div.boxOut"):
        a = naglowek.find("a", href=True)
        if not a:
            continue
        tytul = " ".join(a.get_text(" ", strip=True).replace("\xa0", " ").split())
        if not _jest_cascadia_sleeper(tytul):
            continue
        blok = naglowek.find_parent("div", class_="g-grid").find_next_sibling("div", class_="g-grid")
        if blok is None:
            continue
        opis_el = blok.select_one("div.desc")
        opis = " ".join(opis_el.get_text(" ", strip=True).split()) if opis_el else ""
        cena_el = blok.select_one("div.price")
        telefon = blok.find("a", href=re.compile(r"^tel:"))
        stock = re.search(r"Stock #:\s*(\S+)", blok.get_text(" ", strip=True))
        przebieg = re.search(r"([\d,]{5,})\s*Miles", opis, re.I)
        link = urljoin(url, a["href"])
        oferty.append(Oferta(
            zrodlo="syverson",
            id=stock.group(1) if stock else link,
            tytul=tytul.replace(" - Sleeper", ""),
            rok=wspolne.rok(tytul),
            cena=liczba(cena_el.get_text(" ", strip=True)) if cena_el else None,
            przebieg=liczba(przebieg.group(1)) if przebieg else None,
            silnik=wspolne.silnik(opis),
            km=wspolne.km(opis),
            skrzynia=wspolne.skrzynia(opis),
            przelozenie=wyciagnij_przelozenie(opis),
            apu=rodzaj_apu(opis),
            dealer=DEALER,
            lokalizacja=LOKALIZACJA,
            telefon=telefon.get_text(strip=True) if telefon else "",
            link=link,
            vin=wspolne.vin(blok.get_text(" ", strip=True)),
            opis=opis[:600],
        ))
    return oferty


def _nastepna_strona(html: str, url: str = URL) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    a = soup.find("a", string=re.compile(r"^\s*NEXT\s*$", re.I), href=True)
    return urljoin(url, a["href"]) if a else None


def pobierz(klient, filtr: Filtr) -> Skan:
    """Błąd 1. strony = wyjątek (skan nieudany); błąd dalszej strony lub limit stron = skan częściowy."""
    skan = Skan()
    url: str | None = URL
    odwiedzone: set[str] = set()
    while url:
        if len(odwiedzone) >= MAX_STRON:
            skan.problemy.append(f"limit {MAX_STRON} stron listy — dalsze strony pominięte")
            break
        if url in odwiedzone:
            break  # strona „NEXT” wskazuje na już odwiedzoną — koniec listy
        odwiedzone.add(url)
        try:
            html = klient.tekst(url)
        except Exception as e:
            if len(odwiedzone) == 1:
                raise
            skan.problemy.append(f"strona listy {len(odwiedzone)}: {type(e).__name__}: {e}"[:200])
            break
        skan.oferty.extend(parsuj_liste(html, url))
        url = _nastepna_strona(html, url)
    return skan
