"""Scenariusze nadzoru na wirtualnym grblHAL – używane przez testy i raport docs/11_nadzor_symulacja.md."""
from __future__ import annotations

from dataclasses import replace

from .analiza import podsumowanie, propozycje
from .nadzorca import Nadzorca, Ustawienia, kontrola_zgubionych_krokow
from .wirtualny import CzujnikMocy, Material, WirtualnyGrbl

POSUW = 1500.0


def ustawienia(**kw):
    """F_dop i współczynniki z calc/mechanika_drewno.py (to samo źródło co docs/02)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from calc import mechanika_drewno as M
    o = M.ocena(M.REK, None)
    w = M.WB
    return Ustawienia(f_dop=o["f_dop"], f_stop=2 * o["f_dop"], d_narz=w.d_narz, obroty=w.obroty,
                      k_szczyt=w.k_szczyt, k_r=w.k_r, **kw)


def program_rowki(n=4, dl=300.0, gleb=2.0, posuw=POSUW):
    """Wariant B: n rowków frezem 1/4\" na głębokość gleb, co 20 mm w Y."""
    L = ["G21 G90", "M3 S24000", "G4 P1", "G0 Z5"]
    for i in range(n):
        y = -100.0 + 20.0 * i
        L += [f"G0 X{-dl / 2:.1f} Y{y:.1f}", f"G1 Z{-gleb:.2f} F300", f"G1 X{dl / 2:.1f} F{posuw:g}", "G0 Z5"]
    L += ["M5", "G0 Z5"]
    return L


SCENARIUSZE = [
    # id, opis, materiał, usterki, okres czujnika [s], adaptacja
    ("S1", "sosna u 0,08 – praca normalna", dict(u=0.08), {}, 0.1, True),
    ("S2", "dąb u 0,15 – bez nadzoru (tylko zapis)", dict(u=0.15), {}, 0.1, False),
    ("S3", "dąb u 0,15 – z nadzorem", dict(u=0.15), {}, 0.1, True),
    ("S4", "sęk u 0,35 Ø20 mm w trzecim rowku, czujnik 10 Hz", dict(u=0.08, sek=(0.0, -60.0, 10.0, 0.35)), {}, 0.1, True),
    ("S5", "ten sam sęk, czujnik 1 Hz (gniazdko z pomiarem)", dict(u=0.08, sek=(0.0, -60.0, 10.0, 0.35)), {}, 1.0, True),
    ("S6", "frez złamany od linii 10", dict(u=0.08), {"frez_zlamany_od_linii": 10}, 0.1, True),
    ("S7", "ALARM:1 po linii 9 (krańcówka / E-stop)", dict(u=0.08), {"alarm_linia": 9}, 0.1, True),
    ("S8", "Pn:P w trakcie pracy od linii 8 (krążek w gnieździe)", dict(u=0.08), {"sonda_od_linii": 8}, 0.1, True),
    ("S9", "czujnik mocy przestaje odpowiadać po 10 s (dąb)", dict(u=0.15), {"czujnik_off_od": 10.0}, 0.1, True),
    ("S10", "zgubione kroki X +0,30 mm po linii 10 – kontrola po zadaniu", dict(u=0.08),
     {"zgubione_kroki": (10, 0.30, 0.0, 0.0)}, 0.1, True),
]


def uruchom(sid, ust=None):
    sc = next(s for s in SCENARIUSZE if s[0] == sid)
    _, opis, mat, ust_usterki, okres, adapt = sc
    ust = replace(ust or ustawienia(), adaptacja=adapt)
    m = WirtualnyGrbl(Material(**mat), usterki={} if sid == "S10" else ust_usterki)
    cz = CzujnikMocy(m, p_jalowy=ust.p_jalowy, sprawnosc=ust.sprawnosc, szum=ust.szum, okres=okres)
    n = Nadzorca(m, cz, ust)
    kontrola = None
    if sid == "S10":
        przed = {"X": n.punkt_krancowki("X"), "Z": n.punkt_krazka()}
        m.uzbroj(ust_usterki)                 # usterka liczona od początku zadania
    w = n.wykonaj(program_rowki())
    if sid == "S10":
        po = {"X": n.punkt_krancowki("X"), "Z": n.punkt_krazka()}
        kontrola = kontrola_zgubionych_krokow(przed, po)
        for os_, d, ok in kontrola:
            if not ok:
                n.zdarzenie("ZGUBIONE KROKI", f"punkt odniesienia {os_} przesunięty o {d:+.3f} mm – zadanie do "
                                              "sprawdzenia, przed kolejnym: $H i Z0")
    pods = podsumowanie(w, ust, POSUW)
    return {"id": sid, "opis": opis, "wynik": w, "pods": pods, "propozycje": propozycje(pods),
            "kontrola": kontrola, "maszyna": m, "nadzorca": n}
