"""RAPORT.md — co nowego od ostatniego skanu, najlepsze oferty na górze."""

from __future__ import annotations

TOP = 15


def _cena(c) -> str:
    return f"${c:,}" if isinstance(c, int) else "brak ceny"


def _wiersz(w: dict) -> str:
    przebieg = f"{w['przebieg']:,} mi" if w.get("przebieg") else "przebieg ?"
    przel = w.get("przelozenie") or "?"
    czesci = [f"**{w.get('ocena', 0)} pkt**", _cena(w.get("cena")), f"[{w.get('tytul') or w['klucz']}]({w.get('link', '')})",
              przebieg, f"APU: {w.get('apu', '?')}", f"przeł. {przel}"]
    if w.get("silnik"):
        czesci.append(w["silnik"] + (f" {w['km']} HP" if w.get("km") else ""))
    miejsce = ", ".join(x for x in (w.get("dealer"), w.get("lokalizacja"), w.get("telefon")) if x)
    if miejsce:
        czesci.append(miejsce)
    return "- " + " · ".join(czesci)


def zbuduj(stan: dict, zdarzenia: list[dict], bledy: dict[str, str], teraz: str) -> str:
    aktywne = sorted((w for w in stan.values() if w.get("aktywna")), key=lambda w: -w.get("ocena", 0))
    nowe = [stan[z["klucz"]] for z in zdarzenia if z["typ"] in ("nowa", "wrocila")]
    nowe.sort(key=lambda w: -w.get("ocena", 0))
    obnizki = [z for z in zdarzenia if z["typ"] == "zmiana_ceny"
               and isinstance(z.get("stara"), int) and isinstance(z.get("nowa"), int) and z["nowa"] < z["stara"]]
    obnizki.sort(key=lambda z: -stan[z["klucz"]].get("ocena", 0))
    zniknely = [z for z in zdarzenia if z["typ"] == "zniknela"]

    linie = [f"# Freightliner Cascadia — raport {teraz}", "",
             f"Aktywnych ofert spełniających filtr: **{len(aktywne)}**. "
             f"Nowe: {len(nowe)}, obniżki: {len(obnizki)}, zniknęły: {len(zniknely)}.", ""]

    linie += ["## Nowe oferty", ""]
    linie += [_wiersz(w) for w in nowe] or ["_brak_"]

    linie += ["", "## Obniżki cen", ""]
    for z in obnizki:
        w = stan[z["klucz"]]
        linie.append(f"- {_cena(z['stara'])} → {_cena(z['nowa'])} (−${z['stara'] - z['nowa']:,}) "
                     f"[{w.get('tytul') or w['klucz']}]({w.get('link', '')}) · {w.get('ocena', 0)} pkt")
    if not obnizki:
        linie.append("_brak_")

    linie += ["", f"## Top {TOP} aktywnych", ""]
    linie += [_wiersz(w) for w in aktywne[:TOP]] or ["_brak_"]

    if zniknely:
        linie += ["", "## Zniknęły (sprzedane / zdjęte)", ""]
        linie += [f"- [{z.get('tytul') or z['klucz']}]({z.get('link', '')}) · ostatnio {_cena(z.get('stara'))}"
                  for z in zniknely]

    linie += ["", "## Błędy źródeł", ""]
    linie += [f"- **{nazwa}**: {opis}" for nazwa, opis in sorted(bledy.items())] or ["_brak — wszystkie źródła odpowiedziały_"]
    linie += ["", "_Punkty: APU na baterie 30 / spalinowe 20, przełożenie ≤2.28 → 25, rocznik, cena, przebieg._", ""]
    return "\n".join(linie)
