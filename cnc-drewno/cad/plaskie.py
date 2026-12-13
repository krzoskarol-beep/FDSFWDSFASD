"""Płaskie części wariantu do drewna: DXF do cięcia, rysunki z wymiarami (PDF/PNG), szablony 1:1 (PDF), lista
cięcia (docs/08_lista_ciecia.md).  Uruchom (z katalogu cnc-drewno): python cad/plaskie.py

Od rewizji K1/W7 baza betonowa ma tor X 2080, stopki środkowe i blok nakrętki antyluzowej – wszystkie płaskie części
pochodzą z `../cnc-beton/cad/plaskie.py` (moduł wczytywany, nie kopiowany; wymiary z `../cnc-beton/geometria.py`).
Tutaj jedyna zmiana: płyta wózka X ma dodatkowo gniazdo czujnika GX16 (płytka dotykowa / krążek).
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
    """Płyta wózka X z betonu + przelot Ø16,2 gniazda GX16 (nazwa jak w modelu: plyta_wozka_X)."""
    c = PB.plyta_wozka_x()
    c.uwagi += ". Wariant drewno: gniazdo czujnika GX16 (przelot Ø16,2, wiertło stopniowe)"
    c.otwory.append(Otwor(M.GX16_U, M.GX16_V, 16.2, "gniazdo GX16 (przelot Ø16)"))
    return c


CZESCI = [plyta_wozka_x_2080() if c.nazwa == "plyta_wozka_X" else c for c in PB.CZESCI
          if c.nazwa not in ("wspornik_sondy", "ramie_sondy")]
CZESCI_OPCJA_MAPA = [c for c in PB.CZESCI if c.nazwa in ("wspornik_sondy", "ramie_sondy")]
ZE_ZRODLA = {c.nazwa for c in PB.CZESCI} - {"plyta_wozka_X"}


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
         "Wszystkie płaskie części są wspólne z `../cnc-beton` (jedno źródło wymiarów: `../cnc-beton/geometria.py`); "
         "tu wygenerowane ponownie, żeby komplet był w jednym miejscu. Jedyna różnica: gniazdo GX16 w płycie wózka X. "
         "Pliki: DXF do cięcia `cad/dxf/*.dxf` (obrys + otwory), rysunki z wymiarami `cad/out/rysunki_wymiary.pdf`, "
         "szablony 1:1 `cad/out/szablony_1do1.pdf`.", "",
         "## Profile i pręty", "",
         "| element | materiał | długość [mm] | szt. | obróbka | zmiana vs PR #17 |", "|---|---|---:|---:|---|---|",
         f"| szyna Y | 2040 V-slot | {P.SZYNA_Y_L:.0f} | 2 | końce gwintować M5; planować do 90° | bez zmian |",
         f"| poprzeczka | 2040 V-slot | {P.POPRZECZKA_L:.0f} | 2 | jw. | bez zmian |",
         f"| tor X | **2080** V-slot | {P.TOR_X_L:.0f} | 1 | 6× Ø5,5 przez rdzeń w osi rowka (rząd w osi "
         "belki), rozstaw 110 mm od środka | 2080 × 620 zamiast 2040 × 660 |",
         f"| belka | rura stal 1\"×2\"×14 ga | {P.BELKA_L:.1f} | 1 | końce prostopadle ±0,1 mm; 6× Ø7,0 pod "
         "nitonakrętki M5 współosiowo z torem | bez zmian |",
         f"| pręty ściągające | M8 ocynk | {L_pret:.0f} | 2 | + 4 nakrętki, 4 podkładki | bez zmian |",
         f"| śruba Y | Tr8x8 | {L_y:.0f} | 2 | czop Ø8 pod KP08 i sprzęgło (12 mm w sprzęgle) | jak PR #17 (model 1:1) |",
         f"| śruba X | Tr8x8 | {L_x:.0f} | 1 | z pręta 800 mm; sprzęgło wewnątrz prawej płyty | jak PR #17 (model 1:1) |",
         f"| wspornik stopki | kątownik Al 2\"×2\" (R4b) | {MB.WSP_L:.0f} | 2 | półkę poziomą przyciąć do "
         f"{MB.WSP_X[1] - MB.WSP_X[0]:.1f} mm, pionową do {MB.WSP_Z[1] - MB.WSP_Z[0]:.0f} mm; stopka pod osią szyny Y "
         "| od K1 także w bazie |",
         f"| kątownik nakrętki Y | kątownik Al 2\"×2\" (R4b) | {MB.KNY_L:.0f} | 2 | otwory podłużne wg rysunku | "
         "blok nakrętki (W7) – jak baza |", "",
         "### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)", ""]
    for k, s in enumerate(sztaby, 1):
        reszta = 1000 - sum(x[1] + kerf for x in s)
        T.append(f"- sztaba {k}: " + " + ".join(f"{n} {L:.0f}" for n, L in s) + f" → reszta {reszta:.0f} mm")
    T += ["", f"Potrzeba sztab 2040: **{len(sztaby)}** z 5 w zestawie R1 (piąta – zapas). "
          f"Tor 2080: 1 sztaba 1000 mm → {P.TOR_X_L:.0f} mm + reszta {1000 - P.TOR_X_L - kerf:.0f} mm.",
          "", "## Płyty i kątowniki", "",
          "Rysunki: `docs/img/plaska_*.png`; DXF: `cad/dxf/*.dxf`; szablony 1:1: `cad/out/szablony_1do1.pdf`.", "",
          "| część | wymiar [mm] | szt. | materiał | otwory (wiercone) | trasowane z części | źródło |",
          "|---|---|---:|---|---:|---:|---|"]
    for c in CZESCI + CZESCI_OPCJA_MAPA:
        zr = "jak beton" if c.nazwa in ZE_ZRODLA else "beton + gniazdo GX16"
        if c in CZESCI_OPCJA_MAPA:
            zr += " (tylko opcja: mapa)"
        T.append(f"| {c.nazwa} | {c.w:g} × {c.h:g} | {c.szt} | {c.material} | "
                 f"{sum(not o.trasuj for o in c.otwory)} | {sum(o.trasuj for o in c.otwory)} | {zr} |")
    pole = sum(c.w * c.h * c.szt for c in CZESCI + CZESCI_OPCJA_MAPA if c.material == AL)
    T += ["", f"Płyty Al 1/4\": łącznie {pole / 100:.0f} cm² – 2 arkusze 12\"×12\" (2 × 929 cm²) z R3 wystarczają: "
          "arkusz 1 – płyty wózków Y i X; arkusz 2 – 4 płyty narożne, jarzmo, (opcja) wspornik i ramię sondy.", "",
          "## Kontrola DFM", "", PB.dfm_raport(CZESCI + CZESCI_OPCJA_MAPA), "",
          "Wiercenie: nakiełek przez przyklejony szablon 1:1, wiertło Ø3 na wiertarce stołowej, potem docelowe. "
          "Ø7,2 (tulejki mimośrodowe) i Ø10 – wiertło o 0,1 mm mniejsze + rozwiertak. Gniazdo GX16: wiertło "
          "stopniowe do Ø16.", ""]
    return "\n".join(T)


def main():
    for d in (OUT, DXF_DIR, IMG):
        d.mkdir(parents=True, exist_ok=True)
    wszystkie = CZESCI + CZESCI_OPCJA_MAPA
    bledy = [b for c in wszystkie for b in PB.sprawdz(c)]
    PB.zapisz(wszystkie, DXF_DIR, IMG, OUT)
    (M.ROOT / "docs" / "08_lista_ciecia.md").write_text(lista_ciecia(), encoding="utf-8")
    for b in bledy:
        print("BŁĄD DFM:", b)
    print(f"DXF do cięcia: {len(wszystkie)} części -> {DXF_DIR}; rysunki -> {OUT / 'rysunki_wymiary.pdf'}; "
          f"szablony -> {OUT / 'szablony_1do1.pdf'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
