"""Jeden skan: pobierz ze źródeł → filtr → porównaj ze stanem → zapisz pliki i RAPORT.md.

    python -m truck_monitor [--dane DIR] [--zrodla premier,syverson,fyda] [--wymagaj premier]
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from truck_monitor import config, magazyn, raport
from truck_monitor.http import Klient
from truck_monitor.model import pasuje
from truck_monitor.zrodla import ZRODLA

log = logging.getLogger("truck_monitor")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="truck_monitor", description="Monitor ofert Freightliner Cascadia")
    p.add_argument("--dane", type=Path, default=config.KATALOG_DANYCH, help="katalog na stan.json, CSV i RAPORT.md")
    p.add_argument("--zrodla", default=",".join(ZRODLA), help="lista źródeł po przecinku")
    p.add_argument("--wymagaj", action="append", default=[],
                   help="kod 2, jeśli to źródło padło lub nie dało żadnej oferty (do CI)")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    wybrane = [z.strip() for z in a.zrodla.split(",") if z.strip()]
    nieznane = [z for z in wybrane + a.wymagaj if z not in ZRODLA]
    if nieznane:
        p.error(f"nieznane źródło: {', '.join(nieznane)} (dostępne: {', '.join(ZRODLA)})")

    filtr = config.filtr_z_env()
    klient = Klient(pauza=config.pauza())
    oferty, udane, bledy = [], set(), {}
    for nazwa in wybrane:
        try:
            wynik = ZRODLA[nazwa](klient, filtr)
        except Exception as e:  # jedno źródło nie może zatrzymać reszty
            log.exception("źródło %s padło", nazwa)
            bledy[nazwa] = f"{type(e).__name__}: {e}"[:300]
            continue
        if not wynik:
            bledy[nazwa] = "0 ofert — możliwa zmiana strony; nie oznaczam jego ofert jako zniknięte"
            continue
        udane.add(nazwa)
        pasujace = [o for o in wynik if pasuje(o, filtr)]
        log.info("%s: %d ofert, %d spełnia filtr", nazwa, len(wynik), len(pasujace))
        oferty += pasujace

    teraz = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    stan, zdarzenia = magazyn.aktualizuj(magazyn.wczytaj(a.dane), oferty, udane, teraz)
    magazyn.zapisz(a.dane, stan, zdarzenia)
    (Path(a.dane) / "RAPORT.md").write_text(raport.zbuduj(stan, zdarzenia, bledy, teraz), encoding="utf-8")
    log.info("zapisano %s: %d zdarzeń, błędy: %s", a.dane, len(zdarzenia), ", ".join(bledy) or "brak")

    brakujace = [z for z in a.wymagaj if z not in udane]
    if brakujace:
        log.error("wymagane źródło nie zadziałało: %s", ", ".join(brakujace))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
