"""Stan ofert między skanami i zapis plików wynikowych.

`stan.json` jest źródłem prawdy o ofertach, `zrodla.json` — o ostatnich skanach każdego źródła;
`oferty.csv` (aktywne) i `historia_cen.csv` (dopisywana) są dla człowieka i Excela (UTF-8 z BOM, separator „;”).
"""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from pathlib import Path

from truck_monitor.model import SKAN_CZESCIOWY, SKAN_PELNY, Oferta, ocena

POTWIERDZONA = "potwierdzona"
DO_WERYFIKACJI = "do weryfikacji"

KOLUMNY_OFERT = ["kategoria", "do_sprawdzenia", "ocena", "cena", "rok", "przebieg", "apu", "przelozenie", "silnik",
                 "km", "skrzynia", "tytul", "dealer", "lokalizacja", "telefon", "link", "vin", "zrodla",
                 "inne_linki", "pierwszy_raz", "ostatni_raz", "cena_poczatkowa", "zrodlo", "klucz"]
KOLUMNY_HISTORII = ["czas", "typ", "klucz", "stara", "nowa", "tytul", "link"]


def _zdarzenie(czas: str, typ: str, wpis: dict, **dodatkowe) -> dict:
    return {"czas": czas, "typ": typ, "klucz": wpis["klucz"], **dodatkowe,
            "tytul": wpis.get("tytul", ""), "link": wpis.get("link", "")}


def _tozsamosc(o: Oferta) -> str:
    return f"vin:{o.vin.upper()}" if o.vin else o.klucz


def _indeks_vin(stan: dict) -> dict[str, str]:
    """VIN → klucz wpisu; aktywny wpis ma pierwszeństwo przed nieaktywnym."""
    indeks: dict[str, str] = {}
    for klucz, wpis in stan.items():
        vin = (wpis.get("vin") or "").upper()
        if not vin or wpis.get("scalona_z"):
            continue
        if vin not in indeks or (wpis.get("aktywna") and not stan[indeks[vin]].get("aktywna")):
            indeks[vin] = klucz
    return indeks


def kategoria(wpis: dict, teraz: str) -> tuple[str, list[str]]:
    """Potwierdzona = wszystkie wymagane dane są w ogłoszeniu ORAZ oferta była widoczna w tym skanie."""
    powody = [f"brak: {b}" for b in wpis.get("braki") or []]
    if wpis.get("ostatni_raz") != teraz:
        powody.append(f"niewidoczna w tym skanie (ostatnio {wpis.get('ostatni_raz', '?')})")
    return (DO_WERYFIKACJI if powody else POTWIERDZONA), powody


def aktualizuj(stan: dict, oferty: list[Oferta], pelne_zrodla: set[str], teraz: str) -> tuple[dict, list[dict]]:
    """Zwraca nowy stan i listę zdarzeń: nowa / zmiana_ceny / wrocila / zniknela.

    - Ten sam VIN u kilku dealerów/portali = jeden wpis (z linkami do pozostałych ogłoszeń).
    - Oferta „znika” tylko wtedy, gdy WSZYSTKIE źródła, które ją pokazywały, miały w tym skanie
      skan pełny — inaczej awaria strony albo pominięta podstrona wyglądałyby jak wyprzedaż placu.
    """
    nowy = {k: dict(v) for k, v in stan.items()}
    zdarzenia: list[dict] = []
    widziane: set[str] = set()

    grupy: dict[str, list[Oferta]] = {}
    for o in oferty:
        grupa = grupy.setdefault(_tozsamosc(o), [])
        if all(x.klucz != o.klucz for x in grupa):
            grupa.append(o)

    po_vin = _indeks_vin(nowy)
    for grupa in grupy.values():
        vin = grupa[0].vin.upper()
        klucz = po_vin.get(vin) if vin else None
        if klucz is None:
            klucz = next((x.klucz for x in grupa if x.klucz in nowy), grupa[0].klucz)
        if klucz in widziane:
            continue
        stary = nowy.get(klucz)
        # Ta sama oferta główna co poprzednio — żeby różnica cen między portalami nie udawała obniżki.
        glowna = next((x for x in grupa if stary and x.zrodlo == stary.get("zrodlo")), grupa[0])
        dane = glowna.jako_slownik() | {
            "klucz": klucz, "ocena": ocena(glowna), "aktywna": True, "ostatni_raz": teraz,
            "zrodla": sorted({x.zrodlo for x in grupa}),
            "inne_oferty": [{"klucz": x.klucz, "zrodlo": x.zrodlo, "cena": x.cena, "link": x.link}
                            for x in grupa if x is not glowna],
        }
        widziane.add(klucz)
        if stary is None:
            dane |= {"pierwszy_raz": teraz, "cena_poczatkowa": glowna.cena}
            zdarzenia.append(_zdarzenie(teraz, "nowa", dane, nowa=glowna.cena))
        else:
            dane |= {"pierwszy_raz": stary.get("pierwszy_raz", teraz),
                     "cena_poczatkowa": stary.get("cena_poczatkowa", glowna.cena)}
            if not stary.get("aktywna", True):
                zdarzenia.append(_zdarzenie(teraz, "wrocila", dane, nowa=glowna.cena))
            elif stary.get("cena") != glowna.cena:
                zdarzenia.append(_zdarzenie(teraz, "zmiana_ceny", dane, stara=stary.get("cena"), nowa=glowna.cena))
        nowy[klucz] = dane
        # Wcześniejsze osobne wpisy tego samego pojazdu (zanim było wiadomo, że to ten sam VIN).
        for x in grupa:
            if x.klucz != klucz and x.klucz in nowy and x.klucz not in widziane:
                nowy[x.klucz] |= {"aktywna": False, "scalona_z": klucz}
                widziane.add(x.klucz)

    for klucz, wpis in nowy.items():
        if klucz in widziane or not wpis.get("aktywna"):
            continue
        zrodla = wpis.get("zrodla") or [wpis.get("zrodlo")]
        if not all(z in pelne_zrodla for z in zrodla):
            continue
        wpis["aktywna"] = False
        wpis["zniknela"] = teraz
        zdarzenia.append(_zdarzenie(teraz, "zniknela", wpis, stara=wpis.get("cena")))

    for wpis in nowy.values():
        if wpis.get("aktywna"):
            wpis["kategoria"], wpis["do_sprawdzenia"] = kategoria(wpis, teraz)
    return nowy, zdarzenia


def aktualizuj_zrodla(stare: dict, statusy: dict[str, dict], teraz: str) -> dict:
    """Łączy wynik bieżącego skanu z historią: kiedy źródło ostatnio dało pełny / jakikolwiek wynik."""
    nowe = {k: dict(v) for k, v in stare.items()}
    for nazwa, s in statusy.items():
        wpis = nowe.get(nazwa, {}) | {"status": s["status"], "ostatnia_proba": teraz,
                                       "oferty": s.get("oferty", 0), "pasujace": s.get("pasujace", 0),
                                       "problemy": list(s.get("problemy", []))}
        if s["status"] == SKAN_PELNY:
            wpis["ostatni_pelny"] = teraz
        if s["status"] in (SKAN_PELNY, SKAN_CZESCIOWY):
            wpis["ostatni_udany"] = teraz
        nowe[nazwa] = wpis
    return nowe


def _wczytaj_json(plik: Path) -> dict:
    return json.loads(plik.read_text(encoding="utf-8")) if plik.exists() else {}


def wczytaj(katalog: Path) -> dict:
    return _wczytaj_json(Path(katalog) / "stan.json")


def wczytaj_zrodla(katalog: Path) -> dict:
    return _wczytaj_json(Path(katalog) / "zrodla.json")


def _zapisz_atomowo(plik: Path, tresc: str, kodowanie: str = "utf-8") -> None:
    fd, tymczasowy = tempfile.mkstemp(dir=plik.parent, prefix=plik.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding=kodowanie, newline="") as f:
        f.write(tresc)
    os.replace(tymczasowy, plik)


def _wiersz_csv(w: dict) -> dict:
    return w | {"zrodla": ", ".join(w.get("zrodla") or [w.get("zrodlo", "")]),
                "inne_linki": " ".join(x.get("link", "") for x in w.get("inne_oferty") or []),
                "do_sprawdzenia": "; ".join(w.get("do_sprawdzenia") or [])}


def zapisz(katalog: Path, stan: dict, zdarzenia: list[dict], zrodla: dict | None = None) -> None:
    katalog = Path(katalog)
    katalog.mkdir(parents=True, exist_ok=True)
    _zapisz_atomowo(katalog / "stan.json", json.dumps(stan, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    if zrodla is not None:
        _zapisz_atomowo(katalog / "zrodla.json",
                        json.dumps(zrodla, ensure_ascii=False, indent=1, sort_keys=True) + "\n")

    bufor = io.StringIO()
    pisarz = csv.DictWriter(bufor, KOLUMNY_OFERT, delimiter=";", extrasaction="ignore")
    pisarz.writeheader()
    aktywne = sorted((w for w in stan.values() if w.get("aktywna")),
                     key=lambda w: (w.get("kategoria") != POTWIERDZONA, -w.get("ocena", 0)))
    pisarz.writerows(_wiersz_csv(w) for w in aktywne)
    _zapisz_atomowo(katalog / "oferty.csv", bufor.getvalue(), kodowanie="utf-8-sig")

    historia = katalog / "historia_cen.csv"
    nowy_plik = not historia.exists()
    with historia.open("a", encoding="utf-8-sig" if nowy_plik else "utf-8", newline="") as f:
        pisarz = csv.DictWriter(f, KOLUMNY_HISTORII, delimiter=";", extrasaction="ignore")
        if nowy_plik:
            pisarz.writeheader()
        pisarz.writerows(zdarzenia)
