"""Jeden skan: pobierz ze źródeł → filtr → porównaj ze stanem → zapisz pliki i RAPORT.md.

    python -m truck_monitor [--dane DIR] [--zrodla premier,syverson] [--wymagaj premier]

Kody wyjścia: 0 — zapisano wynik (także przy skanie częściowym, z ostrzeżeniem);
2 — wymagane źródło miało skan nieudany (wynik i tak zapisany).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from truck_monitor import config, magazyn, raport
from truck_monitor.http import Klient
from truck_monitor.model import (SKAN_CZESCIOWY, SKAN_NIEUDANY, SKAN_PELNY, SKAN_WYLACZONY, Skan,
                                 klasyfikuj)
from truck_monitor.zrodla import DOMYSLNE, WYLACZONE, ZRODLA

log = logging.getLogger("truck_monitor")


def skanuj_zrodlo(nazwa: str, pobierz, klient, filtr) -> tuple[list, dict]:
    """Zwraca (pasujące oferty, status źródła). Wyjątek źródła nie wychodzi poza tę funkcję."""
    try:
        wynik = pobierz(klient, filtr)
    except Exception as e:  # jedno źródło nie może zatrzymać reszty
        log.exception("źródło %s padło", nazwa)
        return [], {"status": SKAN_NIEUDANY, "problemy": [f"{type(e).__name__}: {e}"[:300]]}
    skan = wynik if isinstance(wynik, Skan) else Skan(list(wynik))
    if not skan.oferty:
        return [], {"status": SKAN_NIEUDANY,
                    "problemy": ["0 ofert — możliwa zmiana strony; nie oznaczam jego ofert jako zniknięte",
                                 *skan.problemy]}
    pasujace = []
    for o in skan.oferty:
        werdykt = klasyfikuj(o, filtr)
        if werdykt.odrzucona:
            continue
        o.braki = werdykt.braki
        pasujace.append(o)
    status = SKAN_CZESCIOWY if skan.problemy else SKAN_PELNY
    log.info("%s: skan %s, %d ofert, %d spełnia filtr", nazwa, status, len(skan.oferty), len(pasujace))
    return pasujace, {"status": status, "oferty": len(skan.oferty), "pasujace": len(pasujace),
                      "problemy": skan.problemy}


def _ostrzez_w_ci(statusy: dict[str, dict]) -> None:
    """Adnotacje GitHub Actions — częściowa awaria jest widoczna na liście przebiegów, choć job przechodzi."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    for nazwa, s in sorted(statusy.items()):
        if s["status"] in (SKAN_CZESCIOWY, SKAN_NIEUDANY):
            opis = "; ".join(s.get("problemy") or [])[:500].replace("\n", " ")
            print(f"::warning title=Ciężarówki: {nazwa} — skan {s['status']}::{opis}", flush=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="truck_monitor", description="Monitor ofert Freightliner Cascadia")
    p.add_argument("--dane", type=Path, default=config.KATALOG_DANYCH, help="katalog na stan.json, CSV i RAPORT.md")
    p.add_argument("--zrodla", default=",".join(DOMYSLNE),
                   help=f"lista źródeł po przecinku (dostępne: {', '.join(ZRODLA)})")
    p.add_argument("--wymagaj", action="append", default=[],
                   help="kod 2, jeśli to źródło miało skan nieudany (do CI)")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    wybrane = [z.strip() for z in a.zrodla.split(",") if z.strip()]
    nieznane = [z for z in wybrane + a.wymagaj if z not in ZRODLA]
    if nieznane:
        p.error(f"nieznane źródło: {', '.join(nieznane)} (dostępne: {', '.join(ZRODLA)})")

    filtr = config.filtr_z_env()
    klient = Klient(pauza=config.pauza())
    oferty, statusy = [], {}
    for nazwa in wybrane:
        pasujace, statusy[nazwa] = skanuj_zrodlo(nazwa, ZRODLA[nazwa], klient, filtr)
        oferty += pasujace
    for nazwa, powod in WYLACZONE.items():
        if nazwa not in wybrane:
            statusy[nazwa] = {"status": SKAN_WYLACZONY, "problemy": [powod]}

    teraz = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    pelne = {n for n, s in statusy.items() if s["status"] == SKAN_PELNY}
    stan, zdarzenia = magazyn.aktualizuj(magazyn.wczytaj(a.dane), oferty, pelne, teraz)
    zrodla = magazyn.aktualizuj_zrodla(magazyn.wczytaj_zrodla(a.dane), statusy, teraz)
    magazyn.zapisz(a.dane, stan, zdarzenia, zrodla)
    (Path(a.dane) / "RAPORT.md").write_text(raport.zbuduj(stan, zdarzenia, zrodla, teraz), encoding="utf-8")
    niepelne = sorted(n for n, s in statusy.items() if s["status"] in (SKAN_CZESCIOWY, SKAN_NIEUDANY))
    log.info("zapisano %s: %d zdarzeń, niepełne skany: %s", a.dane, len(zdarzenia), ", ".join(niepelne) or "brak")
    _ostrzez_w_ci(statusy)

    nieudane = [z for z in a.wymagaj if statusy.get(z, {}).get("status") == SKAN_NIEUDANY or z not in statusy]
    if nieudane:
        log.error("wymagane źródło nie zadziałało: %s", ", ".join(nieudane))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
