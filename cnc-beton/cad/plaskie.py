"""Płaskie części: DXF DO CIĘCIA (tylko obrys + otwory, cad/dxf/), rysunki z wymiarami i tolerancjami
(PDF cad/out/rysunki_wymiary.pdf i PNG docs/img/plaska_*.png), szablony wiercenia 1:1 (PDF), kontrola DFM
i lista cięcia/wiercenia (docs/08_lista_ciecia.md).

Wszystkie położenia otworów liczone z tych samych stałych co model 3D (cad/model.py),
więc zmiana parametru odświeża DXF, rysunek i model naraz.  Uruchom: python cad/plaskie.py

Konwencja: początek (0,0) w lewym dolnym narożniku części; materiał 6061 1/4" (6,35 mm).
Otwory oznaczone „TRASUJ” mają położenie zależne od dostarczonej części kupnej –
w DXF są tylko na warstwie TRASOWANIE (nie cięte), wierci się je po przyłożeniu części.
"""
from __future__ import annotations

import sys
import math
from dataclasses import dataclass, field
from pathlib import Path

import ezdxf
import matplotlib

# stałe metadane DXF ($TDCREATE, $TDUPDATE, $VERSIONGUID, $FINGERPRINTGUID) – te same pliki przy każdym przebiegu
ezdxf.options.write_fixed_meta_data_for_testing = True
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from ezdxf.addons.drawing import Frontend, RenderContext  # noqa: E402
from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration  # noqa: E402
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

P = M.P
OUT = M.ROOT / "cad" / "out"
DXF_DIR = M.ROOT / "cad" / "dxf"
IMG = M.ROOT / "docs" / "img"


@dataclass
class Otwor:
    x: float
    y: float
    d: float
    opis: str
    trasuj: bool = False
    dl: float = 0.0          # otwór podłużny: rozstaw środków łuków [mm] (0 = okrągły)
    kier: str = "u"          # kierunek otworu podłużnego: "u" (poziomo na rysunku) albo "v"

    def koniec(self, k):
        """Środek łuku k = -1/+1 (dla okrągłego: środek otworu)."""
        h = k * self.dl / 2
        return (self.x + h, self.y) if self.kier == "u" else (self.x, self.y + h)


@dataclass
class Czesc:
    nazwa: str
    w: float
    h: float
    szt: int
    material: str
    otwory: list = field(default_factory=list)
    uwagi: str = ""
    os_x: str = "X"
    os_y: str = "Y"


AL = "Al 6061 1/4\""
KAT = "kątownik Al 1,5\"×1/8\" (R4)"
KAT2 = "kątownik Al 2\"×2\"×1/8\" (R4b)"
F = M.FASOLKA


def plyta_wozka_y(strona: str, prowadniki: bool = False) -> Czesc:
    """prowadniki – otwory prowadników kablowych (tylko beton; ../cnc-drewno bierze płytę z CZESCI bez nich)."""
    w, h = P.PLYTA_Y
    z0 = M.PY_Z[0]
    c = Czesc(f"plyta_wozka_Y_{strona}", w, h, 1, AL,
              uwagi="widok od strony -X; u = Y maszyny (lewa krawędź = PRZÓD, -Y), v = Z od dołu płyty. "
                    f"Szerokość {w:g} (było 150 – przegląd W1: prześwit do tylnej poprzeczki przy Y max)",
              os_x="Y maszyny (przód z lewej)", os_y="Z")
    for u in (w / 2 - P.BAZA_KOL_Y / 2, w / 2 + P.BAZA_KOL_Y / 2):
        c.otwory.append(Otwor(u, M.Z_KOLO_DOL - z0, 5.2, "kółko dolne, M5 ISO 7380 (łeb grzybkowy) + tulejka 6 mm"))
        c.otwory.append(Otwor(u, M.Z_KOLO_GORA - z0, 7.2, "kółko górne, tulejka mimośrodowa (docisk)"))
    for s in (-1, 1):
        c.otwory.append(Otwor(w / 2, M.BELKA_ZC + s * M.PRET_DZ - z0, 8.5, "pręt M8 ściągający belkę"))
    for (dy, z) in M.KNY_OTW:
        c.otwory.append(Otwor(w / 2 + dy, z - z0, 5.5, "kątownik nakrętki Y (M5 ISO 10642 od wewnątrz – fazować 90° do Ø11,6)"))
    for (dy, z) in M.KRANC_Y_OTW:
        c.otwory.append(Otwor(w / 2 + dy, z - z0, 2.5, "krańcówka Y – gwint M3 (wiertło 2,5)"))
    u_s, v_s = w / 2 + M.SRUBA_X_DY, M.BELKA_ZC - z0
    if strona == "R":
        c.otwory.append(Otwor(u_s, v_s, 22.5, "silnik X – piasta NEMA17"))
        for du in (-15.5, 15.5):
            for dv in (-15.5, 15.5):
                c.otwory.append(Otwor(u_s + du, v_s + dv, 3.4, "silnik X – M3 łeb stożkowy od wewnątrz (fazować 90° do Ø6,7)"))
        for z in M.KRANC_X_WSP[1]:
            c.otwory.append(Otwor(w / 2 + M.KRANC_X_WSP[0], z - z0, 2.5, "wspornik krańcówki X – gwint M3 (wiertło 2,5)"))
    else:
        c.otwory.append(Otwor(u_s, v_s, 12.0, "KFL08 – przelot wałka"))
        for dv in (-24.0, 24.0):
            c.otwory.append(Otwor(u_s, v_s + dv, 5.5, "KFL08 – M5 (rozstaw 48 – SPRAWDŹ z łożyskiem)"))
    if prowadniki:
        dy, z = M.KAT_KORYTKA_OTW
        c.otwory.append(Otwor(w / 2 + dy, z - z0, 5.5, "kątownik narożny korytka X (R9) – M5"))
        if strona == "R":
            for (dy, z) in M.WSP_PY_OTW:
                c.otwory.append(Otwor(w / 2 + dy, z - z0, 5.5, "wspornik prowadnika Y – M5"))
    return c


def _v_kat_k1():
    zt = M.JARZMO_ZJ + P.GRUBOSC_PLYTY                   # górna powierzchnia płytki poziomej jarzma
    return zt + M.KAT_T + (M.KAT_K1[1] - M.KAT_T) / 2      # Z śrub M4 kątownika k1 w płycie X


def plyta_wozka_x() -> Czesc:
    w, h = P.PLYTA_X
    z0 = M.PX_Z[0]
    c = Czesc("plyta_wozka_X", w, h, 1, AL, os_x="X maszyny", os_y="Z",
              uwagi="widok od przodu (-Y). Kółka na górnej i dolnej ściance toru 2080 (oś belki ± "
                    f"{P.TOR_X_WYS / 2 + P.KOLO_OS_OD_SCIANKI:.1f} mm), kątownik k1 jarzma nad torem. Stół Z SFU1605 "
                    "trasować z części (różne wykonania)")
    for u in (w / 2 - P.BAZA_KOL_X / 2, w / 2 + P.BAZA_KOL_X / 2):
        c.otwory.append(Otwor(u, M.Z_KOLO_X_DOL - z0, 5.2, "kółko dolne, M5 + tulejka 6 mm"))
        c.otwory.append(Otwor(u, M.Z_KOLO_X_GORA - z0, 7.2, "kółko górne, tulejka mimośrodowa"))
    for du in (-7, 7):
        c.otwory.append(Otwor(w / 2 + du, _v_kat_k1() - z0, 4.5, "kątownik jarzma k1 (M4)"))
    for du in (-20, 20):
        for dv in (-45, 45):
            c.otwory.append(Otwor(w / 2 + du, h / 2 + dv, 5.5, "stół Z – TRASUJ z części; M5 łeb stożkowy od tyłu (strona toru X) – fazować 90° do Ø11,6", trasuj=True))
    return c


def plyta_narozna() -> Czesc:
    w, h = P.PLYTA_NAROZNA
    x0 = M.RAIL_X - 20
    y0 = M.POP_Y - P.NAROZNA_WEWN            # wewn. krawędź w licu poprzeczki (koło Y przy Y max)
    c = Czesc("plyta_narozna", w, h, 4, AL, os_x="|X| od osi ramy", os_y="|Y| od osi ramy",
              uwagi="ta sama płyta na 4 narożnikach (po lewej stronie odwrócona); "
                    "u rośnie na zewnątrz w X, v na zewnątrz w Y")
    for dy in (-10, 10):
        c.otwory.append(Otwor(325 - x0, M.POP_Y + dy - y0, 5.5, "poprzeczka 2040 – M5 + nakrętka T"))
    for dx in (-21, 21):
        c.otwory.append(Otwor(M.SRUBA_Y_X + dx - x0, M.KP08_Y - y0, 5.5, "KP08 – M5 (rozstaw 42)"))
    c.otwory.append(Otwor(M.STOPKA_X - x0, M.POP_Y + M.STOPKA_DY - y0, 10.5, "stopka M10 + nakrętka kontrująca"))
    for dx in (-12, 12):
        c.otwory.append(Otwor(M.SRUBA_Y_X + dx - x0, h - 8, 5.5, "uchwyt silnika Y (tylko przód) – TRASUJ",
                              trasuj=True))
    return c


def wspornik_sondy() -> Czesc:
    c = Czesc("wspornik_sondy", 60, 100, 1, AL, os_x="Y maszyny", os_y="Z",
              uwagi="przykręcany do obejmy frezarki od strony +X; oś obrotu ramienia = X")
    piv = (30, 80)
    c.otwory += [Otwor(*piv, 6.0, "oś Ø6 (wcisk + klej)"),
                 Otwor(piv[0], piv[1] - 15, 6.8, "zatrzask kulkowy M8 – gwint M8 (wiertło 6,8)"),
                 Otwor(10, 10, 5.5, "mocowanie do obejmy – TRASUJ", trasuj=True),
                 Otwor(50, 10, 5.5, "mocowanie do obejmy – TRASUJ", trasuj=True)]
    for (x, y, n) in ((8, 50, "S_dep"), (52, 95, "S_stow")):
        c.otwory += [Otwor(x, y, 2.2, f"łącznik {n} M2"), Otwor(x, y - 9.5 if n == "S_dep" else y,
                                                                 2.2, f"łącznik {n} M2")]
    c.otwory[-1] = Otwor(52 - 9.5, 95, 2.2, "łącznik S_stow M2")
    return c


def ramie_sondy() -> Czesc:
    c = Czesc("ramie_sondy", 120, 40, 1, AL, os_x="wzdłuż ramienia", os_y="",
              uwagi="ramię wisi pionowo (sonda rozłożona) lub poziomo do przodu (schowana)")
    c.otwory += [Otwor(20, 20, 10.0, "tulejka brąz 6x10x10 (wcisk)"),
                 Otwor(35, 20, 3.0, "gniazdo zatrzasku – rozłożona (nakiełek 90°, gł. 1 mm)"),
                 Otwor(20, 35, 3.0, "gniazdo zatrzasku – schowana (nakiełek 90°, gł. 1 mm)"),
                 Otwor(105, 12, 4.5, "blok trzpienia M4"), Otwor(105, 28, 4.5, "blok trzpienia M4")]
    return c


# ------------------------------------------------------------------ jarzmo nakrętki X (tor 2080, blok nakrętki – W7)
def _geom_jarzma():
    """(spód płytki poziomej Z, tył płyty X (Y − oś belki), przód płytki pionowej (Y − oś belki))."""
    return M.JARZMO_ZJ, M.PX_Y[1], M.JARZMO_YN


def jarzmo_X_poziome() -> Czesc:
    zj, y0, yn = _geom_jarzma()
    L = yn + P.GRUBOSC_PLYTY - y0
    c = Czesc("jarzmo_X_poziome", L, 30, 1, AL, os_x="Y maszyny (0 = tył płyty X)", os_y="X maszyny",
              uwagi=f"leży {zj - M.TOR_Z[1]:.0f} mm nad torem 2080; kątownik k1 od góry przy płycie X, k2 od spodu przy "
                    f"płytce pionowej. Otwory k2 podłużne ±{F:g} mm wzdłuż Y: ustawienie bloku nakrętki X współosiowo ze "
                    "śrubą (oś bloku 6 mm od czoła płytki pionowej)")
    for v in (8, 22):
        c.otwory.append(Otwor(M.JARZMO_K1_DY, v, 4.5, "kątownik k1 (M4; nakrętka pod płytką – za torem, nad rurą)"))
        c.otwory.append(Otwor(L - P.GRUBOSC_PLYTY - M.JARZMO_K2_DY, v, 4.5, "kątownik k2 (M4) – podłużny", dl=2 * F,
                              kier="u"))
    return c


def _v_k2_pion():
    """Z śrub M4 k2 w płytce pionowej (środek przyciętej półki pionowej k2, pod płytką poziomą)."""
    return M.JARZMO_ZJ - M.KAT_T - (M.KAT_K2[1] - M.KAT_T) / 2


def jarzmo_X_pionowe() -> Czesc:
    zj, y0, yn = _geom_jarzma()
    H = zj - M.JARZMO_Z0
    c = Czesc("jarzmo_X_pionowe", 30, H, 1, AL, os_x="X maszyny (15 = oś wózka X)",
              os_y=f"Z (0 = dół płytki, Z {M.JARZMO_Z0:.1f})",
              uwagi="płytka za blokiem nakrętki X (prostopadła do Y): blok przykręcony od przodu 2 × M5 przez otwory "
                    f"podłużne pionowe ±{F:g} mm (ustawienie osi bloku na wysokości śruby), nakrętki M5 w gniazdach "
                    "bloku; kątownik k2 od przodu pod płytką poziomą")
    for (dx, z) in M.KNX_OTW:
        c.otwory.append(Otwor(15 + dx, z - M.JARZMO_Z0, 5.5, "blok nakrętki X (M5) – podłużny", dl=2 * F, kier="v"))
    for u in (8, 22):
        c.otwory.append(Otwor(u, _v_k2_pion() - M.JARZMO_Z0, 4.5, "kątownik k2 (M4, łeb od przodu)"))
    return c


def _katownik(nazwa, a, b, dl, szt, uwagi, opis_a, opis_b, material=KAT):
    return Czesc(nazwa, dl, a + b, szt, material, os_x="długość odcinka", os_y="rozwinięcie półek",
                 uwagi=f"{uwagi}. Rozwinięcie: v 0–{a:g} półka {opis_a} (v = 0 wolna krawędź), v {a:g}–{a + b:g} "
                       f"półka {opis_b} (v = {a:g} = gięcie, krawędź zewnętrzna)")


def katownik_jarzma_k1() -> Czesc:
    ka, kb = M.KAT_K1
    c = _katownik("katownik_jarzma_k1", ka, kb, 30, 1, f"odcinek 30 mm, półka pionowa przycięta do {kb:g} mm; "
                  "pozioma na płytce poziomej jarzma, pionowa na tylnej ścianie płyty X", "pozioma", "pionowa")
    zt = M.JARZMO_ZJ + P.GRUBOSC_PLYTY
    for du in (-7, 7):
        c.otwory.append(Otwor(15 + du, ka - M.JARZMO_K1_DY, 4.5, "M4 → płytka pozioma"))
        c.otwory.append(Otwor(15 + du, ka + (_v_kat_k1() - zt), 4.5, "M4 → płyta X"))
    return c


def katownik_jarzma_k2() -> Czesc:
    ka, kb = M.KAT_K2
    c = _katownik("katownik_jarzma_k2", ka, kb, 30, 1, f"odcinek 30 mm, półka pozioma przycięta do {ka:g} mm, pionowa do "
                  f"{kb:g} mm; pozioma pod płytką poziomą jarzma, pionowa na przedniej ścianie płytki pionowej (nad "
                  "blokiem nakrętki X)", "pozioma", "pionowa")
    for u in (8, 22):
        c.otwory.append(Otwor(u, ka - M.JARZMO_K2_DY, 4.5, "M4 → płytka pozioma"))
        c.otwory.append(Otwor(u, ka + (M.JARZMO_ZJ - _v_k2_pion()), 4.5, "M4 → płytka pionowa"))
    return c


def katownik_nakretki_Y() -> Czesc:
    a = M.KAT2_A
    x_out = M.PY_X_IN + P.GRUBOSC_PLYTY
    y0 = M.KNY_DY - M.KNY_L / 2                           # początek odcinka (Y − oś belki)
    c = _katownik("katownik_nakretki_Y", a, a, M.KNY_L, 2, f"odcinek {M.KNY_L:g} mm kątownika 2\"; półka A pionowo na "
                  "zewnętrznej ścianie płyty wózka Y (2 × M5 ISO 10642 od wewnątrz płyty, otwory podłużne pionowe – "
                  "wysokość osi bloku), półka B pozioma NAD śrubą Y, blok nakrętki pod nią (2 × M5 × 16 od góry, "
                  "nakrętki M5 w gniazdach bloku; otwory podłużne w X – odległość osi od płyty). Lewy = lustrzany",
                  "A (na płycie, pionowa)", "B (pozioma, blok pod spodem)", material=KAT2)
    for (dy, z) in M.KNY_OTW:
        c.otwory.append(Otwor(dy - y0, (M.KNY_Z0 + a) - z, 5.5, "M5 → płyta wózka Y – podłużny", dl=2 * F, kier="v"))
    yb = M.KNY_DY + M.BLOK_OTW[1]                         # otwory bloku (Y − oś belki)
    for s in (-1, 1):
        c.otwory.append(Otwor(yb - y0, a + (M.SRUBA_Y_X - x_out) + s * M.BLOK_OTW[0], 5.5,
                              "blok nakrętki Y (M5) – podłużny", dl=2 * F, kier="v"))
    return c


def wspornik_krancowki_X() -> Czesc:
    xk, zk = M.KRANC_X
    x0 = M.PY_X_IN
    la = x0 - 3.18 - xk                                    # pas wzdłuż X
    lb = 16.0                                              # stopa wzdłuż Y
    c = Czesc("wspornik_krancowki_X", 19.05, la + lb, 1, "pas 19 mm z półki kątownika R4 (1/8\"), gięty 90°",
              os_x="Z (0 = dół, Z %.1f)" % zk, os_y="rozwinięcie",
              uwagi=f"v 0–{la:.1f} pas (krańcówka X, v = 0 koniec przy krańcówce), gięcie, v {la:.1f}–{la + lb:.1f} stopa "
                    "na wewnętrznej ścianie prawej płyty wózka Y. Pas odciąć z półki kątownika R4 (piła/nożyce). Gięcie: "
                    "6061-T6 pęka przy promieniu < 2 t – giąć na trzpieniu Ø8 lub zrobić z dwóch kawałków + kątownik M3")
    for x in (5.15, 14.65):
        c.otwory.append(Otwor(7.0, x, 3.4, "krańcówka X (M3 + nakrętka)"))
    dy_w, zs_w = M.KRANC_X_WSP
    for z in zs_w:
        c.otwory.append(Otwor(z - zk, la + (dy_w - M.SRUBA_X_DY - 3.2), 3.4, "M3 → płyta wózka Y (R)"))
    return c


def podkladka_krancowki_Y() -> Czesc:
    yk, zk = M.KRANC_Y
    e = M.KRANC_Y_PODKL_WYS
    c = Czesc("podkladka_krancowki_Y", 10 + e, 20, 2, "ścinek płyty Al 6061 1/4\" (R3)",
              os_x="Y − oś belki − %.2f" % (yk - e),
              os_y="Z − %.1f" % zk,
              uwagi="pod krańcówką Y na zewnętrznej ścianie płyty wózka Y (Z %.0f–%.0f, nad kółkiem dolnym); 2 × M3 "
                    "przez krańcówkę i podkładkę w gwint płyty" % (zk, zk + 20))
    for (dy, z) in M.KRANC_Y_OTW:
        c.otwory.append(Otwor(dy - yk + e, z - zk, 3.4, "M3 → płyta wózka Y (gwint)"))
    return c


def zderzak_krancowki_Y() -> Czesc:
    w = M.ZDERZAK_Y_X[1] - M.ZDERZAK_Y_X[0]
    la = M.KP08_Y + 6.5 - M.ZDERZAK_Y_Y                      # półka pozioma na uchu KP08 (z grubością pionowej)
    lb = M.ZDERZAK_Y_Z[1] - M.ZDERZAK_Y_Z[0]
    c = _katownik("zderzak_krancowki_Y", la, lb, w, 2, f"odcinek {w:g} mm kątownika 1,5\" (półka pozioma przycięta do "
                  f"{la:.1f} mm): pozioma na uchu tylnego KP08 pod jego wewnętrzną śrubą M5 (śruba dłuższa o 3,2 mm), "
                  "pionowa przed KP08 – w nią trafia rolka krańcówki Y (Z ≈ 60)", "pozioma (na uchu KP08)",
                  "pionowa (cel rolki)")
    c.otwory.append(Otwor(w / 2, la - (M.KP08_Y - M.ZDERZAK_Y_Y), 5.5, "M5 → ucho KP08 i płyta narożna"))
    return c


def wspornik_stopki() -> Czesc:
    lx = M.WSP_X[1] - M.WSP_X[0]
    hz = M.WSP_Z[1] - M.WSP_Z[0]
    c = Czesc("wspornik_stopki_srodkowej", M.WSP_L, lx + hz, 2, KAT2, os_x="Y maszyny (19 = połowa szyny Y)",
              os_y="rozwinięcie półek",
              uwagi=f"odcinek {M.WSP_L:g} mm kątownika 2\"; półka pozioma przycięta do {lx:g} mm – pod szyną Y, na zewnątrz "
                    f"(stopka M10 w osi szyny), pionowa przycięta do {hz:g} mm na wewnętrznej ścianie szyny (rowek Z "
                    f"{M.WSP_OTW_Z:g}). v 0–{lx:g}: półka pozioma (v = 0 to wolna krawędź pod zewnętrzną ścianą szyny); "
                    f"v {lx:g}–{lx + hz:g}: półka pionowa. Trzpień stopki równo z górą półki: dolne kółka Y przejeżdżają "
                    f"4 mm wyżej. Pion odsunięty od szyny o {M.WSP_DYST:g} mm 2 tulejkami Al Ø10 × {M.WSP_DYST:g}")
    c.otwory.append(Otwor(M.WSP_L / 2, M.WSP_X[1] - M.STOPKA_SR_X, 8.5,
                          "gwint M10 w półce (trzyma stopkę przy podnoszeniu ramy) + kontra pod półką (przenosi nacisk)"))
    for du in (-10, 10):
        c.otwory.append(Otwor(M.WSP_L / 2 + du, lx + (M.WSP_OTW_Z - M.WSP_Z[0]), M.WSP_OTW_D,
                              "M3 + nakrętka T M3, rowek Z 65"))
    return c


def kotwa_katownik() -> Czesc:
    """Stopka kotwiąca (opcja P.STOPKI_KOTWIACE) – jak cad/model.py stopki_kotwiace i szczegoly.kotwa_katownik."""
    a, t, dl = M.KOTWA_A, M.KOTWA_T, P.KOTWA_L
    c = _katownik("kotwa_katownik", a, a, dl, 4,
                  f"stopka kotwiąca (OPCJA – tylko gdy zlecenie wymaga kotwienia), odcinek {dl:g} mm kątownika stalowego "
                  f"{a:g}×{a:g}×{t:g} S235 (R11), krawędzie stępić; półka pozioma na posadzce, pionowa na zewnętrznej "
                  f"ścianie poprzeczki (2 × M5 × 10 ISO 7380 + podkładka + nakrętka T w bocznym rowku, Z {M.KOTWA_Z_M5:g}); "
                  f"otwory podłużne pionowe ±{P.KOTWA_FASOLKA:g} mm = zakres regulacji stopek po zakotwieniu. Wiercenie stali: "
                  "wiertło HSS z chłodzeniem, fasolka = 2 otwory Ø5,5 + pilnik. Malować (posadzka bywa wilgotna)",
                  "pozioma (na posadzce, wkręt do betonu)", "pionowa (na poprzeczce)", material=f"kątownik stal S235 "
                  f"{a:g}×{a:g}×{t:g} (R11)")
    c.otwory.append(Otwor(dl / 2, a - (M.KOTWA_OTW_Y - M.KOTWA_Y0), P.KOTWA_OTW_D,
                          f"wkręt do betonu {P.KOTWA_WKRET[0]:g}×{P.KOTWA_WKRET[1]:g} (R12)"))
    for du in (-P.KOTWA_M5_DX, P.KOTWA_M5_DX):
        c.otwory.append(Otwor(dl / 2 + du, a + M.KOTWA_Z_M5, 5.5, "M5 + nakrętka T, boczny rowek poprzeczki – podłużny",
                              dl=2 * P.KOTWA_FASOLKA, kier="v"))
    return c


# ------------------------------------------------------------------ prowadniki kablowe (beton, P.PROWADNIKI, docs/12)
PLASK = "płaskownik Al 1,5\"×1/8\" (R14)"
KAT2_DL = "kątownik Al 2\"×2\"×1/8\"×36\" (R4c)"
GIECIE = ("wymiary od zewnętrznych krawędzi gięcia: ciąć z naddatkiem ~10 mm, giąć 90° w imadle (promień ≈ grubość), "
          "przyciąć na wymiar, otwory wiercić PO gięciu, trasując od zewnętrznej krawędzi gięcia")


def _jezyk_y(ruch):
    """X otworów języka złącza Y (abs.) i Y środka języka (ruchome: względem osi belki, stałe: abs.)."""
    m = M.PROW_Y_YM if ruch else M.PROW_Y_YF
    return [M.PROW_Y_XC - M.PROW_OTW_B, M.PROW_Y_XC + M.PROW_OTW_B], m - M.PROW_ZK - M.PROW_ZJ / 2


def wspornik_prowadnika_X() -> Czesc:
    x0, x1 = M.WSP_PX_X
    y0, y1 = M.WSP_PX_Y
    c = Czesc("wspornik_prowadnika_X", x1 - x0, y1 - y0, 1, AL, os_x="X − tx (oś frezu)", os_y="Y − oś belki − %.1f" % y0,
              uwagi="płytka na płytce poziomej jarzma (ścinek R3) pod złączem ruchomym łańcucha X; dociśnięta 2 śrubami "
                    "k2 jarzma (dłuższe o grubość płytki), złącze 2 × M4 ISO 7380 + nakrętka samokontrująca")
    for x in (-7.0, 7.0):                    # jak otwory k2 w płytce poziomej jarzma: podłużne ±FASOLKA wzdłuż Y
        c.otwory.append(Otwor(x - x0, M.JARZMO_YN - M.JARZMO_K2_DY - y0, 4.5, "śruba k2 jarzma M4 – podłużny",
                              dl=2 * F, kier="v"))
    u = M.PROW_X_XM + M.PROW_ZK + M.PROW_ZJ / 2 - x0
    for dy in (-M.PROW_OTW_B, M.PROW_OTW_B):
        c.otwory.append(Otwor(u, M.PROW_X_YC + dy - y0, 4.5, "złącze ruchome łańcucha X – M4 (rozstaw TRASUJ ze złącza)"))
    return c


def korytko_X() -> Czesc:
    a = b = M.KAT2_A
    x0, x1 = M.KORYTKO_X
    y1 = M.KORYTKO_Y[1]
    c = _katownik("korytko_X", a, b, x1 - x0, 1, f"korytko łańcucha X: odcinek {x1 - x0:g} mm kątownika 2\" (R4c), końce "
                  "2,1 mm od płyt wózków Y; półka pozioma pod łańcuchem (v = 0 – tylna wolna krawędź), pionowa z przodu, "
                  "2 kątowniki narożne R9 do płyt wózków Y", "pozioma (pod łańcuchem)", "pionowa (przód)",
                  material=KAT2_DL)
    u = M.PROW_X_XF + M.PROW_ZK + M.PROW_ZJ / 2 - x0
    for dy in (-M.PROW_OTW_B, M.PROW_OTW_B):
        c.otwory.append(Otwor(u, y1 - (M.PROW_X_YC + dy), 4.5, "złącze stałe łańcucha X – M4 (rozstaw TRASUJ ze złącza)"))
    for s in (-1, 1):
        c.otwory.append(Otwor(s * (M.PY_X_IN - 10.0) - x0, a + (M.KAT_KORYTKA_OTW[1] - M.KORYTKO_Z[0]), 5.5,
                              "kątownik narożny R9 – M5"))
    return c


def wspornik_prowadnika_Y_ruchomy() -> Czesc:
    t = M.PLASK[1]
    xo = M.PY_X_IN + P.GRUBOSC_PLYTY
    a, b = M.WSP_PY_ZG - M.WSP_PY_Z, M.WSP_PY_XK - xo
    y0 = M.WSP_PY_Y[0]
    c = Czesc("wspornik_prowadnika_Y_ruchomy", a + b, M.PLASK[0], 1, PLASK, os_x="rozwinięcie: u 0–%.1f pion (u = 0 "
              "góra), u %.1f = gięcie" % (a, a), os_y="Y − oś belki − (%.1f)" % y0,
              uwagi=f"płaskownik {M.PLASK[0]:g} × {t:g} gięty 90°: pion na zewnętrznej ścianie płyty wózka Y R (2 × M5 "
                    f"ISO 7380, nakrętki wewnątrz płyty nad szyną Y), ramię pod odcinkiem górnym łańcucha Y – na nim "
                    f"język złącza ruchomego (2 × M4). {GIECIE}")
    for (dy, z) in M.WSP_PY_OTW:
        c.otwory.append(Otwor(M.WSP_PY_ZG - z, dy - y0, 5.5, "M5 → płyta wózka Y R"))
    xs, yj = _jezyk_y(True)
    for x in xs:
        c.otwory.append(Otwor(a + (x - xo), yj - y0, 4.5, "złącze ruchome łańcucha Y – M4 (rozstaw TRASUJ ze złącza)"))
    return c


def wspornik_prowadnika_Y_staly() -> Czesc:
    t = M.PLASK[1]
    xw = M.WSP_PYS_X[0]
    a, b = M.WSP_PYS_Z[1] - M.WSP_PYS_Z[0], M.WSP_PYS_XK - xw
    y0 = M.WSP_PYS_Y[0]
    yc = sum(M.WSP_PYS_Y) / 2
    c = Czesc("wspornik_prowadnika_Y_staly", a + b, M.PLASK[0], 1, PLASK, os_x="rozwinięcie: u 0–%.0f pion (u = 0 "
              "góra), u %.0f = gięcie" % (a, a), os_y="Y ramy − %.1f" % y0,
              uwagi=f"płaskownik {M.PLASK[0]:g} × {t:g} gięty 90°: pion na wewnętrznej ścianie prawej szyny Y (2 × M3 "
                    f"+ nakrętka T w rowku Z {M.WSP_OTW_Z:g}, 2 tulejki Al Ø10 × {M.WSP_DYST:g} jak wspornik stopki), "
                    f"półka pod kółkami Y – pod nią język złącza stałego łańcucha Y (2 × M4). {GIECIE}")
    for dy in (-10.0, 10.0):
        c.otwory.append(Otwor(M.WSP_PYS_Z[1] - M.WSP_OTW_Z, yc + dy - y0, M.WSP_OTW_D, "M3 + nakrętka T M3, rowek Z 65"))
    xs, yj = _jezyk_y(False)
    for x in xs:
        c.otwory.append(Otwor(a + (x - xw), yj - y0, 4.5, "złącze stałe łańcucha Y – M4 (rozstaw TRASUJ ze złącza)"))
    return c


CZESCI = [plyta_wozka_y("R"), plyta_wozka_y("L"), plyta_wozka_x(), plyta_narozna(), wspornik_sondy(),
          ramie_sondy(), jarzmo_X_poziome(), jarzmo_X_pionowe(), katownik_jarzma_k1(), katownik_jarzma_k2(),
          katownik_nakretki_Y(), wspornik_krancowki_X(), podkladka_krancowki_Y(), zderzak_krancowki_Y(),
          wspornik_stopki()]
# opcja tylko w wersji do betonu – osobna lista, bo ../cnc-drewno buduje swoje CZESCI z tej listy
CZESCI_KOTWIENIE = [kotwa_katownik()] if getattr(P, "STOPKI_KOTWIACE", False) else []
# prowadniki kablowe – jw. osobna lista; płyty wózków Y betonu dostają ich otwory (CZESCI_BETON)
_PROW = bool(getattr(P, "PROWADNIKI", False))
CZESCI_PROWADNIKI = [wspornik_prowadnika_X(), korytko_X(), wspornik_prowadnika_Y_ruchomy(),
                     wspornik_prowadnika_Y_staly()] if _PROW else []
CZESCI_BETON = [plyta_wozka_y("R", _PROW), plyta_wozka_y("L", _PROW)] + CZESCI[2:] + CZESCI_PROWADNIKI


def _odc_odl(p1, p2, q1, q2):
    """Najmniejsza odległość dwóch odcinków na płaszczyźnie (osie otworów podłużnych)."""
    def pkt_odc(p, a, b):
        ax, ay, bx, by = *a, *b
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
        return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))
    return min(pkt_odc(p1, q1, q2), pkt_odc(p2, q1, q2), pkt_odc(q1, p1, p2), pkt_odc(q2, p1, p2))


def mostki(c: Czesc):
    """[(opis, mostek_mm)] – otwór–krawędź i otwór–otwór (otwory podłużne jako kapsuły; trasowane pominięte)."""
    out = []
    ot = [o for o in c.otwory if not o.trasuj]
    for o in ot:
        r = o.d / 2
        (x1, y1), (x2, y2) = o.koniec(-1), o.koniec(1)
        m = min(min(x1, x2) - r, min(y1, y2) - r, c.w - max(x1, x2) - r, c.h - max(y1, y2) - r)
        out.append((f"{c.nazwa}: '{o.opis}' ({o.x:.1f},{o.y:.1f}) Ø{o.d:g} – krawędź", m))
    for i, a in enumerate(ot):
        for b in ot[i + 1:]:
            d = _odc_odl(a.koniec(-1), a.koniec(1), b.koniec(-1), b.koniec(1)) - a.d / 2 - b.d / 2
            out.append((f"{c.nazwa}: '{a.opis}' ({a.x:.1f},{a.y:.1f}) – '{b.opis}' ({b.x:.1f},{b.y:.1f})", d))
    return out


def sprawdz(c: Czesc, min_mostek=None):
    """DFM: każdy mostek >= P.MOSTEK_MIN (3 mm) – otwór–krawędź i otwór–otwór, także otwory podłużne."""
    min_mostek = P.MOSTEK_MIN if min_mostek is None else min_mostek
    return [f"{opis}: mostek {m:.2f} mm < {min_mostek:g}" for opis, m in mostki(c) if m < min_mostek - 1e-9]


def _otwor_dxf(msp, o: Otwor, warstwa):
    r = o.d / 2
    if o.dl <= 0:
        msp.add_circle((o.x, o.y), r, dxfattribs={"layer": warstwa})
        return
    (x1, y1), (x2, y2) = o.koniec(-1), o.koniec(1)
    if o.kier == "u":
        pts = [(x1, y1 - r, 0, 0, 0), (x2, y2 - r, 0, 0, 1), (x2, y2 + r, 0, 0, 0), (x1, y1 + r, 0, 0, 1)]
    else:
        pts = [(x1 + r, y1, 0, 0, 0), (x2 + r, y2, 0, 0, 1), (x2 - r, y2, 0, 0, 0), (x1 - r, y1, 0, 0, 1)]
    msp.add_lwpolyline(pts, format="xyseb", close=True, dxfattribs={"layer": warstwa})


def dxf_ciecie(c: Czesc, sciezka: Path):
    """DXF DO CIĘCIA: tylko obrys (OBRYS) i otwory przelotowe (OTWORY), mm, zamknięte kontury, bez wymiarów i tekstu.
    Otwory „TRASUJ” nie są cięte (wierci się je po przyłożeniu części – są w szablonie PDF)."""
    doc = ezdxf.new("R2010", setup=False)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    for nazwa, kolor in (("OBRYS", 7), ("OTWORY", 1)):
        doc.layers.add(nazwa, color=kolor)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (c.w, 0), (c.w, c.h), (0, c.h)], close=True, dxfattribs={"layer": "OBRYS"})
    for o in c.otwory:
        if not o.trasuj:
            _otwor_dxf(msp, o, "OTWORY")
    # sekcja CLASSES: ezdxf dokłada klasy w kolejności zależnej od przebiegu – sortujemy (brak encji proxy,
    # więc kolejność klas nie zmienia treści), żeby ten sam model dawał te same bajty
    doc.classes.add_required_classes(doc.dxfversion)
    doc.classes.classes = type(doc.classes.classes)(sorted(doc.classes.classes.items()))
    doc.saveas(sciezka)
    return doc


TOLERANCJE = ("Tolerancje (jeśli nie podano inaczej): wymiary zewnętrzne ±0,2; położenie otworów ±0,1 względem "
              "lewego dolnego narożnika (baza A = krawędź dolna, B = lewa); Ø otworów +0,1/0; otwory pod tulejki Ø7,2 i "
              "Ø10 H7 (rozwiercić); otwory podłużne ±0,2 na szerokości. Krawędzie stępić 0,3×45°. Płaskość płyt "
              "wózków ≤0,1 na 150 mm.")


def rysunek(c: Czesc):
    """Dokument ezdxf z wymiarami (do PNG/PDF – NIE do cięcia)."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for nazwa, kolor in (("OBRYS", 7), ("OTWORY", 1), ("TRASOWANIE", 3), ("WYMIARY", 5), ("OPIS", 8)):
        doc.layers.add(nazwa, color=kolor)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (c.w, 0), (c.w, c.h), (0, c.h)], close=True, dxfattribs={"layer": "OBRYS"})
    for o in c.otwory:
        _otwor_dxf(msp, o, "TRASOWANIE" if o.trasuj else "OTWORY")
        k = o.d / 2 + 2
        msp.add_line((o.x - k, o.y), (o.x + k, o.y), dxfattribs={"layer": "OPIS"})
        msp.add_line((o.x, o.y - k), (o.x, o.y + k), dxfattribs={"layer": "OPIS"})
    st = {"dimtxt": 4.0, "dimasz": 2.5, "dimexe": 1.0, "dimexo": 1.0}
    t = lambda v: _liczba(v)  # noqa: E731
    msp.add_linear_dim(base=(0, -12), p1=(0, 0), p2=(c.w, 0), text=t(c.w), dimstyle="EZDXF", override=st,
                       dxfattribs={"layer": "WYMIARY"}).render()
    msp.add_linear_dim(base=(-12, 0), p1=(0, 0), p2=(0, c.h), angle=90, text=t(c.h), dimstyle="EZDXF", override=st,
                       dxfattribs={"layer": "WYMIARY"}).render()
    xs = sorted({round(o.x, 2) for o in c.otwory})
    ys = sorted({round(o.y, 2) for o in c.otwory})
    for k, x in enumerate(xs):
        msp.add_linear_dim(base=(0, c.h + 8 + 8 * k), p1=(0, c.h), p2=(x, c.h), text=t(x), dimstyle="EZDXF",
                           override=st, dxfattribs={"layer": "WYMIARY"}).render()
    for k, y in enumerate(ys):
        msp.add_linear_dim(base=(c.w + 8 + 9 * k, 0), p1=(c.w, 0), p2=(c.w, y), angle=90, text=t(y),
                           dimstyle="EZDXF", override=st, dxfattribs={"layer": "WYMIARY"}).render()
    return doc


def _liczba(v, n=2):
    """Liczba po polsku bez „-0”: 0,00 zamiast −0,00 (przegląd: kosmetyka)."""
    v = 0.0 if abs(v) < 0.5 * 10 ** -n else v
    return f"{v:.{n}f}".rstrip("0").rstrip(".").replace(".", ",") if n else f"{v:.0f}"


def _arkusz_rysunku(doc, c: Czesc):
    fig = plt.figure(figsize=(11.69, 8.27))
    ax = fig.add_axes([0.01, 0.12, 0.50, 0.82])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    fig.set_size_inches(11.69, 8.27)
    ax.set_title(f"{c.nazwa} – {_liczba(c.w)}×{_liczba(c.h)} mm, {c.material}, {c.szt} szt.", fontsize=10, loc="left")
    import textwrap
    tekst = textwrap.wrap((f"Osie: poziomo {c.os_x}, pionowo {c.os_y}. " if c.os_y else "") + c.uwagi, 70)
    tekst += [""] + textwrap.wrap(TOLERANCJE, 70)
    tekst += ["", "Otwory (x, y od lewego dolnego narożnika) [mm]:", "   Ø      x       y   podł.  przeznaczenie"]
    for o in sorted(c.otwory, key=lambda o: (o.y, o.x)):
        pod = f"±{o.dl / 2:g}{o.kier}" if o.dl else "  –  "
        tekst.append(f"{o.d:5g} {o.x:7.2f} {o.y:7.2f} {pod:>6} {o.opis[:34]}{' (TRASUJ)' if o.trasuj else ''}")
    fig.text(0.52, 0.95, "\n".join(tekst), fontsize=6.2, va="top", family="DejaVu Sans Mono")
    fig.text(0.01, 0.03, "Rysunek wykonawczy wygenerowany z cad/plaskie.py (jedno źródło: geometria.py). "
             "Do cięcia: cad/dxf/" + c.nazwa + ".dxf (tylko obrys i otwory).", fontsize=7)
    return fig


def png(doc, c: Czesc, sciezka: Path):
    fig = _arkusz_rysunku(doc, c)
    fig.savefig(sciezka, dpi=140, metadata={"Software": None})
    plt.close(fig)


_PDF_META = {"Creator": "cnc-beton/cad/plaskie.py", "Producer": None, "CreationDate": None}


def rysunki_pdf(czesci, sciezka: Path):
    """Rysunki wykonawcze z wymiarami i tolerancjami (A4 poziomo), jedna część na stronę."""
    with PdfPages(sciezka, metadata=_PDF_META) as pdf:
        for c in czesci:
            fig = _arkusz_rysunku(rysunek(c), c)
            pdf.savefig(fig)
            plt.close(fig)


def _otwor_mpl(ax, o: Otwor, ox, oy, **kw):
    from matplotlib.patches import FancyBboxPatch
    if o.dl <= 0:
        ax.add_patch(plt.Circle((ox + o.x, oy + o.y), o.d / 2, fill=False, **kw))
        return
    r = o.d / 2
    w, h = (o.dl, 0.0) if o.kier == "u" else (0.0, o.dl)
    ax.add_patch(FancyBboxPatch((ox + o.x - w / 2, oy + o.y - h / 2), w, h, boxstyle=f"round,pad={r}", fill=False, **kw))


SKALA_MM = 100.0          # linia kontrolna skali w szablonie 1:1 (test: tests/test_plaskie.py)
_PDF_STRONA_CALE = (8.27, 11.0)


def strona_szablonu(c: Czesc):
    """Jedna strona szablonu 1:1: oś [0, 0, 1, 1] na całej stronie, 1 jednostka danych = 1 mm (test skali)."""
    W, H = _PDF_STRONA_CALE          # cale – mieści A4 i Letter
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W * 25.4); ax.set_ylim(0, H * 25.4); ax.axis("off")
    ox, oy = 20, 40
    ax.add_patch(plt.Rectangle((ox, oy), c.w, c.h, fill=False, lw=0.6))
    for o in c.otwory:
        _otwor_mpl(ax, o, ox, oy, lw=0.4, ls="--" if o.trasuj else "-")
        ax.plot([ox + o.x - o.d / 2 - 3, ox + o.x + o.d / 2 + 3], [oy + o.y] * 2, lw=0.3, color="k")
        ax.plot([ox + o.x] * 2, [oy + o.y - o.d / 2 - 3, oy + o.y + o.d / 2 + 3], lw=0.3, color="k")
    ax.plot([ox, ox + SKALA_MM], [20, 20], lw=1, color="k", gid="skala_100mm")
    for t in range(0, int(SKALA_MM) + 1, 10):
        ax.plot([ox + t] * 2, [20, 23 if t % 50 else 26], lw=0.6, color="k")
    ax.text(ox, 12, "kontrola skali: ta linia ma mieć 100,0 mm", fontsize=7)
    ax.text(ox, oy + c.h + 8, f"{c.nazwa} 1:1  {_liczba(c.w)}x{_liczba(c.h)} mm  szt. {c.szt}  "
            "(przerywane = trasuj z części)", fontsize=8)
    return fig, ax


def szablony_pdf(czesci, sciezka: Path):
    """Szablony 1:1 (A4/Letter, drukować 100 %, sprawdzić linijką skali 100 mm)."""
    with PdfPages(sciezka, metadata=_PDF_META) as pdf:
        for c in czesci:
            fig, _ = strona_szablonu(c)
            pdf.savefig(fig)
            plt.close(fig)


def dfm_raport(czesci) -> str:
    """Tabela DFM: najmniejszy mostek w każdej części (kryterium P.MOSTEK_MIN)."""
    T = [f"| część | materiał | najmniejszy mostek [mm] | gdzie | wynik (≥ {_liczba(P.MOSTEK_MIN)} mm) |",
         "|---|---|---:|---|---|"]
    for c in czesci:
        m = mostki(c)
        if not m:
            continue
        opis, v = min(m, key=lambda t: t[1])
        T.append(f"| {c.nazwa} | {c.material} | {_liczba(v)} | {opis.split(': ', 1)[1][:70]} | "
                 f"{'OK' if v >= P.MOSTEK_MIN - 1e-9 else 'BŁĄD'} |")
    return "\n".join(T)


# ------------------------------------------------------------------ lista cięcia
def lista_ciecia() -> str:
    kerf = 3.0
    profile = [("szyna Y 2040", P.SZYNA_Y_L, 2), ("poprzeczka 2040", P.POPRZECZKA_L, 2)]

    def zuzyte(s):                  # element na całą sztabę nie ma rzazu
        return sum(L + (kerf if L < 1000 else 0.0) for _, L in s)
    sztaby = []                     # plan cięcia sztab 1000 mm (first-fit decreasing)
    for nazwa, L, n in sorted(profile, key=lambda p: -p[1]):
        for _ in range(n):
            for s in sztaby:
                if zuzyte(s) + L <= 1000:
                    s.append((nazwa, L)); break
            else:
                sztaby.append([(nazwa, L)])
    L_y = M.SRUBA_Y_L                    # z geometria.py: od sprzęgła do tylnego KP08
    L_x = M.SRUBA_X_L                    # z geometria.py: od kołnierza KFL08 + 3 mm do 0,5 mm przed wałkiem silnika X
    L_pret = 2 * (M.PY_X_IN + P.GRUBOSC_PLYTY) + 2 * 12
    T = ["# 08. Lista cięcia i wiercenia (generowana: `python cad/plaskie.py`)", "",
         "Wszystkie wymiary z `geometria.py` (to samo źródło co obliczenia i model 3D). Pliki: **DXF do cięcia** "
         "`cad/dxf/*.dxf` (tylko obrys i otwory przelotowe, mm, zamknięte kontury), **rysunki wykonawcze z wymiarami i "
         "tolerancjami** `cad/out/rysunki_wymiary.pdf` (i `docs/img/plaska_*.png`), **szablony wiercenia 1:1** "
         "`cad/out/szablony_1do1.pdf` (linia kontrolna 100 mm).", "",
         "## Profile i pręty", "",
         "| element | materiał | długość [mm] | szt. | obróbka |", "|---|---|---:|---:|---|",
         f"| szyna Y | 2040 V-slot | {_liczba(P.SZYNA_Y_L)} | 2 | końce gwintować M5 (otwory centralne); planować do kąta 90° |",
         f"| poprzeczka | 2040 V-slot | {_liczba(P.POPRZECZKA_L)} | 2 | jw. |",
         f"| tor X | **2080** V-slot | {_liczba(P.TOR_X_L)} | 1 | 6× Ø5,5 na wylot przez rdzeń w osi środkowego rowka, rozstaw 110 mm od środka |",
         f"| belka | rura stal 1\"×2\"×14 ga (A500) | {_liczba(P.BELKA_L, 1)} | 1 | końce planować prostopadle (±0,1 mm – od tego zależy prostopadłość bramy); 6× Ø7,0 w ścianie przedniej pod nitonakrętki M5 (współosiowo z otworami toru X) |",
         f"| pręty ściągające | pręt gwintowany M8 ocynk | {_liczba(L_pret, 0)} | 2 | + 4 nakrętki M8 + 4 podkładki |",
         f"| śruba Y | Tr8x8 | {_liczba(L_y, 0)} | 2 | czop Ø8 pod KP08 i sprzęgło 5–8 – zamówić cięcie na wymiar; w sprzęgle 12 mm (sprzęgło 8,5 mm od czoła silnika); podpory KP08 oś–oś {_liczba(M.ROZPIETOSC_SRUBY_Y, 0)} mm |",
         f"| śruba X | Tr8x8 | {_liczba(L_x, 0)} | 1 | z pręta 800 mm; sprzęgło X wewnątrz prawej płyty (silnik na jej zewn. ścianie) |",
         f"| wspornik stopki środkowej | kątownik Al 2\"×2\"×1/8\" (R4b) | {_liczba(M.WSP_L, 0)} | 2 | półki przyciąć wg rysunku; 2 tulejki Al Ø10 × {_liczba(M.WSP_DYST, 0)} na wspornik |",
         f"| kątownik nakrętki Y | kątownik Al 2\"×2\"×1/8\" (R4b) | {_liczba(M.KNY_L, 0)} | 2 | otwory podłużne wg rysunku |",
         *([f"| korytko łańcucha X | {KAT2_DL} | {_liczba(M.KORYTKO_X[1] - M.KORYTKO_X[0], 0)} | 1 | otwory wg rysunku "
             f"korytko_X (2 × Ø4,5 złącze stałe – trasować ze złącza, 2 × Ø5,5 kątowniki R9) |",
            f"| wsporniki łańcucha Y | {PLASK} | " + " + ".join(_liczba(c.w + 10, 0) for c in CZESCI_PROWADNIKI
                                                              if c.material == PLASK) +
            " | 1 + 1 | z naddatkiem 10 mm na gięcie (rysunki wspornik_prowadnika_Y_*) |"] if CZESCI_PROWADNIKI else []),
         *([f"| stopka kotwiąca (opcja) | kątownik stal S235 {_liczba(M.KOTWA_A, 0)}×{_liczba(M.KOTWA_A, 0)}×"
             f"{_liczba(M.KOTWA_T, 0)} (R11) | {_liczba(P.KOTWA_L, 0)} | 4 | odcinki z 1 m kątownika; otwory wg rysunku "
             f"(1 × Ø{_liczba(P.KOTWA_OTW_D, 1)}, 2 × podłużny Ø5,5); tylko gdy zlecenie wymaga kotwienia |"]
           if getattr(P, "STOPKI_KOTWIACE", False) else []),
         "| oś sondy | pręt stal Ø6 h6 | 40 | 1 | |",
         "| trzpień sondy | pręt stal Ø6 h6 | 70 | 1 | koniec M6 pod nakrętkę kołpakową (stopka Ø10) |",
         "| blok trzpienia | Al 25×25 | 40 | 1 | Ø10 na wylot wzdłuż (2 tulejki brąz 6×10×10), 2× M4 do ramienia |", "",
         "### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)", ""]
    for k, s in enumerate(sztaby, 1):
        reszta = max(0.0, 1000 - zuzyte(s))
        T.append(f"- sztaba {k}: " + " + ".join(f"{n} {_liczba(L, 0)}" for n, L in s) + f" → reszta {_liczba(reszta, 0)} mm")
    T += ["", f"Potrzeba sztab 2040: **{len(sztaby)}** (zestaw 5 × 1000 mm z BOM). Tor 2080: 1 sztaba 1000 mm → "
          f"{_liczba(P.TOR_X_L, 0)} mm + reszta {_liczba(1000 - P.TOR_X_L - kerf, 0)} mm.", "",
          "## Płyty, kątowniki i płaskowniki", "",
          "Kątowniki rysowane w rozwinięciu (półki obok siebie).", "",
          "| część | materiał | wymiar [mm] | szt. | otwory (cięte/wiercone) | w tym podłużne | trasowane z części |",
          "|---|---|---|---:|---:|---:|---:|"]
    for c in CZESCI_BETON + CZESCI_KOTWIENIE:
        T.append(f"| {c.nazwa} | {c.material} | {_liczba(c.w)} × {_liczba(c.h)} | {c.szt} | "
                 f"{sum(not o.trasuj for o in c.otwory)} | {sum(bool(o.dl) and not o.trasuj for o in c.otwory)} | "
                 f"{sum(o.trasuj for o in c.otwory)} |")
    plyty = [c for c in CZESCI_BETON if c.material == AL]
    katy = [c for c in CZESCI_BETON if c.material == KAT or "R4)" in c.material]
    T += ["", "Kątowniki R4 / płaskownik: łącznie " + " + ".join(f"{c.nazwa} {_liczba(c.w, 0)}×{c.szt}" for c in katy)
          + f" = **{_liczba(sum(c.w * c.szt for c in katy), 0)} mm** długości (+ rzazy)."]
    pole = sum(c.w * c.h * c.szt for c in plyty)
    T += ["", f"Łączna powierzchnia płyt {_liczba(pole / 100, 0)} cm² – mieści się na 2 arkuszach 12\"×12\" (2 × 929 cm²) "
          "przy cięciu ręcznym; zalecane rozmieszczenie: arkusz 1 – 3 płyty wózków; arkusz 2 – 4 płyty narożne, jarzmo, "
          "wspornik i ramię sondy" + (", wspornik łańcucha X" if CZESCI_PROWADNIKI else "") + ".", "",
          "Wiercenie: otwór nakiełkiem przez szablon 1:1 (przyklejony), wiertło Ø3 na wiertarce stołowej, potem "
          "docelowe. Otwory pod tulejki mimośrodowe Ø7,2 i tulejki brąz Ø10 – rozwiertak lub wiertło o 0,1 mm "
          "mniejsze + rozwiercanie. Otwory podłużne: dwa otwory na końcach + pilnik (albo frez Ø5,5). Gwint M8 "
          "zatrzasku: wiertło 6,8.", "",
          "## Kontrola DFM (wytwarzalność)", "",
          f"Kryterium: mostek otwór–otwór i otwór–krawędź ≥ {_liczba(P.MOSTEK_MIN)} mm (≈ ½ grubości płyty 1/4\"); "
          "otwory podłużne liczone jako kapsuły, otwory trasowane z części kupnych pominięte (położenie po dostawie). "
          "Sprawdza `sprawdz()` przy każdym `make cad` i test `tests/test_plaskie.py`.", "",
          dfm_raport(CZESCI_BETON + CZESCI_KOTWIENIE), ""]
    return "\n".join(T)


def zapisz(czesci, dxf_dir: Path, img: Path, out: Path):
    """DXF do cięcia + PNG rysunków + PDF rysunków z wymiarami + szablony 1:1; usuwa nieaktualne DXF."""
    nazwy = {c.nazwa for c in czesci}
    for f in dxf_dir.glob("*.dxf"):
        if f.stem not in nazwy:
            f.unlink()
    for f in img.glob("plaska_*.png"):
        if f.stem[len("plaska_"):] not in nazwy:
            f.unlink()
    for c in czesci:
        dxf_ciecie(c, dxf_dir / f"{c.nazwa}.dxf")
        png(rysunek(c), c, img / f"plaska_{c.nazwa}.png")
    rysunki_pdf(czesci, out / "rysunki_wymiary.pdf")
    szablony_pdf(czesci, out / "szablony_1do1.pdf")


def main():
    for d in (OUT, DXF_DIR, IMG):
        d.mkdir(parents=True, exist_ok=True)
    wszystkie = CZESCI_BETON + CZESCI_KOTWIENIE
    bledy = [b for c in wszystkie for b in sprawdz(c)]
    zapisz(wszystkie, DXF_DIR, IMG, OUT)
    (M.ROOT / "docs" / "08_lista_ciecia.md").write_text(lista_ciecia(), encoding="utf-8")
    for b in bledy:
        print("BŁĄD DFM:", b)
    print(f"DXF do cięcia: {len(wszystkie)} części -> {DXF_DIR}; rysunki -> {OUT / 'rysunki_wymiary.pdf'}, {IMG}; "
          f"szablony -> {OUT / 'szablony_1do1.pdf'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
