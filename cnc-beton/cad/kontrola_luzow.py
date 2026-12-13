"""Niezależny pomiar odległości powierzchni B-rep w parach z przeglądu 9f716aa."""
from pathlib import Path
import sys

import szczegoly as S


def pomiary(nazwa):
    pr = S.Projekt(nazwa)
    y0 = -78.0
    d = S.Detalizator(pr)
    cz = d.detal(pr.M.zloz(0, y0, 25, False), elektronika=True)
    bryly = {c.nazwa: c.bryla.val() for c in cz}
    # Odległości wzdłuż stałych torów nie zależą od położenia w środku skoku.
    # Wsporniki mijane przez koła sprawdzamy w Y wskazanym przez dawny raport.
    pary = [
        ("tor_X_2080", "sruby_plyta_wozka_X_N10", y0),
        ("sruba_X", "nakretki_jarzmo_X_N4", y0),
    ]
    for strona, znak in [("L", "-1"), ("R", "+1")]:
        pary.extend([
            ("szyna_Y_" + strona, "sruby_katownik_nakretki_Y_" + znak + "_R6", y0),
            ("sruba_Y_" + strona, "nakretki_katownik_nakretki_Y_" + znak + "_N4", y0),
            ("wspornik_stopki_" + znak, "sruby_plyta_wozka_Y_" + strona + "_N1", -208.0),
        ])
    if nazwa == "beton":
        pary.extend([
            ("czujnik_dlugosci_wspornik", "sruby_plyta_wozka_Y_L_N1", -278.0),
            ("podkladka_wspornik", "sruby_plyta_wozka_Y_R_N1", -278.0),
            ("wspornik_prowadnika_Y_staly", "sruby_plyta_wozka_Y_R_N1", -168.0),
        ])
    for a, b, y in pary:
        yield a, b, y, bryly[a].distance(bryly[b].translate((0, y - y0, 0)))


def main(nazwa):
    limit = S.Projekt(nazwa).MB.P.LUZ_MIN
    rows = list(pomiary(nazwa))
    lines = [f"# Prześwity B-rep • {nazwa}", "",
             "Pomiar nominalny na bryłach CadQuery. Dla wsporników przesunięto śruby kółek "
             "do pozycji mijania w osi Y. Sprawdzenie punktowe uzupełnia symulację ruchu.",
             "", "| Część stała lub odniesienia | Druga część | Y [mm] | Odstęp [mm] | Zapas [mm] |",
             "|---|---|---:|---:|---:|"]
    for a, b, y, gap in rows:
        lines.append(f"| {a} | {b} | {y:g} | {gap:.3f} | {gap-limit:+.3f} |")
    p = Path(__file__).resolve().parents[2] / ("cnc-" + nazwa) / "cad/out/przeswity.md"
    p.parent.mkdir(exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(*lines, sep="\n")
    return int(any(not gap >= limit for _, _, _, gap in rows))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
