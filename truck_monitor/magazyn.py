"""Stan ofert między skanami i zapis plików wynikowych.

`stan.json` jest źródłem prawdy; `oferty.csv` (aktywne) i `historia_cen.csv` (dopisywana)
są dla człowieka i Excela (UTF-8 z BOM, separator „;”).
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from truck_monitor.model import Oferta, ocena

KOLUMNY_OFERT = ["ocena", "cena", "rok", "przebieg", "apu", "przelozenie", "silnik", "km", "skrzynia",
                 "tytul", "dealer", "lokalizacja", "telefon", "link", "pierwszy_raz", "ostatni_raz",
                 "cena_poczatkowa", "zrodlo", "klucz"]
KOLUMNY_HISTORII = ["czas", "typ", "klucz", "stara", "nowa", "tytul", "link"]


def _zdarzenie(czas: str, typ: str, wpis: dict, **dodatkowe) -> dict:
    return {"czas": czas, "typ": typ, "klucz": wpis["klucz"], **dodatkowe,
            "tytul": wpis.get("tytul", ""), "link": wpis.get("link", "")}


def aktualizuj(stan: dict, oferty: list[Oferta], udane_zrodla: set[str], teraz: str) -> tuple[dict, list[dict]]:
    """Zwraca nowy stan i listę zdarzeń: nowa / zmiana_ceny / wrocila / zniknela.

    Oferta „znika” tylko wtedy, gdy jej źródło w tym skanie zadziałało — inaczej
    awaria jednej strony wyglądałaby jak wyprzedaż całego placu.
    """
    nowy = {k: dict(v) for k, v in stan.items()}
    zdarzenia: list[dict] = []
    widziane: set[str] = set()

    for o in oferty:
        if o.klucz in widziane:
            continue
        widziane.add(o.klucz)
        dane = o.jako_slownik() | {"klucz": o.klucz, "ocena": ocena(o), "aktywna": True, "ostatni_raz": teraz}
        stary = nowy.get(o.klucz)
        if stary is None:
            dane |= {"pierwszy_raz": teraz, "cena_poczatkowa": o.cena}
            zdarzenia.append(_zdarzenie(teraz, "nowa", dane, nowa=o.cena))
        else:
            dane |= {"pierwszy_raz": stary.get("pierwszy_raz", teraz),
                     "cena_poczatkowa": stary.get("cena_poczatkowa", o.cena)}
            if not stary.get("aktywna", True):
                zdarzenia.append(_zdarzenie(teraz, "wrocila", dane, nowa=o.cena))
            elif stary.get("cena") != o.cena:
                zdarzenia.append(_zdarzenie(teraz, "zmiana_ceny", dane, stara=stary.get("cena"), nowa=o.cena))
        nowy[o.klucz] = dane

    for klucz, wpis in nowy.items():
        if klucz in widziane or not wpis.get("aktywna") or wpis.get("zrodlo") not in udane_zrodla:
            continue
        wpis["aktywna"] = False
        wpis["zniknela"] = teraz
        zdarzenia.append(_zdarzenie(teraz, "zniknela", wpis, stara=wpis.get("cena")))
    return nowy, zdarzenia


def wczytaj(katalog: Path) -> dict:
    plik = Path(katalog) / "stan.json"
    if not plik.exists():
        return {}
    return json.loads(plik.read_text(encoding="utf-8"))


def _zapisz_atomowo(plik: Path, tresc: str, kodowanie: str = "utf-8") -> None:
    fd, tymczasowy = tempfile.mkstemp(dir=plik.parent, prefix=plik.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding=kodowanie, newline="") as f:
        f.write(tresc)
    os.replace(tymczasowy, plik)


def zapisz(katalog: Path, stan: dict, zdarzenia: list[dict]) -> None:
    katalog = Path(katalog)
    katalog.mkdir(parents=True, exist_ok=True)
    _zapisz_atomowo(katalog / "stan.json", json.dumps(stan, ensure_ascii=False, indent=1, sort_keys=True) + "\n")

    import io
    bufor = io.StringIO()
    pisarz = csv.DictWriter(bufor, KOLUMNY_OFERT, delimiter=";", extrasaction="ignore")
    pisarz.writeheader()
    aktywne = sorted((w for w in stan.values() if w.get("aktywna")), key=lambda w: -w.get("ocena", 0))
    pisarz.writerows(aktywne)
    _zapisz_atomowo(katalog / "oferty.csv", bufor.getvalue(), kodowanie="utf-8-sig")

    historia = katalog / "historia_cen.csv"
    nowy_plik = not historia.exists()
    with historia.open("a", encoding="utf-8-sig" if nowy_plik else "utf-8", newline="") as f:
        pisarz = csv.DictWriter(f, KOLUMNY_HISTORII, delimiter=";", extrasaction="ignore")
        if nowy_plik:
            pisarz.writeheader()
        pisarz.writerows(zdarzenia)
