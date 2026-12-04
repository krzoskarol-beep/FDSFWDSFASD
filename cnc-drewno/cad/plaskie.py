"""Płaskie części wariantu do drewna: DXF, rysunki (PNG), szablony 1:1 (PDF), lista cięcia
(docs/08_lista_ciecia.md).  Uruchom (z katalogu cnc-drewno): python cad/plaskie.py

Funkcje rysujące i części niezmienione (płyty wózków Y, płyta narożna, wspornik i ramię sondy)
pochodzą z `../cnc-beton/cad/plaskie.py` (PR #17) – moduł jest wczytywany, nie kopiowany.
Tutaj są tylko części zmienione albo nowe, liczone z tych samych stałych co cad/model.py:
  - plyta_wozka_X_2080  – kółka na ściankach toru 2080 (± 50,6 mm od osi belki), gniazdo GX16,
                          otwory kątownika jarzma nad torem,
  - jarzmo_X_poziome / jarzmo_X_pionowe – jarzmo nakrętki X nad torem 2080,
  - wspornik_stopki_srodkowej – z kątownika 2"×2" (R4b; półki rozwinięte jako dwie płaskie części).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402  (model drewna; wczytuje model betonu jako model_beton)

MB, P = M.MB, M.P

# --- plaskie.py z PR #17: jego `import model` ma dostać model betonu, nie drewna
_zapis = sys.modules.get("model")
sys.modules["model"] = MB
_spec = importlib.util.spec_from_file_location("plaskie_beton", M.BETON / "cad" / "plaskie.py")
PB = importlib.util.module_from_spec(_spec)
sys.modules["plaskie_beton"] = PB
_spec.loader.exec_module(PB)
sys.modules["model"] = _zapis
_cad_b = str(M.BETON / "cad")
while _cad_b in sys.path:
    sys.path.remove(_cad_b)

Otwor, Czesc = PB.Otwor, PB.Czesc
OUT = M.ROOT / "cad" / "out"
DXF_DIR = M.ROOT / "cad" / "dxf"
IMG = M.ROOT / "docs" / "img"
AL = "Al 6061 1/4\""
KAT = "kątownik Al 1,5\"×1/8\" (R4)"
KAT2 = "kątownik Al 2\"×2\"×1/8\" (R4b)"


def plyta_wozka_x_2080() -> Czesc:
    w, h = P.PLYTA_X
    z0 = MB.PX_Z[0]
    c = Czesc("plyta_wozka_X_2080", w, h, 1, AL, os_x="X maszyny", os_y="Z",
              uwagi="widok od przodu (-Y). Zmiana względem PR #17: kółka na górnej i dolnej ściance toru 2080 "
                    f"(oś belki ± {P.TOR_X_WYS / 2 + P.KOLO_OS_OD_SCIANKI:.1f} mm), kątownik jarzma nad torem, "
                    "gniazdo GX16. Stół Z SFU1605 trasować z części.")
    for u in (w / 2 - P.BAZA_KOL_X / 2, w / 2 + P.BAZA_KOL_X / 2):
        c.otwory.append(Otwor(u, M.Z_KOLO_X_DOL - z0, 5.2, "kółko dolne, M5 + tulejka 6 mm"))
        c.otwory.append(Otwor(u, M.Z_KOLO_X_GORA - z0, 7.2, "kółko górne, tulejka mimośrodowa"))
    zt = MB.BELKA_ZC + P.TOR_X_WYS / 2 + 2.0 + P.GRUBOSC_PLYTY       # górna powierzchnia jarzma
    v_kat = zt + 3.2 + (M.KAT_JARZMA[1] - 3.2) / 2 - z0
    for du in (-8, 8):
        c.otwory.append(Otwor(w / 2 + du, v_kat, 4.5, "kątownik jarzma 1 (M4)"))
    c.otwory.append(Otwor(M.GX16_U, M.GX16_V, 16.2, "gniazdo GX16 (przelot Ø16)"))
    for du in (-20, 20):
        for dv in (-45, 45):
            c.otwory.append(Otwor(w / 2 + du, h / 2 + dv, 5.5, "stół Z – TRASUJ z części; M5 łeb stożkowy od tyłu (strona toru X) – fazować 90° do Ø11,6", trasuj=True))
    return c


def _geom_jarzma():
    zj = MB.BELKA_ZC + P.TOR_X_WYS / 2 + 2.0
    y0 = MB.PX_Y[1]                              # tył płyty X (względem osi belki)
    yn = MB.SRUBA_X_DY + 12                      # przód pionowej płytki
    return zj, y0, yn


def jarzmo_poziome() -> Czesc:
    zj, y0, yn = _geom_jarzma()
    L = yn + P.GRUBOSC_PLYTY - y0
    c = Czesc("jarzmo_X_poziome", L, 30, 1, AL, os_x="Y maszyny (0 = tył płyty X)", os_y="X maszyny",
              uwagi=f"leży {zj - MB.BELKA_ZC - P.TOR_X_WYS / 2:.0f} mm nad torem 2080; kątownik 1 przykręcony "
                    "od góry przy płycie X, kątownik 2 od spodu przy płytce pionowej")
    for v in (8, 22):
        c.otwory.append(Otwor(M.JARZMO_K1_DY, v, 4.5, "kątownik jarzma 1 (M4; nakrętka pod płytką – za torem, nad rurą)"))
        c.otwory.append(Otwor(L - P.GRUBOSC_PLYTY - M.JARZMO_K2_DY, v, 4.5, "kątownik jarzma 2 (M4)"))
    return c


def jarzmo_pionowe() -> Czesc:
    zj, y0, yn = _geom_jarzma()
    H = zj - M.JARZMO_Z0
    vs = MB.BELKA_ZC - M.JARZMO_Z0
    c = Czesc("jarzmo_X_pionowe", 30, H, 1, AL, os_x="X maszyny", os_y="Z (0 = dół płytki)",
              uwagi="płytka prostopadła do Y – kołnierz nakrętki (prostopadły do X) nie da się na niej osadzić; "
                    "nakrętka na kątowniku nakrętki X (rysunek katownik_nakretki_X, jak w ../cnc-beton) przykręconym "
                    "od przodu 2 × M5 (model 1:1)")
    for (dx, z) in MB.KNX_OTW:
        c.otwory.append(Otwor(15 + dx, z - M.JARZMO_Z0, 5.5, "kątownik nakrętki X (M5)"))
    v_kat = H - (M.KAT_JARZMA[1] - 3.2) / 2 - 3.2
    for u in (8, 22):
        c.otwory.append(Otwor(u, v_kat, 4.5, "kątownik jarzma 2 (M4, łeb od przodu)"))
    return c


def kat_jarzma() -> Czesc:
    a, b = M.KAT_JARZMA
    c = Czesc("katownik_jarzma", 30, a + b, 2, KAT, os_x="X maszyny", os_y="rozwinięcie półek",
              uwagi=f"odcinek 30 mm kątownika 1,5\"; półka pionowa przycięta do {b:g} mm. "
                    f"Rozwinięcie: v 0–{a:g} półka pozioma, v {a:g}–{a + b:g} pionowa (gięcie = krawędź kątownika)")
    for u in (8, 22):
        c.otwory.append(Otwor(u, a - M.JARZMO_K1_DY, 4.5, "M4 – półka pozioma (do jarzma poziomego)"))
        c.otwory.append(Otwor(u, a + 3.2 + (b - 3.2) / 2, 4.5, "M4 – półka pionowa"))
    return c


def wspornik_stopki() -> Czesc:
    lx = M.WSP_X[1] - M.WSP_X[0]
    hz = M.WSP_Z[1] - M.WSP_Z[0]
    c = Czesc("wspornik_stopki_srodkowej", 38.1, lx + hz, 2, KAT2, os_x="Y maszyny (19,05 = połowa szyny Y)",
              os_y="rozwinięcie półek",
              uwagi=f"odcinek 38 mm kątownika 2\"; półka pozioma przycięta do {lx:g} mm – pod szyną Y, na zewnątrz "
                    f"(stopka M10 w osi szyny), pionowa przycięta do {hz:g} mm na wewnętrznej ścianie szyny (rowek Z 65). "
                    f"v 0–{lx:g}: półka pozioma (v = 0 to wolna krawędź pod zewnętrzną ścianą szyny, |X| "
                    f"{M.WSP_X[1]:g}); v {lx:g}–{lx + hz:g}: półka pionowa (od spodu, Z {M.WSP_Z[0]:g}). "
                    "Trzpień stopki równo z górą półki: dolne kółka Y przejeżdżają 4 mm wyżej. Pion odsunięty od szyny "
                    f"o {M.WSP_DYST:g} mm 2 tulejkami Al Ø10 × {M.WSP_DYST:g} (model 1:1: koniec śruby dolnego kółka Y).")
    c.otwory.append(Otwor(19.05, M.WSP_X[1] - M.STOPKA_SR_X, 8.5,
                          "gwint M10 w półce (trzyma stopkę przy podnoszeniu ramy) + kontra pod półką (przenosi nacisk)"))
    for du in (-10, 10):
        c.otwory.append(Otwor(19.05 + du, lx + (65.0 - M.WSP_Z[0]), 5.5, "M5 + nakrętka T, rowek Z 65"))
    return c


CZESCI = [plyta_wozka_x_2080(), jarzmo_poziome(), jarzmo_pionowe(), kat_jarzma(), wspornik_stopki(),
          PB.plyta_wozka_y("R"), PB.plyta_wozka_y("L"), PB.plyta_narozna(), PB.katownik_nakretki_Y(),
          PB.katownik_nakretki_X(), PB.wspornik_krancowki_X(), PB.podkladka_krancowki_Y()]
CZESCI_OPCJA_MAPA = [PB.wspornik_sondy(), PB.ramie_sondy()]
ZE_ZRODLA = {"plyta_wozka_Y_R", "plyta_wozka_Y_L", "plyta_narozna", "wspornik_sondy", "ramie_sondy",
             "katownik_nakretki_Y", "katownik_nakretki_X", "wspornik_krancowki_X", "podkladka_krancowki_Y"}


def lista_ciecia() -> str:
    kerf = 3.0
    profile = [("szyna Y 2040", P.SZYNA_Y_L, 2), ("poprzeczka 2040", P.POPRZECZKA_L, 2)]
    sztaby = []
    for nazwa, L, n in sorted(profile, key=lambda p: -p[1]):
        for _ in range(n):
            for s in sztaby:
                if sum(x[1] + kerf for x in s) + L <= 1000:
                    s.append((nazwa, L))
                    break
            else:
                sztaby.append([(nazwa, L)])
    L_y = MB.SRUBA_Y_L                    # z modelu: od sprzęgła do tylnego KP08
    assert abs(P.SRUBA_Y_L - L_y) < 1.0, f"parametry.SRUBA_Y_L {P.SRUBA_Y_L} ≠ model {L_y}"
    L_x = MB.SRUBA_X_L                    # z modelu 1:1
    assert abs(P.SRUBA_X_L - L_x) < 1.0, f"parametry.SRUBA_X_L {P.SRUBA_X_L} ≠ model {L_x}"
    L_pret = 2 * (MB.PY_X_IN + P.GRUBOSC_PLYTY) + 2 * 12
    T = ["# 08. Lista cięcia i wiercenia – wariant do drewna (generowana: `python cad/plaskie.py`)", "",
         "Części niezmienione względem PR #17 mają te same rysunki co w `../cnc-beton` (tu wygenerowane "
         "ponownie, żeby komplet był w jednym miejscu).", "",
         "## Profile i pręty", "",
         "| element | materiał | długość [mm] | szt. | obróbka | zmiana vs PR #17 |", "|---|---|---:|---:|---|---|",
         f"| szyna Y | 2040 V-slot | {P.SZYNA_Y_L:.0f} | 2 | końce gwintować M5; planować do 90° | bez zmian |",
         f"| poprzeczka | 2040 V-slot | {P.POPRZECZKA_L:.0f} | 2 | jw. | bez zmian |",
         f"| tor X | **2080** V-slot | {P.TOR_X_L_DREWNO:.0f} | 1 | 6× Ø5,5 przez rdzeń w osi rowka (rząd w osi "
         "belki), rozstaw 110 mm od środka | 2080 × 620 zamiast 2040 × 660 |",
         f"| belka | rura stal 1\"×2\"×14 ga | {P.BELKA_L:.1f} | 1 | końce prostopadle ±0,1 mm; 6× Ø7,0 pod "
         "nitonakrętki M5 współosiowo z torem | bez zmian |",
         f"| pręty ściągające | M8 ocynk | {L_pret:.0f} | 2 | + 4 nakrętki, 4 podkładki | bez zmian |",
         f"| śruba Y | Tr8x8 | {L_y:.0f} | 2 | czop Ø8 pod KP08 i sprzęgło (12 mm w sprzęgle) | jak PR #17 (model 1:1) |",
         f"| śruba X | Tr8x8 | {L_x:.0f} | 1 | z pręta 800 mm; sprzęgło wewnątrz prawej płyty | jak PR #17 (model 1:1) |",
         "| kątownik jarzma | kątownik Al 1,5\" | 30 | 2 | półka pionowa przyciąć do 25 mm | nowe |",
         f"| wspornik stopki | kątownik Al 2\"×2\" (R4b) | 38 | 2 | półkę poziomą przyciąć do "
         f"{M.WSP_X[1] - M.WSP_X[0]:.1f} mm, pionową do {M.WSP_Z[1] - M.WSP_Z[0]:.0f} mm; stopka pod osią szyny Y "
         "(test kolizji w Blenderze) | zmienione |", "",
         "### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)", ""]
    for k, s in enumerate(sztaby, 1):
        reszta = 1000 - sum(x[1] + kerf for x in s)
        T.append(f"- sztaba {k}: " + " + ".join(f"{n} {L:.0f}" for n, L in s) + f" → reszta {reszta:.0f} mm")
    T += ["", f"Potrzeba sztab 2040: **{len(sztaby)}** z 5 w zestawie R1 (piąta – zapas). "
          f"Tor 2080: 1 sztaba 1000 mm → {P.TOR_X_L_DREWNO:.0f} mm + reszta {1000 - P.TOR_X_L_DREWNO - kerf:.0f} mm.",
          "", "## Płyty i kątowniki", "",
          "Rysunki: `docs/img/plaska_*.png`; DXF: `cad/dxf/*.dxf`; szablony 1:1: `cad/out/szablony_1do1.pdf`.", "",
          "| część | wymiar [mm] | szt. | materiał | otwory (wiercone) | trasowane z części | źródło |",
          "|---|---|---:|---|---:|---:|---|"]
    for c in CZESCI + CZESCI_OPCJA_MAPA:
        zr = "PR #17 bez zmian" if c.nazwa in ZE_ZRODLA else "nowa / zmieniona"
        if c in CZESCI_OPCJA_MAPA:
            zr += " (tylko opcja: mapa)"
        T.append(f"| {c.nazwa} | {c.w:g} × {c.h:g} | {c.szt} | {c.material} | "
                 f"{sum(not o.trasuj for o in c.otwory)} | {sum(o.trasuj for o in c.otwory)} | {zr} |")
    pole = sum(c.w * c.h * c.szt for c in CZESCI + CZESCI_OPCJA_MAPA if c.material == AL)
    T += ["", f"Płyty Al 1/4\": łącznie {pole / 100:.0f} cm² – 2 arkusze 12\"×12\" (2 × 929 cm²) z R3 wystarczają: "
          "arkusz 1 – płyty wózków Y i X; arkusz 2 – 4 płyty narożne, jarzmo, (opcja) wspornik i ramię sondy.", "",
          "Wiercenie: nakiełek przez przyklejony szablon 1:1, wiertło Ø3 na wiertarce stołowej, potem docelowe. "
          "Ø7,2 (tulejki mimośrodowe) i Ø10 – wiertło o 0,1 mm mniejsze + rozwiertak. Gniazdo GX16: wiertło "
          "stopniowe do Ø16.", ""]
    return "\n".join(T)


def main():
    for d in (OUT, DXF_DIR, IMG):
        d.mkdir(parents=True, exist_ok=True)
    wszystkie = CZESCI + CZESCI_OPCJA_MAPA
    bledy = [b for c in wszystkie for b in PB.sprawdz(c)]
    for c in wszystkie:
        doc = PB.dxf(c, DXF_DIR / f"{c.nazwa}.dxf")
        PB.png(doc, c, IMG / f"plaska_{c.nazwa}.png")
    PB.szablony_pdf(wszystkie, OUT / "szablony_1do1.pdf")
    (M.ROOT / "docs" / "08_lista_ciecia.md").write_text(lista_ciecia(), encoding="utf-8")
    for b in bledy:
        print("BŁĄD:", b)
    print(f"DXF: {len(wszystkie)} części -> {DXF_DIR}; rysunki -> {IMG}; szablony -> {OUT / 'szablony_1do1.pdf'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
