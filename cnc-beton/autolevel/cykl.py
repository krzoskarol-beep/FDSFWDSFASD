"""Jedno polecenie operatora: plik z CAM → sesja → ostatnia sekcja, na symulatorze.

Kolejność jest ta, którą na maszynie robi się po kolei (docs/03, docs/16, docs/15):
skan sondą, walidacja mapy, dotyk frezu (oz), punkty wejścia, pomiar długości frezu przez protokół
grblHAL (`MaszynaGrbl`: G53, G38.3, M66), korekta każdej sekcji i wysyłka sekcjami z kontrolą wzorca.
Wynik ląduje w pliku sesji.

Na symulatorze `SimMaszyna` steruje końcem frezu, więc oz do korekty bierze się z dotyku frezu w mapie.
Pomiar czujnikiem idzie osobno, przez wirtualny grblHAL, i jest zapisany w sesji. Na maszynie oz bierze
się z tego pomiaru i ze stałej D (docs/16); port szeregowy podpina się tym samym `MaszynaGrbl`.

    python -m autolevel cykl zadanie.nc --sesja sesja.json
"""
from __future__ import annotations

import json
from pathlib import Path

from nadzor.nadzorca import Nadzorca
from nadzor.scenariusze import WirtualnyGrblBeton, sonda_wirtualna, ustawienia
from nadzor.sekcje import podziel_na_sekcje, wykonaj_sekcjami
from nadzor.wirtualny import Material

from . import sim as S
from .config import Konfiguracja
from .correct import koryguj, obszar_skrawania
from .dlugosc_frezu import Sesja, Stanowisko, kalibruj_czujnik, zmierz_frez
from .grbl_maszyna import MaszynaGrbl, WirtualnyCzujnik
from .przebieg import kalibruj, skanuj, sonduj_punkty
from .wejscia import program_wejsc, sprawdz_wejscia


def wykonaj(linie, sesja_sciezka, cfg: Konfiguracja | None = None, powierzchnia=None, krok=40.0,
            glebokosc=0.5, konturow_na_sekcje=2) -> dict:
    """Pełna ścieżka na symulatorze. `linie` to G-code z CAM (przed korektą). Zapisuje sesję i zwraca przebieg."""
    cfg = cfg or Konfiguracja()
    zad = [ln.strip() for ln in linie if str(ln).strip()]
    pw = powierzchnia or S.nachylona(ax=0.004, ay=-0.002)
    x0, x1, y0, y1 = obszar_skrawania(zad)
    m, sm = skanuj(pw, cfg, x0=x0 - 10, x1=x1 + 10, y0=y0 - 10, y1=y1 + 10, krok=krok)
    m.waliduj(cfg)
    sx, sy = (x0 + x1) / 2, (y0 + y1) / 2
    oz = kalibruj(m, pw, cfg, punkty=((sx, sy), (sx + 5, sy), (sx, sy + 5)), f=0.10)["oz"]

    st = Stanowisko()
    pomiar = zmierz_frez(MaszynaGrbl(WirtualnyCzujnik(st)), st, "frez")
    # Sesja.oz wymaga D. Tu D spina zapisany pomiar z oz z dotyku (patrz nagłówek modułu).
    # oz = (zp_pod − z_cz) − D. Przy D = 0 i zp_pod = z_cz + oz sesja zwraca oz z dotyku.
    D = kalibruj_czujnik(pomiar["z_cz"], pomiar["z_cz"], 0.0)
    ses = Sesja(D)
    ses.nowa_mapa(m.skrot(), pomiar["z_cz"] + oz)
    ses.nowy_frez(pomiar)
    if abs(ses.oz(m.skrot()) - oz) > 1e-3:
        raise RuntimeError("sesja nie trzyma oz z dotyku frezu")

    _, pkt = program_wejsc(zad, cfg)
    wej = sprawdz_wejscia(m, pkt, sonduj_punkty(sm, pkt, cfg), cfg)
    if not wej["ok"]:
        raise RuntimeError(f"punkty wejścia poza mapą: {wej['zle']}")

    sm.sonda_rozlozona = False
    sm.ciecia.clear()
    for sek in podziel_na_sekcje(zad, konturow_na_sekcje):
        sm.wykonaj(koryguj(sek, m, oz, cfg)[0])
    h = lambda x, y: m.z_interp(x, y) - oz  # noqa: E731
    g = [d for _, _, d in S.glebokosci(sm, h, glebokosc)]
    if not g:
        raise RuntimeError("symulator nie zarejestrował dna rowka")
    blad = max(abs(d - glebokosc) for d in g)

    def dla_wirtualnego(sek):
        # Wirtualny grbl ma posadzkę w Z maszynowym 0. G10 z mapy (WCO skanu) przeniósłby ten punkt,
        # a wzorzec i stopka sondy liczą od Z 0. Na maszynie G10 zostaje – tam WCO i posadzka są zgodne.
        return [ln for ln in koryguj(sek, m, oz, cfg)[0] if not ln.upper().lstrip().startswith("G10")]

    mg = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0))
    n = Nadzorca(mg, None, ustawienia())
    sek = wykonaj_sekcjami(n, mg.wzorzec, zad, konturow_na_sekcje, sonda=sonda_wirtualna(mg),
                           przygotuj=dla_wirtualnego)
    wynik = {"koniec": sek["koniec"], "sekcje": f"{sek['wykonane']}/{sek['sekcji']}", "oz": round(oz, 4),
             "glebokosc_max_blad": round(blad, 4), "z_cz": pomiar["z_cz"], "mapa": m.skrot(),
             "probek_dna": len(g)}
    ses.dziennik.append(json.dumps(wynik, ensure_ascii=False))
    Path(sesja_sciezka).parent.mkdir(parents=True, exist_ok=True)
    Path(sesja_sciezka).write_text(json.dumps({**ses.do_slownika(), "cykl": wynik}, indent=1, ensure_ascii=False),
                                  encoding="utf-8")
    return wynik
