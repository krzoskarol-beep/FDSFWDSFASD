"""Płaskie części: DXF (do cięcia/SendCutSend), rysunki z wymiarami (PNG), szablony
wiercenia 1:1 (PDF) i lista cięcia/wiercenia (docs/08_lista_ciecia.md).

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


def plyta_wozka_y(strona: str) -> Czesc:
    w, h = P.PLYTA_Y
    z0 = M.PY_Z[0]
    c = Czesc(f"plyta_wozka_Y_{strona}", w, h, 1, "Al 6061 1/4\"",
              uwagi="widok od strony -X; u = Y maszyny (lewa krawędź = PRZÓD, -Y), v = Z od dołu płyty",
              os_x="Y maszyny (przód z lewej)", os_y="Z")
    for u in (w / 2 - P.BAZA_KOL_Y / 2, w / 2 + P.BAZA_KOL_Y / 2):
        c.otwory.append(Otwor(u, M.Z_KOLO_DOL - z0, 5.2, "kółko dolne, M5 ISO 7380 (łeb grzybkowy) + tulejka 6 mm"))
        c.otwory.append(Otwor(u, M.Z_KOLO_GORA - z0, 7.2, "kółko górne, tulejka mimośrodowa (docisk)"))
    for s in (-1, 1):
        c.otwory.append(Otwor(w / 2, M.BELKA_ZC + s * M.PRET_DZ - z0, 8.5, "pręt M8 ściągający belkę"))
    for (dy, z) in M.KNY_OTW:
        c.otwory.append(Otwor(w / 2 + dy, z - z0, 5.5, "kątownik nakrętki Y (M5 łeb stożkowy od wewnątrz – fazować 90° do Ø11,6)"))
    for (dy, z) in M.KRANC_Y_OTW:
        c.otwory.append(Otwor(w / 2 + dy, z - z0, 2.5, "krańcówka Y – gwint M3 (wiertło 2,5)"))
    u_s, v_s = w / 2 + M.SRUBA_X_DY, M.BELKA_ZC - z0
    if strona == "R":
        c.otwory.append(Otwor(u_s, v_s, 22.5, "silnik X – piasta NEMA17"))
        for du in (-15.5, 15.5):
            for dv in (-15.5, 15.5):
                c.otwory.append(Otwor(u_s + du, v_s + dv, 3.4, "silnik X – M3 łeb stożkowy od wewnątrz (fazować 90° do Ø6,7)"))
        for z in M.KRANC_X_WSP[1]:
            c.otwory.append(Otwor(w / 2 + M.KRANC_X_WSP[0], z - z0, 3.4, "wspornik krańcówki X – M3"))
    else:
        c.otwory.append(Otwor(u_s, v_s, 12.0, "KFL08 – przelot wałka"))
        for dv in (-24.0, 24.0):
            c.otwory.append(Otwor(u_s, v_s + dv, 5.5, "KFL08 – M5 (rozstaw 48 – SPRAWDŹ z łożyskiem)"))
    return c


def plyta_wozka_x() -> Czesc:
    w, h = P.PLYTA_X
    z0 = M.PX_Z[0]
    c = Czesc("plyta_wozka_X", w, h, 1, "Al 6061 1/4\"", os_x="X maszyny", os_y="Z",
              uwagi="widok od przodu (-Y); stół Z SFU1605 trasować z części (różne wykonania)")
    for u in (w / 2 - P.BAZA_KOL_X / 2, w / 2 + P.BAZA_KOL_X / 2):
        c.otwory.append(Otwor(u, M.Z_KOLO_X_DOL - z0, 5.2, "kółko dolne, M5"))
        c.otwory.append(Otwor(u, M.Z_KOLO_X_GORA - z0, 7.2, "kółko górne, tulejka mimośrodowa"))
    for du in (-10, 10):
        c.otwory.append(Otwor(w / 2 + du, P.Z_BELKA[1] - z0 + 22, 4.5, "kątownik jarzma nakrętki X (M4)"))
    for du in (-20, 20):
        for dv in (-45, 45):
            c.otwory.append(Otwor(w / 2 + du, h / 2 + dv, 5.5, "stół Z – TRASUJ z części; M5 łeb stożkowy od tyłu (strona toru X) – fazować 90° do Ø11,6", trasuj=True))
    return c


def plyta_narozna() -> Czesc:
    w, h = P.PLYTA_NAROZNA
    x0 = M.RAIL_X - 20
    y0 = M.POP_Y - P.NAROZNA_WEWN            # wewn. krawędź w licu poprzeczki (koło Y przy Y max)
    c = Czesc("plyta_narozna", w, h, 4, "Al 6061 1/4\"", os_x="|X| od osi ramy", os_y="|Y| od osi ramy",
              uwagi="ta sama płyta na 4 narożnikach (po lewej stronie odwrócona); "
                    "u rośnie na zewnątrz w X, v na zewnątrz w Y")
    for dy in (-10, 10):
        c.otwory.append(Otwor(325 - x0, M.POP_Y + dy - y0, 5.5, "poprzeczka 2040 – M5 + nakrętka T"))
    for dx in (-21, 21):
        c.otwory.append(Otwor(M.SRUBA_Y_X + dx - x0, M.POP_Y + M.KP08_DY - y0, 5.5, "KP08 – M5 (rozstaw 42)"))
    c.otwory.append(Otwor(M.STOPKA_X - x0, M.POP_Y + M.STOPKA_DY - y0, 10.5, "stopka M10 + nakrętka kontrująca"))
    for dx in (-12, 12):
        c.otwory.append(Otwor(M.SRUBA_Y_X + dx - x0, h - 8, 5.5, "uchwyt silnika Y (tylko przód) – TRASUJ",
                              trasuj=True))
    return c


def wspornik_sondy() -> Czesc:
    c = Czesc("wspornik_sondy", 60, 100, 1, "Al 6061 1/4\"", os_x="Y maszyny", os_y="Z",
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
    c = Czesc("ramie_sondy", 120, 40, 1, "Al 6061 1/4\"", os_x="wzdłuż ramienia", os_y="",
              uwagi="ramię wisi pionowo (sonda rozłożona) lub poziomo do przodu (schowana)")
    c.otwory += [Otwor(20, 20, 10.0, "tulejka brąz 6x10x10 (wcisk)"),
                 Otwor(35, 20, 3.0, "gniazdo zatrzasku – rozłożona (nakiełek 90°, gł. 1 mm)"),
                 Otwor(20, 35, 3.0, "gniazdo zatrzasku – schowana (nakiełek 90°, gł. 1 mm)"),
                 Otwor(105, 12, 4.5, "blok trzpienia M4"), Otwor(105, 28, 4.5, "blok trzpienia M4")]
    return c


# ------------------------------------------------------------------ części z modelu 1:1 (cad/szczegoly.py)
KAT = "kątownik Al 1,5\"×1/8\" (R4)"
_ZJ = P.Z_BELKA[1] + 2.0                                  # spód płytki poziomej jarzma
_ZT = _ZJ + P.GRUBOSC_PLYTY
_KA, _KB = M.KAT_JARZMA
_ZK2 = _ZT + 3.2 + (_KB - 3.2) / 2                       # śruby k2 → płytka pionowa


def jarzmo_X_poziome() -> Czesc:
    L = M.JARZMO_YN - M.PX_Y[1]
    c = Czesc("jarzmo_X_poziome", L, 30, 1, "Al 6061 1/4\"", os_x="Y maszyny (0 = tył płyty X)", os_y="X maszyny",
              uwagi=f"leży 2 mm nad rurą belki (Z {_ZJ:.1f}); od tyłu dochodzi do płytki pionowej; kątowniki k1 i k2 "
                    "od góry")
    for v in (8, 22):
        c.otwory.append(Otwor(M.JARZMO_K1_DY, v, 4.5, "kątownik k1 (M4, nakrętka pod płytką – mija rurę)"))
        c.otwory.append(Otwor(L - M.JARZMO_K2_DY, v, 4.5, "kątownik k2 (M4)"))
    return c


def jarzmo_X_pionowe() -> Czesc:
    H = _ZT + _KB - M.JARZMO_Z0
    c = Czesc("jarzmo_X_pionowe", 30, H, 1, "Al 6061 1/4\"", os_x="X maszyny (15 = oś wózka X)",
              os_y=f"Z (0 = dół płytki, Z {M.JARZMO_Z0:.1f})",
              uwagi="płytka za nakrętką X (prostopadła do Y); kątownik nakrętki X od przodu, kątownik k2 od przodu nad "
                    "płytką poziomą")
    for (dx, z) in M.KNX_OTW:
        c.otwory.append(Otwor(15 + dx, z - M.JARZMO_Z0, 5.5, "kątownik nakrętki X (M5)"))
    for du in (-7, 7):
        c.otwory.append(Otwor(15 + du, _ZK2 - M.JARZMO_Z0, 4.5, "kątownik k2 (M4)"))
    return c


def _katownik(nazwa, a, b, dl, szt, uwagi, opis_a, opis_b):
    return Czesc(nazwa, dl, a + b, szt, KAT, os_x="długość odcinka", os_y="rozwinięcie półek",
                 uwagi=f"{uwagi}. Rozwinięcie: v 0–{a:g} półka {opis_a} (v = 0 wolna krawędź), v {a:g}–{a + b:g} "
                       f"półka {opis_b} (v = {a:g} = gięcie, krawędź zewnętrzna)")


def katownik_jarzma_k1() -> Czesc:
    c = _katownik("katownik_jarzma_k1", _KA, _KB, 30, 1, "odcinek 30 mm, półka pionowa przycięta do 25 mm; "
                  "pozioma na płytce poziomej jarzma, pionowa na tylnej ścianie płyty X", "pozioma", "pionowa")
    for du in (-7, 7):
        c.otwory.append(Otwor(15 + du, _KA - M.JARZMO_K1_DY, 4.5, "M4 → płytka pozioma"))
    for o in plyta_wozka_x().otwory:
        if "jarzma" in o.opis:
            c.otwory.append(Otwor(o.x - P.PLYTA_X[0] / 2 + 15, _KA + (M.PX_Z[0] + o.y - _ZT), 4.5, "M4 → płyta X"))
    return c


def katownik_jarzma_k2() -> Czesc:
    c = _katownik("katownik_jarzma_k2", _KA, _KB, 30, 1, "odcinek 30 mm, półka pionowa przycięta do 25 mm; "
                  "pozioma na płytce poziomej, pionowa na przedniej ścianie płytki pionowej", "pozioma", "pionowa")
    for du in (-7, 7):
        c.otwory.append(Otwor(15 + du, _KA - M.JARZMO_K2_DY, 4.5, "M4 → płytka pozioma"))
        c.otwory.append(Otwor(15 + du, _KA + (_ZK2 - _ZT), 4.5, "M4 → płytka pionowa"))
    return c


def katownik_nakretki_Y() -> Czesc:
    z0, z1 = M.KNY_Z
    a = M.KAT_A
    c = _katownik("katownik_nakretki_Y", a, a, z1 - z0, 2, f"odcinek {z1 - z0:g} mm kątownika 1,5\"; półka A na "
                  "zewnętrznej ścianie płyty wózka Y (2 × M5 łeb stożkowy od wewnątrz płyty), półka B prostopadła do "
                  "śruby Y, kołnierz nakrętki od przodu (−Y). Lewy = lustrzany (ten sam rysunek, wiercić od drugiej "
                  "strony)", "A (na płycie)", "B (kołnierz nakrętki)")
    y0 = M.KNY_DY - a                                     # wolna krawędź półki A (Y − oś belki)
    for (dy, z) in M.KNY_OTW:
        c.otwory.append(Otwor(z - z0, dy - y0, 5.5, "M5 → płyta wózka Y"))
    dx = M.SRUBA_Y_X - (M.PY_X_IN + P.GRUBOSC_PLYTY)
    c.otwory.append(Otwor(P.Z_SRUBA_Y - z0, a + dx, M.NAKR_PRZELOT, "korpus nakrętki – ZMIERZYĆ nakrętkę (oferta Ø13)"))
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        c.otwory.append(Otwor(P.Z_SRUBA_Y - z0 + 8 * math.sin(ang), a + dx + 8 * math.cos(ang), 2.5,
                              "kołnierz – gwint M3 na PCD 16 (TRASUJ z nakrętki: ścianka do otworu ≈ 0)", trasuj=True))
    return c


def katownik_nakretki_X() -> Czesc:
    z0, z1 = M.KNX_Z
    c = _katownik("katownik_nakretki_X", 30, M.KNX_F, z1 - z0, 1, f"odcinek {z1 - z0:g} mm kątownika 1,5\"; półka F "
                  f"przycięta do {M.KNX_F:g} mm (pełne 38,1 trafia w rurę belki); półka P na przedniej ścianie płytki "
                  "pionowej jarzma, kołnierz nakrętki na ZEWNĘTRZNEJ (+X) stronie półki F", "P (na jarzmie)",
                  "F (kołnierz)")
    for (dx, z) in M.KNX_OTW:
        c.otwory.append(Otwor(z - z0, 15 + dx, 5.5, "M5 → płytka pionowa jarzma"))
    dy = M.JARZMO_YN - M.SRUBA_X_DY                       # oś śruby X od gięcia
    c.otwory.append(Otwor(M.BELKA_ZC - z0, 30 + dy, M.NAKR_PRZELOT, "korpus nakrętki – ZMIERZYĆ nakrętkę"))
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        c.otwory.append(Otwor(M.BELKA_ZC - z0 + 8 * math.sin(ang), 30 + dy + 8 * math.cos(ang), 2.5,
                              "kołnierz – gwint M3 na PCD 16 (TRASUJ z nakrętki)", trasuj=True))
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
    c = Czesc("podkladka_krancowki_Y", 10, 20, 2, "ścinek płyty Al 6061 1/4\" (R3)", os_x="Y − oś belki − %.2f" % yk,
              os_y="Z − %.1f" % zk,
              uwagi="pod krańcówką Y na zewnętrznej ścianie płyty wózka Y; wycięcie R5,75 na łeb grzybkowy śruby "
                    "dolnego tylnego kółka (otwór M3 przy wycięciu częściowo otwarty – dopuszczalne)")
    for (dy, z) in M.KRANC_Y_OTW:
        c.otwory.append(Otwor(dy - yk, z - zk, 3.4, "M3 → płyta wózka Y (gwint)", trasuj=True))
    c.otwory.append(Otwor(P.BAZA_KOL_Y / 2 - yk, M.Z_KOLO_DOL - zk, 11.5, "wycięcie na łeb kółka (poza obrysem)",
                          trasuj=True))
    return c


CZESCI = [plyta_wozka_y("R"), plyta_wozka_y("L"), plyta_wozka_x(), plyta_narozna(), wspornik_sondy(),
          ramie_sondy(), jarzmo_X_poziome(), jarzmo_X_pionowe(), katownik_jarzma_k1(), katownik_jarzma_k2(),
          katownik_nakretki_Y(), katownik_nakretki_X(), wspornik_krancowki_X(), podkladka_krancowki_Y()]


def sprawdz(c: Czesc, min_mostek=2.0):
    """Otwory w obrysie z mostkiem >= min_mostek i bez nakładania się (trasowane pomijane)."""
    bledy = []
    ot = [o for o in c.otwory if not o.trasuj]
    for o in ot:
        r = o.d / 2
        if o.x - r < min_mostek or o.y - r < min_mostek or o.x + r > c.w - min_mostek or o.y + r > c.h - min_mostek:
            bledy.append(f"{c.nazwa}: otwór {o.opis} ({o.x:.1f},{o.y:.1f}) Ø{o.d} za blisko krawędzi")
    for i, a in enumerate(ot):
        for b in ot[i + 1:]:
            d = ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5
            if d - a.d / 2 - b.d / 2 < min_mostek:
                bledy.append(f"{c.nazwa}: otwory '{a.opis}' i '{b.opis}' za blisko ({d:.1f} mm)")
    return bledy


def dxf(c: Czesc, sciezka: Path):
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    for nazwa, kolor in (("OBRYS", 7), ("OTWORY", 1), ("TRASOWANIE", 3), ("WYMIARY", 5), ("OPIS", 8)):
        doc.layers.add(nazwa, color=kolor)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (c.w, 0), (c.w, c.h), (0, c.h)], close=True, dxfattribs={"layer": "OBRYS"})
    for o in c.otwory:
        warstwa = "TRASOWANIE" if o.trasuj else "OTWORY"
        msp.add_circle((o.x, o.y), o.d / 2, dxfattribs={"layer": warstwa})
        k = o.d / 2 + 2
        msp.add_line((o.x - k, o.y), (o.x + k, o.y), dxfattribs={"layer": "OPIS"})
        msp.add_line((o.x, o.y - k), (o.x, o.y + k), dxfattribs={"layer": "OPIS"})
    st = {"dimtxt": 4.0, "dimasz": 2.5, "dimexe": 1.0, "dimexo": 1.0}
    t = lambda v: f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")  # noqa: E731
    msp.add_linear_dim(base=(0, -12), p1=(0, 0), p2=(c.w, 0), text=t(c.w), dimstyle="EZDXF", override=st,
                       dxfattribs={"layer": "WYMIARY"}).render()
    msp.add_linear_dim(base=(-12, 0), p1=(0, 0), p2=(0, c.h), angle=90, text=t(c.h), dimstyle="EZDXF", override=st,
                       dxfattribs={"layer": "WYMIARY"}).render()
    # wymiary łańcuchowe od lewej i od dołu do każdej unikalnej współrzędnej otworu
    xs = sorted({round(o.x, 2) for o in c.otwory})
    ys = sorted({round(o.y, 2) for o in c.otwory})
    for k, x in enumerate(xs):
        msp.add_linear_dim(base=(0, c.h + 8 + 8 * k), p1=(0, c.h), p2=(x, c.h), text=t(x), dimstyle="EZDXF",
                           override=st, dxfattribs={"layer": "WYMIARY"}).render()
    for k, y in enumerate(ys):
        msp.add_linear_dim(base=(c.w + 8 + 9 * k, 0), p1=(c.w, 0), p2=(c.w, y), angle=90, text=t(y),
                           dimstyle="EZDXF", override=st, dxfattribs={"layer": "WYMIARY"}).render()
    msp.add_text(f"{c.nazwa}  {c.w:g}x{c.h:g}  {c.material}  szt. {c.szt}",
                 dxfattribs={"layer": "OPIS", "height": 3.5}).set_placement((0, -24))
    doc.saveas(sciezka)
    return doc


def png(doc, c: Czesc, sciezka: Path):
    fig = plt.figure(figsize=(11, 7.5))
    ax = fig.add_axes([0.01, 0.05, 0.50, 0.9])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(doc.modelspace(), finalize=True)
    fig.set_size_inches(11, 7.5)
    ax.set_title(f"{c.nazwa} – {c.w:g}×{c.h:g} mm, {c.material}, {c.szt} szt.", fontsize=10, loc="left")
    import textwrap
    tekst = textwrap.wrap((f"Osie: poziomo {c.os_x}, pionowo {c.os_y}. " if c.os_y else "") + c.uwagi, 62)
    tekst += ["", "Otwory (x, y od lewego dolnego narożnika) [mm]:", "   Ø      x       y    przeznaczenie"]
    for o in sorted(c.otwory, key=lambda o: (o.y, o.x)):
        tekst.append(f"{o.d:5g} {o.x:7.2f} {o.y:7.2f}  {o.opis[:36]}")
    fig.text(0.52, 0.93, "\n".join(tekst), fontsize=6.5, va="top", family="DejaVu Sans Mono")
    fig.savefig(sciezka, dpi=140)
    plt.close(fig)


def szablony_pdf(czesci, sciezka: Path):
    """Szablony 1:1 (A4/Letter, drukować 100 %, sprawdzić linijką skali 100 mm)."""
    with PdfPages(sciezka) as pdf:
        for c in czesci:
            W, H = 8.27, 11.0          # cale – mieści A4 i Letter
            fig = plt.figure(figsize=(W, H))
            ax = fig.add_axes([0, 0, 1, 1])
            ax.set_xlim(0, W * 25.4); ax.set_ylim(0, H * 25.4); ax.axis("off")
            ox, oy = 20, 40
            ax.add_patch(plt.Rectangle((ox, oy), c.w, c.h, fill=False, lw=0.6))
            for o in c.otwory:
                ax.add_patch(plt.Circle((ox + o.x, oy + o.y), o.d / 2, fill=False, lw=0.4,
                                        ls="--" if o.trasuj else "-"))
                ax.plot([ox + o.x - o.d / 2 - 3, ox + o.x + o.d / 2 + 3], [oy + o.y] * 2, lw=0.3, color="k")
                ax.plot([ox + o.x] * 2, [oy + o.y - o.d / 2 - 3, oy + o.y + o.d / 2 + 3], lw=0.3, color="k")
            ax.plot([ox, ox + 100], [20, 20], lw=1, color="k")
            for t in range(0, 101, 10):
                ax.plot([ox + t] * 2, [20, 23 if t % 50 else 26], lw=0.6, color="k")
            ax.text(ox, 12, "kontrola skali: ta linia ma mieć 100,0 mm", fontsize=7)
            ax.text(ox, oy + c.h + 8, f"{c.nazwa} 1:1  {c.w:g}x{c.h:g} mm  szt. {c.szt}  "
                    "(przerywane = trasuj z części)", fontsize=8)
            pdf.savefig(fig)
            plt.close(fig)


# ------------------------------------------------------------------ lista cięcia
def lista_ciecia() -> str:
    kerf = 3.0
    profile = [("szyna Y 2040", P.SZYNA_Y_L, 2), ("poprzeczka 2040", P.POPRZECZKA_L, 2),
               ("tor X 2040", P.TOR_X_L, 1)]
    sztaby = []                     # plan cięcia sztab 1000 mm (first-fit decreasing)
    for nazwa, L, n in sorted(profile, key=lambda p: -p[1]):
        for _ in range(n):
            for s in sztaby:
                if sum(x[1] + kerf for x in s) + L <= 1000:
                    s.append((nazwa, L)); break
            else:
                sztaby.append([(nazwa, L)])
    L_y = M.SRUBA_Y_L                    # z modelu: od sprzęgła do tylnego KP08
    L_x = M.SRUBA_X_L                    # z modelu 1:1: od kołnierza KFL08 + 3 mm do 0,5 mm przed wałkiem silnika X
    L_pret = 2 * (M.PY_X_IN + P.GRUBOSC_PLYTY) + 2 * 12
    T = ["# 08. Lista cięcia i wiercenia (generowana: `python cad/plaskie.py`)", "",
         "## Profile i pręty", "",
         "| element | materiał | długość [mm] | szt. | obróbka |", "|---|---|---:|---:|---|",
         f"| szyna Y | 2040 V-slot | {P.SZYNA_Y_L:.0f} | 2 | końce gwintować M5 (otwory centralne); planować do kąta 90° |",
         f"| poprzeczka | 2040 V-slot | {P.POPRZECZKA_L:.0f} | 2 | jw. |",
         f"| tor X | 2040 V-slot | {P.TOR_X_L:.0f} | 1 | 6× Ø5,5 na wylot przez rdzeń w osi rowka przedniego, rozstaw 120 mm od środka |",
         f"| belka | rura stal 1\"×2\"×14 ga (A500) | {P.BELKA_L:.1f} | 1 | końce planować prostopadle (±0,1 mm – od tego zależy prostopadłość bramy); 6× Ø7,0 w ścianie przedniej pod nitonakrętki M5 (współosiowo z otworami toru X) |",
         f"| pręty ściągające | pręt gwintowany M8 ocynk | {L_pret:.0f} | 2 | + 4 nakrętki M8 + 4 podkładki |",
         f"| śruba Y | Tr8x8 | {L_y:.0f} | 2 | czop Ø8 pod KP08 i sprzęgło 5–8 – zamówić cięcie na wymiar; w sprzęgle 12 mm (sprzęgło 8,5 mm od czoła silnika) |",
         f"| śruba X | Tr8x8 | {L_x:.0f} | 1 | z pręta 800 mm; sprzęgło X wewnątrz prawej płyty (silnik na jej zewn. ścianie) |",
         "| oś sondy | pręt stal Ø6 h6 | 40 | 1 | |",
         "| trzpień sondy | pręt stal Ø6 h6 | 70 | 1 | koniec M6 pod nakrętkę kołpakową (stopka Ø10) |",
         "| blok trzpienia | Al 25×25 | 40 | 1 | Ø10 na wylot wzdłuż (2 tulejki brąz 6×10×10), 2× M4 do ramienia |", "",
         "### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)", ""]
    for k, s in enumerate(sztaby, 1):
        reszta = 1000 - sum(x[1] + kerf for x in s)
        T.append(f"- sztaba {k}: " + " + ".join(f"{n} {L:.0f}" for n, L in s) + f" → reszta {reszta:.0f} mm")
    T += ["", f"Potrzeba sztab: **{len(sztaby)}** (zestaw 5 × 1000 mm z BOM).", "",
          "## Płyty, kątowniki i płaskowniki", "",
          "Rysunki: `docs/img/plaska_*.png`; DXF: `cad/dxf/*.dxf`; szablony 1:1: `cad/out/szablony_1do1.pdf`. "
          "Kątowniki rysowane w rozwinięciu (półki obok siebie).", "",
          "| część | materiał | wymiar [mm] | szt. | otwory (cięte/wiercone) | trasowane z części |",
          "|---|---|---|---:|---:|---:|"]
    for c in CZESCI:
        T.append(f"| {c.nazwa} | {c.material} | {c.w:g} × {c.h:g} | {c.szt} | {sum(not o.trasuj for o in c.otwory)} | "
                 f"{sum(o.trasuj for o in c.otwory)} |")
    plyty = [c for c in CZESCI if "1/4" in c.material]
    katy = [c for c in CZESCI if "1/4" not in c.material]
    T += ["", "Kątowniki R4 / płaskownik: łącznie " + " + ".join(f"{c.nazwa} {max(c.w, c.h):g}×{c.szt}" for c in katy)
          + f" = **{sum(max(c.w, c.h) * c.szt for c in katy):.0f} mm** długości (+ rzazy)."]
    pole = sum(c.w * c.h * c.szt for c in plyty)
    T += ["", f"Łączna powierzchnia płyt {pole/100:.0f} cm² – mieści się na 2 arkuszach 12\"×12\" (2 × 929 cm²) "
          "przy cięciu ręcznym; zalecane rozmieszczenie: arkusz 1 – 3 płyty wózków; arkusz 2 – 4 płyty narożne + "
          "wspornik i ramię sondy.", "",
          "Wiercenie: otwór nakiełkiem przez szablon 1:1 (przyklejony), wiertło Ø3 na wiertarce stołowej, potem "
          "docelowe. Otwory pod tulejki mimośrodowe Ø7,2 i tulejki brąz Ø10 – rozwiertak lub wiertło o 0,1 mm "
          "mniejsze + rozwiercanie. Gwint M8 zatrzasku: wiertło 6,8.", ""]
    return "\n".join(T)


def main():
    for d in (OUT, DXF_DIR, IMG):
        d.mkdir(parents=True, exist_ok=True)
    bledy = [b for c in CZESCI for b in sprawdz(c)]
    for c in CZESCI:
        doc = dxf(c, DXF_DIR / f"{c.nazwa}.dxf")
        png(doc, c, IMG / f"plaska_{c.nazwa}.png")
    szablony_pdf(CZESCI, OUT / "szablony_1do1.pdf")
    (M.ROOT / "docs" / "08_lista_ciecia.md").write_text(lista_ciecia(), encoding="utf-8")
    for b in bledy:
        print("BŁĄD:", b)
    print(f"DXF: {len(CZESCI)} części -> {DXF_DIR}; rysunki -> {IMG}; szablony -> {OUT/'szablony_1do1.pdf'}")
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
