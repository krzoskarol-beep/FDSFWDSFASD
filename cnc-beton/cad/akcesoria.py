"""Kontrola kolizji akcesoriów pomiarowych (czujnik długości frezu, podkładka odniesienia, wzorce poślizgu S7 i S7b).

    python cad/akcesoria.py      -> cad/out/kolizje_akcesoria.md, kod 1 przy kolizji lub prześwicie < LUZ_MIN

Akcesoria stoją na stałe (czujnik i podkładka na wspornikach od szyn Y, wzorzec przyklejony do posadzki), więc
sprawdzamy je z uproszczonym modelem (`model.zloz`) w położeniach, w których maszyna naprawdę pracuje obok nich:
skan krawędzi pola, pomiar frezu, dotyk podkładki i wzorca sondą, grawer na krawędzi pola, skraj okna frezu
nisko. Bryły buduje `model.czesci_akcesoriow()` – to samo źródło trafia przez `model.zloz()` do złożenia 1:1
i testu ruchu. Wymiary: geometria.py, opis: docs/16.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "cad"))

import parametry as P  # noqa: E402
import geometria as G  # noqa: E402
import model as M  # noqa: E402


def _rama(xg, yg):
    x0, y0 = G.g54_zero()
    return x0 + xg, y0 + yg


def czesci_akcesoriow():
    """Bryły akcesoriów – delegacja do `model.czesci_akcesoriow()` (jedno źródło także dla złożenia 1:1)."""
    return M.czesci_akcesoriow()


def polozenia():
    """(opis, x G54, y G54, Z końca frezu, sonda rozłożona[, styk zamierzony (prefiks części ruchomej, akcesorium)])
    – położenia pracy obok akcesoriów. Styk zamierzony = dotyk pomiarowy; każda inna para musi mieć ≥ LUZ_MIN."""
    xs, ys = G.CZUJNIK_DL_G54
    xp, yp = G.PODKLADKA_G54
    xw, yw = G.WZORZEC_G54
    xw2, yw2 = G.WZORZEC2_G54
    pol, skos, h = G.WZORZEC_WYM
    zs = G.Z_FREZU_PRZY_DOTYKU_SONDY
    gx = G.OKNO_G54_X
    return [
        ("skan krawędzi −X pola (sonda na posadzce w X 0), frez nad czujnikiem", 0.0 - P.SONDA_DX, ys, zs, True),
        ("pomiar frezu – koniec zakresu szukania (tłoczek wciśnięty 3,5 mm)", xs, ys, G.CZUJNIK_DL_H - 3.5, False,
         ("frez", "czujnik_dlugosci")),
        ("grawer na krawędzi −X pola", 0.0, ys, -3.0, False),
        ("skraj okna −X, Z skanu", gx[0], ys, zs, True),
        ("sonda na podkładce", xp - P.SONDA_DX, yp, G.PODKLADKA_H + zs, True, ("sonda", "podkladka_odniesienia")),
        ("grawer na krawędzi +X pola przy podkładce", P.POLE_X, yp, -3.0, False),
        ("skraj okna +X nisko przy podkładce", gx[1], yp, -3.0, False),
        ("sonda na skosie X wzorca", xw + pol + skos / 2 - P.SONDA_DX, yw, h - skos / 2 + zs, True,
         ("sonda", "wzorzec_poslizgu")),
        ("sonda na wierzchu wzorca", xw - P.SONDA_DX, yw, h + zs, True, ("sonda", "wzorzec_poslizgu")),
        ("grawer na krawędzi +X pola przy wzorcu", P.POLE_X, yw, -3.0, False),
        ("skraj okna +X nisko przy wzorcu", gx[1], yw, -3.0, False),
        ("skraj okna +X, schowana sonda nad wzorcem", gx[1], yw + pol, -3.0, False),
    ] + [
        # S7b (drugi wzorzec – obrót ramy): ten sam X, Y z geometria.WZORZEC2_G54
        ("S7b: sonda na skosie X wzorca", xw2 + pol + skos / 2 - P.SONDA_DX, yw2, h - skos / 2 + zs, True,
         ("sonda", "wzorzec_poslizgu_2")),
        ("S7b: sonda na skosie Y wzorca", xw2 - P.SONDA_DX, yw2 + pol + skos / 2, h - skos / 2 + zs, True,
         ("sonda", "wzorzec_poslizgu_2")),
        ("S7b: sonda na wierzchu wzorca", xw2 - P.SONDA_DX, yw2, h + zs, True, ("sonda", "wzorzec_poslizgu_2")),
        ("S7b: grawer na krawędzi +X pola przy wzorcu", P.POLE_X, yw2, -3.0, False),
        ("S7b: skraj okna +X nisko przy wzorcu", gx[1], yw2, -3.0, False),
        ("S7b: skraj okna +X i +Y, Z dół", gx[1], G.OKNO_G54_Y[1], -3.0, False),
    ]


def _najblizej(akc, ruchome, zasieg=30.0, pomin=None):
    """Najmniejsza odległość bryłowa akcesorium – część ruchoma (pary bliżej niż `zasieg` po obrysach)."""
    best = None
    for a in akc:
        ba = a.bryla.val().BoundingBox()
        for b in ruchome:
            if pomin and a.nazwa == pomin[1] and b.nazwa.startswith(pomin[0]):
                continue
            if M._odstep_bb(ba, b.bryla.val().BoundingBox()) >= zasieg:
                continue
            d = a.bryla.val().distance(b.bryla.val())
            if best is None or d < best[0]:
                best = (d, a.nazwa, b.nazwa)
    return best


def raport():
    akc = czesci_akcesoriow()
    nazwy = {c.nazwa for c in akc}
    linie, ok = [], True
    for opis, xg, yg, z, sonda, *styk in polozenia():
        cz = M.zloz_g54(xg, yg, z, sonda)          # akcesoria są już w złożeniu (model.zloz)
        styk = styk[0] if styk else None

        def zamierzony(r):
            if styk is None:
                return False
            a, b = (r["a"], r["b"]) if r["a"] in nazwy else (r["b"], r["a"])
            return a.startswith(styk[1]) and b.startswith(styk[0])
        zle = [r for r in M.analiza_par(cz) if (r["a"] in nazwy) != (r["b"] in nazwy) and not r["ok"]
               and not zamierzony(r)]
        najm = _najblizej(akc, [c for c in cz if c.grupa != "rama"], pomin=styk)
        ok &= not zle
        txt = "; ".join(f"{r['a']}×{r['b']} " + (f"{r['objetosc']:.0f} mm³" if r["typ"] == "kolizja"
                                               else f"prześwit {r['wartosc']:.2f} mm") for r in zle) or "–"
        m = f"{najm[0]:.1f} ({najm[1]} – {najm[2]})" if najm else "> 30"
        linie.append(f"| {opis} | {xg:.1f} | {yg:.1f} | {z:.1f} | {'TAK' if sonda else 'nie'} | "
                     f"{'OK' if not zle else 'KOLIZJA'} | {m} | {txt} | {styk[0] + '* × ' + styk[1] if styk else '–'} |")
    bil = G.akcesoria_bilans()
    tekst = ["# Kolizje akcesoriów pomiarowych (czujnik długości, podkładka, wzorzec poślizgu)", "",
             "Generowane: `python cad/akcesoria.py`. Model uproszczony (`cad/model.py`) + akcesoria z `geometria.py`. "
             f"Kryterium: brak części wspólnej i prześwit ≥ {P.LUZ_MIN:g} mm do części ruchomych. "
             "**Symulacja na modelu – NIEZWERYFIKOWANE na maszynie** (czujnik nie jest jeszcze zbudowany).", "",
             f"**Wynik: {'OK' if ok else 'KOLIZJA'}**", "",
             "| położenie | X G54 | Y G54 | Z frezu | sonda | stan | najmniejszy prześwit poza stykiem [mm] | naruszenia "
             "| styk zamierzony |", "|---|---:|---:|---:|---|---|---|---|---|"] + linie + ["", "## Bilans z wymiarów (geometria.akcesoria_bilans)",
                                                              "", "| warunek | zapas [mm] |", "|---|---:|"]
    tekst += [f"| {k} | {v:.2f} |" for k, v in bil.items()]
    return ok, "\n".join(tekst) + "\n"


if __name__ == "__main__":
    ok, t = raport()
    (M.OUT / "kolizje_akcesoria.md").write_text(t, encoding="utf-8")
    print(t)
    sys.exit(0 if ok else 1)
