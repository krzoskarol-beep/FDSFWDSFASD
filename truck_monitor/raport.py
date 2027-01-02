"""RAPORT.md — co nowego od ostatniego skanu; potwierdzone oferty osobno od tych do weryfikacji."""

from __future__ import annotations

from truck_monitor.magazyn import DO_WERYFIKACJI, POTWIERDZONA
from truck_monitor.model import SKAN_NIEUDANY, SKAN_WYLACZONY

TOP = 15


def _cena(c) -> str:
    return f"${c:,}" if isinstance(c, int) else "brak ceny"


def _link(w: dict) -> str:
    return f"[{w.get('tytul') or w['klucz']}]({w.get('link', '')})"


def _wiersz(w: dict) -> str:
    przebieg = f"{w['przebieg']:,} mi" if w.get("przebieg") else "przebieg ?"
    przel = w.get("przelozenie") or "?"
    czesci = [f"**{w.get('ocena', 0)} pkt**", _cena(w.get("cena")), _link(w),
              przebieg, f"APU: {w.get('apu', '?')}", f"przeł. {przel}"]
    if w.get("silnik"):
        czesci.append(w["silnik"] + (f" {w['km']} HP" if w.get("km") else ""))
    miejsce = ", ".join(x for x in (w.get("dealer"), w.get("lokalizacja"), w.get("telefon")) if x)
    if miejsce:
        czesci.append(miejsce)
    inne = [f"[{x.get('zrodlo')}]({x.get('link', '')})" for x in w.get("inne_oferty") or []]
    if inne:
        czesci.append("też: " + ", ".join(inne))
    czesci.append(f"potwierdzono {w.get('ostatni_raz', '?')}")
    if w.get("do_sprawdzenia"):
        czesci.append("⚠ " + "; ".join(w["do_sprawdzenia"]))
    return "- " + " · ".join(czesci)


def _normalizuj_zrodla(zrodla: dict) -> dict[str, dict]:
    """Przyjmuje też stary format {nazwa: "opis błędu"}."""
    return {n: (s if isinstance(s, dict) else {"status": SKAN_NIEUDANY, "problemy": [str(s)]})
            for n, s in (zrodla or {}).items()}


def _tabela_zrodel(zrodla: dict[str, dict]) -> list[str]:
    if not zrodla:
        return ["_brak danych o źródłach_"]
    linie = ["| Źródło | Status skanu | Ofert / pasujących | Ostatni pełny skan | Uwagi |",
             "|---|---|---:|---|---|"]
    for nazwa, s in sorted(zrodla.items()):
        uwagi = "; ".join(s.get("problemy") or []).replace("|", "/") or "—"
        linie.append(f"| {nazwa} | {s.get('status', '?')} | {s.get('oferty', 0)} / {s.get('pasujace', 0)} "
                     f"| {s.get('ostatni_pelny') or 'nigdy'} | {uwagi} |")
    return linie


def zbuduj(stan: dict, zdarzenia: list[dict], zrodla: dict, teraz: str) -> str:
    zrodla = _normalizuj_zrodla(zrodla)
    aktywne = sorted((w for w in stan.values() if w.get("aktywna")), key=lambda w: -w.get("ocena", 0))
    potwierdzone = [w for w in aktywne if w.get("kategoria", POTWIERDZONA) == POTWIERDZONA]
    do_weryfikacji = [w for w in aktywne if w.get("kategoria") == DO_WERYFIKACJI]
    nowe = [stan[z["klucz"]] for z in zdarzenia if z["typ"] in ("nowa", "wrocila")]
    nowe.sort(key=lambda w: -w.get("ocena", 0))
    obnizki = [z for z in zdarzenia if z["typ"] == "zmiana_ceny"
               and isinstance(z.get("stara"), int) and isinstance(z.get("nowa"), int) and z["nowa"] < z["stara"]]
    obnizki.sort(key=lambda z: -stan[z["klucz"]].get("ocena", 0))
    zniknely = [z for z in zdarzenia if z["typ"] == "zniknela"]
    problemowe = [n for n, s in zrodla.items() if s.get("problemy") and s.get("status") != SKAN_WYLACZONY]

    linie = [f"# Freightliner Cascadia — raport {teraz}", "",
             f"Potwierdzone: **{len(potwierdzone)}**, do weryfikacji: **{len(do_weryfikacji)}**. "
             f"Nowe: {len(nowe)}, obniżki: {len(obnizki)}, zniknęły: {len(zniknely)}.", ""]
    if problemowe:
        linie += [f"> ⚠ Niepełny skan: {', '.join(sorted(problemowe))} — oferty z tych źródeł nie są "
                  "oznaczane jako zniknięte, dopóki nie przejdzie pełny skan.", ""]

    linie += ["## Status źródeł", ""] + _tabela_zrodel(zrodla)

    linie += ["", "## Nowe oferty", ""]
    linie += [_wiersz(w) for w in nowe] or ["_brak_"]

    linie += ["", "## Obniżki cen", ""]
    for z in obnizki:
        w = stan[z["klucz"]]
        linie.append(f"- {_cena(z['stara'])} → {_cena(z['nowa'])} (−${z['stara'] - z['nowa']:,}) "
                     f"{_link(w)} · {w.get('ocena', 0)} pkt")
    if not obnizki:
        linie.append("_brak_")

    linie += ["", f"## Potwierdzone (top {TOP})", "",
              "_Wszystkie wymagane dane w ogłoszeniu i oferta widoczna w tym skanie._", ""]
    linie += [_wiersz(w) for w in potwierdzone[:TOP]] or ["_brak_"]

    linie += ["", "## Wymagają weryfikacji", "",
              "_Brak wymaganej informacji w ogłoszeniu albo źródło nie potwierdziło oferty w tym skanie — "
              "zadzwonić i dopytać._", ""]
    linie += [_wiersz(w) for w in do_weryfikacji] or ["_brak_"]

    if zniknely:
        linie += ["", "## Zniknęły (sprzedane / zdjęte)", ""]
        linie += [f"- {_link(z)} · ostatnio {_cena(z.get('stara'))}" for z in zniknely]

    linie += ["", "_Punkty: APU na baterie 30 / spalinowe 20, przełożenie ≤2.28 → 25, rocznik, cena, przebieg._", ""]
    return "\n".join(linie)
