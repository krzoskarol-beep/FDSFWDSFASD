"""Ruch maszyny w scenariuszu A symulacji cyklu (scripts/symulacja_cyklu.py) -> plik dla Blendera.

Każdy ruch końca frezu z symulatorów (SimMaszyna: skan, podkładka, punkty wejścia, grawer; SimCzujnik: pomiar
długości) jest zapisywany w G54 z fazą, czasem (z posuwów G-code, bez przyspieszeń) i stanem sondy/wrzeciona.
Do tego: posadzka, mapa, punkty wejścia, rowki, akcesoria z geometria.py i liczby do tablicy stanu.

Uruchom:  python scripts/cykl_do_blendera.py [cad/out/blender_cykl/cykl.json]
Potem:    python3.11 cad/blender/scena_cyklu.py   (bpy) -> cad/out/blender_cykl/grawerka_cykl.blend
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from autolevel import sim as S  # noqa: E402
from autolevel.dlugosc_frezu import SimCzujnik  # noqa: E402
import geometria as G  # noqa: E402

V_XY, V_Z = 3000.0, 600.0       # mm/min – $110/$111 i $112 z docs/04 (G0 i przejazdy czujnika)


def _laduj_symulacje():
    spec = importlib.util.spec_from_file_location("symulacja_cyklu", ROOT / "scripts" / "symulacja_cyklu.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Slad:
    """Wspólna oś czasu obu symulatorów (maszyna i czujnik działają po kolei na tej samej osi Z)."""

    def __init__(self):
        self.ruch = []           # [t, x, y, z, sonda, wrzeciono, faza]
        self.t = 0.0
        self.poz = (0.0, 0.0, 40.0)

    def dodaj(self, x, y, z, posuw, szybki, sonda, wrz, faza):
        x0, y0, z0 = self.poz
        if szybki:
            dt = max(math.hypot(x - x0, y - y0) / V_XY, abs(z - z0) / V_Z) * 60.0
        else:
            dt = math.dist((x0, y0, z0), (x, y, z)) / max(posuw, 1e-6) * 60.0
        if not self.ruch:
            self.ruch.append([0.0, x0, y0, z0, sonda, wrz, faza])
        self.t += dt
        self.poz = (x, y, z)
        self.ruch.append([round(self.t, 3), round(x, 3), round(y, 3), round(z, 3), sonda, wrz, faza])


def klasy(slad: Slad, mod):
    class MaszynaZapis(S.SimMaszyna):
        faza = "start"

        def wykonaj(self, linie, **kw):
            if slad.ruch and tuple(self.w) != slad.poz:     # czujnik przesunął frez między programami
                self.w = list(slad.poz)
            return super().wykonaj(linie, **kw)

        def _jedz(self, cel, sondowanie=False):
            super()._jedz(cel, sondowanie)
            slad.dodaj(*self.w, self.f, self.tryb == 0 and not sondowanie, self.sonda_rozlozona, self.wrzeciono,
                       self.faza)

    class CzujnikZapis(SimCzujnik):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            self.x, self.y = slad.poz[0], slad.poz[1]
            self.z = mod.z53(slad.poz[2]) if slad.ruch else self.z

        def _zapisz(self, posuw, szybki):
            slad.dodaj(self.x, self.y, mod.z54(self.z, self.L), posuw, szybki, False, False, "czujnik")

        def jedz(self, x=None, y=None, z=None):
            if x is not None or y is not None:          # G53 G0: najpierw Z (już w jedz(z=...)), potem XY
                super().jedz(x=x, y=y)
                self._zapisz(V_XY, True)
            if z is not None:
                super().jedz(z=z)
                self._zapisz(V_Z, True)

        def szukaj(self, z_cel, posuw):
            r = super().szukaj(z_cel, posuw)
            self._zapisz(posuw, False)
            return r

    return MaszynaZapis, CzujnikZapis


def _rowki(ruch, pw):
    """Odcinki skrawania z fazy grawer: wrzeciono włączone i koniec frezu pod powierzchnią."""
    out, akt = [], []
    for t, x, y, z, _, wrz, faza in ruch:
        pod = faza == "grawer" and wrz and z < pw.z(x, y) - 0.05
        if pod:
            akt.append([x, y, round(pw.z(x, y), 3), t])
        elif akt:
            if len(akt) > 1:
                out.append(akt)
            akt = []
    if len(akt) > 1:
        out.append(akt)
    return out


def _wynik_kolizji():
    p = ROOT / "cad" / "out" / "kolizje_blender_1do1.md"
    if not p.exists():
        return "brak raportu (make blender-1do1)"
    m = re.search(r"\*\*Wynik: ([^*]+)\*\* w (\d+) położeniach", p.read_text(encoding="utf-8"))
    return f"{m.group(1)} w {m.group(2)} położeniach" if m else "raport bez podsumowania"


OPISY = {
    "skan": "1. Skan posadzki sondą (siatka 25 mm nad zadaniem)",
    "podkladka": "2. Ta sama sonda: dotyk podkładki odniesienia (zp_pod)",
    "wejscia": "3. Sonda w punktach wejścia frezu (garb między węzłami?)",
    "schowanie": "4. Sonda schowana – podjazd",
    "czujnik": "5. Pomiar długości frezu na czujniku -> oz",
    "grawer": "6. Grawer z korektą mapy (wrzeciono, odciąg)",
}


def eksport(sciezka: Path):
    mod = _laduj_symulacje()
    slad = Slad()
    km, kc = klasy(slad, mod)
    zap = {}
    wyn, linie = mod.przebieg(km, kc, zapis=zap)
    ruch = slad.ruch
    pw, m, cfg = zap["posadzka"], zap["mapa"], zap["cfg"]
    fazy = []
    for r in ruch:
        if not fazy or fazy[-1]["nazwa"] != r[6]:
            fazy.append({"nazwa": r[6], "opis": OPISY.get(r[6], r[6]), "t0": r[0], "t1": r[0]})
        fazy[-1]["t1"] = r[0]
    pkt, w = zap["wejscia"]
    zle = {(z["x"], z["y"]) for z in w["zle"]}
    xs = [x for x in range(-120, 521, 10)]
    ys = [y for y in range(-60, 661, 10)]
    a = wyn["A"]
    dane = {
        "format": "alcnc-cykl-blender/1",
        "uwaga": "SYMULACJA – ruch z autolevel/sim.py i SimCzujnik; na sprzęcie NIEZWERYFIKOWANE",
        "g54_w_ramie": list(G.g54_zero()),
        "sonda_dx": cfg.sonda_dx, "sonda_dz": cfg.sonda_dz_nom,
        "ruch": ruch,
        "fazy": fazy,
        "posadzka": {"xs": xs, "ys": ys, "z": [[round(pw.z(x, y), 4) for x in xs] for y in ys], "opis": pw.opis},
        "mapa": [[x, y, round(m.z_wyzw[j][i] + cfg.sonda_dz_nom, 4)] for i, j, x, y in m.punkty()],
        "wejscia": [[x - cfg.sonda_dx, y - cfg.sonda_dy, round(pw.z(x - cfg.sonda_dx, y), 3), (x, y) not in zle]
                    for x, y in pkt],
        "rowki": _rowki(ruch, pw),
        "akcesoria": {
            "czujnik_dlugosci": {"xy": list(G.CZUJNIK_DL_G54), "r": G.CZUJNIK_DL_R, "h": G.CZUJNIK_DL_H},
            "podkladka_odniesienia": {"xy": list(G.PODKLADKA_G54), "r": G.PODKLADKA_R, "h": G.PODKLADKA_H},
            "wzorzec_poslizgu": {"xy": list(G.WZORZEC_G54), "wym": list(G.WZORZEC_WYM)},
            "wzorzec_poslizgu_2": {"xy": list(G.WZORZEC2_G54), "wym": list(G.WZORZEC_WYM)},
        },
        "wyniki": {
            "mapa_pkt": m.nx * m.ny, "oz": round(a["oz"], 3), "zp_pod": round(a["zp_pod"], 3),
            "gleb_min": a["gleb"]["min"], "gleb_max": a["gleb"]["max"], "gleb_cel": mod.GLEBOKOSC,
            "bez_mapy_min": a["bez_mapy"]["min"], "bez_mapy_max": a["bez_mapy"]["max"],
            "wejscia_max_delta": w["max_abs_delta"], "wejscia_ok": w["ok"], "wejscia_n": len(pkt),
            "kolizje_1do1": _wynik_kolizji(), "czas_s": round(slad.t, 1),
        },
        "dziennik": linie,
    }
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    sciezka.write_text(json.dumps(dane, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return dane


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    sc = Path(argv[0]) if argv else ROOT / "cad" / "out" / "blender_cykl" / "cykl.json"
    d = eksport(sc)
    for f in d["fazy"]:
        print(f"{f['opis']:58s} {f['t0']:8.1f} … {f['t1']:8.1f} s")
    print(f"ruchów {len(d['ruch'])}, rowków {len(d['rowki'])}, zapisano {sc}")


if __name__ == "__main__":
    main()
