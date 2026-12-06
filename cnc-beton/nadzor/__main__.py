"""CLI nadzoru grawerki do betonu.

python -m nadzor raport            -> docs/11_nadzor_symulacja.md (scenariusze na wirtualnym grblHAL)
python -m nadzor prompt S3         -> tekst dla modelu językowego z dziennika scenariusza (tylko propozycje)
python -m nadzor uruchom --port /dev/ttyACM0 --plik zadanie.nc [--bez-czujnika]
                                   -> praca na prawdziwym sterowniku (pyserial). NIE uruchamiane w tym repo:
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
            "tor X 2040, śruby Tr8x8, prąd Y ograniczony (silnik ma utknąć przed poślizgiem ramy), Makita RT0701C "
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
    pu.add_argument("--plik", required=True)
    pu.add_argument("--bez-czujnika", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "raport":
        raport()
    elif a.cmd == "prompt":
        r = uruchom(a.scenariusz)
        print(prompt_dla_ai(r["pods"], r["propozycje"], KONTEKST, maszyna=MASZYNA))
    else:
        if not a.bez_czujnika:
            print("Czujnik mocy: podłącz własny odczyt (obiekt z metodą odczyt(t) -> (t, W)) w kodzie – "
                  "albo --bez-czujnika (działają reguły alarm/błąd/sonda). Do betonu czujnik ≥ 10 Hz (docs/10).",
                  file=sys.stderr)
            return 2
        n = Nadzorca(TransportSzeregowy(a.port), None, ustawienia())
        w = n.wykonaj(Path(a.plik).read_text().splitlines())
        print(w.koniec)
        for e in w.zdarzenia:
            print(f"{e['t']:.1f} s {e['typ']}: {e['opis']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
