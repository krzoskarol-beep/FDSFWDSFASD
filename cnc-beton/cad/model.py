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
# Wszystkie wymiary pochodne są w geometria.py (jedno źródło dla calc/, cad/ i DXF – przegląd p. 1).
import geometria as G  # noqa: E402
from geometria import *  # noqa: E402,F401,F403
_TY_MAX, _FREZ_Y_MIN = G._TY_MAX, G._FREZ_Y_MIN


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
    for s in (-1, 1):            # zderzaki krańcówek Y na tylnych KP08 (geometria.ZDERZAK_Y_*)
        x0, x1 = sorted((s * ZDERZAK_Y_X[0], s * ZDERZAK_Y_X[1]))
        y0 = ZDERZAK_Y_Y
        c.append(Czesc(f"zderzak_krancowki_Y_{s:+d}",
                       box(x0, x1, y0, y0 + KAT_T, *ZDERZAK_Y_Z).union(
                           box(x0, x1, y0, KP08_Y + 6.5, ZDERZAK_Y_Z[0], ZDERZAK_Y_Z[0] + KAT_T)),
                       "lightsteelblue", "rama"))
    if P.STOPKI_SRODKOWE:
        c += stopki_srodkowe()
    return c


def stopki_kotwiace():
    """4 kątowniki stalowe 60×60×5 na zewnętrznych ścianach poprzeczek z wkrętem do betonu (docs/15 rozdz. 6).
    Pionowa półka przy poprzeczce (M5 + nakrętki T w rowku Z 45), pozioma na posadzce, na zewnątrz ramy."""
    c = []
    L, A, T = P.KOTWA_L, KOTWA_A, KOTWA_T
    d, _, _, _ = P.KOTWA_WKRET
    for sy in (-1, 1):
        y0, y1 = sorted((sy * KOTWA_Y0, sy * (KOTWA_Y0 + A)))
        yp0, yp1 = sorted((sy * KOTWA_Y0, sy * (KOTWA_Y0 + T)))
        for sx in (-1, 1):
            x = sx * P.KOTWA_X
            kat = box(x - L / 2, x + L / 2, yp0, yp1, 0, A).union(box(x - L / 2, x + L / 2, y0, y1, 0, T))
            c.append(Czesc(f"kotwa_katownik_{sx:+d}{sy:+d}", kat, "dimgray", "rama"))
            yo = sy * KOTWA_OTW_Y
            # wkręt do betonu: łeb z kołnierzem (SW 13, kołnierz Ø17) na półce + trzpień w otworze półki (część
            # w betonie poniżej posadzki pominięta – model nie ma brył pod Z = 0)
            wk = cyl_z(T, T + 7, x, yo, 8.5).union(cyl_z(0, T, x, yo, d / 2))
            c.append(Czesc(f"kotwa_wkret_{sx:+d}{sy:+d}", wk, "silver", "rama"))
    return c


def posadzka():
    """Posadzka jako bryła odniesienia (grupa rama): części pod Z = 0 (trzpień wkrętu kotwy) przestają być
    niewidoczne dla kontroli kolizji. Płaszczyzna Z = 0 to wierzch posadzki; nierówności celowo poza modelem
    (stopki mają regulację 25–60 mm, parametry.H_STOPA przyjęte 35 mm)."""
    return [Czesc("posadzka", box(-780, 820, -780, 620, -P.POSADZKA_GR, 0.0), "gray70", "rama")]


def balast():
    """2 worki piasku po 25 lb przewieszone przez poprzeczki na zewnątrz ramy (docs/15). Worek na środku
    poprzeczki kolidował z frezarką i torem X przy skrajnym Y – ta kontrola to wykryła."""
    dx, dy, h = P.BALAST_WYM
    out = []
    for s in (-1, 1):
        y0, y1 = sorted((s * BALAST_Y0, s * (BALAST_Y0 + dy)))
        out.append(Czesc(f"balast_{'P' if s < 0 else 'T'}", box(-dx / 2, dx / 2, y0, y1, 0.0, h), "black", "rama"))
    return out


def _wzorzec(xw, yw):
    """Wierzch 2·pol × 2·pol na wysokości h, skos 45° od +X i od +Y (jak nadzor.WzorzecPosadzki)."""
    pol, skos, h = WZORZEC_WYM
    sx = (cq.Workplane("XZ").polyline([(-pol, 0), (pol + skos, 0), (pol, h), (-pol, h)]).close()
          .extrude(-2 * pol).translate((0, -pol, 0)))
    sy = (cq.Workplane("YZ").polyline([(-pol, 0), (pol + skos, 0), (pol, h), (-pol, h)]).close()
          .extrude(2 * pol).translate((-pol, 0, 0)))
    return sx.union(sy).translate((xw, yw, 0))


def czesci_akcesoriow():
    """Akcesoria pomiarowe w układzie ramy (grupa rama): czujnik długości, podkładka, wzorzec poślizgu.
    Jedno źródło dla cad/akcesoria.py (położenia pracy) i złożenia 1:1 (cad/szczegoly.py przez zloz())."""
    def _r(xg, yg):
        x0, y0 = g54_zero()
        return x0 + xg, y0 + yg
    out = []
    x_pion = RAIL_X - 10.0 - WSP_DYST
    xs, ys = _r(*CZUJNIK_DL_G54)
    z0, z1 = CZUJNIK_DL_WSP_Z[0], CZUJNIK_DL_H
    zk = z1 - CZUJNIK_KAPTUREK_H
    korpus = cyl_z(z0, zk, xs, ys, CZUJNIK_DL_R).cut(cyl_z(z0 - 0.1, zk + 0.1, xs, ys, CZUJNIK_TULEJA_R))
    out.append(Czesc("czujnik_dlugosci_korpus", korpus, "red", "rama"))
    out.append(Czesc("czujnik_dlugosci_tloczek", cyl_z(z0 + 1.0, z1 - 0.5, xs, ys, CZUJNIK_TLOCZEK_R), "red", "rama"))
    out.append(Czesc("czujnik_dlugosci_kapturek", cyl_z(zk, z1, xs, ys, CZUJNIK_DL_R), "red", "rama"))
    out.append(Czesc("czujnik_dlugosci_wspornik",
                     box(-x_pion, xs - CZUJNIK_DL_R + 1, ys - 10, ys + 10, *CZUJNIK_DL_WSP_Z).union(
                         box(-x_pion, -x_pion + WSP_T, ys - 10, ys + 10, CZUJNIK_DL_WSP_Z[0], WSP_Z[1])),
                     "gray70", "rama"))
    xp, yp = _r(*PODKLADKA_G54)
    out.append(Czesc("podkladka_odniesienia", cyl_z(CZUJNIK_DL_WSP_Z[0], PODKLADKA_H, xp, yp, PODKLADKA_R),
                     "red", "rama"))
    out.append(Czesc("podkladka_wspornik",
                     box(xp + PODKLADKA_R - 1, x_pion, yp - 10, yp + 10, 0.5, CZUJNIK_DL_WSP_Z[0]).union(
                         box(x_pion - WSP_T, x_pion, yp - 10, yp + 10, 0.5, WSP_Z[1])), "gray70", "rama"))
    for i, xy in enumerate(WZORCE_G54):                  # S7 i S7b (obrót ramy, docs/15 rozdz. 5)
        xw, yw = _r(*xy)
        out.append(Czesc("wzorzec_poslizgu" + ("" if i == 0 else f"_{i + 1}"), _wzorzec(xw, yw), "red", "rama"))
    return out


def _rura_prost(os_, u0, u1, a0, a1, z0, z1, otwarta=True):
    """Odcinek łańcucha/korpus złącza: prostopadłościan zewn. (u wzdłuż osi `os_`, a – szerokość) z wnętrzem
    otwartym w osi (ścianki: PROW_SC góra/dół, (W − w)/2 boki)."""
    u0, u1 = sorted((u0, u1))
    bw = (PROW_W - PROW_w) / 2
    if os_ == "X":
        zew = box(u0, u1, a0, a1, z0, z1)
        wew = box(u0 - 0.5, u1 + 0.5, a0 + bw, a1 - bw, z0 + PROW_SC, z1 - PROW_SC)
    else:
        zew = box(a0, a1, u0, u1, z0, z1)
        wew = box(a0 + bw, a1 - bw, u0 - 0.5, u1 + 0.5, z0 + PROW_SC, z1 - PROW_SC)
    return zew.cut(wew) if otwarta else zew


def _luk(os_, ub, zc, a0, a1, s):
    """Łuk 180° łańcucha: półpierścień wokół osi poprzecznej w (ub, zc), po stronie s·u (s = ±1)."""
    bw = (PROW_W - PROW_w) / 2
    ro, ri = PROW_R + PROW_H / 2, PROW_R - PROW_H / 2
    rwo, rwi = PROW_R + PROW_h / 2, PROW_R - PROW_h / 2
    if os_ == "X":
        polowa = box(*sorted((ub, ub + s * 60)), a0 - 1, a1 + 1, zc - 60, zc + 60)
        zew = cyl_y(a0, a1, ub, zc, ro).cut(cyl_y(a0 - 1, a1 + 1, ub, zc, ri))
        wew = cyl_y(a0 + bw, a1 - bw, ub, zc, rwo).cut(cyl_y(a0, a1, ub, zc, rwi))
    else:
        polowa = box(a0 - 1, a1 + 1, *sorted((ub, ub + s * 60)), zc - 60, zc + 60)
        zew = cyl_x(a0, a1, ub, zc, ro).cut(cyl_x(a0 - 1, a1 + 1, ub, zc, ri))
        wew = cyl_x(a0 + bw, a1 - bw, ub, zc, rwo).cut(cyl_x(a0, a1, ub, zc, rwi))
    return zew.intersect(polowa).cut(wew.intersect(polowa))


def _lancuch(os_, m, b, f, zd, zg, a0, a1, s):
    """Ogniwa: odcinek górny m → b, łuk, odcinek dolny b → f (zd, zg – spody odcinków)."""
    w = _luk(os_, b, (zd + zg + PROW_H) / 2, a0, a1, s)
    for u0, z0 in ((m, zg), (f, zd)):
        if abs(b - u0) > 0.01:
            w = w.union(_rura_prost(os_, u0, b, a0, a1, z0, z0 + PROW_H))
    return w


def _zlacze(os_, u_lancuch, s, a0, a1, z0, jezyk_dol):
    """Złącze końcowe (bryła zastępcza): korpus PROW_ZK otwarty w osi + język PROW_ZJ (przedłużenie ścianki
    mocującej: dolnej przy jezyk_dol, górnej w przeciwnym razie). s – zwrot od łańcucha do złącza."""
    u1 = u_lancuch + s * PROW_ZK
    u2 = u1 + s * PROW_ZJ
    zj = (z0, z0 + PROW_SC) if jezyk_dol else (z0 + PROW_H - PROW_SC, z0 + PROW_H)
    korpus = _rura_prost(os_, u_lancuch, u1, a0, a1, z0, z0 + PROW_H)
    jez = box(*sorted((u1, u2)), a0, a1, *zj) if os_ == "X" else box(a0, a1, *sorted((u1, u2)), *zj)
    return korpus.union(jez)


def prowadniki(tx, by):
    """Prowadniki kablowe 15 × 30 R38 (P.PROWADNIKI, geometria „prowadniki kablowe”): łańcuch X za belką na
    korytku z kątownika 2" (2 kątowniki narożne R9 przy płytach wózków Y), łańcuch Y na posadzce przy +X.
    Ogniwa zmieniają kształt z ruchem (łuk wędruje) – w animacji Blendera pomijane (cad/blender/eksport.py)."""
    c = []
    # --- X
    px = prowadnik_x(tx, by)
    y0, y1 = px["y"]
    c.append(Czesc("prowadnik_X_ogniwa", _lancuch("X", px["xm"], px["xb"], px["xf"], PROW_X_ZD, PROW_X_ZG, y0, y1, -1),
                   "black", "brama"))
    c.append(Czesc("prowadnik_X_zlacze_ruchome", _zlacze("X", px["xm"], 1, y0, y1, PROW_X_ZG, True), "black", "wozek_x"))
    c.append(Czesc("prowadnik_X_zlacze_stale", _zlacze("X", px["xf"], 1, y0, y1, PROW_X_ZD, True), "black", "brama"))
    c.append(Czesc("wspornik_prowadnika_X", box(tx + WSP_PX_X[0], tx + WSP_PX_X[1], by + WSP_PX_Y[0], by + WSP_PX_Y[1],
                                                PROW_X_ZG - WSP_PX_T, PROW_X_ZG), "lightsteelblue", "wozek_x"))
    ky0, ky1 = by + KORYTKO_Y[0], by + KORYTKO_Y[1]
    c.append(Czesc("korytko_X", box(*KORYTKO_X, ky0, ky1, KORYTKO_Z[0], KORYTKO_Z[0] + KAT_T).union(
        box(*KORYTKO_X, ky0, ky0 + KAT_T, *KORYTKO_Z)), "lightsteelblue", "brama"))
    for s in (-1, 1):            # kątownik narożny R9: półka na płycie wózka Y, półka na pionie korytka
        xp = s * PY_X_IN
        ya = ky0 + KAT_T
        k = box(*sorted((xp, xp - s * 4.0)), ya, ya + 20.0, KAT_KORYTKA_Z, KAT_KORYTKA_Z + 20.0).union(
            box(*sorted((xp, xp - s * 20.0)), ya, ya + 4.0, KAT_KORYTKA_Z, KAT_KORYTKA_Z + 20.0))
        c.append(Czesc(f"katownik_korytka_X_{s:+d}", k, "silver", "brama"))
    # --- Y
    py = prowadnik_y(by)
    x0, x1 = py["x"]
    c.append(Czesc("prowadnik_Y_ogniwa", _lancuch("Y", py["ym"], py["yb"], py["yf"], PROW_Y_ZD, PROW_Y_ZG, x0, x1, 1),
                   "black", "brama"))
    c.append(Czesc("prowadnik_Y_zlacze_ruchome", _zlacze("Y", py["ym"], -1, x0, x1, PROW_Y_ZG, True), "black", "brama"))
    c.append(Czesc("prowadnik_Y_zlacze_stale", _zlacze("Y", py["yf"], -1, x0, x1, PROW_Y_ZD, False), "black", "rama"))
    xo = PY_X_IN + P.GRUBOSC_PLYTY
    t = PLASK[1]
    c.append(Czesc("wspornik_prowadnika_Y_ruchomy",
                   box(xo, xo + t, by + WSP_PY_Y[0], by + WSP_PY_Y[1], WSP_PY_Z, WSP_PY_Z + WSP_PY_PION).union(
                       box(xo, WSP_PY_XK, by + WSP_PY_Y[0], by + WSP_PY_Y[1], WSP_PY_Z, WSP_PY_Z + t)),
                   "lightsteelblue", "brama"))
    c.append(Czesc("wspornik_prowadnika_Y_staly",
                   box(*WSP_PYS_X, *WSP_PYS_Y, *WSP_PYS_Z).union(
                       box(WSP_PYS_X[0], WSP_PYS_XK, *WSP_PYS_Y, WSP_PYS_Z[0], WSP_PYS_Z[0] + t)),
                   "lightsteelblue", "rama"))
    return c


def stopki_srodkowe():
    """2 stopki pod osią szyn Y w połowie długości na wspornikach z kątownika 2" (rewizja K1, jak ../cnc-drewno)."""
    c = []
    for s in (-1, 1):
        x = s * STOPKA_SR_X
        z_n = WSP_Z[0] - STOPKA_NAKRETKA_H
        c.append(Czesc(f"stopka_srodkowa_{s:+d}",
                       cyl_z(0, 8, x, 0, 20).union(cyl_z(8, WSP_Z[0], x, 0, 5)).union(cyl_z(z_n, WSP_Z[0], x, 0, 9.8)),
                       "black", "rama"))
        x0, x1 = sorted((s * WSP_X[0], s * WSP_X[1]))
        xi0, xi1 = sorted((s * WSP_X[0], s * (WSP_X[0] + WSP_T)))
        wsp = box(x0, x1, -WSP_L / 2, WSP_L / 2, WSP_Z[0], WSP_Z[0] + WSP_T).union(
            box(xi0, xi1, -WSP_L / 2, WSP_L / 2, *WSP_Z))
        c.append(Czesc(f"wspornik_stopki_{s:+d}", wsp, "lightsteelblue", "rama"))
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
        # nakrętka Y: blok antyluzowy pod półką poziomą kątownika 2" na zewnętrznej ścianie płyty (przegląd W7)
        xs = s * SRUBA_Y_X
        yb = ty + KNY_DY
        c.append(Czesc(f"nakretka_Y_{s:+d}", box(xs - BLOK[0] / 2, xs + BLOK[0] / 2, yb - BLOK[1] / 2, yb + BLOK[1] / 2,
                                                 P.Z_SRUBA_Y - BLOK_OS, P.Z_SRUBA_Y + BLOK_OS), "white", "brama"))
        xo = s * (PY_X_IN + P.GRUBOSC_PLYTY)
        xa0, xa1 = sorted((xo, xo + s * KAT_T))
        xb0, xb1 = sorted((xo, xo + s * KAT2_A))
        c.append(Czesc(f"katownik_nakretki_Y_{s:+d}",
                       box(xa0, xa1, yb - KNY_L / 2, yb + KNY_L / 2, KNY_Z0, KNY_Z0 + KAT2_A).union(
                           box(xb0, xb1, yb - KNY_L / 2, yb + KNY_L / 2, KNY_Z0, KNY_Z0 + KAT_T)),
                       "lightsteelblue", "brama"))
    c.append(Czesc("belka_rura_1x2", box(-P.BELKA_L / 2, P.BELKA_L / 2, ty - P.RURA_B / 2, ty + P.RURA_B / 2,
                                         *P.Z_BELKA), "dimgray", "brama"))
    c.append(Czesc(f"tor_X_{P.TOR_X_PROFIL}", box(-P.TOR_X_L / 2, P.TOR_X_L / 2, ty + TOR_Y[0], ty + TOR_Y[1], *TOR_Z),
                   "gray70", "brama"))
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
    # nakrętka X: blok antyluzowy na przedniej ścianie pionowej płytki jarzma (przegląd W7)
    ys = by + SRUBA_X_DY
    c.append(Czesc("nakretka_X", box(tx - BLOK[1] / 2, tx + BLOK[1] / 2, ys - BLOK_OS, ys + BLOK_OS,
                                     BELKA_ZC - BLOK[0] / 2, BELKA_ZC + BLOK[0] / 2), "white", "wozek_x"))
    # jarzmo: płytka pozioma 2 mm nad torem 2080, płytka pionowa za blokiem; kątownik k1 (płyta X ↔ płytka pozioma,
    # nad płytką) i k2 (w narożu płytki poziomej i pionowej, pod płytką)
    zj, yn, t, (ka, kb) = JARZMO_ZJ, by + JARZMO_YN, P.GRUBOSC_PLYTY, KAT_JARZMA
    zt, yp = zj + t, by + PX_Y[1]
    c.append(Czesc("jarzmo_nakretki_X", box(tx - 15, tx + 15, yp, yn + t, zj, zt).union(
        box(tx - 15, tx + 15, yn, yn + t, JARZMO_Z0, zj)), "steelblue", "wozek_x"))
    k1 = box(tx - 15, tx + 15, yp, yp + KAT_T, zt, zt + kb).union(box(tx - 15, tx + 15, yp, yp + ka, zt, zt + KAT_T))
    k2 = box(tx - 15, tx + 15, yn - KAT_T, yn, zj - KAT_K2[1], zj).union(
        box(tx - 15, tx + 15, yn - KAT_K2[0], yn, zj - KAT_T, zj))
    c.append(Czesc("katownik_jarzma_1", k1, "lightsteelblue", "wozek_x"))
    c.append(Czesc("katownik_jarzma_2", k2, "lightsteelblue", "wozek_x"))
    # stół Z (korpus stały na płycie X) – gabaryt
    zs0 = PX_Z[0] - 10
    c.append(Czesc("stol_Z_SFU1605", box(tx - ZSLIDE[0] / 2, tx + ZSLIDE[0] / 2, by + ZSLIDE_Y[0], by + ZSLIDE_Y[1],
                                         zs0, zs0 + ZSLIDE[2]), "lightgray", "kupne"))
    c.append(Czesc("silnik_Z", box(tx - 21, tx + 21, by + ZSLIDE_Y[0], by + ZSLIDE_Y[1] , zs0 + ZSLIDE[2],
                                   zs0 + ZSLIDE[2] + P.SILNIK_Z_DL), "dimgray", "kupne"))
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
    # stopki kotwiące (opcja, docs/15 rozdz. 6) – tu, nie w rama(): ../cnc-drewno składa ramę z rama() i ich nie ma
    kotwy = stopki_kotwiace() if getattr(P, "STOPKI_KOTWIACE", False) else []
    kotwy += prowadniki(tx, by) if getattr(P, "PROWADNIKI", False) else []   # jw. – drewno ich nie ma
    # kompletna maszyna w położeniu pracy: posadzka, balast i akcesoria pomiarowe (tylko beton – drewno
    # składa własny zloz() z rama()/brama()/wozek_x(), więc ich nie dziedziczy)
    return rama() + kotwy + posadzka() + balast() + czesci_akcesoriow() + brama(by) + wozek_x(tx, ty, tz, sonda)


def zloz_g54(x, y, z=5.0, sonda=False):
    """Frez w punkcie G54 (0..400, 0..600) – G54 zero = narożnik pola pracy."""
    x0, y0 = g54_zero()
    return zloz(x0 + x, y0 + y, z, sonda)


# ------------------------------------------------------------------ kolizje
def _objetosc_wspolna(a: cq.Workplane, b: cq.Workplane) -> float:
    try:
        return a.intersect(b).val().Volume()
    except Exception:
        return 0.0


# Jawna lista STYKÓW ZAMIERZONYCH (przegląd W2). Para przedrostków nazw → (maks. zagłębienie [mm], opis).
# Zagłębienie = najmniejszy wymiar części wspólnej obu brył (model uproszczony: kółko V jako walec wchodzi w profil
# na głębokość V, śruba przechodzi przez nakrętkę na całą średnicę itd.). Para spoza listy: część wspólna > 1 mm³
# = KOLIZJA, a prześwit < P.LUZ_MIN = BŁĄD LUZU – chyba że jest w LUZY_PONIZEJ_MIN z uzasadnieniem i dolną granicą.
STYKI = {
    ("kolo_Y", "szyna"): (1.7, "V kółka w rowku szyny 2040 (1,6 mm)"),
    ("kolo_X", "tor_X"): (1.7, "V kółka w rowku toru 2080 (1,6 mm)"),
    ("frez", "posadzka"): (3.01, "grawer: koniec frezu pracuje do 3 mm pod powierzchnią posadzki (Z −3 okna)"),
    ("sonda", "posadzka"): (0.01, "dotyk stopki sondy przy sondowaniu (stopka na Z = 0)"),
    ("kolo_Y", "plyta_wozka_Y"): (0.0, "kółko na tulejce 6 mm – styk tylko przez śrubę (model: brak)"),
    ("kolo_X", "plyta_wozka_X"): (0.0, "jw."),
    ("nakretka_Y", "sruba_Y"): (8.01, "śruba Tr8 przechodzi przez blok nakrętki"),
    ("nakretka_X", "sruba_X"): (8.01, "śruba Tr8 przechodzi przez blok nakrętki"),
    ("nakretka_Y", "katownik_nakretki_Y"): (0.0, "czoło bloku przykręcone do półki poziomej"),
    ("nakretka_X", "jarzmo"): (0.0, "czoło bloku przykręcone do płytki pionowej jarzma"),
    ("katownik_nakretki_Y", "plyta_wozka_Y"): (0.0, "półka pionowa na zewnętrznej ścianie płyty"),
    ("stopka_", "plyta_narozna"): (6.36, "trzpień M10 przez płytę narożną"),
    ("stopka_srodkowa", "wspornik_stopki"): (3.21, "trzpień M10 wkręcony w półkę wspornika"),
    ("wspornik_stopki", "szyna"): (0.0, "półka pozioma pod szyną (styk)"),
    ("uchwyt", "frezarka"): (40.01, "obejma 65 mm na korpusie frezarki (bryła zastępcza: pełny prostopadłościan 40 mm)"),
    ("uchwyt", "sonda"): (0.0, "wspornik sondy przykręcony do obejmy od strony +X"),
    ("tulejka", "frezarka"): (22.01, "tulejka w wrzecionie (bryła zastępcza)"),
    ("tulejka", "frez"): (6.01, "chwyt frezu w tulejce"),
    ("frezarka", "oslona"): (3.01, "pierścień osłony na korpusie (bryła zastępcza)"),
    ("uchwyt", "oslona"): (3.01, "osłona przykręcona do obejmy"),
    ("krociec", "oslona"): (3.01, "króciec w pierścieniu osłony"),
    ("frezarka", "krociec"): (11.0, "kolano króćca przy korpusie (bryła zastępcza)"),
    ("uchwyt", "krociec"): (32.01, "króciec przez obejmę (bryła zastępcza)"),
    ("sonda", "oslona"): (3.01, "wspornik sondy na osłonie"),
    ("sonda", "sonda"): (12.01, "części sondy"),
    ("uchwyt", "stol_Z"): (0.0, "obejma na wózku stołu Z"),
    ("silnik_Z", "stol_Z"): (0.0, "silnik na stole"),
    ("plyta_wozka_X", "stol_Z"): (0.0, "stół Z przykręcony do płyty"),
    ("plyta_narozna", "poprzeczka"): (0.0, "poprzeczka na płycie narożnej"),
    ("poprzeczka", "szyna"): (0.0, "szyna na poprzeczce"),
    ("belka", "plyta_wozka_Y"): (0.0, "rura między płytami wózków Y"),
    ("belka", "tor_X"): (0.0, "tor na czole rury"),
    ("belka", "sruba_X"): (0.0, "–"),
    ("silnik_X", "plyta_wozka_Y"): (0.0, "silnik X na prawej płycie"),
    ("sruba_X", "plyta_wozka_Y"): (6.36, "śruba X przez otwór w płycie (KFL08 / sprzęgło)"),
    ("silnik_X", "sruba_X"): (8.01, "śruba X w sprzęgle przy wałku silnika (bryła zastępcza)"),
    ("sprzeglo_Y", "sruba_Y"): (8.01, "czop śruby w sprzęgle"),
    ("sprzeglo_Y", "silnik_Y"): (0.0, "–"),
    ("jarzmo", "plyta_wozka_X"): (0.0, "jarzmo przy tylnej ścianie płyty X"),
    ("katownik_jarzma", "jarzmo"): (0.0, "kątowniki przykręcone do płytek jarzma"),
    ("katownik_jarzma", "plyta_wozka_X"): (0.0, "k1 na tylnej ścianie płyty X"),
    ("pret", "plyta_wozka_Y"): (6.36, "pręt M8 przez płytę"),
    ("pret", "belka"): (8.01, "pręt M8 wewnątrz rury (rura jako bryła pełna)"),
    ("lozysko", "sruba_Y"): (8.01, "śruba Y w łożysku KP08"),
    ("lozysko", "plyta_narozna"): (0.0, "KP08 na płycie narożnej"),
    ("prowadnik_X", "prowadnik_X"): (0.0, "ogniwa przy złączach końcowych"),
    ("prowadnik_Y", "prowadnik_Y"): (0.0, "jw."),
    ("prowadnik_X", "wspornik_prowadnika_X"): (0.0, "złącze ruchome łańcucha X na płytce na jarzmie"),
    ("prowadnik_X", "korytko_X"): (0.0, "odcinek dolny łańcucha X i złącze stałe na korytku"),
    ("wspornik_prowadnika_X", "jarzmo"): (0.0, "płytka na płytce poziomej jarzma (śruby M4 kątownika k2)"),
    ("katownik_korytka", "korytko_X"): (0.0, "kątownik narożny R9 na półce i pionie korytka"),
    ("katownik_korytka", "plyta_wozka_Y"): (0.0, "kątownik narożny R9 na wewnętrznej ścianie płyty wózka Y"),
    ("prowadnik_Y", "wspornik_prowadnika_Y"): (0.0, "złącza łańcucha Y pod wspornikami"),
    ("wspornik_prowadnika_Y_ruchomy", "plyta_wozka_Y"): (0.0, "część pionowa wspornika na zewnętrznej ścianie płyty"),
    ("prowadnik_Y", "posadzka"): (0.0, "odcinek dolny łańcucha Y leży na posadzce"),
    ("zderzak_krancowki_Y", "lozysko_KP08"): (3.19, "półka zderzaka na uchu KP08 (model uproszczony: KP08 jako pełny "
                                                 "prostopadłościan; ucho ma 6 mm)"),
}

# Pary, które w modelu uproszczonym (bryły zastępcze, gabaryty) są bliżej niż LUZ_MIN – dolna granica i powód.
# Model 1:1 (cad/szczegoly.py + Blender) sprawdza je na prawdziwych kształtach.
LUZY_PONIZEJ_MIN = {
    ("szyna", "plyta_wozka_Y"): (1.0, "układ kółek V z tulejką 6 mm: ściana płyty 1,1 mm od bocznej ścianki szyny 2040 "
                                      "(OpenBuilds: 1,1–1,45 mm). Od strony szyny płyta ma tylko łby stożkowe wpuszczone "
                                      "– model 1:1 sprawdza łby, Blender ruch"),
    ("tor_X", "plyta_wozka_X"): (1.0, "jw. dla wózka X na torze 2080"),
}


def _w_liscie(a, b, lista):
    for (x, y), v in lista.items():
        if (a.startswith(x) and b.startswith(y)) or (a.startswith(y) and b.startswith(x)):
            return v
    return None


def _glebokosc(a: cq.Workplane, b: cq.Workplane):
    """(objętość wspólna [mm³], zagłębienie [mm] = najmniejszy wymiar części wspólnej)."""
    try:
        w = a.intersect(b).val()
        v = w.Volume()
        if v <= 0:
            return 0.0, 0.0
        bb = w.BoundingBox()
        return v, min(bb.xlen, bb.ylen, bb.zlen)
    except Exception:
        return 0.0, 0.0


def _odstep_bb(A, B):
    return max(B.xmin - A.xmax, A.xmin - B.xmax, B.ymin - A.ymax, A.ymin - B.ymax, B.zmin - A.zmax, A.zmin - B.zmax)


def analiza_par(czesci, tol=1.0, luz_min=None, styki=None, luzy=None, statyczne=("rama",)):
    """Każda para (bez rama–rama) z prześwitem bryłowym < luz_min: dict(a, b, typ, wartosc, ok).
    typ: 'styk' (para z STYKI, wartosc = zagłębienie), 'kolizja' (część wspólna poza STYKI lub za głęboko),
    'luz' (brak części wspólnej, wartosc = prześwit [mm])."""
    luz_min = P.LUZ_MIN if luz_min is None else luz_min
    styki = STYKI if styki is None else styki
    luzy = LUZY_PONIZEJ_MIN if luzy is None else luzy
    out = []
    bb = {c.nazwa: c.bryla.val().BoundingBox() for c in czesci}
    for i, a in enumerate(czesci):
        for b in czesci[i + 1:]:
            if a.grupa in statyczne and b.grupa in statyczne:
                continue
            if _odstep_bb(bb[a.nazwa], bb[b.nazwa]) >= luz_min:
                continue
            styk = _w_liscie(a.nazwa, b.nazwa, styki)
            v, g = _glebokosc(a.bryla, b.bryla)
            if v > tol:
                ok = styk is not None and g <= styk[0] + 1e-6
                out.append(dict(a=a.nazwa, b=b.nazwa, typ="styk" if ok else "kolizja", wartosc=g, objetosc=v, ok=ok))
                continue
            if styk is not None:
                continue
            d = a.bryla.val().distance(b.bryla.val())
            if d < luz_min - 1e-6:
                wyj = _w_liscie(a.nazwa, b.nazwa, luzy)
                ok = wyj is not None and d >= wyj[0] - 1e-6
                out.append(dict(a=a.nazwa, b=b.nazwa, typ="luz", wartosc=d, objetosc=0.0, ok=ok))
    return out


def kolizje(czesci, tol=1.0, **kw):
    """Naruszenia: kolizje (część wspólna poza listą styków lub za głęboko) i prześwity < LUZ_MIN.
    Zwraca (a, b, wartość) – dla kolizji objętość [mm³], dla luzu prześwit [mm] ze znakiem minus."""
    return [(r["a"], r["b"], r["objetosc"] if r["typ"] == "kolizja" else -r["wartosc"])
            for r in analiza_par(czesci, tol, **kw) if not r["ok"]]


def poza_podloga(czesci):
    """Części (poza frezem i szczotką osłony) poniżej posadzki."""
    return [(c.nazwa, c.bryla.val().BoundingBox().zmin) for c in czesci
            if c.bryla.val().BoundingBox().zmin < -1e-6
            and not c.nazwa.startswith(("frez", "sonda", "posadzka", "kotwa_wkret"))]


def polozenia_skrajne():
    xs, ys = X_OKNO, Y_OKNO
    out = []
    for x in xs:
        for y in ys:
            out.append(("frez", x, y, -3.0, False))
            out.append(("frez", x, y, 60.0, False))
    out.append(("sonda", xs[1] - 1, ys[0], 20.0, True))
    out.append(("sonda", xs[0], ys[1], 20.0, True))
    if P.STOPKI_SRODKOWE:          # skraj X na wysokości stopek środkowych (Y 0): frez nisko, sonda rozłożona i schowana
        for x in xs:
            out.append(("frez przy stopce środkowej", x, 0.0, -3.0, False))
        out.append(("sonda przy stopce środkowej", xs[1] - 1, 0.0, 20.0, True))
        out.append(("sonda przy stopce środkowej", xs[0], 0.0, 20.0, True))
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
                     + ("; ".join(f"{a}×{b} " + (f"{v:.0f} mm³" if v >= 0 else f"prześwit {-v:.2f} mm")
                                  for a, b, v in k) + ("; " if k and p else "")
                        + "; ".join(f"{n} z={zz:.1f}" for n, zz in p) or "–") + " |")
    return ok, linie


def tabela_stykow():
    t = ["## Styki zamierzone (jawna lista – cad/model.py STYKI)\n", "| część A | część B | maks. zagłębienie [mm] | opis |",
         "|---|---|---:|---|"]
    t += [f"| {a}* | {b}* | {g:.2f} | {o} |" for (a, b), (g, o) in STYKI.items()]
    t += ["", f"## Prześwity poniżej {P.LUZ_MIN:g} mm dopuszczone z dolną granicą\n", "| część A | część B | min. [mm] | powód |",
          "|---|---|---:|---|"]
    t += [f"| {a}* | {b}* | {g:.2f} | {o} |" for (a, b), (g, o) in LUZY_PONIZEJ_MIN.items()]
    return "\n".join(t) + "\n"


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
    _powtarzalne().ustal_step(sciezka)


def _powtarzalne():
    """cad/powtarzalne.py ładowany po ścieżce – model importują też cnc-drewno i Blender z innym sys.path."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("powtarzalne", Path(__file__).with_name("powtarzalne.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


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
        f"Kryterium: każda para części (poza rama–rama) ma prześwit ≥ {P.LUZ_MIN:g} mm albo jest na liście styków "
        "zamierzonych i nie przekracza ich maks. zagłębienia (niżej). Wynik OK = brak naruszeń.\n\n"
        + "\n".join(tab) + "\n\n" + tabela_stykow(), encoding="utf-8")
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
