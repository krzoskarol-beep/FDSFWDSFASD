"""Edytowalny model 3D wariantu do drewna (CadQuery) -> cad/out/*.step + kolizje + pole pracy.

Uruchom (z katalogu cnc-drewno):  python cad/model.py            STEP + raport kolizji i pola
                                   python cad/model.py --kolizje  tylko kontrola

Model wersji do betonu (`../cnc-beton/cad/model.py`, PR #17) jest WCZYTYWANY, nie kopiowany.
Ten plik opisuje tylko różnice (lista ZMIANY niżej) i dokłada elementy drewniane: materiał
na płycie, krążek NC, gniazdo czujnika, stopki środkowe z podkładkami.

Układ: początek w środku ramy na powierzchni, na której stoi rama; X wzdłuż belki, Y wzdłuż szyn.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
BETON = ROOT.parent / "cnc-beton"

# --- wczytanie modelu z PR #17 bez mieszania modułów `parametry` obu wersji
_zapis = sys.modules.pop("parametry", None)
_spec = importlib.util.spec_from_file_location("model_beton", BETON / "cad" / "model.py")
MB = importlib.util.module_from_spec(_spec)
sys.modules["model_beton"] = MB
_spec.loader.exec_module(MB)
sys.modules.pop("parametry", None)
if _zapis is not None:
    sys.modules["parametry"] = _zapis
if str(BETON) in sys.path:
    sys.path.remove(str(BETON))
sys.path.insert(0, str(ROOT))
import parametry as P  # noqa: E402  (wariant do drewna)

Czesc, box, cyl_z, cyl_y = MB.Czesc, MB.box, MB.cyl_z, MB.cyl_y
OUT = ROOT / "cad" / "out"
KOLORY = dict(MB.KOLORY, burlywood=(0.87, 0.72, 0.53))

ZMIANY = [
    "tor X 2080 × 620 i 2 stopki środkowe na wspornikach z kątownika 2\" – od rewizji K1 przeglądu są w wersji BAZOWEJ "
    "(../cnc-beton/cad/model.py), tu dziedziczone bez zmian geometrii (porównanie brył: tests/test_model_drewno.py)",
    "nakrętki X i Y jako bloki antyluzowe (przegląd W7) – dziedziczone z bazy",
    "podkładki antypoślizgowe pod 6 stopkami (nie rysują blatu)",
    "gniazdo czujnika GX16 na płycie wózka X (krążek / sonda / wtyk pracy)",
    "krążek NC na materiale (tylko w ustawieniu Z0), materiał i płyta ofiarna w scenariuszach",
]

# ------------------------------------------------------------------ geometria (z bazy – jedno źródło: geometria.py)
Z_KOLO_X_GORA, Z_KOLO_X_DOL = MB.Z_KOLO_X_GORA, MB.Z_KOLO_X_DOL
STOPKA_SR_X, WSP_DYST, WSP_X, WSP_Z, WSP_T = MB.STOPKA_SR_X, MB.WSP_DYST, MB.WSP_X, MB.WSP_Z, MB.WSP_T
STOPKA_NAKRETKA_H = MB.STOPKA_NAKRETKA_H
PODKLADKA_T = P.PODKLADKA_T
JARZMO_Z0, KAT_JARZMA, JARZMO_K1_DY, JARZMO_K2_DY = MB.JARZMO_Z0, MB.KAT_JARZMA, MB.JARZMO_K1_DY, MB.JARZMO_K2_DY
GX16_U, GX16_V = 130.0, 100.0      # gniazdo na płycie X (u, v od lewego dolnego narożnika) – poza stołem Z i kółkami


def rama():
    c = MB.rama()
    # podkładki pod wszystkimi stopkami (dolne 3 mm talerza)
    for cz in list(c):
        if cz.nazwa.startswith("stopka"):
            bb = cz.bryla.val().BoundingBox()
            xc, yc = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
            c.append(Czesc(f"podkladka_{cz.nazwa}", cyl_z(0, PODKLADKA_T, xc, yc, P.PODKLADKA_D / 2 + 0.5),
                           "red", "rama"))
    return c


def brama(ty):
    return MB.brama(ty)


def wozek_x(tx, ty, tz, sonda_rozlozona=False):
    c = MB.wozek_x(tx, ty, tz, sonda_rozlozona)
    by = ty - MB.FREZ_Y_OD_BELKI
    # gniazdo czujnika GX16 na przedniej ścianie płyty X, u góry z prawej (z dala od osłony i sondy)
    gy = by + MB.PX_Y[0]
    c.append(Czesc("gniazdo_GX16", cyl_y(gy - 25, gy, tx + GX16_U - P.PLYTA_X[0] / 2, MB.PX_Z[0] + GX16_V, 9),
                   "black", "wozek_x"))
    return c


def material(grubosc, x0=-180.0, x1=240.0, y0=-388.0, y1=232.0):
    """Materiał (deska) leżący na płycie ofiarnej wewnątrz ramy; rama stoi na tej samej płycie."""
    return [Czesc("material_deska", box(x0, x1, y0, y1, 0, grubosc), "burlywood", "material")]


def krazek(x, y, z0, h=P.KRAZEK_H):
    return [Czesc("krazek_NC", cyl_z(z0, z0 + h, x, y, 20), "silver", "material")]


def zloz(tx=0.0, ty=0.0, tz=5.0, sonda=False):
    by = ty - MB.FREZ_Y_OD_BELKI
    return rama() + brama(by) + wozek_x(tx, ty, tz, sonda)


# ------------------------------------------------------------------ kolizje
# jawna lista styków bazy + styki drewniane (przegląd W2)
STYKI = dict(MB.STYKI)
STYKI.update({
    ("podkladka", "stopka"): (3.01, "podkładka pod talerzem stopki"),
    ("gniazdo_GX16", "plyta_wozka_X"): (6.36, "gniazdo w otworze Ø16 płyty X"),
    ("frez", "material"): (1.01, "frez na głębokości 1 mm w materiale (położenie robocze)"),
    ("krazek", "material"): (0.0, "krążek leży na materiale"),
    ("sonda", "material"): (0.01, "dotyk stopki sondy przy sondowaniu (stopka na wierzchu materiału)"),
})
LUZY_PONIZEJ_MIN = dict(MB.LUZY_PONIZEJ_MIN)


def kolizje(czesci, tol=1.0):
    return MB.kolizje(czesci, tol, styki=STYKI, luzy=LUZY_PONIZEJ_MIN, statyczne=("rama", "material"))


def g54_zero():
    return MB.g54_zero()


def polozenia(grubosci=(0.0, 19.0, 40.0)):
    """(opis, x ramy, y ramy, Z frezu nad podłożem ramy, sonda, grubość materiału).

    Frez: 4 narożniki okna narzędzia, na głębokości 1 mm i na z_max = 35 mm nad materiałem.
    Sonda: tylko tam, gdzie jest potrzebna – nad narożnikami pola 400 × 600 ± 10 mm
    (narzędzie na X − 60), na wysokości przejazdu sondy 20 mm nad materiałem.
    Frez na skraju X przy stopkach środkowych (Y 0). Pełny ruch po trajektorii: test w Blenderze (make blender)."""
    xs, ys = MB.X_OKNO, MB.Y_OKNO
    x0, y0 = g54_zero()
    out = []
    for t in grubosci:
        for x in xs:
            for y in ys:
                out.append(("frez", x, y, t - 1.0, False, t))
                out.append(("frez", x, y, t + 35.0, False, t))
        for (gx, gy) in ((-10, -10), (410, -10), (410, 610), (-10, 610)):
            out.append(("sonda", x0 + gx - P.SONDA_DX, y0 + gy, t + 20.0, True, t))
        for x in xs:    # skraj X na wysokości stopek środkowych (Y 0) – tu test w Blenderze znalazł kolizję sondy
            out.append(("frez przy stopce środkowej", x, 0.0, t - 1.0, False, t))
    return out


def raport_kolizji(grubosci=(0.0, 19.0, 40.0)):
    linie, ok = [], True
    for (opis, x, y, z, sonda, t) in polozenia(grubosci):
        cz = zloz(x, y, z, sonda) + (material(t) if t > 0 else [])
        k = kolizje(cz)
        stan = "OK" if not k else "KOLIZJA"
        ok &= not k
        linie.append(f"| {t:g} | {opis} | {x:.1f} | {y:.1f} | {z:.1f} | {stan} | "
                     + ("; ".join(f"{a}×{b} " + (f"{v:.0f} mm³" if v >= 0 else f"prześwit {-v:.2f} mm")
                                  for a, b, v in k) or "–") + " |")
    return ok, linie


def pole_pracy():
    """Czy frez i sonda sięgają narożników pola 400 × 600 (G54) – z osłoną i sondą zamontowanymi."""
    x0, y0 = g54_zero()
    wyn = []
    for (gx, gy) in ((0, 0), (400, 0), (400, 600), (0, 600)):
        tx, ty = x0 + gx, y0 + gy
        frez = MB.X_OKNO[0] - 1e-6 <= tx <= MB.X_OKNO[1] + 1e-6 and MB.Y_OKNO[0] - 1e-6 <= ty <= MB.Y_OKNO[1] + 1e-6
        sx = tx - P.SONDA_DX
        sonda = MB.X_OKNO[0] - 1e-6 <= sx <= MB.X_OKNO[1] + 1e-6
        wyn.append({"g54": (gx, gy), "rama": (tx, ty), "frez": frez, "sonda": sonda})
    return wyn


def eksport(sciezka, czesci, nazwa):
    assy = cq.Assembly(name=nazwa)
    kol = KOLORY
    for c in czesci:
        assy.add(c.bryla, name=c.nazwa, color=cq.Color(*kol[c.kolor]))
    assy.save(str(sciezka), exportType="STEP")
    MB._powtarzalne().ustal_step(sciezka)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ok, linie = raport_kolizji()
    pp = pole_pracy()
    pole_ok = all(p["frez"] and p["sonda"] for p in pp)
    tab = ["| materiał [mm] | położenie | X ramy | Y ramy | Z frezu | wynik | szczegóły |",
           "|---:|---|---:|---:|---:|---|---|"] + linie
    tp = ["| narożnik pola G54 | X, Y ramy | frez sięga | sonda sięga |", "|---|---|---|---|"]
    tp += [f"| {p['g54']} | ({p['rama'][0]:.0f}, {p['rama'][1]:.0f}) | {'TAK' if p['frez'] else 'NIE'} | "
           f"{'TAK' if p['sonda'] else 'NIE'} |" for p in pp]
    (OUT / "kolizje.md").write_text(
        "# Kontrola kolizji i pola – wariant do drewna (model uproszczony)\n\n"
        "Zmiany względem modelu z PR #17:\n\n" + "\n".join(f"- {z}" for z in ZMIANY) + "\n\n"
        f"Okno frezu (rama): X {MB.X_OKNO[0]:.1f}…{MB.X_OKNO[1]:.1f}, Y {MB.Y_OKNO[0]:.1f}…{MB.Y_OKNO[1]:.1f}. "
        "Materiał 0 = rama stoi na dużej płycie (materiał pod stopkami); 19 i 40 = deska na płycie ofiarnej "
        "wewnątrz ramy. Kryterium jak w bazie: prześwit ≥ 2 mm albo styk z jawnej listy w granicy zagłębienia.\n\n"
        "## Pole 400 × 600 z zamontowaną sondą i osłoną\n\n" + "\n".join(tp) + "\n\n"
        "## Kolizje\n\n" + "\n".join(tab) + "\n", encoding="utf-8")
    print("\n".join(tp))
    print(f"kolizje: {'brak' if ok else 'SĄ'} w {len(linie)} położeniach")
    if "--kolizje" in sys.argv:
        return 0 if ok and pole_ok else 1
    x0, y0 = g54_zero()
    eksport(OUT / "grawerka_drewno.step", zloz(x0 + 200, y0 + 300, 19 + 5.0) + material(19.0), "grawerka_drewno")
    eksport(OUT / "grawerka_drewno_z0_krazek.step",
            zloz(x0 + 200, y0 + 300, 19 + P.KRAZEK_H + 4) + material(19.0) + krazek(x0 + 200, y0 + 300, 19.0),
            "grawerka_drewno_z0")
    eksport(OUT / "grawerka_drewno_sonda.step", zloz(x0 + 200 - P.SONDA_DX, y0 + 300, 19 + 20.0, True)
            + material(19.0), "grawerka_drewno_sonda")
    print(f"zapisano STEP w {OUT}")
    return 0 if ok and pole_ok else 1


if __name__ == "__main__":
    sys.exit(main())
