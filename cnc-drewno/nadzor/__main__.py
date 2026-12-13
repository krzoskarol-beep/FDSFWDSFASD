"""CLI nadzoru.

python -m nadzor raport            -> docs/12_nadzor_symulacja.md (scenariusze na wirtualnym grblHAL)
python -m nadzor prompt S3         -> tekst dla modelu językowego z dziennika scenariusza (tylko propozycje)
python -m nadzor uruchom --port /dev/ttyACM0 --plik zadanie.nc [--bez-czujnika]
                                   -> praca na prawdziwym sterowniku (pyserial). NIE uruchamiane w tym repo:
                                      najpierw próby z docs/11 rozdz. 5 (E-stop, P-0, lampka zamiast frezarki).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .analiza import prompt_dla_ai
from .nadzorca import Nadzorca
from .scenariusze import SCENARIUSZE, uruchom, ustawienia

ROOT = Path(__file__).resolve().parents[1]
KONTEKST = ("rama 2040, belka stalowa, napęd śrubowy Tr8x8, Makita RT0701C 24000 obr/min, frez 1/4\" 2 ostrza, "
            "tolerancja XY 0,20 mm (docs/02), F_dop z docs/02")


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


def _l(x, n=1):
    return f"{x:.{n}f}".replace(".", ",")


def raport():
    from .scenariusze import program_rowki
    L = ["# 12. Nadzór pracy – symulacja (generowane: `python -m nadzor raport`)\n",
         "Wirtualny grblHAL (`../cnc-beton/nadzor/wirtualny.py`) + materiał + czujnik mocy frezarki; nadzór",
         "(`../cnc-beton/nadzor/nadzorca.py`, wspólny z betonem) steruje tylko przez `!`, nadpisanie posuwu 0x91/0x92 i zatrzymanie strumienia. Program: wariant B, 4 rowki",
         f"300 mm frezem 1/4\" na 2 mm, {program_rowki()[6].split('F')[-1]} mm/min. F_dop i współczynniki z docs/02.",
         "**To symulacja – nie pomiar.** Model mocy: P = P_jałowy + u·MRR/η + szum 3 W.\n",
         "| id | scenariusz | koniec | czas [s] | siła maks. [N] | czas > F_dop [s] | posuw (mediana) | u z dziennika | reakcja nadzoru |",
         "|---|---|---|---:|---:|---:|---:|---:|---|"]
    wyniki = [uruchom(s[0]) for s in SCENARIUSZE]
    for r in wyniki:
        p = r["pods"]
        ev = r["wynik"].zdarzenia
        reakcja = "; ".join(f"{_l(e['t'])} s {e['typ']}" for e in ev[:3]) + (" …" if len(ev) > 3 else "") or "—"
        if r["kontrola"]:
            reakcja = "; ".join(f"{o}: {'+' if d >= 0 else '−'}{_l(abs(d), 3)} mm {'OK' if ok else 'WYKRYTE'}"
                                for o, d, ok in r["kontrola"])
        u = _l(p["u_mediana_J_mm3"], 3) if p["u_mediana_J_mm3"] is not None else "—"
        L.append(f"| {r['id']} | {r['opis']} | {p['koniec']} | {_l(p['czas_s'])} | {_l(p['sila_maks_N'])} | "
                 f"{_l(p['czas_ponad_F_dop_s'])} | {p['nadpisanie_mediana_proc']:.0f} % | {u} | {reakcja} |")
    L.append("")
    s2, s3, s4, s5 = (next(r for r in wyniki if r["id"] == i)["pods"] for i in ("S2", "S3", "S4", "S5"))
    L += ["## Co z tego wynika\n",
          f"- **Twarde drewno (S2 → S3):** bez nadzoru siła przekracza F_dop przez {s2['czas_ponad_F_dop_s']:.0f} s "
          f"(maks. {s2['sila_maks_N']:.0f} N, czyli ugięcie poza tolerancją 0,20 mm). Z nadzorem posuw schodzi do "
          f"{s3['nadpisanie_mediana_proc']:.0f} %, przekroczenie trwa {_l(s3['czas_ponad_F_dop_s'])} s (czas reakcji), "
          f"zadanie trwa {s3['czas_s']:.0f} zamiast {s2['czas_s']:.0f} s.",
          f"- **Sęk (S4 vs S5):** czujnik 10 Hz (przekładnik prądowy) wstrzymuje przy {s4['sila_maks_N']:.0f} N; "
          f"gniazdko z pomiarem 1 Hz sęka **nie widzi** (maks. {s5['sila_maks_N']:.0f} N) – nadaje się tylko do "
          "trendu (gatunek drewna, tępienie frezu), nie do zdarzeń krótszych niż ~2 s.",
          "- **Złamany frez (S6):** wykryty po 2 s braku mocy przy G1 poniżej wierzchu – tylko gdy oczekiwana moc "
          "skrawania > 4σ szumu (B tak; napisy V-bitem A – nie, ich moc to pojedyncze waty).",
          "- **Alarm, sonda (S7, S8):** zatrzymanie strumienia / wstrzymanie natychmiast; to dubluje blokady sprzętowe, "
          "nie zastępuje ich.",
          "- **Awaria czujnika (S9):** adaptacja wyłączona, posuw zostaje na ostatnim bezpiecznym poziomie, praca "
          "kończy się normalnie.",
          "- **Zgubione kroki (S10):** w trakcie pracy niewidoczne (MPos = pozycja zadana, silniki bez enkoderów); "
          "wykryte po zadaniu przez porównanie punktu zadziałania krańcówki X i krążka Z przed/po (rozdzielczość "
          "~0,005 mm przy 3 mm/min).\n"]
    out = ROOT / "docs" / "12_nadzor_symulacja.md"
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
        print(prompt_dla_ai(r["pods"], r["propozycje"], KONTEKST))
    else:
        if not a.bez_czujnika:
            print("Czujnik mocy: podłącz własny odczyt (obiekt z metodą odczyt(t) -> (t, W)) w kodzie – "
                  "albo --bez-czujnika (działają reguły alarm/błąd/sonda).", file=sys.stderr)
            return 2
        n = Nadzorca(TransportSzeregowy(a.port), None, ustawienia())
        w = n.wykonaj(Path(a.plik).read_text().splitlines())
        print(w.koniec)
        for e in w.zdarzenia:
            print(f"{e['t']:.1f} s {e['typ']}: {e['opis']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
