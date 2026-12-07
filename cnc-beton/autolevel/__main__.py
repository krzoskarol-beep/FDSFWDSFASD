"""CLI: python -m autolevel <polecenie> ...   (python -m autolevel -h)

Typowy przebieg (szczegóły: docs/03_autolevel.md):
  siatka -> program-sondy -> [ioSender: wyślij $#, potem program] -> wczytaj-log
  -> sprawdz [-> program-punktow/scal-pomiar przy odstających, zageszczenie]
  -> program-kalibracji + kalibracja-narzedzia (sonda schowana)
  -> weryfikacja-program -> weryfikacja-sprawdz (tuż przed frezowaniem)
  -> koryguj -> ioSender BEZ włączonej mapy wysokości.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import cykl, toolcal, verify
from .config import Konfiguracja
from .dlugosc_frezu import BladPomiaru
from .correct import BladKorekcji, koryguj, obszar_skrawania
from .heightmap import BladMapy, Mapa
from .iosender import wczytaj_map
from .probe_log import mapa_z_logu, punkty_z_logu
from .probe_program import BladProgramu, program_punktow, program_sondy, siatka_dla_obszaru


def _punkty(s: str):
    out = []
    for p in s.split(";"):
        p = p.strip()
        if p:
            x, y, *reszta = (float(v) for v in p.split(","))
            out.append((x, y, *reszta))
    return out


def _wco(s):
    return [float(v) for v in s.split(",")] if s else None


def _zapisz_nc(linie, sciezka):
    Path(sciezka).write_text("\n".join(linie) + "\n", encoding="utf-8")
    print(f"zapisano {sciezka} ({len(linie)} linii)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m autolevel", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="konfiguracja JSON (domyślnie wartości z config.py)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("siatka", help="pusta mapa dla obszaru (XY punktów na betonie, G54)")
    for a in ("x0", "x1", "y0", "y1"):
        s.add_argument(f"--{a}", type=float)
    s.add_argument("--zadanie", help="obszar = ruchy skrawania z pliku CAM + --margines")
    s.add_argument("--margines", type=float, default=10.0)
    s.add_argument("--krok", type=float, default=100.0)
    s.add_argument("-o", required=True)

    s = sub.add_parser("program-sondy", help="program G-code sondowania wszystkich punktów mapy")
    s.add_argument("mapa"); s.add_argument("-o", required=True)

    s = sub.add_parser("wczytaj-log", help="wypełnij mapę z logu konsoli ([G54] z $# + [PRB])")
    s.add_argument("mapa"); s.add_argument("log"); s.add_argument("-o", required=True)
    s.add_argument("--wco", help="X,Y,Z offset G54, jeśli log nie zawiera $#")

    s = sub.add_parser("wczytaj-iosender", help="import mapy .map z ioSender")
    s.add_argument("plik"); s.add_argument("--wco"); s.add_argument("-o", required=True)

    s = sub.add_parser("sprawdz", help="walidacja mapy + propozycja zagęszczenia")
    s.add_argument("mapa")

    s = sub.add_parser("zageszczenie", help="dodaj linie siatki wg propozycji; nowe punkty puste")
    s.add_argument("mapa"); s.add_argument("-o", required=True)
    s.add_argument("--program", help="zapisz też program sondy dla nowych punktów")

    s = sub.add_parser("program-punktow", help="program sondy dla listy punktów 'x,y;x,y' lub brakujących")
    s.add_argument("mapa"); s.add_argument("--punkty"); s.add_argument("-o", required=True)

    s = sub.add_parser("scal-pomiar", help="wczytaj ponowny pomiar punktów (odstające / brakujące)")
    s.add_argument("mapa"); s.add_argument("log"); s.add_argument("--punkty")
    s.add_argument("-o", required=True)

    s = sub.add_parser("program-kalibracji", help="podjazd frezem nad punkty kalibracji (M0)")
    s.add_argument("mapa"); s.add_argument("--punkty", required=True); s.add_argument("-o", required=True)

    s = sub.add_parser("kalibracja-narzedzia", help="oz z dotyku frezu: --pomiary 'x,y,z;...'")
    s.add_argument("mapa"); s.add_argument("--pomiary", required=True)
    s.add_argument("--szczelinomierz", type=float, required=True)
    s.add_argument("--narzedzie", default=""); s.add_argument("-o", required=True)

    s = sub.add_parser("weryfikacja-program", help="program punktów kontrolnych")
    s.add_argument("mapa"); s.add_argument("-o", required=True)

    s = sub.add_parser("weryfikacja-sprawdz", help="porównaj punkty kontrolne z mapą")
    s.add_argument("mapa"); s.add_argument("log"); s.add_argument("--wco")
    s.add_argument("-o", required=True)

    s = sub.add_parser("cykl", help="symulator: CAM → skan → pomiar frezu (grblHAL) → sekcje; zapis sesji")
    s.add_argument("zadanie")
    s.add_argument("--sesja", required=True)
    s.add_argument("--glebokosc", type=float, default=0.5)

    s = sub.add_parser("pomiar-frez", help="maszyna: pomiar długości frezu czujnikiem przez port grblHAL; "
                                           "wynik dopisywany do sesji (docs/16)")
    s.add_argument("--port", required=True)
    s.add_argument("--sesja", required=True, help="istniejąca sesja albo nowa (wtedy podaj --kalibracja)")
    s.add_argument("--kalibracja", help="plik alcnc-czujnik/1 ze stałą D, gdy sesji jeszcze nie ma")
    s.add_argument("--narzedzie", default="")
    s.add_argument("--x", type=float, help="G53 X tłoczka po bazowaniu (T-L1; domyślnie z geometrii stanowiska)")
    s.add_argument("--y", type=float, help="G53 Y tłoczka po bazowaniu (T-L1)")
    s.add_argument("--z-cz-nom", type=float, help="nominalne Z przełączenia czujnika w G53")

    s = sub.add_parser("koryguj", help="korekcja Z ścieżki grawerowania")
    s.add_argument("zadanie"); s.add_argument("--mapa", required=True)
    s.add_argument("--kalibracja", required=True); s.add_argument("--weryfikacja")
    s.add_argument("--bez-weryfikacji", action="store_true",
                   help="tylko dla symulacji / pracy na sucho – w nagłówku zostanie odnotowane")
    s.add_argument("-o", required=True)

    a = ap.parse_args(argv)
    cfg = Konfiguracja.wczytaj(a.config)
    try:
        return _wykonaj(a, cfg)
    except (BladMapy, BladKorekcji, BladProgramu, toolcal.BladKalibracji, verify.BladWeryfikacji,
            BladPomiaru) as e:
        print(f"BŁĄD: {e}", file=sys.stderr)
        return 2


def _wykonaj(a, cfg: Konfiguracja) -> int:
    if a.cmd == "siatka":
        if a.zadanie:
            x0, x1, y0, y1 = obszar_skrawania(Path(a.zadanie).read_text(encoding="utf-8").splitlines())
            x0, x1, y0, y1 = x0 - a.margines, x1 + a.margines, y0 - a.margines, y1 + a.margines
        elif None in (a.x0, a.x1, a.y0, a.y1):
            raise BladProgramu("podaj --x0 --x1 --y0 --y1 albo --zadanie")
        else:
            x0, x1, y0, y1 = a.x0, a.x1, a.y0, a.y1
        m = siatka_dla_obszaru(x0, x1, y0, y1, a.krok, cfg)
        m.zapisz(a.o)
        print(f"siatka {m.nx}x{m.ny}: X {[round(v, 1) for v in m.xs]} Y {[round(v, 1) for v in m.ys]}")
        return 0
    m = Mapa.wczytaj(a.mapa) if hasattr(a, "mapa") else None
    if a.cmd == "program-sondy":
        _zapisz_nc(program_sondy(m, cfg), a.o)
    elif a.cmd == "wczytaj-log":
        m = mapa_z_logu(Path(a.log).read_text(encoding="utf-8"), m, cfg, wco=_wco(a.wco))
        m.zapisz(a.o)
        print(f"mapa zapisana: {a.o}, skrót {m.skrot()}")
        _raport_walidacji(m, cfg)
    elif a.cmd == "wczytaj-iosender":
        m = wczytaj_map(a.plik, cfg.sonda_dx, cfg.sonda_dy, wco=_wco(a.wco))
        m.zapisz(a.o)
        _raport_walidacji(m, cfg)
    elif a.cmd == "sprawdz":
        return _raport_walidacji(m, cfg)
    elif a.cmd == "zageszczenie":
        nx, ny = m.propozycja_zageszczenia(cfg.tol_interpolacja)
        if not nx and not ny:
            print("zagęszczenie niepotrzebne")
            return 0
        n = m.zageszczona(nx, ny)
        n.zapisz(a.o)
        print(f"nowe linie X {nx} Y {ny}; brakujących punktów: {len(n.brakujace())}")
        if a.program:
            _zapisz_nc(program_punktow([(x, y) for _, _, x, y in n.brakujace()], cfg, "zageszczenie"), a.program)
    elif a.cmd == "program-punktow":
        pkt = [p[:2] for p in _punkty(a.punkty)] if a.punkty else [(x, y) for _, _, x, y in m.brakujace()]
        _zapisz_nc(program_punktow(pkt, cfg, "punkty"), a.o)
    elif a.cmd == "scal-pomiar":
        pkt = [p[:2] for p in _punkty(a.punkty)] if a.punkty else [(x, y) for _, _, x, y in m.brakujace()]
        zs, _ = punkty_z_logu(Path(a.log).read_text(encoding="utf-8"), pkt, cfg)
        r = m.scal_ponowny_pomiar({p: z for p, z in zip(pkt, zs)}, cfg.tol_powtarzalnosc * 2)
        m.zapisz(a.o)
        print(f"potwierdzone {len(r['potwierdzone'])}, zastąpione {len(r['zastapione'])}")
        _raport_walidacji(m, cfg)
    elif a.cmd == "program-kalibracji":
        _zapisz_nc(toolcal.program_kalibracji(m, [p[:2] for p in _punkty(a.punkty)], cfg), a.o)
    elif a.cmd == "kalibracja-narzedzia":
        kal = toolcal.kalibruj(m, _punkty(a.pomiary), a.szczelinomierz, cfg, a.narzedzie)
        toolcal.zapisz(kal, a.o)
        print(f"oz = {kal['oz']:.3f} mm (rozrzut {kal['rozrzut']:.3f})")
    elif a.cmd == "weryfikacja-program":
        prog, pkt = verify.program_weryfikacji(m, cfg)
        _zapisz_nc(prog, a.o)
    elif a.cmd == "weryfikacja-sprawdz":
        w = verify.sprawdz_log(m, Path(a.log).read_text(encoding="utf-8"), cfg, wco=_wco(a.wco))
        verify.zapisz(w, a.o)
        print(("OK" if w["ok"] else "NIEZGODNA") + f": max |Δ| = {w['max_abs_delta']:.3f} mm (tol {w['tol']})")
        for u in w["uwagi"]:
            print("  uwaga:", u)
        return 0 if w["ok"] else 3
    elif a.cmd == "pomiar-frez":
        return _pomiar_frez(a)
    elif a.cmd == "cykl":
        linie = Path(a.zadanie).read_text(encoding="utf-8").splitlines()
        w = cykl.wykonaj(linie, a.sesja, cfg, glebokosc=a.glebokosc)
        print(f"koniec {w['koniec']}, sekcje {w['sekcje']}, oz {w['oz']:.3f} mm, "
              f"max błąd głębokości {w['glebokosc_max_blad']:.3f} mm; sesja {a.sesja}")
        return 0 if w["koniec"] == "zakonczone" and w["glebokosc_max_blad"] <= 0.05 else 3
    elif a.cmd == "koryguj":
        m = Mapa.wczytaj(a.mapa)
        m.waliduj(cfg)
        kal = toolcal.wczytaj(a.kalibracja, m)
        if a.bez_weryfikacji:
            wer = "weryfikacja=POMINIETA"
        else:
            if not a.weryfikacja:
                raise verify.BladWeryfikacji("podaj --weryfikacja (wynik weryfikacja-sprawdz) albo "
                                             "--bez-weryfikacji dla pracy na sucho")
            w = verify.wymagaj(a.weryfikacja, m, cfg)
            wer = f"weryfikacja={w['max_abs_delta']}"
        linie = Path(a.zadanie).read_text(encoding="utf-8").splitlines()
        wy, r = koryguj(linie, m, kal["oz"], cfg, opis_kal=f"oz={kal['oz']}", weryfikacja=wer)
        _zapisz_nc(wy, a.o)
        print(f"h: {r.h_min:.3f}..{r.h_max:.3f} mm; Z wyjścia {r.z_out_min:.3f}..{r.z_out_max:.3f}; "
              f"ruchów skrawania {r.ruchy_skrawania}; blokad sondy {r.blokady_sondy}")
        for o in r.ostrzezenia:
            print("  ostrzeżenie:", o)
    return 0


def _pomiar_frez(a) -> int:
    """Pomiar długości frezu na maszynie: ten sam `zmierz_frez` co w symulatorze, przez port grblHAL."""
    import json
    from pathlib import Path

    from nadzor.__main__ import TransportSzeregowy

    from .dlugosc_frezu import Sesja, Stanowisko, zmierz_frez
    from .grbl_maszyna import MaszynaGrbl
    st = Stanowisko()
    if a.x is not None:
        st.x = a.x
    if a.y is not None:
        st.y = a.y
    if a.z_cz_nom is not None:
        st.z_cz_nom = a.z_cz_nom
    if Path(a.sesja).is_file():
        ses = Sesja.wczytaj(a.sesja)
    elif a.kalibracja:
        ses = Sesja(json.loads(Path(a.kalibracja).read_text(encoding="utf-8")))
    else:
        raise BladPomiaru("KALIBRACJA", "brak sesji i --kalibracja ze stałą D czujnika (docs/16)")
    pomiar = zmierz_frez(MaszynaGrbl(TransportSzeregowy(a.port)), st, a.narzedzie)
    ses.nowy_frez(pomiar)
    ses.zapisz(a.sesja)
    print(f"z_cz = {pomiar['z_cz']:.3f} mm (rozrzut {pomiar['rozrzut']:.4f}); sesja {a.sesja}")
    return 0


def _raport_walidacji(m: Mapa, cfg: Konfiguracja) -> int:
    try:
        ostrz = m.waliduj(cfg)
    except BladMapy as e:
        print(f"MAPA NIEWAŻNA:\n{e}", file=sys.stderr)
        return 2
    zs = m.wartosci()
    print(f"mapa OK: {m.nx}x{m.ny}, zakres {max(zs) - min(zs):.3f} mm")
    for o in ostrz:
        print("  ostrzeżenie:", o)
    nx, ny = m.propozycja_zageszczenia(cfg.tol_interpolacja)
    if nx or ny:
        print(f"  propozycja zagęszczenia: X {nx} Y {ny} (polecenie zageszczenie)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
