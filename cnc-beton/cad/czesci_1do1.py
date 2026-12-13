"""Biblioteka części 1:1 (CadQuery): złączne ISO, profile V-slot, kółka V, NEMA 17, KP08, KFL08, sprzęgło,
nakrętka antyluzowa, mikrołącznik, dławnica, przewód.

Każda funkcja buduje część w UKŁADZIE LOKALNYM: oś części = +Z. Złączne: spód łba w Z = 0, trzpień w +Z
(kierunek wkręcania). `ustaw(w, kier, punkt)` obraca +Z na kierunek osi maszyny ("+X", "-Y" …) i przesuwa.

Wymiary: normy ISO (łby, nakrętki, podkładki) i karty katalogowe/oferty z BOM (opis przy każdej funkcji).
Gwinty są kosmetyczne (gładki walec o średnicy nominalnej) – jak w każdym modelu CAD.
"""
from __future__ import annotations

import math

import cadquery as cq

# ------------------------------------------------------------------ narzędzia geometrii
KIER = {"+Z": None, "-Z": ((1, 0, 0), 180), "+X": ((0, 1, 0), 90), "-X": ((0, 1, 0), -90),
        "+Y": ((1, 0, 0), -90), "-Y": ((1, 0, 0), 90)}
WEKTOR = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def ustaw(w: cq.Workplane, kier: str, p=(0.0, 0.0, 0.0), obrot_z: float = 0.0) -> cq.Workplane:
    """Lokalne +Z -> kierunek `kier`, potem przesunięcie do p. obrot_z – obrót wokół własnej osi przed ustawieniem."""
    if obrot_z:
        w = w.rotate((0, 0, 0), (0, 0, 1), obrot_z)
    r = KIER[kier]
    if r:
        w = w.rotate((0, 0, 0), r[0], r[1])
    return w.translate(tuple(p))


def walec(r, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).circle(r).extrude(z1 - z0)


def tuleja(r_zew, r_wew, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).circle(r_zew).circle(r_wew).extrude(z1 - z0)


def szesciokat(s, z0, z1, otwor=0.0):
    """Graniastosłup sześciokątny o rozwartości klucza s."""
    w = cq.Workplane("XY").workplane(offset=z0).polygon(6, s / math.cos(math.pi / 6))
    if otwor:
        w = w.circle(otwor / 2)
    return w.extrude(z1 - z0)


def obrot(punkty):
    """Bryła obrotowa: profil (r, z) obracany wokół osi Z."""
    return cq.Workplane("XZ").polyline(punkty).close().revolve(360, (0, 0, 0), (0, 1, 0))


def pudlo(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def zlacz(ksztalty):
    """Kilka brył jako jedna część (compound – bez kosztownej sumy)."""
    ks = [k.val() if isinstance(k, cq.Workplane) else k for k in ksztalty]
    return cq.Workplane("XY").newObject([cq.Compound.makeCompound(ks)])


# ------------------------------------------------------------------ złączne (ISO)
# d: (dk 4762, k 4762, s 4762 | dk 7380, k 7380, s 7380 | dk 10642, k 10642 | s nakr., m 4032, m 7040 | d podkł., h podkł.)
ZL = {3: dict(dk=5.5, k=3.0, s=2.5, dk7380=5.7, k7380=1.65, s7380=2.0, dk10642=6.72, k10642=1.86, sn=5.5, m=2.4,
              m_nyl=4.0, dp=7.0, hp=0.5),
      4: dict(dk=7.0, k=4.0, s=3.0, dk7380=7.6, k7380=2.2, s7380=2.5, dk10642=8.96, k10642=2.48, sn=7.0, m=3.2,
              m_nyl=5.0, dp=9.0, hp=0.8),
      5: dict(dk=8.5, k=5.0, s=4.0, dk7380=9.5, k7380=2.75, s7380=3.0, dk10642=11.2, k10642=3.1, sn=8.0, m=4.7,
              m_nyl=5.0, dp=10.0, hp=1.0),
      8: dict(dk=13.0, k=8.0, s=6.0, dk7380=14.0, k7380=4.4, s7380=5.0, dk10642=17.9, k10642=4.96, sn=13.0, m=6.8,
              m_nyl=8.0, dp=16.0, hp=1.6),
      10: dict(dk=16.0, k=10.0, s=8.0, dk7380=17.5, k7380=5.5, s7380=6.0, dk10642=22.4, k10642=6.2, sn=16.0, m=8.4,
               m_nyl=10.0, dp=20.0, hp=2.0)}
WPUSZCZENIE = 1.3
DYSTANS_N4 = 2.5
DLUGOSCI = (4, 5, 6, 8, 10, 12, 14, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80)
NAZWY_LBA = {"4762": "ISO 4762 (imbus, łeb walcowy)", "7380": "ISO 7380 (imbus, łeb grzybkowy)",
             "10642": "ISO 10642 (imbus, łeb stożkowy)", "4017": "ISO 4017 (łeb sześciokątny)"}


def dlugosc_std(min_l, max_l=None):
    for L in DLUGOSCI:
        if L >= min_l - 1e-6 and (max_l is None or L <= max_l + 1e-6):
            return L
    raise ValueError(f"brak długości śruby w zakresie {min_l:.1f}–{max_l}")


def sruba(d, L, typ="4762"):
    """Śruba: spód łba w Z = 0, trzpień 0..L (dla łba stożkowego L liczona od wierzchu łba, jak w ISO 10642)."""
    z = ZL[d]
    if typ == "4762":
        leb = walec(z["dk"] / 2, -z["k"], 0).cut(szesciokat(z["s"], -z["k"] - 0.01, -z["k"] + 0.6 * z["k"]))
        return leb.union(walec(d / 2, 0, L))
    if typ == "7380":
        r, k = z["dk7380"] / 2, z["k7380"]
        leb = obrot([(0, 0), (r, 0), (r, -0.3 * k), (0.62 * r, -k), (0, -k)])
        leb = leb.cut(szesciokat(z["s7380"], -k - 0.01, -0.35 * k))
        return leb.union(walec(d / 2, 0, L))
    if typ == "10642":       # wierzch łba w Z = 0 (równo z powierzchnią), stożek 90° w głąb
        r, k = z["dk10642"] / 2, z["k10642"]
        leb = obrot([(0, 0), (r, 0), (d / 2, k), (0, k)]).cut(szesciokat(z["s7380"], -0.01, 0.6 * k))
        return leb.union(walec(d / 2, k, L))
    if typ == "4017":
        return szesciokat(z["sn"], -0.7 * d, 0).union(walec(d / 2, 0, L))
    raise ValueError(typ)


def nakretka(d, z0=0.0, nyloc=False):
    z = ZL[d]
    h = z["m_nyl"] if nyloc else z["m"]
    w = szesciokat(z["sn"], z0, z0 + (z["m"] if nyloc else h), otwor=d)
    if nyloc:
        w = w.union(tuleja(z["sn"] / 2 * 0.95, d / 2, z0 + z["m"], z0 + h))
    return w


def podkladka(d, z0=0.0):
    z = ZL[d]
    return tuleja(z["dp"] / 2, d / 2 + 0.3, z0, z0 + z["hp"])


# ------------------------------------------------------------------ V-slot 20 (OpenBuilds) – rowek i nakrętka T
# Rowek w układzie (w – w poprzek, g – głębokość od ścianki): wlot V 9,16 → 6,2 na 1,48 mm, wargi do 1,8 mm,
# komora 11,0 szer. do 3,3 mm, ścianki 45° do rdzenia 5,7 mm na głębokości 6,0.
ROWEK = [(-4.58, 0), (-3.1, 1.48), (-3.1, 1.8), (-5.5, 1.8), (-5.5, 3.3), (-2.85, 6.0), (2.85, 6.0), (5.5, 3.3),
         (5.5, 1.8), (3.1, 1.8), (3.1, 1.48), (4.58, 0)]
NAKRETKA_T = [(-5.2, 1.85), (-5.2, 3.3), (-2.6, 5.9), (2.6, 5.9), (5.2, 3.3), (5.2, 1.85)]
T_GLEB_MAX = 5.8           # koniec trzpienia śruby w rowku (rdzeń od 6,0)


def _rowek_2d(wp: cq.Workplane, pts, u0, v0, nu, nv):
    """Wielokąt rowka na płaszczyźnie przekroju: środek wlotu (u0, v0), normalna ścianki (nu, nv) do wewnątrz."""
    tu, tv = -nv, nu
    return wp.polyline([(u0 + w * tu + g * nu, v0 + w * tv + g * nv) for w, g in pts]).close()


def vslot(dlugosc, a=20.0, b=40.0, nazwa_plaszczyzny="XY"):
    """Profil V-slot a × b (a, b wielokrotności 20) wzdłuż normalnej płaszczyzny, przekrój wyśrodkowany (0,0)."""
    wp = cq.Workplane(nazwa_plaszczyzny)
    pr = wp.rect(a, b).extrude(dlugosc)
    na, nb = round(a / 20), round(b / 20)
    rowki = []
    for i in range(na):                # ścianki ±b/2 (rowki wzdłuż a)
        u = -a / 2 + 10 + 20 * i
        rowki += [(u, -b / 2, 0, 1), (u, b / 2, 0, -1)]
    for j in range(nb):
        v = -b / 2 + 10 + 20 * j
        rowki += [(-a / 2, v, 1, 0), (a / 2, v, -1, 0)]
    for (u, v, nu, nv) in rowki:
        pr = pr.cut(_rowek_2d(cq.Workplane(nazwa_plaszczyzny), ROWEK, u, v, nu, nv).extrude(dlugosc))
    for i in range(na):
        for j in range(nb):
            pr = pr.cut(cq.Workplane(nazwa_plaszczyzny).center(-a / 2 + 10 + 20 * i, -b / 2 + 10 + 20 * j)
                        .circle(2.1).extrude(dlugosc))
    return pr


def nakretka_t(d=5):
    """Nakrętka T M5 (lub M3) do rowka V-slot (lokalnie: Z = 0 na ściance profilu, +Z w głąb; dł. 10 wzdłuż X)."""
    w = cq.Workplane("XZ").polyline([(x, z) for x, z in NAKRETKA_T]).close().extrude(5, both=True)
    w = w.union(pudlo(-2.9, 2.9, -5, 5, 1.2, 1.86))
    return w.cut(walec(d / 2, 0, 7))        # w poprzek rowka = X, wzdłuż rowka = Y


# ------------------------------------------------------------------ połączenie śrubowe
class Polaczenie:
    """Zestaw: śruba (+ podkładka) przez pakiet grubości `grub` (+ nakrętka / nakrętka T / gwint w części).

    Lokalnie: powierzchnia pod łbem Z = 0, materiał 0..grub, trzpień w +Z. Wynik: bryły + liczniki sztuk."""

    def __init__(self, d, grub, leb="4762", koniec="nakretka", podkl_leb=False, gwint=None, nyloc=True,
                 L=None, opis="", gniazdo=None):
        """koniec="gniazdo": nakrętka samokontrująca w gnieździe sześciokątnym części (blok nakrętki), bez
        podkładki; `gniazdo` – odległość dna gniazda (przylgi nakrętki) od powierzchni pod łbem."""
        self.ksztalty, self.sztuki = [], {}
        z = ZL[d]
        h0 = z["hp"] if (podkl_leb and leb != "10642") else 0.0
        if koniec == "nakretka":
            hn = z["hp"] + (z["m_nyl"] if nyloc else z["m"])
            Lmin = h0 + grub + hn + 0.5
            Lw = L or dlugosc_std(Lmin)
        elif koniec == "T":
            Lw = L or dlugosc_std(h0 + grub + 3.5, h0 + grub + T_GLEB_MAX)
        elif koniec == "gniazdo":
            if d != 5:
                raise ValueError("gniazdo tylko dla M5 bloku N4")
            Lw = L or dlugosc_std(h0 + gniazdo + DYSTANS_N4 + z["m_nyl"] + 0.5)
        elif koniec == "gwint":
            Lw = L or dlugosc_std(h0 + grub + 0.6 * gwint, h0 + grub + gwint)
        else:
            Lw = L
        s = sruba(d, Lw, leb)
        if leb == "10642":
            s = s  # wierzch łba równo z powierzchnią
        else:
            s = s.translate((0, 0, -h0))
            if podkl_leb:
                self.ksztalty.append(podkladka(d, -h0))
                self._licz(f"podkładka M{d} ISO 7089", 1)
        self.ksztalty.append(s)
        self.i_sruby = len(self.ksztalty) - 1
        self._licz(f"śruba M{d}×{Lw:g} {NAZWY_LBA[leb]}", 1)
        if koniec == "nakretka":
            self.ksztalty.append(podkladka(d, grub))
            self.ksztalty.append(nakretka(d, grub + z["hp"], nyloc))
            self._licz(f"podkładka M{d} ISO 7089", 1)
            self._licz(f"nakrętka M{d} " + ("samokontrująca ISO 7040" if nyloc else "ISO 4032"), 1)
        elif koniec == "gniazdo":
            self.ksztalty.append(tuleja(3.8, 2.65, gniazdo, gniazdo + DYSTANS_N4))
            self._licz("pierścień N4 Ø7,6/5,3 × 2,5 mm", 1)
            self.ksztalty.append(nakretka(d, gniazdo + DYSTANS_N4, True))
            self._licz(f"nakrętka M{d} samokontrująca ISO 7040", 1)
        elif koniec == "T":
            self.ksztalty.append(nakretka_t(d).translate((0, 0, grub)))
            self._licz(f"nakrętka T M{d} do V-slot", 1)
        self.L = Lw

    def _licz(self, k, n):
        self.sztuki[k] = self.sztuki.get(k, 0) + n

    def bryly(self, kier, p, rowek=None):
        """rowek – oś maszyny, wzdłuż której biegnie rowek V-slot (nakrętka T ustawiona wzdłuż niego)."""
        oz = 0.0
        if rowek:
            i = "XYZ".index(rowek)
            for kat in (0.0, 90.0):
                b = ustaw(pudlo(-1, 1, -5, 5, 0, 1), kier, (0, 0, 0), kat).val().BoundingBox()
                if (b.xlen, b.ylen, b.zlen)[i] > 9:
                    oz = kat
                    break
        return [ustaw(k, kier, p, oz) for k in self.ksztalty]


def dodaj_sztuki(a: dict, b: dict, n=1):
    for k, v in b.items():
        a[k] = a.get(k, 0) + v * n
    return a


# ------------------------------------------------------------------ części kupne (karty / oferty)
def kolo_v():
    """Kółko V „solid” (OpenBuilds; BOM N1): Ø24,39 × 10,23, POM, 2 łożyska 625-2RS (Ø16 × 5, otwór 5) i dystans.
    Zwraca (kółko, łożyska) wzdłuż +Z, środek szerokości w Z = 0."""
    h = 10.23 / 2
    prof = [(8.0, -h), (9.6, -h), (11.0, -2.6), (12.195, -0.6), (12.195, 0.6), (11.0, 2.6), (9.6, h), (8.0, h)]
    kolo = obrot(prof)
    loz = tuleja(8.0, 2.5, -h, h).cut(tuleja(6.6, 3.6, -h - 0.1, -h + 0.6)).cut(tuleja(6.6, 3.6, h - 0.6, h + 0.1))
    return kolo, loz


def tulejka_dystansowa(dl=6.0):
    return tuleja(5.0, 2.55, 0, dl)


def tulejka_mimosrodowa(dl=6.0, w_plycie=6.35):
    """Tulejka mimośrodowa OpenBuilds: sześciokąt 10 × dl, czop Ø7,1 w otworze Ø7,2 płyty (otwór Ø5 przesunięty 0,79)."""
    w = szesciokat(10.0, 0, dl).union(walec(3.55, -w_plycie, 0))
    return w.cut(walec(2.55, -w_plycie - 0.1, dl + 0.1).translate((0.79, 0, 0)))


def nema17(dl=48.0):
    """17HS19-2004S1 (BOM N9, karta StepperOnline): 42,3 × 42,3 × 48, piasta Ø22 × 2, wałek Ø5 × 24 z płaskiem,
    4 × M3 gł. 4,5 na kwadracie 31, złącze JST PH 6 pin z boku. Czoło w Z = 0, korpus w −Z, wałek w +Z.
    Zwraca (pokrywy Al, stojan, wałek, złącze)."""
    a, c = 42.3, 4.0
    def kw(z0, z1):
        return (cq.Workplane("XY").workplane(offset=z0).rect(a, a).extrude(z1 - z0).edges("|Z").chamfer(c))
    pok = kw(-8.5, 0).union(kw(-dl, -dl + 8.5))
    for dx in (-15.5, 15.5):
        for dy in (-15.5, 15.5):
            pok = pok.cut(walec(1.5, -4.5, 0.1).translate((dx, dy, 0)))
    pok = pok.union(walec(11.0, 0, 2.0))
    stojan = kw(-dl + 8.5, -8.5).faces(">Z or <Z").edges().fillet(0.4) if False else kw(-dl + 8.5, -8.5)
    wal = walec(2.5, 2.0, 24.0).cut(pudlo(2.0, 3.0, -3, 3, 9.0, 24.1))
    zl = pudlo(a / 2 - 0.5, a / 2 + 5.5, -8, 8, -dl + 10, -dl + 18)
    return pok, stojan, wal, zl


def kp08():
    """Łożysko KP08 (BOM N5): podstawa 55 × 13, wys. osi 15, całk. 29, otwory Ø5 rozstaw 42, wkładka 608 z pierścieniem.
    Oś obrotu +Z (szer. 13 wzdłuż Z, środek Z = 0); podstawa w lokalnym −Y (spód podstawy na Y = −15)."""
    t = 13.0
    obud = pudlo(-27.5, 27.5, -15, -9, -t / 2, t / 2).union(walec(14.0, -t / 2, t / 2))
    obud = obud.union(pudlo(-14, 14, -15, 0, -t / 2, t / 2))
    for dx in (-21, 21):
        obud = obud.cut(walec(2.75, -t, t).rotate((0, 0, 0), (1, 0, 0), 90).translate((dx, -12, 0)))
    obud = obud.cut(walec(11.0, -t, t))
    wkl = tuleja(11.0, 4.0, -t / 2 - 2.0, t / 2 + 2.0)
    return obud, wkl


def kfl08():
    """Łożysko kołnierzowe KFL08 (BOM N6): kołnierz 60 × 27 (owalny) × 4,5, oprawa Ø22, całk. 11,5, otwory Ø5,5 rozstaw 48
    (TRASOWAĆ – wykonania różnią się). Lokalnie: przylga w Z = 0, oprawa w +Z, otwory na osi Y."""
    kol = (cq.Workplane("XY").slot2D(60.0, 27.0, angle=90).extrude(4.5))
    kol = kol.union(walec(13.0, 0, 11.5))
    for dy in (-24, 24):
        kol = kol.cut(walec(2.75, -1, 6).translate((0, dy, 0)))
    kol = kol.cut(walec(11.0, -1, 12.0))
    wkl = tuleja(11.0, 4.0, 0.5, 11.5 + 2.0)
    return kol, wkl


def sprzeglo(D=19.0, L=25.0, d1=5.0, d2=8.0):
    """Sprzęgło spiralne 5–8 (BOM N7) Ø19 × 25: 3 rowki spirali (uproszczone jako obwodowe), 4 wkręty M4 dociskowe.
    Oś +Z, 0..L; otwór d1 od Z = 0 (silnik), d2 od Z = L (śruba)."""
    w = walec(D / 2, 0, L).cut(walec(d1 / 2, -0.1, L / 2)).cut(walec(d2 / 2, L / 2, L + 0.1))
    for z in (9.5, 12.5, 15.5):
        w = w.cut(tuleja(D / 2 + 0.1, D / 2 - 3.0, z - 0.4, z + 0.4))
    for z in (4.0, L - 4.0):
        w = w.cut(walec(2.0, 0, D).rotate((0, 0, 0), (1, 0, 0), -90).translate((0, 0, z)))
    return w


def blok_antyluzowy():
    """Blok nakrętki antyluzowej Tr8x8 (BOM N4: OpenBuilds / Rat Rig HW1021GC, POM). Wymiary wg modelu bd_warehouse
    AcmeAntiBacklashNutBlock8mm: 34 × 33 × 12 (narożniki R3), gwint Tr8 wzdłuż Y w połowie grubości, 2 × Ø5,1 na
    (±10, −6,5) z pogłębieniem Ø9 × 2 od czoła (+Z) i gniazdem nakrętki M5 (klucz 8, gł. 5) od spodu (−Z), szczelina
    kasująca luz z wkrętem M5 z boku. Lokalnie: środek bloku w (0, 0, 0), oś śruby = Y, czoło montażowe Z = +6."""
    b = cq.Workplane("XY").rect(34, 33).extrude(12).translate((0, 0, -6)).edges("|Z").fillet(3)
    b = b.cut(walec(4.0, -20, 20).rotate((0, 0, 0), (1, 0, 0), 90))
    b = b.cut(pudlo(-9, 17, 3.5, 8.5, -7, 7)).cut(walec(2.5, -7, 7).translate((-9, 6, 0)))
    for x in (-10, 10):
        b = b.cut(walec(2.55, -7, 7).translate((x, -6.5, 0)))
        b = b.cut(walec(4.5, 4, 7).translate((x, -6.5, 0)))
        b = b.cut(szesciokat(8.0, -7, -1).translate((x, -6.5, 0)))
    return b


def nakretka_antyluzowa():
    """Nakrętka antyluzowa Tr8x8 POM (BOM N4, oferta uxcell B0DSZKT3Z1): kołnierz Ø22 × 3,5 z 4 × Ø3,4 na PCD 16,
    korpus Ø13 (oferty 13 mm; ZMIERZYĆ), sprężyna Ø12 (50 mm swobodna, ~18 po ściśnięciu), druga nakrętka Ø13 × 11.
    Lokalnie: przylga kołnierza Z = 0, kołnierz w −Z, korpus i reszta w +Z. Zwraca (nakrętki, sprężyna)."""
    n = walec(11.0, -3.5, 0).union(walec(6.5, 0, 11.5))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        n = n.cut(walec(1.7, -4, 0.1).translate((8 * math.cos(a), 8 * math.sin(a), 0)))
    n = n.union(walec(6.5, 29.5, 40.5).cut(pudlo(5.0, 8, -8, 8, 29, 41)))
    n = n.cut(walec(4.0, -4, 41))
    sp = tuleja(6.0, 5.0, 11.5, 29.5)
    return n, sp


def mikrolacznik(dzwignia=True):
    """Krańcówka mechaniczna (BOM E5): mikrołącznik KW12 20 × 10 × 6,4 z dźwignią i rolką. Lokalnie: korpus
    X 0..20, Y 0..10, Z 0..6,4; dźwignia nad ścianką Y = 10, rolka wystaje do X −3, Y 15."""
    k = pudlo(0, 20, 0, 10, 0, 6.4)
    for x in (5.15, 14.65):
        k = k.cut(walec(1.6, -0.1, 6.5).translate((x, 3.0, 0)))
    if dzwignia:
        k = k.union(pudlo(-1, 17, 10.0, 10.6, 1.2, 5.2)).union(walec(2.5, 1.7, 4.7).translate((-1.0, 13.0, 0)))
    return k


def dlawnica_pg7():
    """Dławnica PG7 (E7): gwint w ściance, nakrętka 19 mm na zewnątrz. Lokalnie: ścianka Z = 0, korpus w +Z."""
    return szesciokat(19.0, 0, 6).union(walec(7.5, 6, 16)).cut(walec(3.0, -1, 17))


def przestaw(w: cq.Workplane, macierz, p=(0.0, 0.0, 0.0)) -> cq.Workplane:
    """Obrót macierzą 3 × 3 (kolumny = obrazy lokalnych X, Y, Z; wyznacznik +1) i przesunięcie."""
    from OCP.gp import gp_Trsf
    k = [[float(v) for v in col] for col in macierz]        # kolumny
    tr = gp_Trsf()
    tr.SetValues(k[0][0], k[1][0], k[2][0], 0.0,
                 k[0][1], k[1][1], k[2][1], 0.0,
                 k[0][2], k[1][2], k[2][2], 0.0)
    ksz = [cq.Shape.cast(o.wrapped.Moved(cq.occ_impl.geom.Location(tr).wrapped)) for o in w.vals()]
    return cq.Workplane("XY").newObject(ksz).translate(tuple(p))


def rura_lamana(punkty, R, r):
    """Rura (R zewn., r wewn.) po łamanej, kolanka jako kule; końce otwarte i płaskie."""
    out = None
    for a, b in zip(punkty[:-1], punkty[1:]):
        d = cq.Vector(*b) - cq.Vector(*a)
        L = d.Length
        z = cq.Solid.makeCylinder(R, L, cq.Vector(*a), d.normalized())
        out = z if out is None else out.fuse(z)
    for p in punkty[1:-1]:
        out = out.fuse(cq.Solid.makeSphere(R, cq.Vector(*p), angleDegrees1=-90, angleDegrees2=90))
    for a, b in zip(punkty[:-1], punkty[1:]):
        d = cq.Vector(*b) - cq.Vector(*a)
        e = d.normalized()
        out = out.cut(cq.Solid.makeCylinder(r, d.Length + 2 * R, cq.Vector(*a) - e * R, e))
    for p in punkty[1:-1]:
        out = out.cut(cq.Solid.makeSphere(r, cq.Vector(*p), angleDegrees1=-90, angleDegrees2=90))
    return cq.Workplane("XY").newObject([out.clean()])


def przewod(punkty, r):
    """Przewód: odcinki walców + kule w załamaniach (punkty w mm, układ maszyny)."""
    import cadquery as _cq
    bryly = []
    for a, b in zip(punkty, punkty[1:]):
        va, vb = _cq.Vector(*a), _cq.Vector(*b)
        d = vb - va
        if d.Length < 1e-6:
            continue
        bryly.append(_cq.Solid.makeCylinder(r, d.Length, va, d.normalized()))
    for p in punkty[1:-1]:
        bryly.append(_cq.Solid.makeSphere(r, _cq.Vector(*p), angleDegrees1=-90, angleDegrees2=90))
    return zlacz(bryly)


def dlugosc_trasy(punkty):
    return sum(math.dist(a, b) for a, b in zip(punkty, punkty[1:]))


def luk(p0, p1, wys, n=10):
    """Pętla przewodu: łuk (parabola) z p0 do p1 z wierzchołkiem `wys` mm wyżej niż wyższy koniec."""
    zt = max(p0[2], p1[2]) + wys
    pts = []
    for i in range(n + 1):
        t = i / n
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t
        zl = p0[2] + (p1[2] - p0[2]) * t
        z = zl + 4 * (zt - (p0[2] + p1[2]) / 2) * t * (1 - t)
        pts.append((x, y, z))
    return pts
