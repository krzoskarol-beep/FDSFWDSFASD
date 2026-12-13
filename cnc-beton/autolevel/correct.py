"""Korekcja Z ścieżki grawerowania wg mapy wysokości.

Wejście: G-code z CAM, w którym Z = 0 to powierzchnia betonu, Z < 0 to głębokość.
Wyjście: G-code, w którym każdy punkt ma Z_out = Z_in + h(x, y), h = z_wyzw - oz.

Reguły bezpieczeństwa (każda ma test w tests/test_korekcja.py):
1. Brak ekstrapolacji: punkt z Z_in < min_wysokosc_przejazdu poza mapą -> błąd. Ruch powyżej tej wysokości,
   który zaczyna się, kończy albo przebiega poza mapą, idzie na Z = z_max: posadzka nie jest tam zmierzona,
   a walidacja mapy ogranicza nachylenie tylko wewnątrz niej, więc „h_max + Z_in” nie daje tam żadnego zapasu.
2. Przejazdy G0 w XY tylko na wysokości >= min_wysokosc_przejazdu i wewnątrz mapy zawsze płasko
   nad MAKSIMUM mapy (Z_out = h_max + Z_in), z podniesieniem przed ruchem w bok.
3. Plik już skorygowany (znacznik ALCNC-CORRECTED) -> odmowa (brak podwójnej korekty).
   Na początku pliku G49 i przywrócenie G54 z chwili skanu – żadne offsety
   sendera/sterownika nie dodają się do korekty.
4. Na początku pliku (po podniesieniu Z) i przed każdym M3/M4 test „sonda schowana”: G91 G38.5 Z1 – przy rozłożonej sondzie
   obwód sondy jest zamknięty (niewyzwolony), a G38.4/5 wymaga stanu wyzwolonego
   na starcie, więc grblHAL zatrzymuje program ALARMEM 4 zanim ruszy wrzeciono. Po teście frez wraca w G90 na
   wysokość sprzed testu (bezwzględnie – G38.5 może skończyć się przed 1 mm), więc kolejne testy nie podnoszą Z
   ponad z_max i nie opuszczają go poniżej.
5. Kody zmieniające układ współrzędnych, jednostki, tryb przyrostowy, zmianę
   narzędzia lub sondowanie w pliku zadania -> błąd (zamiast cichej interpretacji).
6. Ruch roboczy bez posuwu F z pliku zadania -> błąd: F z testu sondy (G38.5 … F) jest w grblHAL modalne, więc bez
   tej reguły plik bez F pojechałby posuwem testu. M3/M4 bez dodatnich obrotów S -> błąd: nadzór (nadzor/) poznaje
   pracę frezarki po obrotach w raporcie stanu.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import MARKER, __version__
from .config import Konfiguracja
from .gcode import BladGcode, fmt, komentarze, punkty_luku, slowa
from .heightmap import Mapa


class BladKorekcji(Exception):
    pass


class PodwojnaKorekta(BladKorekcji):
    pass


ZABRONIONE_G = {
    20: "cale (G20) – wyeksportuj w mm (G21)",
    91: "tryb przyrostowy G91 – wyeksportuj w G90",
    92: "G92 zmienia układ współrzędnych",
    10: "G10 zmienia układ współrzędnych",
    28: "G28 jedzie do pozycji maszynowej z pominięciem mapy",
    30: "G30 jedzie do pozycji maszynowej z pominięciem mapy",
    53: "G53 ruch w układzie maszynowym z pominięciem mapy",
    43: "G43/G43.1 offset długości narzędzia dodałby się do korekty",
    38: "sondowanie w pliku zadania",
    18: "płaszczyzna G18 – tylko G17",
    19: "płaszczyzna G19 – tylko G17",
    93: "posuw odwrotny G93",
    55: "inny układ niż G54", 56: "inny układ niż G54", 57: "inny układ niż G54",
    58: "inny układ niż G54", 59: "inny układ niż G54",
    81: "cykle wiercenia", 82: "cykle wiercenia", 83: "cykle wiercenia",
}
DOZWOLONE_G = {0, 1, 2, 3, 4, 17, 21, 40, 49, 54, 61, 64, 80, 90, 94}
DOZWOLONE_M = {0, 1, 2, 3, 4, 5, 7, 8, 9, 30}


@dataclass
class Raport:
    linie_we: int = 0
    linie_wy: int = 0
    ruchy_skrawania: int = 0
    blokady_sondy: int = 0
    ruchy_poza_mapa: int = 0
    h_min: float = 0.0
    h_max: float = 0.0
    z_out_min: float = math.inf
    z_out_max: float = -math.inf
    ostrzezenia: list = field(default_factory=list)


class Korektor:
    def __init__(self, mapa: Mapa, oz: float, cfg: Konfiguracja):
        limity = (cfg.x_min, cfg.x_max, cfg.y_min, cfg.y_max, cfg.z_min, cfg.z_max, cfg.max_glebokosc, oz)
        if (not all(map(math.isfinite, limity)) or cfg.x_min >= cfg.x_max or cfg.y_min >= cfg.y_max
                or cfg.z_min > 0 or cfg.z_max <= 1 or cfg.max_glebokosc <= 0):
            raise BladKorekcji("nieprawidłowe granice ruchu lub kalibracja Z")
        self.m = mapa
        self.oz = oz
        self.cfg = cfg
        zs = mapa.wartosci()
        if len(zs) != mapa.nx * mapa.ny or not all(map(math.isfinite, zs)):
            raise BladKorekcji("mapa niekompletna")
        self.h_max = max(zs) - oz
        self.h_min = min(zs) - oz
        self.x = self.y = None
        self.z_in = None
        self.z_out = None
        self.f = None
        self.s = None
        self.ostatni_f_wy = None
        self.tryb = 0
        self.wy: list[str] = []
        self.r = Raport(h_min=self.h_min, h_max=self.h_max)

    # ------------------------------------------------------------ geometria
    def h(self, x, y):
        return self.m.z_interp(x, y) - self.oz

    def z_dla(self, x, y, z_in, ctx):
        """Z wyjściowe dla punktu; reguła 1 (brak ekstrapolacji)."""
        if self.m.wewnatrz(x, y):
            return z_in + self.h(x, y)
        if z_in >= self.cfg.min_wysokosc_przejazdu:
            return self.poza_mapa()
        raise BladKorekcji(
            f"{ctx}: punkt ({x:.3f}, {y:.3f}) na Z={z_in:.3f} jest poza mapą "
            f"X[{self.m.xs[0]:.1f}..{self.m.xs[-1]:.1f}] Y[{self.m.ys[0]:.1f}..{self.m.ys[-1]:.1f}] "
            "– brak ekstrapolacji; rozszerz skan albo przesuń ramę")

    def poza_mapa(self):
        """Z dla ruchu nad niezmierzoną posadzką: najwyższe dozwolone położenie osi."""
        if not self.r.ruchy_poza_mapa:
            self.r.ostrzezenia.append(
                f"ruchy poza mapą prowadzone na Z={fmt(self.cfg.z_max)} (z_max) – posadzka nie jest tam zmierzona")
        self.r.ruchy_poza_mapa += 1
        return self.cfg.z_max

    # ------------------------------------------------------------ wyjście
    def emit(self, s):
        self.wy.append(s)

    def sprawdz_xy(self, x, y, ctx):
        if x is not None and y is not None and not self.cfg.osiagalny_dla_narzedzia(x, y):
            raise BladKorekcji(f"{ctx}: XY ({x}, {y}) poza zakresem narzędzia G54")

    def ruch(self, g, x, y, z, ctx):
        self.sprawdz_xy(x, y, ctx)
        if not math.isfinite(z) or z < self.cfg.z_min - 1e-9:
            raise BladKorekcji(f"{ctx}: Z={z} niepoprawne lub poniżej z_min={self.cfg.z_min}")
        if z > self.cfg.z_max + 1e-9:
            raise BladKorekcji(f"{ctx}: Z={z:.3f} ponad z_max={self.cfg.z_max} (h_max={self.h_max:.3f})")
        if g == 1 and (self.f is None or self.f <= 0):
            raise BladKorekcji(f"{ctx}: ruch roboczy bez posuwu F – plik z CAM musi podać F przed pierwszym G1/G2/G3 "
                               "(inaczej obowiązywałby posuw testu sondy)")
        czesci = [f"G{g}"]
        if x is not None:
            czesci.append("X" + fmt(x))
        if y is not None:
            czesci.append("Y" + fmt(y))
        czesci.append("Z" + fmt(z))
        if g == 1 and self.f != self.ostatni_f_wy:
            czesci.append("F" + fmt(self.f))
            self.ostatni_f_wy = self.f
        self.emit(" ".join(czesci))
        self.z_out = z
        self.r.z_out_min = min(self.r.z_out_min, z)
        self.r.z_out_max = max(self.r.z_out_max, z)

    def blokada_sondy(self):
        self.emit("(ALCNC: test 'sonda schowana' - przy rozlozonej sondzie ALARM 4, wrzeciono nie ruszy)")
        self.emit(f"G91 G38.5 Z1 F{fmt(self.cfg.posuw_blokady)}")
        self.emit("G90")
        # powrót bezwzględny na wysokość sprzed testu: G38.5 kończy się też przed 1 mm (styk sondy zmieni stan
        # w trakcie), a względne „G0 Z-1” sprowadziłoby wtedy frez poniżej tej wysokości
        self.emit(f"G0 Z{fmt(self.z_out)}")
        self.ostatni_f_wy = None
        self.r.blokady_sondy += 1

    # ------------------------------------------------------------ ruchy
    def g0(self, x1, y1, z1_in, ctx):
        zmiana_xy = (x1 is not None and x1 != self.x) or (y1 is not None and y1 != self.y)
        if z1_in is None:
            z1_in = self.z_in
        if zmiana_xy:
            if z1_in is not None and z1_in < self.cfg.min_wysokosc_przejazdu:
                raise BladKorekcji(f"{ctx}: przejazd G0 w XY na Z={z1_in} poniżej "
                                   f"{self.cfg.min_wysokosc_przejazdu} mm nad powierzchnią")
            nx = x1 if x1 is not None else self.x
            ny = y1 if y1 is not None else self.y
            if nx is None or ny is None:
                raise BladKorekcji(f"{ctx}: pierwszy przejazd musi podać X i Y")
            cel_w_mapie = self.m.wewnatrz(nx, ny)
            # mapa jest prostokątem, więc odcinek między dwoma punktami wewnątrz niej też leży wewnątrz
            w_mapie = cel_w_mapie and self.x is not None and self.m.wewnatrz(self.x, self.y)
            if w_mapie and z1_in is not None:
                z_przejazd = self.h_max + z1_in
            elif self.x is None or z1_in is None:
                z_przejazd = self.cfg.z_max        # start programu: położenie albo wysokość jeszcze nieznane
            else:
                z_przejazd = self.poza_mapa()
            if self.z_out is None or self.z_out < z_przejazd - 1e-9:
                self.ruch(0, None, None, z_przejazd, ctx)
            self.ruch(0, nx, ny, max(self.z_out, z_przejazd), ctx)
            # zjazd tylko nad zmierzoną posadzką i tylko, gdy program podał już wysokość
            if cel_w_mapie and z1_in is not None and abs(self.z_out - (self.h_max + z1_in)) > 1e-9:
                self.ruch(0, None, None, self.h_max + z1_in, ctx)
            self.x, self.y, self.z_in = nx, ny, z1_in
            return
        # tylko Z
        if z1_in is None:
            return
        if z1_in < 0:
            raise BladKorekcji(f"{ctx}: G0 w materiał (Z={z1_in}) – użyj G1")
        if self.x is None:
            if z1_in < self.cfg.min_wysokosc_przejazdu:
                raise BladKorekcji(f"{ctx}: nieznane XY i niski Z")
            # nie zjeżdżaj w nieznanym XY: frez może stać nad czujnikiem długości (wierzch 12 mm, pas −X) albo
            # podkładką; zjazd na h_max + Z dopiero nad pierwszym XY z programu (gałąź przejazdu powyżej)
            self.z_in = z1_in
            return
        else:
            self.ruch(0, None, None, self.z_dla(self.x, self.y, z1_in, ctx), ctx)
        self.z_in = z1_in

    def liniowy(self, x1, y1, z1, ctx, pts=None):
        if self.x is None or self.y is None or self.z_in is None:
            raise BladKorekcji(f"{ctx}: ruch roboczy przed ustaleniem pozycji (brak G0 X Y Z na początku)")
        x0, y0, z0 = self.x, self.y, self.z_in
        if pts is None:
            d = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(math.ceil(d / self.cfg.dlugosc_segmentu)))
            pts = [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n, k / n) for k in range(1, n + 1)]
        else:
            # łuk: dodatkowo dziel długie cięciwy
            gest = []
            px, py, pt = x0, y0, 0.0
            for (qx, qy, qt) in pts:
                d = math.hypot(qx - px, qy - py)
                n = max(1, int(math.ceil(d / self.cfg.dlugosc_segmentu)))
                for k in range(1, n + 1):
                    gest.append((px + (qx - px) * k / n, py + (qy - py) * k / n, pt + (qt - pt) * k / n))
                px, py, pt = qx, qy, qt
            pts = gest
        for (px, py, t) in pts:
            zin = z0 + (z1 - z0) * t
            self.ruch(1, px, py, self.z_dla(px, py, zin, ctx), ctx)
            if zin < 0:
                self.r.ruchy_skrawania += 1
        self.x, self.y, self.z_in = x1, y1, z1

    # ------------------------------------------------------------ główna pętla
    def naglowek(self, opis_kal: str, weryfikacja: str):
        self.emit(f"({MARKER} v{__version__} mapa={self.m.skrot()} {opis_kal} {weryfikacja})")
        self.emit("(NIE stosuj ponownie mapy wysokosci w senderze - korekta juz jest w pliku)")
        self.emit(f"(h_min={self.h_min:.3f} h_max={self.h_max:.3f} oz={self.oz:.3f})")
        self.emit("G21 G90 G17 G94")
        self.emit("G49")
        if self.m.wco_g54 is not None:
            x, y, z = self.m.wco_g54
            self.emit(f"G10 L2 P1 X{fmt(x)} Y{fmt(y)} Z{fmt(z)} (G54 z chwili skanu)")
        else:
            self.r.ostrzezenia.append("mapa bez zapisanego G54 – nie zmieniaj zera G54 po skanie")
        self.emit("G54")
        self.emit("M5")
        # pierwszy ruch: w górę do z_max-1 (bezpieczny z każdej pozycji), potem test sondy –
        # rozłożona sonda zatrzyma program ZANIM jakikolwiek przejazd powlecze ją po betonie
        self.emit(f"G0 Z{fmt(self.cfg.z_max - 1)}")
        self.z_out = self.cfg.z_max - 1
        self.blokada_sondy()

    def przetworz(self, linie, opis_kal="", weryfikacja="") -> list[str]:
        self.naglowek(opis_kal, weryfikacja)
        for nr, linia in enumerate(linie, 1):
            self.r.linie_we += 1
            ctx = f"linia {nr}"
            if MARKER in linia:
                raise PodwojnaKorekta(f"{ctx}: plik już skorygowany ({MARKER}) – użyj oryginału z CAM")
            try:
                ws = slowa(linia)
            except BladGcode as e:
                raise BladKorekcji(f"{ctx}: {e}") from e
            if not ws:
                for k in komentarze(linia):
                    self.emit(k if k.startswith("(") else f"({k.lstrip(';').strip()})")
                continue
            self.linia(ws, ctx)
        self.r.linie_wy = len(self.wy)
        if self.r.ruchy_skrawania == 0:
            self.r.ostrzezenia.append("brak ruchów poniżej Z=0 – czy plik ma Z=0 na powierzchni betonu?")
        return self.wy

    def linia(self, ws, ctx):
        pola = [lit for lit, _ in ws if lit not in ("G", "M", "N")]
        if len(set(pola)) != len(pola) or not all(math.isfinite(v) for _, v in ws):
            raise BladKorekcji(f"{ctx}: powtórzone słowo lub niepoprawna liczba")
        gs = [v for lit, v in ws if lit == "G"]
        if sum(v in (0, 1, 2, 3, 80) for v in gs) > 1 or sum(
                lit == "M" and v in (3, 4, 5) for lit, v in ws) > 1:
            raise BladKorekcji(f"{ctx}: sprzeczne polecenia ruchu lub wrzeciona")
        if 4 in gs:
            if gs != [4] or pola != ["P"] or any(l == "M" or (l == "P" and v < 0) for l, v in ws):
                raise BladKorekcji(f"{ctx}: wymagane osobne G4 P z nieujemnym czasem")
            self.emit("G4 P" + fmt(dict(ws)["P"]))
            return
        if "R" in pola and ("I" in pola or "J" in pola):
            raise BladKorekcji(f"{ctx}: łuk wymaga R albo I/J")
        osie = {}
        luk = {}
        m_kody = []
        for lit, val in ws:
            if lit == "N":
                continue
            if lit == "G":
                kod = val
                baza = int(kod)
                if baza in ZABRONIONE_G:
                    raise BladKorekcji(f"{ctx}: G{fmt(val)} niedozwolone – {ZABRONIONE_G[baza]}")
                if kod != baza or baza not in DOZWOLONE_G:
                    raise BladKorekcji(f"{ctx}: nieobsługiwany kod G{fmt(val)}")
                if baza in (0, 1, 2, 3):
                    self.tryb = baza
            elif lit == "M":
                kod = int(val)
                if kod == 6:
                    raise BladKorekcji(f"{ctx}: M6 zmiana narzędzia – podziel zadanie na pliki per narzędzie "
                                       "i zrób kalibrację Z po każdej wymianie")
                if kod not in DOZWOLONE_M or kod != val:
                    raise BladKorekcji(f"{ctx}: nieobsługiwany kod M{fmt(val)}")
                m_kody.append(kod)
            elif lit in "XYZ":
                osie[lit] = val
            elif lit in "IJR":
                luk[lit] = val
            elif lit == "K":
                raise BladKorekcji(f"{ctx}: K – łuki poza płaszczyzną XY")
            elif lit == "F":
                self.f = val
            elif lit == "S":
                self.s = val
            elif lit == "T":
                pass
            elif lit == "P":
                pass
            else:
                raise BladKorekcji(f"{ctx}: nieobsługiwane słowo {lit}{fmt(val)}")

        if luk and self.tryb not in (2, 3):
            raise BladKorekcji(f"{ctx}: I/J/R poza łukiem")
        if osie.get("Z", 0) < -self.cfg.max_glebokosc:
            raise BladKorekcji(f"{ctx}: przekroczona głębokość CAM {self.cfg.max_glebokosc} mm")
        self.sprawdz_xy(osie.get("X", self.x), osie.get("Y", self.y), ctx)
        wrzeciono = [kod for kod in m_kody if kod in (3, 4)]
        if wrzeciono and (self.s is None or self.s <= 0):
            raise BladKorekcji(f"{ctx}: M{wrzeciono[0]} bez obrotów S – podaj S (np. S25000) w tej linii albo wcześniej; "
                               "nadzór poznaje pracę frezarki po obrotach w raporcie stanu")
        if any(l == "S" for l, _ in ws) and not wrzeciono:
            self.emit(f"S{fmt(self.s)}")
        for kod in m_kody:
            if kod in (3, 4):
                self.blokada_sondy()
                self.emit(f"M{kod} S{fmt(self.s)}")
                self.emit(f"G4 P{fmt(self.cfg.rozkrecenie_s)}")
            else:
                self.emit(f"M{kod}")
        if not osie:
            if luk:
                raise BladKorekcji(f"{ctx}: I/J/R bez osi")
            return
        x1 = osie.get("X", self.x)
        y1 = osie.get("Y", self.y)
        z1 = osie.get("Z", self.z_in)
        if self.tryb == 0:
            self.g0(osie.get("X"), osie.get("Y"), osie.get("Z"), ctx)
        elif self.tryb == 1:
            if z1 is None or x1 is None or y1 is None:
                raise BladKorekcji(f"{ctx}: G1 przed ustaleniem pełnej pozycji")
            self.liniowy(x1, y1, z1, ctx)
        else:
            if self.x is None:
                raise BladKorekcji(f"{ctx}: łuk przed ustaleniem pozycji")
            pts = punkty_luku(self.x, self.y, x1, y1, luk.get("I"), luk.get("J"), luk.get("R"),
                              cw=(self.tryb == 2), tol=self.cfg.tolerancja_luku)
            self.liniowy(x1, y1, z1, ctx, pts=pts)


def koryguj(linie, mapa: Mapa, oz: float, cfg: Konfiguracja, opis_kal="", weryfikacja=""):
    k = Korektor(mapa, oz, cfg)
    wy = k.przetworz(linie, opis_kal=opis_kal, weryfikacja=weryfikacja)
    return wy, k.r


def obszar_skrawania(linie) -> tuple[float, float, float, float]:
    """Prostokąt XY ruchów roboczych poniżej Z=0 w pliku z CAM (do doboru obszaru skanu)."""
    xs, ys = [], []
    x = y = z = None
    tryb = 0
    for linia in linie:
        ws = slowa(linia)
        for lit, v in ws:
            if lit == "G" and int(v) in (0, 1, 2, 3) and v == int(v):
                tryb = int(v)
        osie = {lit: v for lit, v in ws if lit in "XYZ"}
        if not osie:
            continue
        nx, ny, nz = osie.get("X", x), osie.get("Y", y), osie.get("Z", z)
        if tryb in (1, 2, 3) and nz is not None and nz < 0:
            for px, py in ((x, y), (nx, ny)):
                if px is not None and py is not None:
                    xs.append(px); ys.append(py)
            if tryb in (2, 3) and x is not None:
                ij = {lit: v for lit, v in ws if lit in "IJR"}
                for px, py, _ in punkty_luku(x, y, nx, ny, ij.get("I"), ij.get("J"), ij.get("R"),
                                             cw=(tryb == 2), tol=0.01):
                    xs.append(px); ys.append(py)
        x, y, z = nx, ny, nz
    if not xs:
        raise BladKorekcji("brak ruchów skrawania (Z<0) w pliku")
    return min(xs), max(xs), min(ys), max(ys)
