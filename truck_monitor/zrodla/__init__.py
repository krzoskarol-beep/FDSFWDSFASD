"""Źródła ofert. Każde ma `pobierz(klient, filtr) -> list[Oferta]`.

Nowy dealer = nowy moduł z funkcją `pobierz` i wpis w ZRODLA.
"""

from truck_monitor.zrodla import fyda, premier, syverson

ZRODLA = {
    "premier": premier.pobierz,
    "syverson": syverson.pobierz,
    "fyda": fyda.pobierz,
}
