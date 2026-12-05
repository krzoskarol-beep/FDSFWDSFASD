"""Scenariusze nadzoru grawerki do betonu na wirtualnym grblHAL – testy i raport docs/11_nadzor_symulacja.md.

Różnice względem drewna:
- siła z mocy: frez diamentowy fi 6 (ciągły styk ziaren, k_szczyt = 1), 25000 obr/min, u betonu 2–25 J/mm³,
- F_dop = min(siła z pełnego łańcucha ugięć, ½ siły poślizgu ramy) – calc/weryfikacja.py,
- **poślizg ramy po posadzce** – krańcówki go nie widzą (jadą razem z ramą), sondowanie Z na płaskiej
  posadzce też nie. Wykrywa go wzorzec ze skosami 45° przyklejony do posadzki (`WzorzecPosadzki`):
  na skosie przesunięcie w X/Y zmienia wysokość dotyku sondy o tyle samo.
"""
from __future__ import annotations

import math
from dataclasses import replace

from .analiza import podsumowanie, propozycje
from .nadzorca import Nadzorca, Ustawienia, kontrola_zgubionych_krokow
from .wirtualny import CzujnikMocy, Material, WirtualnyGrbl

POSUW = 600.0          # mm/min – przejazd z docs/02 rozdz. 1 (0,5 × 6 mm)
D_NARZ = 6.0
OBROTY = 25000.0


def ustawienia(**kw):
    """F_dop i współczynniki z calc/weryfikacja.py (pełny łańcuch, konstrukcja z docs/02 + U4)."""
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for p in (root, root / "calc"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import weryfikacja as W
    f_lancuch = W.ocena(W.REK)["f_dop"]
    f_slizg = W.poslizg()["F_slizg"]
    f_dop = min(f_lancuch, f_slizg / 2)
    kw.setdefault("f_dop", f_dop)
    kw.setdefault("f_stop", min(2 * f_dop, 0.8 * f_slizg))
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


class WirtualnyGrblBeton(WirtualnyGrbl):
    """Wirtualny grblHAL + wzorzec na posadzce + usterka `poslizg_ramy: (n, dx, dy)` – po linii n cała
    rama przesuwa się po posadzce (MPos i krańcówki bez zmian, posadzka i wzorzec względem maszyny tak)."""

    def __init__(self, *a, wzorzec=None, **kw):
        self.wzorzec = wzorzec or WzorzecPosadzki()
        super().__init__(*a, **kw)

    def reset_twardy(self):
        self.rama = [0.0, 0.0]          # przesunięcie ramy względem posadzki
        return super().reset_twardy()

    def pn(self):
        s = super().pn()
        if "P" not in s:
            x, y, z = self.rzeczywista()
            if z <= self.wzorzec.wysokosc(x + self.rama[0], y + self.rama[1]) + 1e-9:
                s += "P"
        return s

    def _usterki_po_linii(self):
        super()._usterki_po_linii()
        pr = self.u.get("poslizg_ramy")
        if pr and self.wykonane == pr[0]:
            self.rama = [self.rama[0] + pr[1], self.rama[1] + pr[2]]


def pomiar_wzorca(n: Nadzorca, wz: WzorzecPosadzki, z_start=12.0, zakres=10.0, posuw=60.0):
    """Trzy sondowania G38.2 na wzorcu. Zwraca {nazwa: Z dotknięcia} (None – brak dotknięcia)."""
    out = {}
    for nazwa, x, y in wz.punkty():
        n.w.pozycja_prb = None
        n.wyslij(["G90", f"G0 Z{z_start:.3f}", f"G0 X{x:.3f} Y{y:.3f}",
                  f"G38.2 Z{z_start - zakres:.3f} F{posuw:g}", f"G0 Z{z_start:.3f}"])
        out[nazwa] = n.w.pozycja_prb[2] if n.w.pozycja_prb else None
    n.wyslij([f"G0 Z{z_start:.3f}", "G0 X0 Y0"])     # odjazd znad wzorca na bezpiecznej wysokości
    return out


def przesuniecie_ramy(przed: dict, po: dict):
    """Przesunięcie ramy względem posadzki (dx, dy) [mm] ze zmian wysokości na skosach 45°,
    po odjęciu zmiany na wierzchu (podniesienie / pochylenie ramy, dryf Z)."""
    if None in przed.values() or None in po.values():
        return None
    dz0 = po["wierzch"] - przed["wierzch"]
    return (-(po["skos X"] - przed["skos X"] - dz0), -(po["skos Y"] - przed["skos Y"] - dz0))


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
    ("S8", "Pn:P od linii 8 (sonda opuszczona albo zwarcie przewodu)", dict(u=5.0), {"sonda_od_linii": 8}, 0.1, True),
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
    if sid in KONTROLA:
        przed = {"X": n.punkt_krancowki("X"), "Y": n.punkt_krancowki("Y", start=-310.0), "Z": n.punkt_krazka()}
        wz_przed = pomiar_wzorca(n, m.wzorzec)
        m.uzbroj(usterki)                     # usterka liczona od początku zadania
    w = n.wykonaj(program_rowki())
    if sid in KONTROLA and w.koniec == "zakonczone":
        po = {"X": n.punkt_krancowki("X"), "Y": n.punkt_krancowki("Y", start=-310.0), "Z": n.punkt_krazka()}
        kontrola = kontrola_zgubionych_krokow(przed, po)
        rama = przesuniecie_ramy(wz_przed, pomiar_wzorca(n, m.wzorzec))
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
