"""Symulator maszyny i powierzchni do testów bez sprzętu.

To NIE jest symulacja fizyki skrawania. Model obejmuje tylko to, co da się sprawdzić
w programie: geometrię powierzchni, pozycję narzędzia i stopki sondy, logikę G38.x
grblHAL (stan początkowy, ALARM 4/5), raporty [PRB], blokadę wrzeciona i to, gdzie
ostrze znalazło się względem prawdziwej powierzchni. Ugięcia ramy, luzy, zużycie
diamentu i drgania są poza modelem – te sprawdza plan testów fizycznych (docs/06).
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .gcode import fmt, punkty_luku, slowa


# ------------------------------------------------------------------ powierzchnie
class Powierzchnia:
    """Prawdziwa wysokość betonu w G54. `zaklocenia`: lokalne garby widziane tylko przez sondę
    (pył, kamyk) – {(x, y): (promien, wysokosc)}; usuwane metodą `oczysc()`."""

    def __init__(self, f, opis=""):
        self.f = f
        self.opis = opis
        self.zaklocenia: dict = {}

    def z(self, x, y):
        return self.f(x, y)

    def z_dla_sondy(self, x, y, r_stopki=5.0):
        z = self.f(x, y)
        for (px, py), (r, h) in self.zaklocenia.items():
            if math.hypot(x - px, y - py) <= r + r_stopki:
                z = max(z, self.f(px, py) + h)
        return z

    def oczysc(self):
        self.zaklocenia.clear()


def plaska(z0=0.0):
    return Powierzchnia(lambda x, y: z0, f"płaska z={z0}")


def nachylona(z0=0.0, ax=0.01, ay=-0.005, x0=200.0, y0=300.0):
    return Powierzchnia(lambda x, y: z0 + ax * (x - x0) + ay * (y - y0),
                        f"nachylona {100*ax:.1f}% / {100*ay:.1f}%")


def nierowna(z0=0.0, ax=0.004, amp=0.5, lam=900.0, garb=(200.0, 300.0, 40.0, 0.8)):
    """Pochylenie + długofalowe falowanie (zacieranie) + lokalny garb (łata/naprawa).

    garb = (x, y, sigma, wysokość) – gaussowski. Przy sigma 40 mm i siatce 100 mm garb jest
    „widoczny” tylko, jeśli trafia w węzeł siatki; między węzłami siatka 100 mm go nie
    zobaczy (test test_garb_miedzy_wezlami pokazuje to ograniczenie liczbowo)."""
    gx, gy, gs, gh = garb

    def f(x, y):
        return (z0 + ax * (x - 200) + amp * math.sin(2 * math.pi * x / lam) * math.cos(2 * math.pi * y / (1.3 * lam))
                + gh * math.exp(-((x - gx) ** 2 + (y - gy) ** 2) / (2 * gs ** 2)))
    return Powierzchnia(f, f"nierówna: pochylenie {100*ax:.1f}%, falowanie ±{amp} mm/λ{lam:.0f}, garb {gh} mm σ{gs:.0f}")


# ------------------------------------------------------------------ maszyna
class AlarmMaszyny(Exception):
    pass


class Naruszenie(Exception):
    """Zdarzenie, które w realu oznacza szkodę: frez/sonda w betonie, wrzeciono przy rozłożonej sondzie."""


@dataclass
class SimMaszyna:
    pow: Powierzchnia
    sonda_dx: float = 60.0
    sonda_dy: float = 0.0
    sonda_dz: float = -15.0           # rzeczywiste położenie stopki względem końca frezu
    sonda_rozlozona: bool = False
    sonda_zacieta: bool = False       # rozłożona, ale nigdy nie wyzwala
    szum_sondy: float = 0.0           # sigma [mm]
    wco: list = field(default_factory=lambda: [100.0, 50.0, -80.0])
    granice_mpos: tuple = None        # ((xmin,xmax),(ymin,ymax),(zmin,zmax)) – miękkie krańcówki
    seed: int = 1

    def __post_init__(self):
        self.rng = random.Random(self.seed)
        self.w = [0.0, 0.0, 40.0]     # pozycja robocza końca frezu (G54)
        self.abs = True
        self.tryb = 0
        self.f = 100.0
        self.wrzeciono = False
        self.log: list[str] = []
        self.ciecia: list[tuple] = []  # (x, y, z_narz, z_pow) próbki pod powierzchnią przy włączonym wrzecionie
        self.min_luz_sondy = math.inf  # najmniejszy prześwit stopki sondy nad betonem (poza G38)
        self.min_luz_freza_bez_wrzeciona = math.inf
        self.zatrzymana = False
        self.pauzy = 0

    # -------------------------------------------------------------- pomocnicze
    def mpos(self):
        return [self.w[k] + self.wco[k] for k in range(3)]

    def wyzwolona(self):
        if not self.sonda_rozlozona:
            return True                # schowana: obwód otwarty = stan „wyzwolony”
        if self.sonda_zacieta:
            return False
        sx, sy = self.w[0] + self.sonda_dx, self.w[1] + self.sonda_dy
        return self.w[2] + self.sonda_dz <= self.pow.z_dla_sondy(sx, sy) + 1e-9

    def _sprawdz_granice(self, cel):
        if self.granice_mpos is None:
            return
        for k in range(3):
            m = cel[k] + self.wco[k]
            lo, hi = self.granice_mpos[k]
            if not (lo - 1e-9 <= m <= hi + 1e-9):
                self._alarm(f"ALARM:2 (miękka krańcówka oś {'XYZ'[k]} {m:.3f})")

    def _alarm(self, tekst):
        self.log.append(tekst)
        self.zatrzymana = True
        raise AlarmMaszyny(tekst)

    def _jedz(self, cel, sondowanie=False):
        """Ruch liniowy z próbkowaniem co 0,5 mm: cięcie, kolizje."""
        self._sprawdz_granice(cel)
        x0, y0, z0 = self.w
        x1, y1, z1 = cel
        d = math.dist((x0, y0, z0), (x1, y1, z1))
        n = max(1, int(math.ceil(d / 0.5)))
        for k in range(1, n + 1):
            t = k / n
            x, y, z = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t
            zp = self.pow.z(x, y)
            if z < zp - 1e-9:
                if not self.wrzeciono:
                    raise Naruszenie(f"frez w betonie przy wyłączonym wrzecionie ({x:.2f},{y:.2f}) "
                                     f"o {zp - z:.3f} mm")
                if self.tryb == 0 and ((x1, y1) != (x0, y0) or z1 < z0):
                    raise Naruszenie(f"G0 w materiale ({x:.2f},{y:.2f})")
                self.ciecia.append((x, y, z, zp))
            else:
                self.min_luz_freza_bez_wrzeciona = min(self.min_luz_freza_bez_wrzeciona, z - zp)
            if self.sonda_rozlozona and not sondowanie:
                luz = z + self.sonda_dz - self.pow.z_dla_sondy(x + self.sonda_dx, y + self.sonda_dy)
                self.min_luz_sondy = min(self.min_luz_sondy, luz)
                if luz < -0.5:
                    raise Naruszenie(f"sonda wleczona po betonie ({x:.2f},{y:.2f})")
        self.w = [x1, y1, z1]

    def _cel(self, osie):
        c = list(self.w)
        for k, o in enumerate("XYZ"):
            if o in osie:
                c[k] = osie[o] if self.abs else self.w[k] + osie[o]
        return c

    def _prb(self, ok):
        m = self.mpos()
        self.log.append(f"[PRB:{m[0]:.3f},{m[1]:.3f},{m[2]:.3f}:{1 if ok else 0}]")

    # -------------------------------------------------------------- sondowanie
    def _g38(self, kod, cel):
        szuka_kontaktu = kod in (38.2, 38.3)
        blad_gdy_brak = kod in (38.2, 38.4)
        if szuka_kontaktu and self.wyzwolona():
            self._alarm("ALARM:4 (sonda wyzwolona przed startem G38.2)")
        if not szuka_kontaktu and not self.wyzwolona():
            self._alarm("ALARM:4 (sonda niewyzwolona przed startem G38.4/5)")
        x0, y0, z0 = self.w
        x1, y1, z1 = cel
        if (x0, y0) != (x1, y1):
            raise NotImplementedError("sim: G38 tylko w osi Z")
        if szuka_kontaktu and not self.sonda_zacieta:
            zs = self.pow.z_dla_sondy(x0 + self.sonda_dx, y0 + self.sonda_dy)
            z_kontakt = zs - self.sonda_dz + (self.rng.gauss(0, self.szum_sondy) if self.szum_sondy else 0.0)
            if z1 < z0 and z_kontakt >= z1:
                self._jedz([x0, y0, max(z_kontakt, z1)], sondowanie=True)
                self._prb(True)
                return
        elif not szuka_kontaktu:
            # G38.4/5: szukaj utraty kontaktu; schowana sonda nigdy go nie traci
            self._jedz(cel, sondowanie=True)
            if blad_gdy_brak:
                self._alarm("ALARM:5 (brak zmiany stanu sondy)")
            self._prb(False)
            return
        self._jedz(cel, sondowanie=True)
        self._prb(False)
        if blad_gdy_brak:
            self._alarm("ALARM:5 (sonda nie dotknęła – koniec zakresu)")

    # -------------------------------------------------------------- wykonanie
    def raport_hash(self):
        m = self.mpos()
        self.log += [f"[G54:{fmt(self.wco[0])},{fmt(self.wco[1])},{fmt(self.wco[2])}]",
                     "[G55:0.000,0.000,0.000]", "[G28:0.000,0.000,0.000]", "[G92:0.000,0.000,0.000]",
                     "[TLO:0.000]", f"[PRB:{m[0]:.3f},{m[1]:.3f},{m[2]:.3f}:0]", "ok"]

    def wykonaj(self, linie, stop_na_m0=False):
        for linia in linie:
            if self.zatrzymana:
                return
            ws = slowa(linia)
            if not ws:
                continue
            gk = [round(v, 1) for l, v in ws if l == "G"]
            mk = [int(v) for l, v in ws if l == "M"]
            osie = {l: v for l, v in ws if l in "XYZ"}
            ij = {l: v for l, v in ws if l in "IJR"}
            for l, v in ws:
                if l == "F":
                    self.f = v
            for g in gk:
                if g == 90:
                    self.abs = True
                elif g == 91:
                    self.abs = False
                elif g in (0, 1, 2, 3):
                    self.tryb = int(g)
            if 10 in gk:
                p = {l: v for l, v in ws if l in "LP"}
                if p.get("L") != 2 or p.get("P") != 1:
                    raise NotImplementedError("sim: tylko G10 L2 P1")
                m = self.mpos()
                for k, o in enumerate("XYZ"):
                    if o in osie:
                        self.wco[k] = osie[o]
                self.w = [m[k] - self.wco[k] for k in range(3)]
                self.log.append("ok")
                continue
            for m in mk:
                if m in (3, 4):
                    if self.sonda_rozlozona:
                        raise Naruszenie("wrzeciono uruchomione przy rozłożonej sondzie")
                    self.wrzeciono = True
                elif m == 5:
                    self.wrzeciono = False
                elif m == 0:
                    self.pauzy += 1
                    if stop_na_m0:
                        return
                elif m == 30:
                    self.wrzeciono = False
            g38 = [g for g in gk if 38 <= g < 39]
            if g38:
                self._g38(g38[0], self._cel(osie))
                self.log.append("ok")
                continue
            if osie:
                if self.tryb in (0, 1):
                    self._jedz(self._cel(osie))
                else:
                    cel = self._cel(osie)
                    pts = punkty_luku(self.w[0], self.w[1], cel[0], cel[1], ij.get("I"), ij.get("J"),
                                      ij.get("R"), cw=self.tryb == 2, tol=0.01)
                    z0 = self.w[2]
                    for (px, py, t) in pts:
                        self._jedz([px, py, z0 + (cel[2] - z0) * t])
            self.log.append("ok")

    def tekst_logu(self):
        return "\n".join(self.log)


# ------------------------------------------------------------------ zadanie testowe
def zadanie_tekstowe(tekst="BETON", x0=50.0, y0=150.0, wysokosc=70.0, glebokosc=0.8,
                     okrag=(200.0, 420.0, 70.0), z_bezp=5.0, posuw=600.0, posuw_wglebny=100.0):
    """G-code grawerowania konturów liter (Z=0 na powierzchni) + okrąg G2 – jak z CAM."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    tp = TextPath((0, 0), tekst, size=1.0, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    ext = tp.get_extents()
    sk = wysokosc / ext.height
    wy = ["(zadanie testowe: kontury liter + okrag G2)", "G21 G90 G17 G94", "G54", "M5",
          f"G0 Z{fmt(z_bezp)}", f"G0 X{fmt(x0)} Y{fmt(y0)}", "M3 S30000"]
    for poly in tp.to_polygons(closed_only=True):
        pts = [(x0 + (px - ext.x0) * sk, y0 + (py - ext.y0) * sk) for px, py in poly]
        wy.append(f"G0 Z{fmt(z_bezp)}")
        wy.append(f"G0 X{fmt(pts[0][0])} Y{fmt(pts[0][1])}")
        wy.append(f"G1 Z{fmt(-glebokosc)} F{fmt(posuw_wglebny)}")
        wy.append(f"G1 F{fmt(posuw)}")
        for (px, py) in pts[1:]:
            wy.append(f"G1 X{fmt(px)} Y{fmt(py)}")
        wy.append(f"G0 Z{fmt(z_bezp)}")
    if okrag:
        cx, cy, r = okrag
        wy += [f"G0 X{fmt(cx + r)} Y{fmt(cy)}", f"G1 Z{fmt(-glebokosc)} F{fmt(posuw_wglebny)}",
               f"G2 X{fmt(cx + r)} Y{fmt(cy)} I{fmt(-r)} J0 F{fmt(posuw)}", f"G0 Z{fmt(z_bezp)}"]
    wy += ["M5", "G0 X0 Y0", "M30"]
    return wy


def glebokosci(sim: SimMaszyna, h_mapy, glebokosc, tol_dna=0.05):
    """Rzeczywista głębokość w próbkach dna rowka (pomija wgłębienia i rampy).

    Dno wybieramy po zadanej głębokości odtworzonej z mapy (z_narz - h_mapy ≈ -glebokosc);
    błąd liczymy względem PRAWDZIWEJ powierzchni."""
    wynik = []
    for (x, y, z, zp) in sim.ciecia:
        if h_mapy is not None:
            if abs((z - h_mapy(x, y)) + glebokosc) > tol_dna:
                continue
        wynik.append((x, y, zp - z))
    return wynik
