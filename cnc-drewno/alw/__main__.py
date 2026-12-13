"""CLI: python -m alw <polecenie>   (z katalogu cnc-drewno; python -m alw -h)

Proste Z na płaskim drewnie (docs/04):
  z0 -> [ioSender: makro z krążkiem] -> plaskosc-program -> [$#, program] -> plaskosc-ocen
  -> przygotuj (tryb płaski: blokady + ochrona blatu) -> ioSender, wtyk pracy wpięty.
Płyta nierówna (opcja, sonda wychylna): polecenia `python -m autolevel` z wersji do betonu
(siatka, program-sondy, wczytaj-log, ...) + test między węzłami:
  miedzywezly-program -> [program] -> miedzywezly-ocen [--powtorka log]
  -> brakujace-program -> [program] -> brakujace-wczytaj -> (powtórz test) -> kalibracja, koryguj.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from autolevel.config import Konfiguracja
from autolevel.correct import obszar_skrawania
from autolevel.heightmap import BladMapy, Mapa
from autolevel.probe_log import punkty_z_logu
from autolevel.probe_program import BladProgramu, program_punktow

from . import cfg_drewno, krazek as K, miedzywezly as MW
from .plaski import BladPrzygotowania, przygotuj


def _nc(linie, sciezka):
    Path(sciezka).write_text("\n".join(linie) + "\n", encoding="utf-8")
    print(f"zapisano {sciezka} ({len(linie)} linii)")


def _linie(sciezka):
    return Path(sciezka).read_text(encoding="utf-8").splitlines()


def _obszar(a):
    if a.zadanie:
        x0, x1, y0, y1 = obszar_skrawania(_linie(a.zadanie))
        return x0 - a.margines, x1 + a.margines, y0 - a.margines, y1 + a.margines
    if None in (a.x0, a.x1, a.y0, a.y1):
        raise SystemExit("podaj --zadanie albo --x0 --x1 --y0 --y1")
    return a.x0, a.x1, a.y0, a.y1


def _cfg(a) -> Konfiguracja:
    if a.config:
        return Konfiguracja.wczytaj(a.config)
    return cfg_drewno()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alw", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="konfiguracja JSON autolevelu (domyślnie cfg_drewno())")
    ap.add_argument("--h", type=float, default=25.0, help="wysokość krążka (kalibracja K-1)")
    ap.add_argument("--zakres", type=float, default=10.0, help="zakres szukania krążka")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("z0", help="makro Z0 z krążkiem"); s.add_argument("-o", required=True)

    def obszar(s):
        for n in ("x0", "x1", "y0", "y1"):
            s.add_argument(f"--{n}", type=float)
        s.add_argument("--zadanie", help="obszar = ruchy skrawania z pliku CAM")
        s.add_argument("--margines", type=float, default=10.0)

    s = sub.add_parser("plaskosc-program", help="krążek w 5 punktach obszaru (M0 między punktami)")
    obszar(s); s.add_argument("-o", required=True)
    s = sub.add_parser("plaskosc-ocen", help="log -> rozrzut wysokości i decyzja: Z0 czy mapa")
    obszar(s); s.add_argument("log"); s.add_argument("--tol", type=float, default=0.10)
    s.add_argument("-o")
    s = sub.add_parser("przygotuj", help="plik CAM -> plik trybu płaskiego (blokady, ochrona blatu)")
    s.add_argument("zadanie_cam"); s.add_argument("--grubosc", type=float, required=True)
    s.add_argument("--podklad", action="store_true", help="materiał leży na płycie ofiarnej")
    s.add_argument("--zapas-blat", type=float, default=1.0); s.add_argument("-o", required=True)

    s = sub.add_parser("miedzywezly-program", help="program sondy dla punktów testowych mapy")
    s.add_argument("mapa"); s.add_argument("--zadanie"); s.add_argument("--tryb", default="srodki+krawedzie")
    s.add_argument("-o", required=True)
    s = sub.add_parser("miedzywezly-ocen", help="log testu -> wynik i mapa zagęszczona")
    s.add_argument("mapa"); s.add_argument("log"); s.add_argument("--zadanie")
    s.add_argument("--tryb", default="srodki+krawedzie"); s.add_argument("--tol", type=float, default=0.05)
    s.add_argument("--powtorka", help="log ponownego pomiaru złych punktów (program: --program-powtorki)")
    s.add_argument("--program-powtorki", help="zapisz program ponownego pomiaru złych punktów")
    s.add_argument("-o", required=True, help="mapa wyjściowa (zagęszczona albo bez zmian)")
    s = sub.add_parser("brakujace-program", help="program sondy dla węzłów bez pomiaru")
    s.add_argument("mapa"); s.add_argument("-o", required=True)
    s = sub.add_parser("brakujace-wczytaj", help="log -> uzupełniona mapa")
    s.add_argument("mapa"); s.add_argument("log"); s.add_argument("-o", required=True)

    a = ap.parse_args(argv)
    k = K.Krazek(h=a.h, zakres=a.zakres)
    cfg = _cfg(a)
    try:
        if a.cmd == "z0":
            _nc(K.program_z0(k), a.o)
        elif a.cmd == "plaskosc-program":
            _nc(K.program_plaskosci(K.punkty_plaskosci(*_obszar(a)), k), a.o)
        elif a.cmd == "plaskosc-ocen":
            w = K.ocen_plaskosc(Path(a.log).read_text(encoding="utf-8"), K.punkty_plaskosci(*_obszar(a)), k, a.tol)
            print(f"rozrzut {w['rozrzut']:.3f} mm (tol {a.tol}) -> {w['decyzja']}")
            if a.o:
                Path(a.o).write_text(json.dumps(w, indent=1, ensure_ascii=False), encoding="utf-8")
            return 0 if w["ok"] else 2
        elif a.cmd == "przygotuj":
            wy, info = przygotuj(_linie(a.zadanie_cam), cfg, a.grubosc, a.podklad, a.zapas_blat)
            _nc(wy, a.o)
            print(f"głębokość max {info['glebokosc_max']:.2f} mm (limit {info['limit']:.2f}); "
                  f"blokady G38.5: {info['raport'].blokady_sondy}")
            for o in info["raport"].ostrzezenia:
                print("UWAGA:", o)
        elif a.cmd == "miedzywezly-program":
            m = Mapa.wczytaj(a.mapa)
            ob = obszar_skrawania(_linie(a.zadanie)) if a.zadanie else None
            pts = MW.punkty_testowe(m, a.tryb, ob)
            _nc(program_punktow([(p.x, p.y) for p in pts], cfg, f"test miedzy wezlami {len(pts)} pkt"), a.o)
        elif a.cmd == "miedzywezly-ocen":
            m = Mapa.wczytaj(a.mapa)
            ob = obszar_skrawania(_linie(a.zadanie)) if a.zadanie else None
            pts = MW.punkty_testowe(m, a.tryb, ob)
            zs, _ = punkty_z_logu(Path(a.log).read_text(encoding="utf-8"), [(p.x, p.y) for p in pts], cfg)
            w = MW.ocen(m, pts, zs, a.tol)
            print(f"punkty testowe {w['n']}, max |reszta| {w['max_abs']:.3f} mm, ponad tol: {len(w['zle'])}")
            if w["ok"]:
                m.zapisz(a.o)
                print("mapa bez zmian – interpolacja między węzłami w tolerancji")
                return 0
            if not a.powtorka:
                pp = [(r["x"], r["y"]) for r in w["zle"]]
                if a.program_powtorki:
                    _nc(program_punktow(pp, cfg, "powtorka zlych punktow"), a.program_powtorki)
                print("zmierz ponownie złe punkty (--program-powtorki) i podaj log w --powtorka")
                return 2
            z2, _ = punkty_z_logu(Path(a.powtorka).read_text(encoding="utf-8"),
                                  [(r["x"], r["y"]) for r in w["zle"]], cfg)
            w = MW.potwierdz(m, w, z2, a.tol, cfg.tol_powtarzalnosc)
            if w["ok"]:
                m.zapisz(a.o)
                print(f"zakłócenia (nie powtórzyły się): {len(w['zaklocenia'])} – mapa bez zmian")
                return 0
            m2, brak = MW.zageszczenie(m, w)
            m2.zapisz(a.o)
            print(f"mapa zagęszczona {m.nx}x{m.ny} -> {m2.nx}x{m2.ny}; brakujące węzły: {brak} "
                  "(brakujace-program), potem test ponownie")
        elif a.cmd == "brakujace-program":
            m = Mapa.wczytaj(a.mapa)
            _nc(program_punktow([(x, y) for (_, _, x, y) in m.brakujace()], cfg, "brakujace wezly"), a.o)
        elif a.cmd == "brakujace-wczytaj":
            m = Mapa.wczytaj(a.mapa)
            b = m.brakujace()
            zs, _ = punkty_z_logu(Path(a.log).read_text(encoding="utf-8"), [(x, y) for (_, _, x, y) in b], cfg)
            for (i, j, _, _), z in zip(b, zs):
                m.z_wyzw[j][i] = z
            m.zapisz(a.o)
            print(f"uzupełniono {len(b)} węzłów; brakujące: {len(m.brakujace())}")
    except (K.BladKrazka, BladPrzygotowania, BladMapy, BladProgramu) as e:
        print(f"BŁĄD: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
