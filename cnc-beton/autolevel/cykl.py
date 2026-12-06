"""Jedno polecenie operatora na symulatorze: plik z CAM → oz z czujnika długości → sekcje.

Głębokość rowka bierze się z pomiaru frezu (`MaszynaGrbl`) i ze stałej stanowiska D, tym samym wzorem
co na maszynie (`oz = (zp_pod − z_cz) − D`). Plik sekcji idzie do nadzoru razem z `G10` ze skanu.
Zero G54 jest ustawiane przed pierwszym pomiarem wzorca, więc oba pomiary są w jednym układzie.

Na porcie szeregowym ten sam podział, korekta i wzorzec robi `python -m nadzor uruchom`.

    python -m autolevel cykl zadanie.nc --sesja sesja.json
"""
from __future__ import annotations

import json
from pathlib import Path

import geometria as G
from nadzor.nadzorca import Nadzorca
from nadzor.scenariusze import WirtualnyGrblBeton, sonda_wirtualna, ustawienia
from nadzor.sekcje import podziel_na_sekcje, wykonaj_sekcjami
from nadzor.wirtualny import Material

from . import sim as S
from .config import Konfiguracja
from .correct import koryguj, obszar_skrawania
from .dlugosc_frezu import Sesja, Stanowisko, kalibruj_czujnik, zmierz_frez
from .grbl_maszyna import MaszynaGrbl, WirtualnyCzujnik
from .probe_log import punkty_z_logu
from .probe_program import program_punktow
from .przebieg import rozloz, skanuj, sonduj_punkty
from .wejscia import program_wejsc, sprawdz_wejscia

# Ta sama geometria co scripts/symulacja_cyklu.py: wózek w G53, koniec frezu o L niżej, stopka sondy o C_P niżej.
L0 = 40.0
C_P = 55.0
H_CZ = -100.0
SONDA_DZ = L0 - C_P                              # −15 mm, Konfiguracja.sonda_dz_nom
POSADZKA_G53 = H_CZ - G.CZUJNIK_DL_H
H_POD = POSADZKA_G53 + G.PODKLADKA_H
SZCZELINOMIERZ = 0.10


def _z53(z_konca_frezu):
    """Z końca frezu w G54 przy wysięgu L0 → Z wózka w G53."""
    return z_konca_frezu + L0 + POSADZKA_G53


def _z_podkladka(pw):
    """Wierzch podkładki na stałym G54 Z, widziany tylko przez sondę."""
    x, y = G.PODKLADKA_G54
    pw.zaklocenia[(x, y)] = (G.PODKLADKA_R, G.PODKLADKA_H - pw.f(x, y))
    return pw


def wykonaj(linie, sesja_sciezka, cfg: Konfiguracja | None = None, powierzchnia=None, krok=40.0,
            glebokosc=0.5, konturow_na_sekcje=2) -> dict:
    """Pełna ścieżka na symulatorze. `linie` to G-code z CAM (przed korektą). Zapisuje sesję i zwraca przebieg."""
    cfg = cfg or Konfiguracja()
    zad = [ln.strip() for ln in linie if str(ln).strip()]
    pw = _z_podkladka(powierzchnia or S.nachylona(ax=0.004, ay=-0.002))
    x0, x1, y0, y1 = obszar_skrawania(zad)
    sm0 = S.SimMaszyna(pw, sonda_dz=SONDA_DZ, szum_sondy=0.0, seed=1)
    m, sm = skanuj(pw, cfg, x0=x0 - 10, x1=x1 + 10, y0=y0 - 10, y1=y1 + 10, krok=krok, maszyna=sm0)
    m.waliduj(cfg)

    rozloz(sm)
    sm.wykonaj(["G90 G0 Z40"])                       # stopka jest 15 mm pod frezem; dojazd do podkładki wysoko
    sm.log.clear()
    sm.raport_hash()
    sm.wykonaj(program_punktow([G.PODKLADKA_G54], cfg, "podkladka", zp=30))
    z_pod54, _ = punkty_z_logu(sm.tekst_logu(), [G.PODKLADKA_G54], cfg)
    z_pod54 = z_pod54[0]
    zp_pod = _z53(z_pod54)
    st = Stanowisko(x=G.CZUJNIK_DL_G54[0], y=G.CZUJNIK_DL_G54[1], z_cz_nom=H_CZ + L0)
    pomiar = zmierz_frez(MaszynaGrbl(WirtualnyCzujnik(st, h_cz=H_CZ)), st, "frez")
    # D ze trzpienia wzorcowego o wysięgu L0, nie z dopasowania do wyniku dotyku frezu.
    D = kalibruj_czujnik(H_CZ + L0, H_POD + L0 + SZCZELINOMIERZ, SZCZELINOMIERZ)
    ses = Sesja(D)
    ses.nowa_mapa(m.skrot(), zp_pod)
    ses.nowy_frez(pomiar)
    oz = ses.oz(m.skrot())

    _, pkt = program_wejsc(zad, cfg)
    wej = sprawdz_wejscia(m, pkt, sonduj_punkty(sm, pkt, cfg), cfg)
    if not wej["ok"]:
        raise RuntimeError(f"punkty wejścia poza mapą: {wej['zle']}")

    def przygotuj(sek):
        return koryguj(sek, m, oz, cfg)[0]

    plik = przygotuj(podziel_na_sekcje(zad, konturow_na_sekcje)[0])
    if not any(ln.upper().lstrip().startswith("G10") for ln in plik):
        raise RuntimeError("korekta nie wstawiła G10 ze skanu")

    sm.sonda_rozlozona = False
    sm.ciecia.clear()
    for sek in podziel_na_sekcje(zad, konturow_na_sekcje):
        sm.wykonaj(przygotuj(sek))
    h = lambda x, y: m.z_interp(x, y) - oz  # noqa: E731
    g = [d for _, _, d in S.glebokosci(sm, h, glebokosc)]
    if not g:
        raise RuntimeError("symulator nie zarejestrował dna rowka")
    blad = max(abs(d - glebokosc) for d in g)

    mg = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(mg, None, ustawienia())
    sek = wykonaj_sekcjami(n, mg.wzorzec, zad, konturow_na_sekcje, sonda=sonda_wirtualna(mg),
                           przygotuj=przygotuj, wco=m.wco_g54)
    wynik = {"koniec": sek["koniec"], "sekcje": f"{sek['wykonane']}/{sek['sekcji']}", "oz": round(oz, 4),
             "glebokosc_max_blad": round(blad, 4), "z_cz": pomiar["z_cz"], "zp_pod": round(zp_pod, 4),
             "mapa": m.skrot(), "probek_dna": len(g), "wco": list(mg.wco), "wco_mapy": list(m.wco_g54)}
    ses.dziennik.append(json.dumps(wynik, ensure_ascii=False))
    Path(sesja_sciezka).parent.mkdir(parents=True, exist_ok=True)
    Path(sesja_sciezka).write_text(json.dumps({**ses.do_slownika(), "cykl": wynik}, indent=1, ensure_ascii=False),
                                  encoding="utf-8")
    return wynik
