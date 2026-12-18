"""Fyda Freightliner (KY, OH, PA) — lista HTML DealerSpike, ok. 6 stron.

Domyślnie WYŁĄCZONE (patrz `zrodla.WYLACZONE`): strona nie odpowiada skanerowi.
Parser zostaje, bo działa na zapisanej kopii strony i można go uruchomić ręcznie.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

from truck_monitor.model import Filtr, Oferta, Skan, liczba, rodzaj_apu, wyciagnij_przelozenie
from truck_monitor.zrodla import wspolne

BAZA = "https://www.fydafreightliner.com"
URL = BAZA + "/used-freightliner-trucks--xpreownedinventory?make=freightliner&p={strona}"
DEALER = "Fyda Freightliner"
MAX_STRON = 12


def _pola(wiersz) -> dict[str, str]:
    pola = {}
    for li in wiersz.find_all("li"):
        etykieta = li.find("span", class_="unitLabel")
        wartosc = li.find("span", class_="unitValue")
        if etykieta and wartosc:
            pola[etykieta.get_text(" ", strip=True)] = wartosc.get_text(" ", strip=True)
    return pola


def parsuj_liste(html: str) -> tuple[list[Oferta], int]:
    soup = BeautifulSoup(html, "html.parser")
    oferty = []
    for wiersz in soup.select("div.vehicle_row"):
        if not any(k.startswith("dspModel-CASCADIA") for k in wiersz.get("class", [])):
            continue
        tytul_el = wiersz.select_one("div.unitTitle")
        tytul = " ".join(tytul_el.get_text(" ", strip=True).replace("®", "").split()) if tytul_el else ""
        pola = _pola(wiersz)
        sleeper = pola.get("Sleeper", "") + pola.get("Sleepersize", "")
        opis_el = wiersz.select_one("div.unitComment") or wiersz.select_one("div.InventoryComment")
        opis = " ".join(opis_el.get_text(" ", strip=True).split()) if opis_el else ""
        if not sleeper and "sleeper" not in opis.lower():
            continue
        link = wiersz.find("a", href=re.compile(r"xPreOwnedInventoryDetail"))
        link_url = ""
        if link:
            m = re.search(r"id=(\d+)", link["href"])
            link_url = f"{BAZA}/default.asp?page=xPreOwnedInventoryDetail&id={m.group(1)}" if m else link["href"]
        cena_el = wiersz.select_one("div.InvPrice")
        silnik = pola.get("Engine model", "") or wspolne.silnik(opis)
        if pola.get("Engine") and silnik:
            silnik = f"{pola['Engine'].title()} {silnik}"
        oferty.append(Oferta(
            zrodlo="fyda",
            id=pola.get("Stock") or link_url,
            tytul=tytul,
            rok=wspolne.rok(tytul),
            cena=liczba(cena_el.get_text(" ", strip=True)) if cena_el else None,
            przebieg=liczba(pola.get("Mileage")),
            silnik=silnik,
            km=liczba(pola.get("Horsepower")) or wspolne.km(opis),
            skrzynia=pola.get("Transmission", "") or wspolne.skrzynia(opis),
            przelozenie=liczba_float(pola.get("Ratio")) or wyciagnij_przelozenie(opis),
            apu=rodzaj_apu(opis),
            dealer=DEALER,
            lokalizacja=pola.get("Location", ""),
            telefon="",
            link=link_url,
            vin=wspolne.vin(pola.get("VIN", "") + " " + opis),
            opis=opis[:600],
        ))
    m = re.search(r"Page:\s*\d+\s*of\s*(\d+)", soup.get_text(" ", strip=True))
    return oferty, int(m.group(1)) if m else 1


def liczba_float(tekst: str | None) -> float | None:
    m = re.search(r"\d+\.\d+", tekst or "")
    return float(m.group()) if m else None


def pobierz(klient, filtr: Filtr) -> Skan:
    oferty, stron = parsuj_liste(klient.tekst(URL.format(strona=1)))
    skan = Skan(oferty)
    if stron > MAX_STRON:
        skan.problemy.append(f"limit {MAX_STRON} z {stron} stron listy — dalsze strony pominięte")
    for strona in range(2, min(stron, MAX_STRON) + 1):
        try:
            skan.oferty.extend(parsuj_liste(klient.tekst(URL.format(strona=strona)))[0])
        except Exception as e:
            skan.problemy.append(f"strona listy {strona}: {type(e).__name__}: {e}"[:200])
    return skan
