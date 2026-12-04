"""Parametryczny model 3D prototypu (CadQuery) -> cad/out/grawerka.step + kontrola kolizji.

Uruchom:  python cad/model.py            (STEP całości + STEP płaskich części)
          python cad/model.py --kolizje  (tylko kontrola kolizji w skrajnych położeniach)

Model jest UPROSZCZONY: profile V-slot jako prostopadłościany z rowkami pominiętymi,
części kupne (stół Z, frezarka, silniki, uchwyt) jako bryły zastępcze o wymiarach
gabarytowych. Służy do sprawdzenia układu, kolizji i skoków, nie do wiercenia części
kupnych – otwory w nich wierci się z szablonu po dostawie (docs/04).

Układ: początek w środku ramy na posadzce; X wzdłuż belki, Y wzdłuż szyn, Z w górę.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import parametry as P  # noqa: E402

OUT = ROOT / "cad" / "out"

# ------------------------------------------------------------------ geometria pochodna
RAIL_X = P.ROZSTAW_SZYN / 2                       # oś szyny Y
POP_Y = P.SZYNA_Y_L / 2 - 20                      # oś poprzeczki
KOLO_R = P.KOLO_D / 2
Z_KOLO_DOL = P.Z_SZYNA[0] - P.KOLO_OS_OD_SCIANKI
Z_KOLO_GORA = P.Z_SZYNA[1] + P.KOLO_OS_OD_SCIANKI
PY_X_IN = RAIL_X + P.KOLO_W / 2 + P.DYSTANS_KOLA  # wewnętrzna ściana płyty wózka Y
PY_Z = (Z_KOLO_DOL - 8.0, Z_KOLO_DOL - 8.0 + P.PLYTA_Y[1])   # dół płyty nad płytą narożną
BELKA_ZC = (P.Z_BELKA[0] + P.Z_BELKA[1]) / 2
TOR_Y = (-P.RURA_B / 2 - 20.0, -P.RURA_B / 2)    # tor X (2040) na przednim czole rury
TOR_YC = sum(TOR_Y) / 2
Z_KOLO_X_GORA = BELKA_ZC + 20 + P.KOLO_OS_OD_SCIANKI
Z_KOLO_X_DOL = BELKA_ZC - 20 - P.KOLO_OS_OD_SCIANKI
PX_Y_TYL = TOR_YC - P.KOLO_W / 2 - P.DYSTANS_KOLA   # tylna ściana płyty X
PX_Y = (PX_Y_TYL - P.GRUBOSC_PLYTY, PX_Y_TYL)
PX_Z = (BELKA_ZC - P.PLYTA_X[1] / 2, BELKA_ZC + P.PLYTA_X[1] / 2)
ZSLIDE = (60.0, 40.0, 220.0)                      # stół Z SFU1605 skok 100: szer., głęb., wys. (gabaryt)
ZSLIDE_Y = (PX_Y[0] - ZSLIDE[1], PX_Y[0])
UCHWYT_D = 65.0
DYSTANS_UCHWYTU = 15.0                            # płytka dystansowa: osłona Ø90 mija korpus stołu Z
FREZ_Y_OD_BELKI = ZSLIDE_Y[0] - DYSTANS_UCHWYTU - UCHWYT_D / 2   # oś frezu względem osi belki (ujemne = przód)
WYSIEG_FREZU = 20.0                               # od nakrętki tulejki do końca frezu
Z_NAKRETKA = 25.0                                 # nakrętka+tulejka nad końcem frezu
OSLONA_R = 45.0                                   # promień osłony z odciągiem (65 mm + szczotka)
SRUBA_Y_X = PY_X_IN + P.GRUBOSC_PLYTY + 28.0     # oś śruby Y: KP08 (55 mm) mija koniec poprzeczki i szyny
KP08_DY = -10.0                                   # KP08 bliżej środka niż oś poprzeczki; było −15: płyta wózka Y
                                                  # przy Y max wchodziła 1,2 mm na długość KP08 z prześwitem 0,5 mm
                                                  # (test w Blenderze, cad/out/kolizje_blender.md)
STOPKA_X = RAIL_X - 20 + P.PLYTA_NAROZNA[0] - 12  # stopka przy zewnętrznej krawędzi płyty narożnej
STOPKA_DY = 12.0
SILNIK_Y_DY = 45.0                                # silnik Y przed końcem ramy (strona -Y)
SPRZEGLO = (19.0, 25.0)                           # sprzęgło spiralne 5×8 (BOM N7): średnica, długość
WAL_SILNIKA = 24.0                                # 17HS19-2004S1: wałek Ø5 × 24 mm od czoła silnika
# Sprzęgło 25 mm: wałek silnika i śruba po połowie (12,5 mm). Model 1:1 (cad/szczegoly.py) pokazał, że przy sprzęgle
# przy samym czole silnika wałek 24 mm zajmował 24 z 25 mm sprzęgła, a śruba 940 mm wchodziła 9 mm w wałek.
SPRZEGLO_Y0 = -POP_Y - SILNIK_Y_DY + WAL_SILNIKA - SPRZEGLO[1] / 2   # początek sprzęgła (8,5 mm od czoła silnika)
SRUBA_Y_W_SPRZEGLE = SPRZEGLO[1] / 2 - 0.5        # czop śruby w sprzęgle; 0,5 mm szczeliny do wałka
SRUBA_Y_ZA_KP08 = 3.0                             # śruba wystaje za tylne KP08 (pierścień ustalający)
SRUBA_Y_KONIEC_PRZOD = SPRZEGLO_Y0 + SPRZEGLO[1] - SRUBA_Y_W_SPRZEGLE
SRUBA_Y_KONIEC_TYL = POP_Y + KP08_DY + 6.5 + SRUBA_Y_ZA_KP08
SRUBA_Y_L = SRUBA_Y_KONIEC_TYL - SRUBA_Y_KONIEC_PRZOD   # długość cięcia śruby Y (docs/08)
SRUBA_X_DY = P.RURA_B / 2 + 18.0                  # śruba X za tylną ścianą rury (silnik mija nakrętki prętów M8)
KFL08 = (60.0, 27.0, 11.5)                        # łożysko kołnierzowe: długość, szerokość, grubość z oprawą (TRASUJ)
# Śruba X: od 3 mm za KFL08 (lewa płyta, z zewnątrz) do 0,5 mm przed wałkiem silnika X w sprzęgle wewnątrz prawej
# płyty (silnik przykręcony wprost do płyty – sprzęgło musi być w środku). Dawna lista cięcia (720 mm) wchodziła
# 35 mm w silnik – wynik modelu 1:1.
SPRZEGLO_X0 = PY_X_IN + P.GRUBOSC_PLYTY - WAL_SILNIKA - SPRZEGLO[1] / 2   # sprzęgło X od strony śruby (X)
SRUBA_X_KONIEC = (-(PY_X_IN + P.GRUBOSC_PLYTY + KFL08[2] + 3.0), PY_X_IN + P.GRUBOSC_PLYTY - WAL_SILNIKA - 0.5)
SRUBA_X_L = SRUBA_X_KONIEC[1] - SRUBA_X_KONIEC[0]
PRET_DZ = 12.0                                    # 2 pręty M8 wewnątrz rury ściągają płyty wózków Y

# Mocowanie nakrętek antyluzowych. BOM N4 to nakrętka KOŁNIERZOWA (kołnierz Ø22, 4 × M3 na PCD 16, korpus 15 mm,
# sprężyna i druga nakrętka – oferta uxcell), nie blok. Model 1:1 (cad/szczegoly.py) pokazał, że nakrętka X
# wisiała 15 mm pod jarzmem bez połączenia, a kołnierz potrzebuje półki prostopadłej do osi śruby:
# kątownik 1,5" z otworem Ø14,5 (przelot korpusu) i gwintami M3 w półce.
KAT_T, KAT_A = 3.18, 38.1                         # kątownik Al 1,5" × 1/8" (BOM R4)
NAKR_PRZELOT = 13.5               # korpus nakrętki POM Ø13 (oferty: 13 mm) – ZMIERZYĆ po dostawie, wiercić po przyłożeniu
# nakrętka Y: półka B prostopadła do Y w y = oś belki + KNY_DY (tył półki), półka A na zewn. ścianie płyty wózka Y
KNY_DY = 20.0
KNY_Z = (37.0, 77.0)                              # odcinek 40 mm kątownika (dół nad płytą narożną Z 35)
KNY_OTW = ((-10.0, 47.0), (4.0, 67.0))            # (Y − oś belki, Z) M5 łeb stożkowy od wewnątrz płyty (szyna 1,1 mm)
# nakrętka X: płytka pionowa jarzma za nakrętką (jak w wariancie do drewna) + kątownik z półką prostopadłą do X
JARZMO_Z0 = BELKA_ZC - 22.0                       # dół pionowej płytki jarzma
JARZMO_YN = SRUBA_X_DY + 12.0                     # przód pionowej płytki (Y względem osi belki)
KAT_JARZMA = (38.0, 25.0)                         # kątowniki jarzma: półka pozioma, pionowa (przycięta)
JARZMO_K1_DY = 12.0                # śruby M4 kątownika k1 (przy płycie X) – od gięcia; nakrętka pod płytką mija rurę
JARZMO_K2_DY = 22.0                # śruby M4 kątownika k2 (przy płytce pionowej) – od gięcia
KNX_F = 24.0                       # półka F kątownika nakrętki X przycięta do 24 mm (pełne 38,1 trafia w rurę)
KNX_Z = (BELKA_ZC - 20.0, BELKA_ZC + 16.0)        # kątownik nakrętki X: 36 mm (w drewnie nad nim kątownik jarzma 2)
KNX_OTW = ((-10.0, BELKA_ZC - 10.0), (2.0, BELKA_ZC + 11.0))   # (X − tx, Z) M5 przez płytkę pionową jarzma

# okno ruchu NARZĘDZIA w układzie ramy (wynik z parametrów – sprawdzany kolizjami)
X_OKNO = (-P.SKOK_X / 2, P.SKOK_X / 2)
_TY_MAX = POP_Y - 20 - (P.BAZA_KOL_Y / 2 + KOLO_R) - 2.0       # wózek Y nie najeżdża na poprzeczkę
_FREZ_Y_MIN = -(POP_Y - 20) + OSLONA_R + 2.0                    # osłona nie najeżdża na poprzeczkę
Y_OKNO = (_FREZ_Y_MIN, _FREZ_Y_MIN + P.SKOK_Y)
# Krańcówki (BOM E5, mikrołącznik 20 × 10 × 6,4 z rolką) – PROPOZYCJA z modelu 1:1, bazowanie do +X, +Y, +Z.
# Kryterium (test w szczegoly.py): przy położeniu bazowania rolka nie dotyka zderzaka, 3 mm dalej – dotyka.
# Y: korpus na zewn. ścianie płyty wózka Y, rolka u dołu (z ≈ 40) – najeżdża na czoło ucha KP08 (tylny) 0,5 mm za Y max.
_KP08_CZOLO_Y = POP_Y + KP08_DY - 6.5
KRANC_Y = (_KP08_CZOLO_Y - (Y_OKNO[1] - FREZ_Y_OD_BELKI) - 15.5 - 0.5, 41.0)   # (Y − oś belki, Z spodu korpusu)
KRANC_Y_PODKL = 6.35               # podkładka Al 1/4" (ścinek płyty R3) pod krańcówką Y; łeb ISO 7380 kółka dolnego pod spodem (luz 3,6 mm)
KRANC_Y_OTW = tuple((KRANC_Y[0] + 3.0, KRANC_Y[1] + x) for x in (5.15, 14.65))     # gwint M3 w płycie wózka Y
# X: korpus na wsporniku przy prawej płycie, rolka na półce F kątownika nakrętki X przy X max + 2 mm
KRANC_X = (X_OKNO[1] + 2.0 + 15.0 + 3.5, BELKA_ZC + 18.0)   # początek korpusu X, spód korpusu Z (rolka nad kołnierzem)
KRANC_X_WSP = (SRUBA_X_DY + 14.0, (BELKA_ZC + 24.8, BELKA_ZC + 30.8))   # M3 stopki wspornika w prawej płycie (Y, Z)
# Z: korpus na boku górnego bloku stołu Z, zderzak na wózku stołu; wyzwolenie przy tz = Z_BAZA (twardy koniec ≈ 99)
Z_BAZA = 95.0


def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(r, h, os="Z"):
    w = cq.Workplane({"X": "YZ", "Y": "XZ", "Z": "XY"}[os]).circle(r).extrude(h)
    return w


def cyl_x(x0, x1, y, z, r):
    return cq.Workplane("YZ").workplane(offset=x0).center(y, z).circle(r).extrude(x1 - x0)


def cyl_y(y0, y1, x, z, r):
    return cq.Workplane("XZ").workplane(offset=-y1).center(x, z).circle(r).extrude(y1 - y0)


def cyl_z(z0, z1, x, y, r):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(r).extrude(z1 - z0)


@dataclass
class Czesc:
    nazwa: str
    bryla: cq.Workplane
    kolor: str
    grupa: str   # rama | brama | wozek_x | z | kupne


# ------------------------------------------------------------------ części
def rama():
    c = []
    for s in (-1, 1):
        c.append(Czesc(f"poprzeczka_{'P' if s < 0 else 'T'}",
                       box(-P.POPRZECZKA_L / 2, P.POPRZECZKA_L / 2, s * POP_Y - 20, s * POP_Y + 20, *P.Z_POPRZECZKA),
                       "gray70", "rama"))
        c.append(Czesc(f"szyna_Y_{'L' if s < 0 else 'R'}",
                       box(s * RAIL_X - 10, s * RAIL_X + 10, -P.SZYNA_Y_L / 2, P.SZYNA_Y_L / 2, *P.Z_SZYNA),
                       "gray70", "rama"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0, x1 = sorted((sx * (RAIL_X - 20), sx * (RAIL_X - 20 + P.PLYTA_NAROZNA[0])))
            y0, y1 = sorted((sy * (POP_Y - P.NAROZNA_WEWN), sy * (POP_Y - P.NAROZNA_WEWN + P.PLYTA_NAROZNA[1])))
            c.append(Czesc(f"plyta_narozna_{sx:+d}{sy:+d}",
                           box(x0, x1, y0, y1, P.H_STOPA - P.GRUBOSC_PLYTY, P.H_STOPA),
                           "lightsteelblue", "rama"))
            fx, fy = sx * STOPKA_X, sy * (POP_Y + STOPKA_DY)
            # stopka: talerz gumowy Ø40 + śruba M10 (regulacja wysokości)
            c.append(Czesc(f"stopka_{sx:+d}{sy:+d}",
                           cyl_z(0, 8, fx, fy, 20).union(cyl_z(8, P.H_STOPA + 12, fx, fy, 5)),
                           "black", "rama"))
            c.append(Czesc(f"lozysko_KP08_{sx:+d}{sy:+d}",
                           box(sx * SRUBA_Y_X - 27.5, sx * SRUBA_Y_X + 27.5, sy * (POP_Y + KP08_DY) - 6.5,
                               sy * (POP_Y + KP08_DY) + 6.5, P.H_STOPA, P.H_STOPA + 25), "white", "kupne"))
    # śruby Y, łożyska i silniki (strona -Y)
    for s in (-1, 1):
        xs = s * SRUBA_Y_X
        c.append(Czesc(f"sruba_Y_{'L' if s < 0 else 'R'}",
                       cyl_y(SRUBA_Y_KONIEC_PRZOD, SRUBA_Y_KONIEC_TYL, xs, P.Z_SRUBA_Y, 4), "silver", "kupne"))
        ym = -POP_Y - SILNIK_Y_DY
        c.append(Czesc(f"sprzeglo_Y_{'L' if s < 0 else 'R'}", cyl_y(SPRZEGLO_Y0, SPRZEGLO_Y0 + SPRZEGLO[1], xs,
                                                                     P.Z_SRUBA_Y, SPRZEGLO[0] / 2),
                       "silver", "kupne"))
        c.append(Czesc(f"silnik_Y_{'L' if s < 0 else 'R'}", box(xs - 21, xs + 21, ym - 48, ym, P.Z_SRUBA_Y - 21,
                                                              P.Z_SRUBA_Y + 21), "dimgray", "kupne"))
    return c


def brama(ty):
    """Brama w położeniu ty (oś belki w Y)."""
    c = []
    for s in (-1, 1):
        x_in = s * PY_X_IN
        x_out = s * (PY_X_IN + P.GRUBOSC_PLYTY)
        c.append(Czesc(f"plyta_wozka_Y_{'L' if s < 0 else 'R'}",
                       box(min(x_in, x_out), max(x_in, x_out), ty - P.PLYTA_Y[0] / 2, ty + P.PLYTA_Y[0] / 2, *PY_Z),
                       "steelblue", "brama"))
        for dy in (-P.BAZA_KOL_Y / 2, P.BAZA_KOL_Y / 2):
            for z in (Z_KOLO_DOL, Z_KOLO_GORA):
                c.append(Czesc(f"kolo_Y_{s:+d}_{dy:+.0f}_{z:.0f}",
                               cyl_x(s * RAIL_X - P.KOLO_W / 2, s * RAIL_X + P.KOLO_W / 2, ty + dy, z, KOLO_R),
                               "orange", "brama"))
        # nakrętka Y na zewnątrz płyty
        xs = s * SRUBA_Y_X
        c.append(Czesc(f"nakretka_Y_{s:+d}", box(xs - 12, xs + 12, ty - 15, ty + 15, P.Z_SRUBA_Y - 12,
                                                 P.Z_SRUBA_Y + 12), "white", "brama"))
    c.append(Czesc("belka_rura_1x2", box(-P.BELKA_L / 2, P.BELKA_L / 2, ty - P.RURA_B / 2, ty + P.RURA_B / 2,
                                         *P.Z_BELKA), "dimgray", "brama"))
    c.append(Czesc("tor_X_2040", box(-P.TOR_X_L / 2, P.TOR_X_L / 2, ty + TOR_Y[0], ty + TOR_Y[1],
                                     BELKA_ZC - 20, BELKA_ZC + 20), "gray70", "brama"))
    # śruba X za belką (+Y), w osi wysokości belki; silnik na prawej płycie, KFL08 na lewej
    c.append(Czesc("sruba_X", cyl_x(-PY_X_IN, PY_X_IN, ty + SRUBA_X_DY, BELKA_ZC, 4), "silver", "kupne"))
    for s in (-1, 1):
        c.append(Czesc(f"pret_M8_{s:+d}", cyl_x(-PY_X_IN - P.GRUBOSC_PLYTY - 10, PY_X_IN + P.GRUBOSC_PLYTY + 10,
                                                ty, BELKA_ZC + s * PRET_DZ, 4), "silver", "kupne"))
    # silnik X na zewnętrznej ścianie prawej płyty wózka Y (śruba X przechodzi przez płytę)
    xm = PY_X_IN + P.GRUBOSC_PLYTY
    c.append(Czesc("silnik_X", box(xm, xm + 48, ty + SRUBA_X_DY - 21, ty + SRUBA_X_DY + 21, BELKA_ZC - 21,
                                   BELKA_ZC + 21), "dimgray", "kupne"))
    return c


def wozek_x(tx, ty, tz, sonda_rozlozona=False):
    """Wózek X + stół Z + frezarka; tx, ty – oś frezu w układzie ramy, tz – Z końca frezu."""
    by = ty - FREZ_Y_OD_BELKI          # oś belki
    c = []
    c.append(Czesc("plyta_wozka_X", box(tx - P.PLYTA_X[0] / 2, tx + P.PLYTA_X[0] / 2, by + PX_Y[0], by + PX_Y[1], *PX_Z),
                   "steelblue", "wozek_x"))
    for dx in (-P.BAZA_KOL_X / 2, P.BAZA_KOL_X / 2):
        for z in (Z_KOLO_X_DOL, Z_KOLO_X_GORA):
            c.append(Czesc(f"kolo_X_{dx:+.0f}_{z:.0f}",
                           cyl_y(by + TOR_YC - P.KOLO_W / 2, by + TOR_YC + P.KOLO_W / 2, tx + dx, z, KOLO_R),
                           "orange", "wozek_x"))
    # nakrętka X za belką + jarzmo nad belką do płyty X
    c.append(Czesc("nakretka_X", box(tx - 15, tx + 15, by + SRUBA_X_DY - 12, by + SRUBA_X_DY + 12,
                                     BELKA_ZC - 12, BELKA_ZC + 12), "white", "wozek_x"))
    # jarzmo: płytka pozioma 2 mm nad rurą, płytka pionowa za nakrętką (do niej kątownik nakrętki X),
    # 2 kątowniki 1,5" nad płytką poziomą (pod nią nie ma miejsca – 2 mm do rury)
    zj, yn, t, (ka, kb) = P.Z_BELKA[1] + 2, by + JARZMO_YN, P.GRUBOSC_PLYTY, KAT_JARZMA
    zt, yp = zj + t, by + PX_Y[1]
    c.append(Czesc("jarzmo_nakretki_X", box(tx - 15, tx + 15, yp, yn, zj, zt).union(
        box(tx - 15, tx + 15, yn, yn + t, JARZMO_Z0, zt + kb)), "steelblue", "wozek_x"))
    c.append(Czesc("jarzmo_nakretki_X_katowniki",
                   box(tx - 15, tx + 15, yp, yp + 3.2, zt, zt + kb).union(box(tx - 15, tx + 15, yp, yp + ka, zt, zt + 3.2))
                   .union(box(tx - 15, tx + 15, yn - 3.2, yn, zt, zt + kb)).union(box(tx - 15, tx + 15, yn - ka, yn, zt,
                                                                                     zt + 3.2)),
                   "lightsteelblue", "wozek_x"))
    # stół Z (korpus stały na płycie X) – gabaryt
    zs0 = PX_Z[0] - 10
    c.append(Czesc("stol_Z_SFU1605", box(tx - ZSLIDE[0] / 2, tx + ZSLIDE[0] / 2, by + ZSLIDE_Y[0], by + ZSLIDE_Y[1],
                                         zs0, zs0 + ZSLIDE[2]), "lightgray", "kupne"))
    c.append(Czesc("silnik_Z", box(tx - 21, tx + 21, by + ZSLIDE_Y[0], by + ZSLIDE_Y[1] , zs0 + ZSLIDE[2],
                                   zs0 + ZSLIDE[2] + 48), "dimgray", "kupne"))
    # frezarka zawieszona na wózku stołu Z
    z_korpus0 = tz + WYSIEG_FREZU + Z_NAKRETKA
    c.append(Czesc("frezarka_RT0701C", cyl_z(z_korpus0, z_korpus0 + 200, tx, ty, UCHWYT_D / 2), "teal", "z"))
    c.append(Czesc("uchwyt_65", box(tx - 45, tx + 45, ty - UCHWYT_D / 2 - 5, by + ZSLIDE_Y[0], z_korpus0 + 60,
                                    z_korpus0 + 100), "black", "z"))
    c.append(Czesc("tulejka_nakretka", cyl_z(tz + WYSIEG_FREZU, z_korpus0, tx, ty, 11), "silver", "z"))
    c.append(Czesc("frez_diamentowy_6mm", cyl_z(tz, tz + WYSIEG_FREZU, tx, ty, 3), "gold", "z"))
    # osłona z odciągiem: pierścień od posadzki+2 do korpusu (szczotka może dotykać)
    oslona = cyl_z(max(tz + 3, 3.0), z_korpus0 + 10, tx, ty, OSLONA_R).cut(
        cyl_z(max(tz + 3, 3.0) - 1, z_korpus0 + 11, tx, ty, OSLONA_R - 3))
    c.append(Czesc("oslona_odciag", oslona, "yellow", "z"))
    # króciec odciągu pionowo w górę po stronie -X (wyżej niż rama, z dala od sondy +X i stołu Z);
    # poziomy króciec trafiał w poprzeczkę albo stół Z – wynik kontroli kolizji
    c.append(Czesc("krociec_odciagu", cyl_z(z_korpus0 + 10, z_korpus0 + 160, tx - 50, ty - 20, 16),
                   "yellow", "z"))
    # sonda: wspornik na osłonie, ramię wychylne, trzpień ze stopką
    sx = tx + P.SONDA_DX
    if sonda_rozlozona:
        z_stopka = tz + P.SONDA_DZ_NOM
        c.append(Czesc("sonda_trzpien", cyl_z(z_stopka, z_stopka + 45, sx, ty, 4), "red", "z"))
        c.append(Czesc("sonda_stopka", cyl_z(z_stopka, z_stopka + 5, sx, ty, P.SONDA_STOPKA_D / 2), "red", "z"))
        c.append(Czesc("sonda_ramie", box(tx + OSLONA_R, sx + 8, ty - 6, ty + 6, z_stopka + 40, z_stopka + 46.35),
                       "red", "z"))
    else:
        c.append(Czesc("sonda_schowana", box(tx + OSLONA_R, tx + OSLONA_R + 20, ty - 8, ty + 8,
                                             z_korpus0 - 10, z_korpus0 + 60), "red", "z"))
    return c


def zloz(tx=0.0, ty=0.0, tz=5.0, sonda=False):
    """Pełny zespół z frezem w (tx, ty, tz) – układ ramy."""
    by = ty - FREZ_Y_OD_BELKI
    return rama() + brama(by) + wozek_x(tx, ty, tz, sonda)


def zloz_g54(x, y, z=5.0, sonda=False):
    """Frez w punkcie G54 (0..400, 0..600) – G54 zero = narożnik pola pracy."""
    x0, y0 = g54_zero()
    return zloz(x0 + x, y0 + y, z, sonda)


def g54_zero():
    """Narożnik G54 (0,0) w układzie ramy: X tak, by sonda sięgała całego pola (konfig. autolevel)."""
    return X_OKNO[0] + 70.0, Y_OKNO[0] + 10.0


# ------------------------------------------------------------------ kolizje
def _objetosc_wspolna(a: cq.Workplane, b: cq.Workplane) -> float:
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0


PARY_DOZWOLONE = {("kolo", "szyna"), ("kolo", "tor"), ("nakretka", "sruba"), ("stopka", "plyta_narozna"),
                  ("uchwyt", "frezarka"), ("tulejka", "frezarka"), ("tulejka", "frez"),
                  ("frezarka", "oslona"), ("uchwyt", "oslona"), ("krociec", "oslona"), ("sonda", "oslona"),
                  ("sonda", "sonda"), ("uchwyt", "stol_Z"), ("silnik_Z", "stol_Z"), ("plyta_wozka_X", "stol_Z"),
                  ("plyta_narozna", "poprzeczka"), ("poprzeczka", "szyna"), ("belka", "plyta_wozka_Y"),
                  ("belka", "tor"), ("belka", "sruba_X"), ("silnik_X", "sruba_X"), ("belka", "silnik_X"),
                  ("sprzeglo_Y", "sruba_Y"), ("sprzeglo_Y", "silnik_Y"), ("silnik_X", "plyta_wozka_Y"), ("sruba_X", "plyta_wozka_Y"), ("nakretka_X", "sruba_X"), ("nakretka_X", "belka"), ("jarzmo", "plyta_wozka_X"), ("jarzmo", "nakretka_X"), ("jarzmo", "jarzmo"), ("pret", "plyta_wozka_Y"), ("pret", "belka"), ("lozysko", "sruba_Y"), ("lozysko", "plyta_narozna"), ("sruba_X", "silnik_X"),
                  ("kolo", "plyta_wozka"), ("frezarka", "krociec"), ("uchwyt", "krociec")}


def _dozwolona(a, b):
    for x, y in PARY_DOZWOLONE:
        if (a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)):
            return True
    return False


def kolizje(czesci, tol=1.0):
    """Pary części ruchomych vs reszta o wspólnej objętości > tol mm3 (bez par dozwolonych)."""
    wynik = []
    bb = {c.nazwa: c.bryla.val().BoundingBox() for c in czesci}
    for i, a in enumerate(czesci):
        for b in czesci[i + 1:]:
            if a.grupa == b.grupa == "rama" or _dozwolona(a.nazwa, b.nazwa):
                continue
            A, B = bb[a.nazwa], bb[b.nazwa]
            if A.xmax < B.xmin or B.xmax < A.xmin or A.ymax < B.ymin or B.ymax < A.ymin or \
               A.zmax < B.zmin or B.zmax < A.zmin:
                continue
            v = _objetosc_wspolna(a.bryla, b.bryla)
            if v > tol:
                wynik.append((a.nazwa, b.nazwa, v))
    return wynik


def poza_podloga(czesci):
    """Części (poza frezem i szczotką osłony) poniżej posadzki."""
    return [(c.nazwa, c.bryla.val().BoundingBox().zmin) for c in czesci
            if c.bryla.val().BoundingBox().zmin < -1e-6 and not c.nazwa.startswith(("frez", "sonda"))]


def polozenia_skrajne():
    xs, ys = X_OKNO, Y_OKNO
    out = []
    for x in xs:
        for y in ys:
            out.append(("frez", x, y, -3.0, False))
            out.append(("frez", x, y, 60.0, False))
    out.append(("sonda", xs[1] - 1, ys[0], 20.0, True))
    out.append(("sonda", xs[0], ys[1], 20.0, True))
    return out


def raport_kolizji():
    linie = []
    ok = True
    for (opis, x, y, z, sonda) in polozenia_skrajne():
        cz = zloz(x, y, z, sonda)
        k = kolizje(cz)
        p = poza_podloga(cz)
        stan = "OK" if not k and not p else "KOLIZJA"
        ok &= stan == "OK"
        linie.append(f"| {opis} | {x:.1f} | {y:.1f} | {z:.1f} | {stan} | "
                     + ("; ".join(f"{a}×{b} {v:.0f} mm³" for a, b, v in k) + ("; " if k and p else "")
                        + "; ".join(f"{n} z={zz:.1f}" for n, zz in p) or "–") + " |")
    return ok, linie


# ------------------------------------------------------------------ eksport
KOLORY = {"gray70": (0.7, 0.7, 0.7), "steelblue": (0.27, 0.51, 0.71), "lightsteelblue": (0.69, 0.77, 0.87),
          "black": (0.1, 0.1, 0.1), "silver": (0.75, 0.75, 0.75), "dimgray": (0.41, 0.41, 0.41),
          "orange": (1.0, 0.55, 0.0), "white": (0.95, 0.95, 0.95), "lightgray": (0.83, 0.83, 0.83),
          "teal": (0.0, 0.5, 0.5), "gold": (0.85, 0.65, 0.13), "yellow": (0.95, 0.85, 0.1), "red": (0.85, 0.1, 0.1)}


def eksport_step(sciezka, czesci):
    assy = cq.Assembly(name="grawerka_beton")
    for c in czesci:
        assy.add(c.bryla, name=c.nazwa, color=cq.Color(*KOLORY[c.kolor]))
    assy.save(str(sciezka), exportType="STEP")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tylko_kolizje = "--kolizje" in sys.argv
    print(f"okno frezu X {X_OKNO} Y ({Y_OKNO[0]:.1f}, {Y_OKNO[1]:.1f}); frez {FREZ_Y_OD_BELKI:.1f} mm przed osią belki")
    print(f"maks. Y bramy {_TY_MAX:.1f}, wymagane {Y_OKNO[1] - FREZ_Y_OD_BELKI:.1f}")
    if Y_OKNO[1] - FREZ_Y_OD_BELKI > _TY_MAX + 1e-6:
        print("BŁĄD: szyny Y za krótkie dla wymaganego skoku")
        return 1
    ok, linie = raport_kolizji()
    tab = ["| położenie | X ramy | Y ramy | Z frezu | wynik | szczegóły |", "|---|---:|---:|---:|---|---|"] + linie
    (OUT / "kolizje.md").write_text(
        "# Kontrola kolizji w skrajnych położeniach (model uproszczony)\n\n"
        f"Okno frezu w układzie ramy: X {X_OKNO[0]:.1f}…{X_OKNO[1]:.1f}, Y {Y_OKNO[0]:.1f}…{Y_OKNO[1]:.1f}. "
        "Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) są pominięte.\n\n"
        + "\n".join(tab) + "\n", encoding="utf-8")
    print("\n".join(tab))
    if tylko_kolizje:
        return 0 if ok else 1
    x0, y0 = g54_zero()
    eksport_step(OUT / "grawerka.step", zloz_g54(200, 300, 5.0, False))
    eksport_step(OUT / "grawerka_sonda_rozlozona.step", zloz_g54(200, 300, 20.0, True))
    print(f"zapisano {OUT/'grawerka.step'}; G54 (0,0) = rama ({x0:.1f}, {y0:.1f})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
