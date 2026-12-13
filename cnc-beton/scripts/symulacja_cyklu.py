"""Symulacja działania programów w pełnym cyklu pracy – bez maszyny, na dwóch symulatorach z repozytorium.

Łączy moduły, które w normalnej pracy operator uruchamia po kolei:
  autolevel (skan, walidacja mapy, punkty wejścia, korekta), autolevel.dlugosc_frezu (czujnik długości,
  Sesja: rama -> mapa -> frez), nadzor (strumień do grblHAL, moc, sekcje z kontrolą wzorca na posadzce),
  nadzor.analiza (podsumowanie + tekst dla modelu językowego – bez wywołania API).

Scenariusze:
  A  normalny cykl: skan -> walidacja -> kalibracja czujnika -> pomiar frezu -> oz -> punkty wejścia -> grawer
  B  wymiana frezu: tylko pomiar długości, mapa zostaje (i co by było ze starym oz)
  C  nadzór sekcjami: bez poślizgu, potem poślizg ramy 0,40 mm -> STOP, mapa unieważniona
  D  usterka czujnika długości (przerwany przewód NC) -> BladPomiaru, frez kończy na Z bezpiecznym
  E  garb między węzłami siatki pod punktem wejścia frezu -> zadanie zablokowane
  F  tekst dla AI z dziennika nadzoru (tylko tekst; brak ścieżki do sterownika – tests/test_bez_ai.py)

Uruchom:  python scripts/symulacja_cyklu.py            (wypisuje dziennik)
          python scripts/symulacja_cyklu.py --md docs/18_symulacja_cyklu.md
Wynik jest deterministyczny (stałe ziarna). To SYMULACJA – na sprzęcie NIEZWERYFIKOWANE.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autolevel import sim as S  # noqa: E402
from autolevel.config import Konfiguracja  # noqa: E402
from autolevel.correct import obszar_skrawania  # noqa: E402
from autolevel.dlugosc_frezu import (BladPomiaru, Sesja, SimCzujnik, Stanowisko, kalibruj_czujnik,  # noqa: E402
                                     zmierz_frez)
from autolevel.probe_log import punkty_z_logu  # noqa: E402
from autolevel.probe_program import program_punktow  # noqa: E402
from autolevel.przebieg import GLEBOKOSC, graweruj, rozloz, skanuj, sonduj_punkty  # noqa: E402
from autolevel.wejscia import program_wejsc, sprawdz_wejscia  # noqa: E402
from nadzor.analiza import podsumowanie, prompt_dla_ai, propozycje  # noqa: E402
from nadzor.nadzorca import Nadzorca  # noqa: E402
from nadzor.scenariusze import (POSUW, WirtualnyGrblBeton, WzorzecPosadzki, program_rowki, sonda_wirtualna,  # noqa: E402
                                ustawienia)
from nadzor.sekcje import wykonaj_sekcjami  # noqa: E402
from nadzor.wirtualny import CzujnikMocy, Material  # noqa: E402
import geometria as G  # noqa: E402

# ------------------------------------------------------------------ geometria symulacji (wartości przyjęte)
# Z w G53 rośnie w górę. Wózek Z: koniec frezu = Z − L, stopka sondy = Z − C_P. Wartości dobrane tak, by
# stopka była 15 mm pod końcem frezu (Konfiguracja.sonda_dz_nom) – na maszynie wychodzą z pomiaru.
# Położenia i wysokości czujnika i podkładki z geometria.py (te same co w modelu CAD i docs/16).
L0 = 40.0             # mm, wysięg frezu nominalny (od punktu odniesienia wózka)
C_P = 55.0            # mm, stopka sondy pod punktem odniesienia wózka (rozłożona)
H_CZ = -100.0         # G53 Z punktu przełączenia czujnika długości (Stanowisko.z_cz_nom = H_CZ + L0)
POSADZKA_G53 = H_CZ - G.CZUJNIK_DL_H                 # G53 Z posadzki w zerze G54 (wierzch czujnika 12 mm nad nią)
H_POD = POSADZKA_G53 + G.PODKLADKA_H                 # G53 Z wierzchu podkładki odniesienia
Z_PRZEJAZD_PODKLADKA = G.Z_PRZEJAZD_AKCESORIA   # mm G54, przejazd sondy nad podkładką (stopka 15 mm nad posadzką)
SZCZELINOMIERZ = 0.10
TOL_GLEB = 0.10       # mm, kryterium głębokości rowka w symulacji (jak docs/07)


def _przesunieta(pw, d):
    """Powierzchnia widziana przez SimMaszyna przy frezie dłuższym o d (SimMaszyna steruje końcem frezu)."""
    if d == 0:
        return pw
    p = S.Powierzchnia(lambda x, y: pw.z(x, y) + d, f"{pw.opis}, frez {d:+.2f} mm")
    p.zaklocenia = dict(pw.zaklocenia)
    return p


def _maszyna(pw, dl, klasa=S.SimMaszyna):
    """SimMaszyna z frezem o wysięgu L0 + dl (sonda przykręcona do wózka – jej położenie się nie zmienia)."""
    return klasa(_przesunieta(pw, dl), sonda_dz=(L0 + dl) - C_P, szum_sondy=0.005, seed=3)


def z53(z54):
    """Z końca frezu w G54 (frez nominalny) -> Z wózka w G53."""
    return z54 + L0 + POSADZKA_G53


def z54(z53_, L=L0):
    """Z wózka w G53 -> Z końca frezu o wysięgu L w G54."""
    return z53_ - L - POSADZKA_G53


def posadzka_z_podkladka(pw):
    """Podkładka odniesienia (S6) poza polem frezu: widzi ją tylko sonda (zakłócenie powierzchni dla sondy).
    Siedzi na wsporniku ramy, nie na posadzce: wierzch na stałym G54 Z = PODKLADKA_H, niezależnie od nierówności."""
    x, y = G.PODKLADKA_G54
    pw.zaklocenia[(x, y)] = (G.PODKLADKA_R, G.PODKLADKA_H - pw.f(x, y))
    return pw


def dotyk_podkladki(sm, cfg):
    """Sonda dotyka podkładki w tym samym rozłożeniu co skan; zwraca Z końca frezu (G54) przy dotyku."""
    rozloz(sm)
    sm.log.clear()
    sm.raport_hash()
    sm.wykonaj(program_punktow([G.PODKLADKA_G54], cfg, "podkladka odniesienia", zp=Z_PRZEJAZD_PODKLADKA))
    zs, _ = punkty_z_logu(sm.tekst_logu(), [G.PODKLADKA_G54], cfg)
    return zs[0]


def schowaj(sm):
    """Sonda chowana przed pomiarem frezu (stopka 15 mm pod frezem uderzyłaby w posadzkę przy czujniku)."""
    sm.wykonaj(["G90 G0 Z40"])
    sm.sonda_rozlozona = False


def _staty(g):
    return {"n": len(g), "min": round(min(g), 3), "max": round(max(g), 3),
            "bl_max": round(max(abs(d - GLEBOKOSC) for d in g), 3)}


class Dziennik:
    def __init__(self):
        self.linie: list[str] = []

    def __call__(self, s=""):
        self.linie.append(s)


def _zmierz(st, wysiew, klasa=SimCzujnik, **kw):
    return zmierz_frez(klasa(st, wysiew=wysiew, h_cz=H_CZ, szum_mm=0.002, seed=5, **kw), st)


# ------------------------------------------------------------------ scenariusze
def przebieg(klasa_maszyny=S.SimMaszyna, klasa_czujnika=SimCzujnik, zapis=None):
    """zapis: opcjonalny słownik – dostaje maszynę i czujnik scenariusza A (eksport ruchu do Blendera)."""
    cfg = Konfiguracja()
    st = Stanowisko(x=G.CZUJNIK_DL_G54[0], y=G.CZUJNIK_DL_G54[1], z_cz_nom=H_CZ + L0)
    log = Dziennik()
    wyn = {}

    # ---------------------------------------------------------- A
    log("## A. Normalny cykl na nierównej posadzce")
    pw = S.nierowna()
    zad = S.zadanie_tekstowe(glebokosc=GLEBOKOSC)
    x0, x1, y0, y1 = obszar_skrawania(zad)
    log(f"Posadzka: {pw.opis}. Zadanie: napis BETON + okrąg, głębokość {GLEBOKOSC} mm, "
        f"obszar X {x0:.0f}…{x1:.0f}, Y {y0:.0f}…{y1:.0f} mm.")
    sm = _maszyna(posadzka_z_podkladka(pw), 0.0, klasa_maszyny)
    sm.faza = "skan"
    m, sm = skanuj(pw, cfg, x0=x0 - 10, x1=x1 + 10, y0=y0 - 10, y1=y1 + 10, krok=25, maszyna=sm)
    ostrz = m.waliduj(cfg)
    zs = [z for row in m.z_wyzw for z in row]
    log(f"1. Skan sondą: siatka {m.nx}×{m.ny} = {m.nx * m.ny} pkt co 25 mm; Z wyzwolenia "
        f"{min(zs):.3f}…{max(zs):.3f} mm; walidacja mapy: {'OK' if not ostrz else '; '.join(ostrz)}.")
    sm.faza = "podkladka"
    z_pod54 = dotyk_podkladki(sm, cfg)
    zp_pod = z53(z_pod54)
    log(f"2. Ta sama sonda, to samo rozłożenie – dotyk podkładki X {G.PODKLADKA_G54[0]:g} Y {G.PODKLADKA_G54[1]:g}: "
        f"Z frezu {z_pod54:.3f} (G54) -> zp_pod = {zp_pod:.3f} (G53; geometria {H_POD + C_P:.3f}).")
    sm.faza = "wejscia"
    prog_w, pkt = program_wejsc(zad, cfg)
    z_w = sonduj_punkty(sm, pkt, cfg)
    w = sprawdz_wejscia(m, pkt, z_w, cfg)
    log(f"3. Punkty wejścia frezu (sonda jeszcze rozłożona): {len(pkt)} pkt ({len(prog_w)} linii G-code); max |Δ| "
        f"względem mapy {w['max_abs_delta']:.3f} mm (próg {w['tol']}) -> "
        f"{'OK, zadanie dozwolone' if w['ok'] else 'BLOKADA'}.")
    sm.faza = "schowanie"
    schowaj(sm)
    D = kalibruj_czujnik(_zmierz(st, 0.0)["z_cz"], H_POD + SZCZELINOMIERZ + L0, SZCZELINOMIERZ)
    log(f"4. Sonda schowana. Kalibracja czujnika długości (raz, przy uruchomieniu: trzpień wzorcowy + szczelinomierz "
        f"{SZCZELINOMIERZ:.2f} mm): D = {D['D']:.3f} mm (geometria symulacji: {H_POD - H_CZ:.3f}).")
    ses = Sesja(D)
    ses.nowa_mapa(m.skrot(), zp_pod)
    cz = klasa_czujnika(st, wysiew=0.0, h_cz=H_CZ, szum_mm=0.002, seed=5)
    p1 = zmierz_frez(cz, st)
    ses.nowy_frez(p1)
    oz = ses.oz(m.skrot())
    log(f"5. Pomiar frezu na czujniku X {st.x:g} Y {st.y:g}: dotknięcia {p1['dotyki']}, rozrzut {p1['rozrzut']:.4f} mm; "
        f"oz = {oz:.3f} mm (oczekiwane C_P − L = {C_P - L0:.3f}).")
    sm.faza = "grawer"
    if zapis is not None:
        zapis.update(maszyna=sm, czujnik=cz, mapa=m, wejscia=(pkt, w), oz=oz, zadanie=zad, posadzka=pw, cfg=cfg)
    wy, rap, g = graweruj(m, oz, sm, cfg, zad)
    sA = _staty(g)
    log(f"6. Korekta + grawer: {len(wy)} linii po korekcie, Z wyj. {rap.z_out_min:.2f}…{rap.z_out_max:.2f}; "
        f"głębokość dna {sA['min']:.3f}…{sA['max']:.3f} mm w {sA['n']} próbkach, max błąd {sA['bl_max']:.3f} mm "
        f"-> {'OK' if sA['bl_max'] <= TOL_GLEB else 'POZA TOLERANCJĄ'}.")
    sm0 = S.SimMaszyna(_przesunieta(pw, 0.0))
    sm0.wykonaj(zad)
    g0 = [d for *_, d in S.glebokosci(sm0, lambda x, y: 0.0, GLEBOKOSC)]
    s0 = _staty(g0)
    log(f"   Porównanie – ten sam program bez mapy (Z0 w jednym punkcie): głębokość {s0['min']:.3f}…{s0['max']:.3f} mm.")
    wyn["A"] = {"walidacja": ostrz, "oz": oz, "wejscia": w, "gleb": sA, "bez_mapy": s0, "zp_pod": zp_pod}

    # ---------------------------------------------------------- B
    log()
    log("## B. Wymiana frezu – mapa zostaje, mierzy się tylko długość")
    ses.wymiana_frezu()
    try:
        ses.oz(m.skrot())
        zablok = None
    except BladPomiaru as e:
        zablok = e.kod
    log(f"1. Po wymianie, przed pomiarem: oz -> BladPomiaru {zablok} (zadanie nie wystartuje).")
    dl = 0.50
    p2 = _zmierz(st, dl)
    ses.nowy_frez(p2)
    oz2 = ses.oz(m.skrot())
    log(f"2. Nowy frez (wysięg {dl:+.2f} mm): z_cz {p2['z_cz']:.3f}, oz = {oz2:.3f} mm (zmiana {oz2 - oz:+.3f}).")
    _, _, g2 = graweruj(m, oz2, _maszyna(pw, dl), cfg, zad)
    sB = _staty(g2)
    _, _, g2z = graweruj(m, oz, _maszyna(pw, dl), cfg, zad)
    sBz = _staty(g2z)
    log(f"3. Grawer nowym frezem, ta sama mapa: głębokość {sB['min']:.3f}…{sB['max']:.3f}, max błąd "
        f"{sB['bl_max']:.3f} mm. Ze starym oz (bez pomiaru) byłoby {sBz['min']:.3f}…{sBz['max']:.3f} mm.")
    wyn["B"] = {"blokada": zablok, "oz": oz2, "gleb": sB, "stary_oz": sBz}

    # ---------------------------------------------------------- C
    log()
    log("## C. Nadzór: wysyłanie sekcjami z kontrolą wzorca na posadzce (wirtualny grblHAL + moc)")
    wyn["C"] = {}
    s7, s7b = WzorzecPosadzki(150.0, 60.0), WzorzecPosadzki(150.0, -240.0)    # świat wirtualny: odstęp 300 mm
    obrot = {"obrot_ramy": (40, 0.05, s7.x, s7.y)}                            # 0,05° wokół S7, w 1. sekcji
    for nazwa, us, wz in (("bez poślizgu", {}, [s7]),
                          ("poślizg ramy X +0,40 mm w 1. sekcji", {"poslizg_ramy": (22, 0.40, 0.0)}, [s7]),
                          ("obrót ramy 0,05° wokół wzorca S7, tylko S7", obrot, [s7]),
                          ("obrót ramy 0,05° wokół wzorca S7, wzorce S7 i S7b", obrot, [s7, s7b])):
        ust = ustawienia()
        mg = WirtualnyGrblBeton(Material(d_narz=6.0, u=5.0), usterki=us, wzorzec=wz)
        n = Nadzorca(mg, CzujnikMocy(mg, p_jalowy=ust.p_jalowy, sprawnosc=ust.sprawnosc, szum=ust.szum), ust)
        if us:
            ses.nowa_mapa(m.skrot(), zp_pod)      # ta sama sesja: mapa ważna przed zadaniem
        r = wykonaj_sekcjami(n, wz if len(wz) > 1 else wz[0], program_rowki(n=6), 2, sesja=ses,
                             sonda=sonda_wirtualna(mg))
        pods = podsumowanie(n.w, ust, POSUW)
        prz = ", ".join(f"({d[0]:+.3f};{d[1]:+.3f})" for d in r["przesuniecia"])
        dod = ""
        if len(wz) > 1 or "obrót" in nazwa:
            dod = ("; obrót wg wzorców [°]: " + ", ".join(f"{k:+.4f}" for k in r["obroty_deg"]) +
                   "; największe przesunięcie w narożnikach obszaru cięcia [mm]: " +
                   ", ".join(f"{k:.3f}" for k in r["max_w_obszarze"]))
        log(f"- {nazwa}: koniec = {r['koniec']}, sekcje {r['wykonane']}/{r['sekcji']}, przesunięcie wzorca "
            f"po sekcjach [mm]: {prz}{dod}; siła maks. {pods['sila_maks_N']} N (F_dop {pods['F_dop_N']} N), "
            f"nadpisanie posuwu mediana {pods['nadpisanie_mediana_proc']} %; wrzeciono po końcu: "
            f"{'pracuje' if mg.wrzeciono else 'stoi'}.")
        if r["koniec"] == "poslizg":
            log(f"  Zdarzenie: {r['zdarzenia'][-1]['typ']} – {r['zdarzenia'][-1]['opis']}")
            try:
                ses.oz(m.skrot())
                po = "mapa nadal ważna (BŁĄD)"
            except BladPomiaru as e:
                po = f"BladPomiaru {e.kod} – wymagany nowy skan i dotyk podkładki"
            log(f"  Sesja po poślizgu: {po}.")
            wyn["C"]["po_poslizgu"] = po
        wyn["C"][nazwa] = {"koniec": r["koniec"], "wykonane": r["wykonane"], "sekcji": r["sekcji"],
                           "wrzeciono": mg.wrzeciono, "pods": pods}
        if not us:
            wyn["F_pods"] = pods

    # ---------------------------------------------------------- D
    log()
    log("## D. Usterka czujnika długości: przerwany przewód NC")
    cz = SimCzujnik(st, h_cz=H_CZ, usterki=("przerwa",))
    try:
        zmierz_frez(cz, st)
        kod = None
    except BladPomiaru as e:
        kod, opis = e.kod, str(e)
    log(f"Wynik: BladPomiaru {opis}. Frez skończył na Z {cz.z:.1f} (Z bezpieczny {st.z_bezp}); "
        f"najniżej Z {cz.min_z:.1f}; tłoczek nie wciśnięty poza punkt przełączenia: {cz.wsuniecie_tloczka():.3f} mm.")
    wyn["D"] = {"kod": kod, "z_koniec": cz.z, "z_bezp": st.z_bezp}

    # ---------------------------------------------------------- E
    log()
    log("## E. Garb między węzłami siatki pod punktem wejścia frezu")
    def _od_wezla(x, y):           # odległość od najbliższego węzła siatki A (garb najmniej widoczny w środku oczka)
        return min(math.hypot(x - gx, y - gy) for gx in m.xs for gy in m.ys)
    px, py = max(pkt, key=lambda p: _od_wezla(*p))
    pwE = S.nierowna()
    f0 = pwE.f
    pwE.f = lambda x, y: f0(x, y) + 0.6 * math.exp(-((x - px) ** 2 + (y - py) ** 2) / (2 * 4.0 ** 2))
    mE, smE = skanuj(pwE, cfg, x0=x0 - 10, x1=x1 + 10, y0=y0 - 10, y1=y1 + 10, krok=25, maszyna=_maszyna(pwE, 0.0))
    oE = mE.waliduj(cfg)
    wE = sprawdz_wejscia(mE, pkt, sonduj_punkty(smE, pkt, cfg), cfg)
    zle = "; ".join(f"({z['x']:.1f};{z['y']:.1f}) Δ {z['delta']:+.3f} mm {z['powod']}" for z in wE["zle"])
    log(f"Garb 0,6 mm σ 4 mm w ({px:.1f};{py:.1f}) – środek oczka siatki. Walidacja mapy: "
        f"{'OK (mapa garbu nie widzi)' if not oE else '; '.join(oE)}. Pomiar punktów wejścia: "
        f"{'OK' if wE['ok'] else 'BLOKADA – ' + zle}.")
    wyn["E"] = {"walidacja": oE, "wejscia": wE, "garb": (px, py)}

    # ---------------------------------------------------------- F
    log()
    log("## F. Tekst dla modelu językowego (po zadaniu, tylko odczyt)")
    pods = wyn.pop("F_pods")
    props = propozycje(pods)
    pr = prompt_dla_ai(pods, props, kontekst="frezarka do posadzki betonowej, przebieg C bez poślizgu (symulacja)",
                       maszyna="frezarki CNC do posadzki betonowej")
    log(f"Wnioski reguł deterministycznych ({len(props)}):")
    for p in props:
        log(f"- {p}")
    log(f"Prompt: {len(pr)} znaków; nie jest nigdzie wysyłany. Model może tylko proponować – zatwierdza człowiek.")
    wyn["F"] = {"propozycje": props, "prompt": pr}
    return wyn, log.linie


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--md", help="zapisz dziennik do pliku Markdown")
    a = ap.parse_args(argv)
    _, linie = przebieg()
    tekst = "\n".join(linie)
    print(tekst)
    if a.md:
        nag = ("# 18. Symulacja działania programów – pełny cykl\n\n"
               "Wygenerowane przez `python scripts/symulacja_cyklu.py --md docs/18_symulacja_cyklu.md` "
               "(deterministyczne; test: `tests/test_symulacja_cyklu.py`). **Symulacja** na modelach z "
               "`autolevel/sim.py`, `autolevel/dlugosc_frezu.py` (SimCzujnik) i `nadzor/wirtualny.py` – "
               "na sprzęcie NIEZWERYFIKOWANE. Geometria (wysięg 40 mm, stopka sondy 55 mm pod wózkiem, "
               "punkt przełączenia czujnika G53 −100) to wartości przyjęte do symulacji, nie pomiary; położenia i "
               "wysokości czujnika, podkładki i wzorca są z `geometria.py` (jak w modelu CAD i docs/16).\n\n"
               "**Wsad i program na PC.** Wsadem sterownika zostaje grblHAL (docs/04): generowanie kroków w "
               "czasie rzeczywistym, krańcówki, E-stop i sonda to dojrzały projekt open source (GPL), rozwijany od lat; "
               "własny wsad to miesiące pracy i ryzyko w najbardziej krytycznej warstwie. Własny jest program "
               "na PC – moduły `autolevel` i `nadzor`, których przebieg pokazuje ten dokument; rozmawiają z "
               "grblHAL zwykłym protokołem szeregowym (`python -m nadzor uruchom --port …`). Model językowy "
               "dostaje wyłącznie tekst po zadaniu (scenariusz F).\n\n"
               "**Błędy znalezione tą symulacją (poprawione, testy regresji):** (1) nagłówek programu sondy zjeżdżał "
               "na Z przejazdu w bieżącym XY – po dotyku podkładki stopka usiadłaby na podkładce "
               "(`test_naglowek_nie_zjezdza_w_biezacym_xy_po_dotyku_podkladki`); (2) program po korekcie wykonywał "
               "pierwsze „G0 Z5” z CAM w bieżącym XY – po pomiarze frezu to miejsce nad czujnikiem długości "
               "(wierzch 12 mm), frez zjechałby na 5,9 mm (`test_brak_zjazdu_w_nieznanym_xy`, "
               "`tests/test_cykl_blender.py`). Teraz zjazd dopiero nad pierwszym punktem programu.\n\n"
               "**W Blenderze:** `make blender-cykl` -> `cad/out/blender_cykl/grawerka_cykl.blend` – model 1:1 jedzie "
               "po ruchu scenariusza A (skan, podkładka, punkty wejścia, czujnik, grawer), posadzka w kolorach "
               "wysokości, punkty mapy, rowki, tablica stanu. Otwórz, Numpad 0 (widok kamery), Spacja (odtwarzanie).\n\n"
               "![skan](img/cykl_skan.jpg)\n![czujnik](img/cykl_czujnik.jpg)\n![grawer](img/cykl_grawer.jpg)\n\n")
        Path(a.md).write_text(nag + tekst + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
