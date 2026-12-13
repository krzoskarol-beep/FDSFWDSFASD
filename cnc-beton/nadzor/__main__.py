"""CLI nadzoru grawerki do betonu.

python -m nadzor raport            -> docs/11_nadzor_symulacja.md (scenariusze na wirtualnym grblHAL)
python -m nadzor prompt S3         -> tekst dla modelu językowego z dziennika scenariusza (tylko propozycje)
python -m nadzor uruchom --port /dev/ttyACM0 --plik zadanie.nc --mapa mapa.json --kalibracja kal.json
                       --weryfikacja wer.json [--bez-czujnika]
                                   -> plik z CAM, korekta każdej sekcji (z G10), wzorzec na posadzce.
                                      Operator rozkłada i chowa sondę na polecenie. NIE uruchamiane w tym repo:
                                      najpierw kroki z docs/10 rozdz. 6 (E-stop, lampka zamiast frezarki).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .analiza import prompt_dla_ai
from .nadzorca import Nadzorca
from .scenariusze import KONTROLA, SCENARIUSZE, program_rowki, uruchom, ustawienia

ROOT = Path(__file__).resolve().parents[1]
MASZYNA = "przenośnej grawerki CNC do betonu stawianej na posadzce"
KONTEKST = ("brama na stopkach z gumą + balast 22,7 kg (rama może się przesunąć po posadzce), belka stalowa, "
            "tor X 2080, śruby Tr8x8, prąd Y ograniczony (silnik ma utknąć przed poślizgiem ramy), Makita RT0701C "
            "25000 obr/min, frez diamentowy fi 6, przejście 0,5 mm, tolerancja XY 0,5 mm i głębokości 0,3 mm, "
            "F_dop z docs/09; pył krzemionkowy – odciąg klasy M obowiązkowy (docs/05)")


class TransportSzeregowy:
    """grblHAL przez USB-CDC / UART (pyserial). Nieblokujący odczyt linii."""

    def __init__(self, port, baud=115200):
        import serial  # pyserial – opcjonalna zależność
        self.s = serial.Serial(port, baud, timeout=0)
        self._buf = b""

    def zapisz(self, dane: bytes):
        self.s.write(dane)

    def czytaj_linie(self):
        self._buf += self.s.read(4096)
        *linie, self._buf = self._buf.split(b"\n")
        return [l.decode(errors="replace").strip() for l in linie]

    def krok(self, dt):
        time.sleep(dt)

    def czas(self):
        """Zegar nadzoru: czas rzeczywisty, nie liczba obiegów pętli (obieg trwa dłużej niż dt)."""
        return time.monotonic()


def _l(x, n=1):
    return f"{x:.{n}f}".replace(".", ",").replace("-", "−")


def raport():
    ust = ustawienia()
    import weryfikacja as W            # ścieżkę calc/ dodaje ustawienia()
    prog = program_rowki()
    L = ["# 11. Nadzór pracy – symulacja (generowane: `python -m nadzor raport`)\n",
         "Wirtualny grblHAL (`nadzor/wirtualny.py`) + beton + czujnik mocy frezarki + wzorzec na posadzce; nadzór",
         "(`nadzor/nadzorca.py`) steruje tylko przez `!`, nadpisanie posuwu 0x91/0x92 i zatrzymanie strumienia.",
         f"Program: wariant B, 4 rowki 150 mm frezem diamentowym fi 6 na 0,5 mm, {prog[6].split('F')[-1]} mm/min.",
         f"F_dop = {_l(ust.f_dop)} N (mniejsza z: pełny łańcuch ugięć {_l(W.ocena(W.REK)['f_dop'])} N i ½ siły, przy "
         f"której rama rusza obrotem, {_l(W.poslizg()['F_obrot'])} N – docs/09 rozdz. 4), wstrzymanie powyżej "
         f"{_l(ust.f_stop)} N.",
         "**To symulacja – nie pomiar.** Model mocy: P = P_jałowy + u·MRR/η + szum 3 W.\n",
         "| id | scenariusz | koniec | czas [s] | siła maks. [N] | czas > F_dop [s] | posuw (mediana) | u z dziennika | reakcja nadzoru |",
         "|---|---|---|---:|---:|---:|---:|---:|---|"]
    wyniki = {s[0]: uruchom(s[0]) for s in SCENARIUSZE}
    for r in wyniki.values():
        p = r["pods"]
        ev = r["wynik"].zdarzenia
        reakcja = "; ".join(f"{_l(e['t'])} s {e['typ']}" for e in ev[:3]) + (" …" if len(ev) > 3 else "") or "—"
        if r["id"] in KONTROLA:
            k = "; ".join(f"krańcówka {o} {_l(d, 3)}" if o != "Z" else f"wierzch wzorca Z {_l(d, 3)}"
                          for o, d, _ in r["kontrola"])
            rx, ry = r["rama"]
            reakcja = f"{k}; wzorzec X {_l(rx + 0.0, 3)}, Y {_l(ry + 0.0, 3)} mm → {ev[-1]['typ'] if ev else 'OK'}"
        u = _l(p["u_mediana_J_mm3"], 2) if p["u_mediana_J_mm3"] is not None else "—"
        L.append(f"| {r['id']} | {r['opis']} | {p['koniec']} | {_l(p['czas_s'])} | {_l(p['sila_maks_N'])} | "
                 f"{_l(p['czas_ponad_F_dop_s'])} | {p['nadpisanie_mediana_proc']:.0f} % | {u} | {reakcja} |")
    L.append("")
    s2, s3, s4, s5 = (wyniki[i]["pods"] for i in ("S2", "S3", "S4", "S5"))
    L += ["## Co z tego wynika\n",
          f"- **Zwykły beton u 8 (S2 → S3):** przejazd z docs/02 daje {s2['sila_maks_N']:.0f} N, czyli ponad F_dop – "
          f"bez nadzoru przez {s2['czas_ponad_F_dop_s']:.0f} s skrawania rowek wychodzi poza tolerancję 0,5 mm. "
          f"Z nadzorem posuw schodzi do {s3['nadpisanie_mediana_proc']:.0f} %, przekroczenie trwa "
          f"{_l(s3['czas_ponad_F_dop_s'])} s (czas reakcji), zadanie trwa {s3['czas_s']:.0f} zamiast {s2['czas_s']:.0f} s. "
          f"Wniosek dla CAM (calc/weryfikacja.py): dla betonu u ≈ 8 posuw ≤ {W.posuw_dopuszczalny():.0f} mm/min, "
          f"dla kruszywa granitowego u ≈ 25 ≤ {W.posuw_dopuszczalny(u=25.0):.0f} mm/min albo płytsze przejście.",
          f"- **Ziarno granitu (S4 vs S5):** czujnik 10 Hz wstrzymuje od razu po wejściu frezu w ziarno (siła "
          f"{s4['sila_maks_N']:.0f} N > {_l(ust.f_stop, 0)} N); gniazdko 1 Hz ziarna **nie widzi** (zapisane maks. "
          f"{s5['sila_maks_N']:.0f} N, a rzeczywista siła w ziarnie dochodzi do {s4['sila_maks_N']:.0f} N; "
          f"rama rusza przy {_l(W.poslizg()['F_obrot'], 0)} N z obrotem, {_l(W.poslizg()['F_slizg'], 0)} N w samym "
          f"przesunięciu – docs/09). Do betonu czujnik ≥ 10 Hz jest warunkiem, "
          "nie opcją." + (
              f" Uwaga: przy 600 mm/min ostatnia próbka przed wstrzymaniem ({s4['sila_maks_N']:.0f} N) jest powyżej "
              "siły poślizgu ramy – wstrzymanie nie wyklucza przesunięcia, dlatego po każdym wstrzymaniu obowiązuje "
              "kontrola punktu odniesienia na posadzce (docs/15), a w strefie kruszywa posuw z CAM jak wyżej."
              if s4["sila_maks_N"] > W.poslizg()["F_obrot"] else ""),
          "- **Frez wysunięty (S6):** wykryty po 2 s braku mocy. W betonie sygnał jest silny (oczekiwane ≥ 100 W przy "
          "u ≥ 2), więc reguła działa także dla lekkich przejść – inaczej niż napisy V-bitem w drewnie.",
          "- **Alarm, sonda (S7, S8):** zatrzymanie natychmiast. Schowana sonda autolevel rozwiera obwód (S_dep), "
          "więc przez całe zadanie raport ma pokazywać Pn:P (docs/04). Brak P przy pracującej frezarce oznacza, że "
          "sonda (stopka 15 mm poniżej frezu) jest rozłożona albo przewód zwiera – dalsza praca wbiłaby ją w posadzkę.",
          "- **Awaria czujnika (S9):** adaptacja wyłączona, posuw zostaje na ostatnim bezpiecznym poziomie.",
          "- **Zgubione kroki (S10) i poślizg ramy (S11):** w trakcie pracy niewidoczne. Po zadaniu: krańcówki widzą "
          "tylko zgubione kroki (jadą razem z ramą); **poślizg ramy widzi wyłącznie wzorzec przyklejony do posadzki** "
          "(skosy 45° → przesunięcie XY zamienia się na zmianę wysokości dotyku sondy). Oba razem rozróżniają "
          "przyczynę: krańcówka przesunięta → kroki; krańcówki w porządku, wzorzec przesunięty → rama.\n"]
    out = ROOT / "docs" / "11_nadzor_symulacja.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"zapisano {out.relative_to(ROOT)}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m nadzor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("raport")
    pp = sub.add_parser("prompt")
    pp.add_argument("scenariusz")
    pu = sub.add_parser("uruchom")
    pu.add_argument("--port", required=True)
    pu.add_argument("--plik", required=True, help="G-code z CAM, przed korektą autolevel")
    pu.add_argument("--mapa", help="mapa ze skanu; bez niej uruchom nie startuje")
    pu.add_argument("--kalibracja", help="plik oz albo sesja z pomiarem czujnika długości")
    pu.add_argument("--weryfikacja")
    pu.add_argument("--bez-weryfikacji", action="store_true")
    pu.add_argument("--kontury", type=int, default=2)
    pu.add_argument("--czujnik", help="port czujnika mocy (SCT-013 + RP2040, linie z mocą w W – docs/10)")
    pu.add_argument("--bez-czujnika", action="store_true",
                    help="bez reguł siły; sekcje, alarm i wzorzec działają")
    pu.add_argument("--dziennik", help="plik dziennika JSONL (domyślnie dziennik-<data>.jsonl przy porcie)")
    pu.add_argument("--licznik", default="serwis.json", help="skumulowany licznik serwisu (docs/17)")
    a = ap.parse_args(argv)
    if a.cmd == "raport":
        raport()
    elif a.cmd == "prompt":
        r = uruchom(a.scenariusz)
        print(prompt_dla_ai(r["pods"], r["propozycje"], KONTEKST, maszyna=MASZYNA))
    else:
        return uruchom_na_porcie(a)
    return 0


def uruchom_na_porcie(a, nadzorca=None, pytaj=None):
    """Korekta sekcjami i wzorzec. `nadzorca` zamiast portu – test na wirtualnym grblHAL.

    Zwraca kod wyjścia. Przy przekazanym nadzorcy dopisuje przebieg do `a` nie da się; funkcja zwraca
    (kod, wynik) gdy nadzorca nie jest None, inaczej sam kod."""
    from autolevel.config import Konfiguracja
    from autolevel.correct import koryguj
    from autolevel.heightmap import Mapa
    from autolevel import toolcal, verify

    from .scenariusze import sonda_reczna, sonda_wirtualna
    from .sekcje import wykonaj_sekcjami

    if not a.bez_czujnika and not getattr(a, "czujnik", None) and not (nadzorca is not None and nadzorca.cz is not None):
        print("Czujnik mocy nie jest podłączony: reguły siły nie działają. Podaj --czujnik PORT "
              "(przekładnik ≥ 10 Hz, docs/10) albo --bez-czujnika, jeśli świadomie zostawiasz tylko "
              "alarm, sondę i wzorzec.", file=sys.stderr)
        return 2 if nadzorca is None else (2, None)
    if not a.mapa or not a.kalibracja:
        print("Podaj --mapa i --kalibracja. --plik to G-code z CAM; korektę sekcji robi nadzór.", file=sys.stderr)
        return 2 if nadzorca is None else (2, None)
    cfg = Konfiguracja()
    mapa = Mapa.wczytaj(a.mapa)
    mapa.waliduj(cfg)
    kal = toolcal.wczytaj(a.kalibracja, mapa) if _kalibracja_oz(a.kalibracja) else _oz_z_sesji(a.kalibracja, mapa)
    if a.bez_weryfikacji:
        pass
    elif not a.weryfikacja:
        print("Podaj --weryfikacja (świeższy wynik niż mapa, limit wieku w konfiguracji) albo --bez-weryfikacji.",
              file=sys.stderr)
        return 2 if nadzorca is None else (2, None)
    else:
        verify.wymagaj(a.weryfikacja, mapa, cfg)
    if nadzorca is not None:
        n = nadzorca
    else:
        from .czujnik import CzujnikSzeregowy
        cz = CzujnikSzeregowy(TransportSzeregowy(a.czujnik)) if getattr(a, "czujnik", None) else None
        n = Nadzorca(TransportSzeregowy(a.port), cz, ustawienia())
    wz = getattr(getattr(n, "tr", None), "wzorce", None) or wzorzec_z_geometrii()
    if pytaj is None:
        pytaj = input
    # Wirtualny grbl składa sondę sam. Na kablu robi to operator i nadzór sprawdza Pn w raporcie.
    sonda = sonda_wirtualna(n.tr) if hasattr(n.tr, "sonda_rozlozona") else sonda_reczna(pytaj, *wz_sonda(n))

    def przygotuj(sek, mapa=mapa, oz=kal["oz"], cfg=cfg):
        return koryguj(sek, mapa, oz, cfg)[0]

    linie = Path(a.plik).read_text(encoding="utf-8").splitlines()
    wyn = wykonaj_sekcjami(n, wz, linie, a.kontury, sonda=sonda, przygotuj=przygotuj, wco=mapa.wco_g54)
    print(wyn["koniec"], f"sekcje {wyn['wykonane']}/{wyn['sekcji']}")
    for e in wyn["zdarzenia"]:
        print(f"{e['t']:.1f} s {e['typ']}: {e['opis']}")
    dziennik = getattr(a, "dziennik", None)
    if dziennik is None and nadzorca is None:
        from datetime import datetime
        dziennik = f"dziennik-{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    if dziennik:
        from .analiza import aktualizuj_licznik, zapisz_dziennik
        n.w.droga_z_mm = round(n.droga_z, 2)
        zapisz_dziennik(n.w, dziennik)
        licz = aktualizuj_licznik(getattr(a, "licznik", None) or "serwis.json", n.w, n.u.skok_z)
        print(f"dziennik {dziennik}; licznik serwisu: zadania {licz['zadania']}, sprężyna przeciwwagi "
              f"{licz['cykle_sprezyny']:.2f}/3000 cykli, droga Z {licz['droga_z_mm']:.0f} mm (docs/17)")
    return (0 if wyn["koniec"] == "zakonczone" else 3) if nadzorca is None else (
        0 if wyn["koniec"] == "zakonczone" else 3, wyn)


def wzorzec_z_geometrii():
    """Wzorce poślizgu S7 i S7b tam, gdzie naprawdę stoją: geometria.WZORCE_G54 (nie środek pola z symulacji).
    Dwa wzorce – przesunięcie i obrót ramy (sekcje.py, docs/15 rozdz. 5)."""
    import geometria as GE
    from .scenariusze import WzorzecPosadzki
    pol, skos, h = GE.WZORZEC_WYM
    return [WzorzecPosadzki(x=x, y=y, h=h, pol=pol, skos=skos) for x, y in GE.WZORCE_G54]


def _kalibracja_oz(sciezka):
    import json
    return json.loads(Path(sciezka).read_text(encoding="utf-8")).get("format") != "alcnc-sesja/1"


def _oz_z_sesji(sciezka, mapa):
    from autolevel.dlugosc_frezu import Sesja
    ses = Sesja.wczytaj(sciezka)
    return {"oz": ses.oz(mapa.skrot())}


def wz_sonda(n):
    """(dx, dy, dz) stopki. Z wirtualnej maszyny albo z geometrii betonu."""
    tr = getattr(n, "tr", None)
    if tr is not None and getattr(tr, "sonda", None):
        return tr.sonda
    import geometria as GE
    return (GE.P.SONDA_DX, 0.0, GE.P.SONDA_DZ_NOM)


if __name__ == "__main__":
    sys.exit(main())
