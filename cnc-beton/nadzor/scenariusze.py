"""Scenariusze nadzoru grawerki do betonu na wirtualnym grblHAL – testy i raport docs/11_nadzor_symulacja.md.

Różnice względem drewna:
- siła z mocy: frez diamentowy fi 6 (ciągły styk ziaren, k_szczyt = 1), 25000 obr/min, u betonu 2–25 J/mm³,
- F_dop = min(siła z pełnego łańcucha ugięć, ½ siły poślizgu ramy) – calc/weryfikacja.py,
- **poślizg ramy po posadzce** – krańcówki go nie widzą (jadą razem z ramą), sondowanie Z na płaskiej
  posadzce też nie. Wykrywa go wzorzec ze skosami 45° przyklejony do posadzki (`WzorzecPosadzki`):
  na skosie przesunięcie w X/Y zmienia wysokość dotyku sondy o tyle samo,
- **sonda boczna zamiast krążka** (docs/04): stopka SONDA_DX obok frezu i |SONDA_DZ_NOM| poniżej jego końca,
  rozkładana i chowana ręcznie. Wejście sondy: schowana -> Pn:P, rozłożona i wolna -> brak P, stopka dociśnięta
  -> Pn:P. Dlatego w trakcie pracy P ma być widoczne (`Ustawienia.sonda_schowana_pn`), a wzorzec mierzy się
  stopką, nie frezem (`SondaBoczna`, `pomiar_wzorca`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Callable

from .analiza import podsumowanie, propozycje
from .nadzorca import Nadzorca, Ustawienia, kontrola_zgubionych_krokow
from .wirtualny import CzujnikMocy, Material, WirtualnyGrbl

POSUW = 600.0          # mm/min – przejazd z docs/02 rozdz. 1 (0,5 × 6 mm)
D_NARZ = 6.0
OBROTY = 25000.0


def ustawienia(**kw):
    """F_dop i współczynniki z calc/weryfikacja.py: pełny łańcuch ugięć (konstrukcja z docs/02 + U4) i siła,
    przy której rama rusza obrotem (frez w narożniku pola – mniej niż poślizg w czystym przesunięciu)."""
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for p in (root, root / "calc"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import weryfikacja as W
    kw.setdefault("f_dop", W.f_dop_pracy())
    kw.setdefault("f_stop", W.f_stop_pracy())
    kw.setdefault("sonda_schowana_pn", True)
    kw.setdefault("synchronizacja", True)
    import parametry as P
    kw.setdefault("wybieg_s", P.WYBIEG_FREZARKI_S)
    return Ustawienia(d_narz=D_NARZ, obroty=OBROTY, k_szczyt=1.0, k_r=1.0, u_min=2.0, **kw)


# ------------------------------------------------------------------ wzorzec na posadzce
class WzorzecPosadzki:
    """Kostka stalowa przyklejona do posadzki poza polem (BOM S7, geometria.WZORZEC_*): płaski wierzch 2·pol × 2·pol
    na wysokości h, od strony +X i +Y skosy 45° o szerokości `skos`. Współrzędne w układzie posadzki."""

    def __init__(self, x=150.0, y=60.0, h=10.0, pol=2.0, skos=10.0):
        self.x, self.y, self.h, self.pol, self.skos = x, y, h, pol, skos

    def wysokosc(self, xf, yf):
        lx, ly = xf - self.x, yf - self.y
        if abs(lx) <= self.pol and abs(ly) <= self.pol:
            return self.h
        if self.pol < lx <= self.pol + self.skos and abs(ly) <= self.pol:
            return self.h - (lx - self.pol)
        if self.pol < ly <= self.pol + self.skos and abs(lx) <= self.pol:
            return self.h - (ly - self.pol)
        return -math.inf

    def punkty(self):
        """(nazwa, x, y) punktów sondowania: wierzch, skos X, skos Y (środek skosu)."""
        s = self.pol + self.skos / 2
        return [("wierzch", self.x, self.y), ("skos X", self.x + s, self.y), ("skos Y", self.x, self.y + s)]


def _sonda_z_parametrow():
    """(dx, dy, dz) stopki sondy względem końca frezu – z parametry.py wersji do betonu."""
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    import geometria as GE
    return (GE.P.SONDA_DX, 0.0, GE.P.SONDA_DZ_NOM)


class WirtualnyGrblBeton(WirtualnyGrbl):
    """Wirtualny grblHAL + wzorzec na posadzce + sonda boczna + usterka `poslizg_ramy: (n, dx, dy)` – po linii n
    cała rama przesuwa się po posadzce (MPos i krańcówki bez zmian, posadzka i wzorzec względem maszyny tak).

    Wejście sondy jak w docs/04: schowana (`sonda_rozlozona = False`) -> aktywne; rozłożona -> aktywne tylko,
    gdy stopka dotyka wzorca albo posadzki. Wzorzec i posadzka są w układzie roboczym (G54): po `G10 L2 P1`
    Z 0 zostaje na posadzce, a nie w Z maszynowym 0. Usterka `sonda_od_linii: n` znaczy tu: od linii n obwód
    sondy jest zamknięty (sonda opadła albo przewód zwarty do GND) – wejście nieaktywne."""

    def __init__(self, *a, wzorzec=None, sonda=None, **kw):
        wz = wzorzec or WzorzecPosadzki()
        self.wzorce = list(wz) if isinstance(wz, (list, tuple)) else [wz]
        self.wzorzec = self.wzorce[0]
        self.sonda = tuple(sonda or _sonda_z_parametrow())
        super().__init__(*a, **kw)

    def reset_twardy(self):
        self.rama = [0.0, 0.0]          # przesunięcie ramy względem posadzki
        self.obrot = 0.0                # obrót ramy względem posadzki [rad] wokół self.obrot_c (usterka obrot_ramy)
        self.obrot_c = (0.0, 0.0)
        self.sonda_rozlozona = False
        return super().reset_twardy()

    def sonda_aktywna(self):
        if self.wykonane >= self.u.get("sonda_od_linii", 10**9):
            return False
        if not self.sonda_rozlozona:
            return True
        mx, my, mz = self.rzeczywista()
        x, y, z = mx - self.wco[0], my - self.wco[1], mz - self.wco[2]
        dx, dy, dz = self.sonda
        fx, fy = self.na_posadzce(x + dx, y + dy)
        pod_stopka = max(0.0, *(w.wysokosc(fx, fy) for w in self.wzorce))
        return z + dz <= pod_stopka + 1e-9

    def na_posadzce(self, x, y):
        """Punkt posadzki pod punktem (x, y) układu roboczego: obrót ramy wokół obrot_c, potem przesunięcie."""
        cx, cy = self.obrot_c
        c, s = math.cos(self.obrot), math.sin(self.obrot)
        return (cx + c * (x - cx) - s * (y - cy) + self.rama[0], cy + s * (x - cx) + c * (y - cy) + self.rama[1])

    def _usterki_po_linii(self):
        super()._usterki_po_linii()
        pr = self.u.get("poslizg_ramy")
        if pr and self.wykonane == pr[0]:
            self.rama = [self.rama[0] + pr[1], self.rama[1] + pr[2]]
        ob = self.u.get("obrot_ramy")         # (n, kąt [°], x, y środka obrotu na posadzce)
        if ob and self.wykonane == ob[0]:
            self.obrot += math.radians(ob[1])
            self.obrot_c = (ob[2], ob[3])


class BladSondy(RuntimeError):
    """Sonda boczna nie jest w położeniu, którego wymaga następny krok (wejście sondy mówi co innego)."""


@dataclass
class SondaBoczna:
    """Sonda wychylna obok frezu. `rozloz` i `schowaj` wykonuje operator (albo siłownik) i wracają, gdy ramię stoi;
    nadzór sam nie zakłada, że się udało – sprawdza wejście sondy w raporcie (schowana = Pn:P, rozłożona = brak P)."""
    rozloz: Callable[[], None]
    schowaj: Callable[[], None]
    dx: float
    dy: float
    dz: float                       # stopka względem końca frezu (ujemne = poniżej)


def sonda_wirtualna(m: WirtualnyGrblBeton) -> SondaBoczna:
    def ustaw(stan):
        m.sonda_rozlozona = stan
    return SondaBoczna(lambda: ustaw(True), lambda: ustaw(False), *m.sonda)


def sonda_reczna(pytaj: Callable[[str], object], dx: float, dy: float, dz: float) -> SondaBoczna:
    """Operator rozkłada i chowa sondę; `pytaj(tekst)` czeka na potwierdzenie (np. `input`)."""
    return SondaBoczna(lambda: pytaj("Frez musi STAĆ (sprawdź wzrokiem). ROZŁÓŻ sondę do oporu i potwierdź [Enter]: "),
                       lambda: pytaj("SCHOWAJ sondę do oporu i potwierdź [Enter]: "), dx, dy, dz)


def pomiar_wzorca(n: Nadzorca, wz, z_start=12.0, zakres=10.0, posuw=60.0, sonda: SondaBoczna = None):
    """Trzy sondowania G38.2 na wzorcu. Zwraca {nazwa: Z dotknięcia} (None – brak dotknięcia).
    `wz` może być listą wzorców (S7 i S7b): wszystkie mierzy przy jednym rozłożeniu sondy i zwraca listę słowników.

    z_start to wysokość elementu sondującego nad posadzką. Bez `sonda` sonduje koniec frezu (maszyna z krążkiem).
    Z `sonda` nad punkty jedzie stopka: frez stoi o (dx, dy) obok i |dz| wyżej, przed rozłożeniem oś Z idzie w górę
    (ramię sięga |dz| poniżej frezu), a po pomiarze sonda musi wrócić do położenia schowanego. Wejście sondy
    niezgodne z położeniem ramienia -> BladSondy (nic więcej nie jest wysyłane)."""
    dx, dy, dz = (sonda.dx, sonda.dy, sonda.dz) if sonda else (0.0, 0.0, 0.0)
    zt = z_start - dz
    if sonda:
        n.wyslij(["G90", f"G0 Z{zt:.3f}"])
        sonda.rozloz()
        if n.wejscie_sondy():
            raise BladSondy("po rozłożeniu wejście sondy nadal aktywne (Pn:P) – ramię nie doszło do położenia "
                            "roboczego albo przerwa w obwodzie; wzorzec niezmierzony")
    lista = isinstance(wz, (list, tuple))
    wyniki = []
    for w in (wz if lista else [wz]):
        out = {}
        for nazwa, x, y in w.punkty():
            n.w.pozycja_prb = None
            n.wyslij(["G90", f"G0 Z{zt:.3f}", f"G0 X{x - dx:.3f} Y{y - dy:.3f}",
                      f"G38.2 Z{zt - zakres:.3f} F{posuw:g}", f"G0 Z{zt:.3f}"])
            out[nazwa] = n.w.pozycja_prb[2] if n.w.pozycja_prb else None
        wyniki.append(out)
    n.wyslij([f"G0 Z{zt:.3f}", "G0 X0 Y0"])          # odjazd znad wzorca na bezpiecznej wysokości
    if sonda:
        sonda.schowaj()
        if not n.wejscie_sondy():
            raise BladSondy("po schowaniu brak Pn:P – sonda nie jest schowana; frezarka nie może ruszyć "
                            "(test G38.5 w pliku zadania dałby ALARM 4)")
    return wyniki if lista else wyniki[0]


def przesuniecie_ramy(przed: dict, po: dict):
    """Przesunięcie ramy względem posadzki (dx, dy) [mm] ze zmian wysokości na skosach 45°,
    po odjęciu zmiany na wierzchu (podniesienie / pochylenie ramy, dryf Z)."""
    if None in przed.values() or None in po.values():
        return None
    dz0 = po["wierzch"] - przed["wierzch"]
    return (-(po["skos X"] - przed["skos X"] - dz0), -(po["skos Y"] - przed["skos Y"] - dz0))


def ruch_ramy(przed, po, wzorce, punkty=()):
    """Ruch ramy po posadzce jako bryły sztywnej z pomiarów 1 albo 2 wzorców (S7, S7b).

    Jeden wzorzec mierzy tylko przesunięcie w swoim miejscu – obrót ramy wokół punktu blisko niego jest
    niewidoczny. Dwa wzorce dają przesunięcie i kąt: różnica przesunięć prostopadła do odcinka S7–S7b / jego
    długość. Składowa wzdłuż odcinka (`rozciagniecie`) dla bryły sztywnej wynosi 0 – większa znaczy, że wzorzec
    sam się ruszył (odklejony, potrącony) albo pomiar jest błędny.
    `punkty` – miejsca, w których liczy się błąd (narożniki obszaru cięcia, G54). Zwraca None, gdy któregoś
    dotknięcia brak, inaczej słownik: d (przesunięcia wzorców), kat [rad], rozciagniecie, max (największa
    składowa przesunięcia w punktach i na wzorcach), punkt, w_punkcie."""
    if not isinstance(wzorce, (list, tuple)):
        przed, po, wzorce = [przed], [po], [wzorce]
    if len(wzorce) > 2:
        raise ValueError("obsługiwane 1 albo 2 wzorce")
    d = [przesuniecie_ramy(a, b) for a, b in zip(przed, po)]
    if any(x is None for x in d):
        return None
    x1, y1 = wzorce[0].x, wzorce[0].y
    dx1, dy1 = d[0]
    kat = rozc = 0.0
    if len(d) == 2:
        x2, y2 = wzorce[1].x, wzorce[1].y
        dl = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / dl, (y2 - y1) / dl
        ex, ey = d[1][0] - dx1, d[1][1] - dy1
        kat = (-ex * uy + ey * ux) / dl
        rozc = ex * ux + ey * uy

    def w(px, py):
        return (dx1 - kat * (py - y1), dy1 + kat * (px - x1))

    pkt = [(z.x, z.y) for z in wzorce] + [tuple(p) for p in punkty]
    p_max = max(pkt, key=lambda p: max(abs(c) for c in w(*p)))
    w_max = w(*p_max)
    return {"d": d, "kat": kat, "rozciagniecie": rozc, "max": max(abs(w_max[0]), abs(w_max[1])),
            "punkt": p_max, "w_punkcie": w_max}


# ------------------------------------------------------------------ program i scenariusze
def program_rowki(n=4, dl=150.0, gleb=0.5, posuw=POSUW):
    """Wariant B: n rowków frezem diamentowym fi 6 jednym przejściem 0,5 mm (docs/02 rozdz. 1), co 20 mm w Y.
    Jedno przejście, bo wirtualny materiał nie pamięta zebranej warstwy (głębokość skrawania = −Z)."""
    L = ["G21 G90", f"M3 S{OBROTY:g}", "G4 P2", "G0 Z5"]
    for i in range(n):
        y = -100.0 + 20.0 * i
        L += [f"G0 X{-dl / 2:.1f} Y{y:.1f}", f"G1 Z{-gleb:.2f} F100", f"G1 X{dl / 2:.1f} F{posuw:g}", "G0 Z5"]
    L += ["M5", "G0 Z5"]
    return L


KRUSZYWO = (0.0, -60.0, 8.0, 25.0)      # x, y, promień [mm], u [J/mm³] – ziarno granitu fi 16 w 3. rowku (u 25 = górna granica z docs/02)

SCENARIUSZE = [
    # id, opis, materiał, usterki, okres czujnika [s], adaptacja
    ("S1", "jastrych / zaprawa u 4 – praca normalna", dict(u=4.0), {}, 0.1, True),
    ("S2", "beton u 8 – bez nadzoru (tylko zapis)", dict(u=8.0), {}, 0.1, False),
    ("S3", "beton u 8 – z nadzorem", dict(u=8.0), {}, 0.1, True),
    ("S4", "ziarno granitu fi 16 (u 25) w 3. rowku, czujnik 10 Hz", dict(u=5.0, sek=KRUSZYWO), {}, 0.1, True),
    ("S5", "to samo ziarno, czujnik 1 Hz (gniazdko z pomiarem)", dict(u=5.0, sek=KRUSZYWO), {}, 1.0, True),
    ("S6", "frez wysunięty z tulejki / złamany od linii 10", dict(u=5.0), {"frez_zlamany_od_linii": 10}, 0.1, True),
    ("S7", "ALARM:1 po linii 9 (krańcówka / E-stop)", dict(u=5.0), {"alarm_linia": 9}, 0.1, True),
    ("S8", "brak Pn:P od linii 8 (sonda rozłożona albo zwarcie przewodu)", dict(u=5.0), {"sonda_od_linii": 8}, 0.1, True),
    ("S9", "czujnik mocy przestaje odpowiadać po 10 s (beton u 8)", dict(u=8.0), {"czujnik_off_od": 10.0}, 0.1, True),
    ("S10", "zgubione kroki Y +0,30 mm po linii 10 – kontrola po zadaniu", dict(u=5.0),
     {"zgubione_kroki": (10, 0.0, 0.30, 0.0)}, 0.1, True),
    ("S11", "poślizg ramy X +0,40 mm po linii 10 – kontrola po zadaniu", dict(u=5.0),
     {"poslizg_ramy": (10, 0.40, 0.0)}, 0.1, True),
]
KONTROLA = ("S10", "S11")


def uruchom(sid, ust=None):
    sc = next(s for s in SCENARIUSZE if s[0] == sid)
    _, opis, mat, usterki, okres, adapt = sc
    ust = replace(ust or ustawienia(), adaptacja=adapt)
    m = WirtualnyGrblBeton(Material(d_narz=D_NARZ, **mat), usterki={} if sid in KONTROLA else usterki)
    cz = CzujnikMocy(m, p_jalowy=ust.p_jalowy, sprawnosc=ust.sprawnosc, szum=ust.szum, okres=okres)
    n = Nadzorca(m, cz, ust)
    kontrola = rama = None
    sonda = sonda_wirtualna(m)
    if sid in KONTROLA:
        # odniesienie Z to wierzch wzorca: krążka pod frezem tu nie ma, a schowana sonda nie sonduje (ALARM 4)
        wz_przed = pomiar_wzorca(n, m.wzorzec, sonda=sonda)
        przed = {"X": n.punkt_krancowki("X"), "Y": n.punkt_krancowki("Y", start=-310.0), "Z": wz_przed["wierzch"]}
        m.uzbroj(usterki)                     # usterka liczona od początku zadania
    w = n.wykonaj(program_rowki())
    if sid in KONTROLA and w.koniec == "zakonczone":
        wz_po = pomiar_wzorca(n, m.wzorzec, sonda=sonda)
        po = {"X": n.punkt_krancowki("X"), "Y": n.punkt_krancowki("Y", start=-310.0), "Z": wz_po["wierzch"]}
        kontrola = kontrola_zgubionych_krokow(przed, po)
        rama = przesuniecie_ramy(wz_przed, wz_po)
        for os_, d, ok in kontrola:
            if not ok:
                n.zdarzenie("ZGUBIONE KROKI", f"krańcówka {os_} przesunięta o {d:+.3f} mm – przed kolejnym zadaniem $H")
        if rama and max(abs(rama[0]), abs(rama[1])) > 0.05 and all(ok for _, _, ok in kontrola):
            n.zdarzenie("POŚLIZG RAMY", f"wzorzec przesunięty o X {rama[0]:+.3f}, Y {rama[1]:+.3f} mm przy "
                                        "niezmienionych krańcówkach – rama przesunęła się po posadzce; "
                                        "zadanie do oceny, przed kolejnym: G54 od nowa i skan (docs/03)")
    pods = podsumowanie(w, ust, POSUW)
    return {"id": sid, "opis": opis, "wynik": w, "pods": pods, "propozycje": propozycje(pods),
            "kontrola": kontrola, "rama": rama, "maszyna": m, "nadzorca": n}
