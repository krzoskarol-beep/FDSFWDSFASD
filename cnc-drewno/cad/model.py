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
    "tor X: 2080 × 620 mm zamiast 2040 × 660 (rzędy kółek X co 101,2 mm – docs/02 rozdz. 3a)",
    "kółka wózka X: na górnej i dolnej ściance 2080 (Z = oś belki ± 50,6)",
    "jarzmo nakrętki X nad torem 2080 i pionowo za nakrętką (w PR #17 nad rurą – kolizja z wyższym torem)",
    "2 stopki środkowe pod osią szyn Y na wspornikach z kątownika 2\" od wewnętrznej ściany szyny (zwis szyn, docs/02 rozdz. 6)",
    "podkładki antypoślizgowe pod 6 stopkami (nie rysują blatu)",
    "gniazdo czujnika GX16 na płycie wózka X (krążek / sonda / wtyk pracy)",
    "krążek NC na materiale (tylko w ustawieniu Z0), materiał i płyta ofiarna w scenariuszach",
]

# ------------------------------------------------------------------ geometria różnic
Z_KOLO_X_GORA = MB.BELKA_ZC + P.TOR_X_WYS / 2 + P.KOLO_OS_OD_SCIANKI
Z_KOLO_X_DOL = MB.BELKA_ZC - P.TOR_X_WYS / 2 - P.KOLO_OS_OD_SCIANKI
# Stopka środkowa pod osią szyny Y. Test kolizji w Blenderze (cad/out/kolizje_blender.md) pokazał, że dawna stopka
# (|X| 306, półka wspornika do wewnątrz od |X| 296 na Z 35) leżała w drodze schowanej sondy (X do frez + 65,
# dół 35 mm nad końcem frezu) przy ramie stojącej na materiale (t = 0) i 0,5 mm od osłony – przenikanie do 460 mm³.
# Teraz: pion kątownika 2"×2"×1/8" na wewnętrznej ścianie szyny (rowek Z 65), półka pozioma na zewnątrz pod szyną,
# poniżej dolnych kółek Y (dół kółka Z 32,2); trzpień stopki wkręcony w półkę równo z jej górą, kontra pod półką.
STOPKA_SR_X = MB.RAIL_X                        # oś stopki = oś szyny Y (|X| 330)
# Model 1:1 (cnc-beton/cad/szczegoly.py): śruba M5×30 dolnego kółka Y z nakrętką kończy się na |X| 317,5 – pion
# wspornika na samej ścianie szyny (|X| 316,8–320) zahaczał o nią przy przejeździe bramy. Pion odsunięty o 4 mm
# (2 tulejki Al Ø10 × 4 na śrubach M5): |X| 312,8–316, luz 1,5 mm.
WSP_DYST = 4.0
WSP_X = (MB.RAIL_X - 10.0 - WSP_DYST - 3.2, MB.RAIL_X + 10.0)   # |X| 312,8 (pion) … 340 (zewn. ściana szyny)
# Pion do Z 70 (było 73): test ruchu modelu 1:1 w Blenderze – płyta wózka X (dół Z 72,2) przechodziła 0,5 mm od
# górnej krawędzi wspornika przy X ±240. Otwór M5 na Z 65 (rowek szyny) – 2,25 mm materiału nad otworem; obciążenie
# od stopki pcha wspornik w górę, czyli śruba opiera się o dolną krawędź otworu.
WSP_Z = (25.0, 70.0)                           # półka Z 25–28,2; pion do Z 70
WSP_T = 3.2                                    # 1/8"
STOPKA_NAKRETKA_H = 8.0                        # kontra M10 pod półką
PODKLADKA_T = P.PODKLADKA_T
JARZMO_Z0 = MB.BELKA_ZC - 22.0       # dół pionowej płytki jarzma (oś śruby X 22 mm wyżej)
KAT_JARZMA = (38.0, 25.0)            # kątownik jarzma: półka pozioma, półka pionowa (przycięta)
# śruby M4 kątowników jarzma od gięcia (model 1:1): przy 22 mm nakrętka k1 pod płytką trafiała w tor 2080 –
# 32 mm = za torem, nad rurą (11 mm luzu); k2 tak samo (jeden rysunek kątownika)
JARZMO_K1_DY = 32.0
JARZMO_K2_DY = 32.0
GX16_U, GX16_V = 130.0, 100.0      # gniazdo na płycie X (u, v od lewego dolnego narożnika) – poza stołem Z i kółkami


def _zamien(czesci, nazwa, nowa):
    return [nowa if c.nazwa == nazwa else c for c in czesci if c.nazwa != nazwa or nowa is not None] \
        if nowa is not None else [c for c in czesci if c.nazwa != nazwa]


def rama():
    c = MB.rama()
    for s in (-1, 1):
        x = s * STOPKA_SR_X
        z_n = WSP_Z[0] - STOPKA_NAKRETKA_H
        c.append(Czesc(f"stopka_srodkowa_{s:+d}",
                       cyl_z(0, 8, x, 0, P.PODKLADKA_D / 2).union(cyl_z(8, WSP_Z[0], x, 0, 5))
                       .union(cyl_z(z_n, WSP_Z[0], x, 0, 9.8)), "black", "rama"))
        x0, x1 = sorted((s * WSP_X[0], s * WSP_X[1]))
        xi0, xi1 = sorted((s * WSP_X[0], s * (WSP_X[0] + WSP_T)))
        wsp = box(x0, x1, -19, 19, WSP_Z[0], WSP_Z[0] + WSP_T).union(box(xi0, xi1, -19, 19, *WSP_Z))
        c.append(Czesc(f"wspornik_stopki_{s:+d}", wsp, "lightsteelblue", "rama"))
    # podkładki pod wszystkimi stopkami (dolne 3 mm talerza)
    for cz in list(c):
        if cz.nazwa.startswith("stopka"):
            bb = cz.bryla.val().BoundingBox()
            xc, yc = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
            c.append(Czesc(f"podkladka_{cz.nazwa}", cyl_z(0, PODKLADKA_T, xc, yc, P.PODKLADKA_D / 2 + 0.5),
                           "red", "rama"))
    return c


def brama(ty):
    c = MB.brama(ty)
    tor = box(-P.TOR_X_L_DREWNO / 2, P.TOR_X_L_DREWNO / 2, ty + MB.TOR_Y[0], ty + MB.TOR_Y[1],
              MB.BELKA_ZC - P.TOR_X_WYS / 2, MB.BELKA_ZC + P.TOR_X_WYS / 2)
    c = [Czesc("tor_X_2080", tor, "gray70", "brama") if x.nazwa == "tor_X_2040" else x for x in c]
    return c


def wozek_x(tx, ty, tz, sonda_rozlozona=False):
    c = [x for x in MB.wozek_x(tx, ty, tz, sonda_rozlozona)
         if not x.nazwa.startswith(("kolo_X", "jarzmo_nakretki_X"))]
    by = ty - MB.FREZ_Y_OD_BELKI
    # jarzmo nakrętki X: w PR #17 przechodziło 2 mm nad rurą; tor 2080 jest wyższy (do Z 187,2),
    # więc jarzmo idzie nad torem i schodzi pionowo za nakrętką (wynik kontroli kolizji)
    zj = MB.BELKA_ZC + P.TOR_X_WYS / 2 + 2.0
    yn = by + MB.SRUBA_X_DY + 12
    jarzmo = box(tx - 15, tx + 15, by + MB.PX_Y[1], yn + P.GRUBOSC_PLYTY, zj, zj + P.GRUBOSC_PLYTY).union(
        box(tx - 15, tx + 15, yn, yn + P.GRUBOSC_PLYTY, JARZMO_Z0, zj))
    c.append(Czesc("jarzmo_nakretki_X", jarzmo, "steelblue", "wozek_x"))
    # 2 kątowniki 1,5" (z R4) łączą jarzmo: z tyłem płyty X (nad jarzmem) i w narożu poziomej/pionowej płytki
    yp, t, zt = by + MB.PX_Y[1], 3.2, zj + P.GRUBOSC_PLYTY
    k1 = box(tx - 15, tx + 15, yp, yp + t, zt, zt + KAT_JARZMA[1]).union(box(tx - 15, tx + 15, yp, yp + KAT_JARZMA[0], zt, zt + t))
    k2 = box(tx - 15, tx + 15, yn - t, yn, zj - KAT_JARZMA[1], zj).union(box(tx - 15, tx + 15, yn - KAT_JARZMA[0], yn, zj - t, zj))
    c.append(Czesc("katownik_jarzma_1", k1, "lightsteelblue", "wozek_x"))
    c.append(Czesc("katownik_jarzma_2", k2, "lightsteelblue", "wozek_x"))
    for dx in (-P.BAZA_KOL_X / 2, P.BAZA_KOL_X / 2):
        for z in (Z_KOLO_X_DOL, Z_KOLO_X_GORA):
            c.append(Czesc(f"kolo_X_{dx:+.0f}_{z:.0f}",
                           cyl_y(by + MB.TOR_YC - P.KOLO_W / 2, by + MB.TOR_YC + P.KOLO_W / 2, tx + dx, z, MB.KOLO_R),
                           "orange", "wozek_x"))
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
PARY_DOZWOLONE = MB.PARY_DOZWOLONE | {
    ("podkladka", "stopka"), ("wspornik_stopki", "szyna"), ("wspornik_stopki", "stopka_srodkowa"),
    ("gniazdo_GX16", "plyta_wozka_X"), ("frez", "material"), ("kolo", "tor_X_2080"),
    ("belka", "tor_X_2080"), ("krazek", "material"),
    ("katownik_jarzma", "jarzmo"), ("katownik_jarzma", "plyta_wozka_X"),
}


def _dozwolona(a, b):
    return any((a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x))
               for x, y in PARY_DOZWOLONE)


def kolizje(czesci, tol=1.0):
    wynik = []
    bb = {c.nazwa: c.bryla.val().BoundingBox() for c in czesci}
    for i, a in enumerate(czesci):
        for b in czesci[i + 1:]:
            if (a.grupa in ("rama", "material") and b.grupa in ("rama", "material")) or _dozwolona(a.nazwa, b.nazwa):
                continue
            A, B = bb[a.nazwa], bb[b.nazwa]
            if A.xmax < B.xmin or B.xmax < A.xmin or A.ymax < B.ymin or B.ymax < A.ymin or \
               A.zmax < B.zmin or B.zmax < A.zmin:
                continue
            try:
                v = a.bryla.intersect(b.bryla).val().Volume()
            except Exception:
                v = 0.0
            if v > tol:
                wynik.append((a.nazwa, b.nazwa, v))
    return wynik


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
                     + ("; ".join(f"{a}×{b} {v:.0f} mm³" for a, b, v in k) or "–") + " |")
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
        "wewnątrz ramy. Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) pominięte.\n\n"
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
