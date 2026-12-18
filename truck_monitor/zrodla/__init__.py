"""Źródła ofert. Każde ma `pobierz(klient, filtr) -> Skan` (lub listę ofert = skan pełny).

Nowy dealer = nowy moduł z funkcją `pobierz` i wpis w ZRODLA.
"""

from truck_monitor.zrodla import fyda, premier, syverson

ZRODLA = {
    "premier": premier.pobierz,
    "syverson": syverson.pobierz,
    "fyda": fyda.pobierz,
}

# Źródła pomijane w domyślnym skanie (można je wywołać ręcznie: --zrodla fyda).
WYLACZONE = {
    "fyda": "strona Fyda Freightliner jest niedostępna dla skanera (nie odpowiada / blokuje automaty) — "
            "źródło wyłączone; ręcznie: --zrodla fyda",
}

DOMYSLNE = [nazwa for nazwa in ZRODLA if nazwa not in WYLACZONE]
