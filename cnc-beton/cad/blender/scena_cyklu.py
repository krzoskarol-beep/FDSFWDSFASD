"""Jedna scena Blendera z całym cyklem pracy: model 1:1 jedzie po ruchu z symulacji programów.

Wejście (generowane, nie ręczne):
  cad/out/blender_1do1/model_1do1.blend  model 1:1 z materiałami (w repozytorium; make blender-1do1)
  cad/out/blender_1do1_ruch/  kinematyka części (cad/blender/eksport.py beton_1do1) – kto jedzie z X, Y, Z
  cad/out/blender_cykl/cykl.json  ruch końca frezu z symulatorów (python scripts/cykl_do_blendera.py)

Uruchom (Python z bpy = Blender 5.x):
  python3.11 cad/blender/scena_cyklu.py [--obrazy docs/img]
Wynik: cad/out/blender_cykl/grawerka_cykl.blend – otwórz w Blenderze i naciśnij Spację (odtwarzanie).

Kolekcje: model 1:1 (zespoły jak w model_1do1.blend), „symulacja – posadzka i mapa”, „symulacja – ścieżka i
rowki”, „akcesoria pomiarowe”, „opisy”. Przewody są ukryte (giętkie, w modelu nieruchome) – włącz kolekcję
„przewody”, by je zobaczyć. Osłona z odciągiem: w każdej klatce wariant z eksportu kinematyki o najbliższym Z (co
10 mm) – kształt szczotki zależy od Z. To wizualizacja SYMULACJI – na sprzęcie NIEZWERYFIKOWANE.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
from pathlib import Path

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("EGL_PLATFORM", "surfaceless")

import bpy  # noqa: I001
import numpy as np

TU = Path(__file__).resolve().parent
BETON = TU.parents[1]
OUT = BETON / "cad" / "out"
FPS = 24
# klatki na fazę: skan trwa ~24 min wg posuwów – skrócony bardziej niż grawer
KLATKI = {"skan": 720, "podkladka": 72, "wejscia": 168, "schowanie": 24, "czujnik": 144, "grawer": 1440}
RAMPA = [(0.82, 0.89, 0.97), (0.61, 0.76, 0.93), (0.37, 0.62, 0.88), (0.18, 0.45, 0.77), (0.11, 0.31, 0.55)]
CZCIONKA = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def _laduj(nazwa, sciezka):
    spec = importlib.util.spec_from_file_location(nazwa, sciezka)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SZ = _laduj("szczegolowy", TU / "szczegolowy.py")


# ------------------------------------------------------------------ pomocnicze
def _mat(nazwa, kolor, alfa=1.0, emisja=0.0):
    m = bpy.data.materials.get(nazwa) or bpy.data.materials.new(nazwa)
    m.diffuse_color = (*kolor, alfa)
    m.use_nodes = True
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is not None:
        b.inputs["Base Color"].default_value = (*kolor, 1.0)
        b.inputs["Roughness"].default_value = 0.7
        b.inputs["Alpha"].default_value = alfa
        if emisja:
            b.inputs["Emission Color"].default_value = (*kolor, 1.0)
            b.inputs["Emission Strength"].default_value = emisja
    if alfa < 1.0 and hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    return m


def _kolekcja(sc, nazwa):
    k = bpy.data.collections.new(nazwa)
    sc.collection.children.link(k)
    return k


def _obiekt(kol, nazwa, v, f, mats, idx=None):
    me = bpy.data.meshes.new(nazwa)
    me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, t)) for t in f])
    for m in mats:
        me.materials.append(m)
    if idx is not None:
        me.polygons.foreach_set("material_index", np.asarray(idx, dtype=np.int32))
    me.validate()
    me.update()
    ob = bpy.data.objects.new(nazwa, me)
    kol.objects.link(ob)
    return ob


def _walec(cx, cy, z0, z1, r, n=24):
    v = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n), z) for z in (z0, z1)
         for k in range(n)]
    f = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    f += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    return v, f


def _kula(cx, cy, cz, r, n=8, m=5):
    v = [(cx, cy, cz - r)]
    for i in range(1, m):
        th = math.pi * i / m - math.pi / 2
        for k in range(n):
            v.append((cx + r * math.cos(th) * math.cos(2 * math.pi * k / n),
                      cy + r * math.cos(th) * math.sin(2 * math.pi * k / n), cz + r * math.sin(th)))
    v.append((cx, cy, cz + r))
    f = [(0, 1 + (k + 1) % n, 1 + k) for k in range(n)]
    for i in range(m - 2):
        a, b = 1 + i * n, 1 + (i + 1) * n
        f += [(a + k, a + (k + 1) % n, b + (k + 1) % n, b + k) for k in range(n)]
    t = len(v) - 1
    a = 1 + (m - 2) * n
    f += [(a + k, a + (k + 1) % n, t) for k in range(n)]
    return v, f


def _widocznosc(ob, klatki_wartosci):
    """[(klatka, ukryty)] – klucze stałe dla hide_viewport i hide_render."""
    pop = None
    for kl, ukr in klatki_wartosci:
        if ukr == pop:
            continue
        ob.hide_viewport = ob.hide_render = ukr
        ob.keyframe_insert("hide_viewport", frame=kl)
        ob.keyframe_insert("hide_render", frame=kl)
        pop = ukr


def _tekst(kol, nazwa, tresc, x, y, rozmiar, kolor, czcionka, kam):
    """Tekst przypięty do kamery (x, y w mm kadru, środek = 0): czytelny w widoku kamery (Numpad 0) i w renderze."""
    cu = bpy.data.curves.new(nazwa, "FONT")
    cu.body = tresc
    cu.size = rozmiar
    cu.align_y = "TOP"
    if czcionka is not None:
        cu.font = czcionka
    ob = bpy.data.objects.new(nazwa, cu)
    ob.parent = kam
    ob.location = (x, y, -1000.0)
    cu.materials.append(_mat("tekst_" + nazwa, kolor))
    kol.objects.link(ob)
    return ob


# ------------------------------------------------------------------ czas -> klatka
class Os:
    def __init__(self, fazy):
        self.t, self.f = [], []
        kl = 1.0
        for i, fa in enumerate(fazy):
            t0 = fa["t0"] if i == 0 else fazy[i - 1]["t1"]
            self.t.append(t0)
            self.f.append(kl)
            kl += KLATKI.get(fa["nazwa"], 48)
        self.t.append(fazy[-1]["t1"] + 1e-6)
        self.f.append(kl)
        self.koniec = int(kl) + FPS * 3

    def __call__(self, t):
        return float(np.interp(t, self.t, self.f))


# ------------------------------------------------------------------ scena
def zbuduj(d, kin_man, kin_npz):
    # model 1:1 z repozytorium (materiały PBR, właściwości bom/opis/zespół) – nie wymaga cadquery
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "blender_1do1" / "model_1do1.blend"))
    sc = bpy.context.scene
    sc.name = "grawerka_cykl"
    obiekty = [(ob, {"nazwa": ob.name, "opis": ob.get("opis", ""),
                     "grupa": "przewody" if any(c.name == "przewody" for c in ob.users_collection) else ""}, None)
               for ob in sc.objects if ob.type == "MESH"]
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    sc.render.fps = FPS
    gx, gy = d["g54_w_ramie"]
    czcionka = bpy.data.fonts.load(str(CZCIONKA)) if CZCIONKA.exists() else None
    if czcionka is not None:
        czcionka.pack()
    os_ = Os(d["fazy"])
    sc.frame_start, sc.frame_end = 1, os_.koniec

    def m_xyz(x, y, z):                       # G54 (koniec frezu) -> układ ramy / modelu
        return x + gx, y + gy, z

    # ---------------- kinematyka: pusty obiekt na każdą grupę ruchu, części podpięte pod niego
    kin = {}
    for o in kin_man["obiekty"]:
        kin.setdefault(o["nazwa"], []).append(o)
    puste = {}

    def pusty(wsp, h):
        klucz = (tuple(wsp), tuple(round(a * b, 6) for a, b in zip(wsp, h)))
        if klucz not in puste:
            e = bpy.data.objects.new(f"ruch_X{wsp[0]:g}_Y{wsp[1]:g}_Z{wsp[2]:g}", None)
            e.empty_display_size = 20
            sc.collection.objects.link(e)
            e["wsp"], e["h"] = list(wsp), list(h)
            puste[klucz] = e
        return puste[klucz]

    rz = d["ruch"]
    T = np.array([[r[1] + gx, r[2] + gy, r[3]] for r in rz])
    kl = np.array([os_(r[0]) for r in rz])
    kol_przew = None
    oslona_stat = []
    sonda_schowana = None
    for ob, o, v in obiekty:
        if o["grupa"] == "przewody":
            kol_przew = ob.users_collection[0]
            continue
        warianty = kin.get(o["nazwa"], [])
        if any(w["tylko_tz"] is not None for w in warianty):
            oslona_stat.append((ob, o))
            continue
        if not warianty:
            continue
        w = warianty[0]
        if any(w["wsp"]):
            ob.parent = pusty(w["wsp"], w["h"])
        if o["nazwa"] == "sonda_schowana":
            sonda_schowana = ob
    if kol_przew is not None:
        kol_przew.hide_viewport = kol_przew.hide_render = True
    for e in puste.values():
        wsp, h = np.array(e["wsp"]), np.array(e["h"])
        for k, (t, p) in enumerate(zip(kl, T)):
            e.location = tuple(wsp * (p - h))
            e.keyframe_insert("location", frame=t)

    # ---------------- osłona z odciągiem: warianty Z z eksportu kinematyki, najbliższy Z w każdej klatce
    kol_osl = oslona_stat[0][0].users_collection[0] if oslona_stat else sc.collection
    for ob, o in oslona_stat:
        ob.hide_viewport = ob.hide_render = True
        mat = ob.material_slots[0].material
        war = sorted((w for w in kin[o["nazwa"]] if w["tylko_tz"] is not None), key=lambda w: w["tylko_tz"])
        tz = np.array([w["tylko_tz"] for w in war])
        wyb = np.abs(T[:, 2][:, None] - tz[None, :]).argmin(axis=1)
        for i, w in enumerate(war):
            x = _obiekt(kol_osl, f"{o['nazwa']}@z{w['tylko_tz']:g}", kin_npz[f"v{w['id']}"], kin_npz[f"f{w['id']}"], [mat])
            x.parent = pusty(w["wsp"], w["h"])
            x["opis"] = f"{o['opis']} – wariant kształtu dla Z frezu {w['tylko_tz']:g} mm (eksport kinematyki)"
            _widocznosc(x, [(1, True)] + [(kl[k], bool(wyb[k] != i)) for k in range(len(kl))])

    # ---------------- sonda rozłożona (symbol: stopka 15 mm pod frezem, 60 mm w +X)
    kol_sym = _kolekcja(sc, "symulacja – sonda, ścieżka, rowki")
    pz = pusty([1.0, 1.0, 1.0], [0.0, 0.0, 0.0])
    v, f = _walec(d["sonda_dx"], 0.0, d["sonda_dz"], d["sonda_dz"] + 55.0, 5.0)
    stopka = _obiekt(kol_sym, "sonda_rozlozona (symbol: stopka Ø10)", v, f, [_mat("sonda", (0.85, 0.2, 0.15))])
    stopka.parent = pz
    stopka["opis"] = "Położenie stopki rozłożonej sondy wg Konfiguracja (dx 60, dz −15); kształt uproszczony"
    zmiany = [(1, True)] + [(kl[k], not rz[k][4]) for k in range(len(rz))]
    _widocznosc(stopka, zmiany)
    if sonda_schowana is not None:
        _widocznosc(sonda_schowana, [(k, not u) for k, u in zmiany])

    # ---------------- posadzka z kolorem wysokości + mapa (punkty pojawiają się w trakcie skanu)
    kol_pos = _kolekcja(sc, "symulacja – posadzka i mapa")
    p = d["posadzka"]
    xs, ys, Z = np.array(p["xs"]), np.array(p["ys"]), np.array(p["z"])
    lo, hi = float(Z.min()), float(Z.max())
    kosz = lambda z: min(len(RAMPA) - 1, int((z - lo) / (hi - lo + 1e-9) * len(RAMPA)))  # noqa: E731
    mats_r = [_mat(f"wysokosc_{i}", c) for i, c in enumerate(RAMPA)]
    nx = len(xs)
    v = [(x + gx, y + gy, float(Z[j, i])) for j, y in enumerate(ys) for i, x in enumerate(xs)]
    f, idx = [], []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            a = j * nx + i
            f.append((a, a + 1, a + nx + 1, a + nx))
            idx.append(kosz(float(Z[j:j + 2, i:i + 2].mean())))
    pos = _obiekt(kol_pos, "posadzka (symulacja: nierówna)", v, f, mats_r, idx)
    pos["opis"] = f"{p['opis']}; kolor: jasny = nisko ({lo:.2f} mm), ciemny = wysoko ({hi:.2f} mm) w G54"
    r = 5000.0
    tlo = _obiekt(kol_pos, "posadzka (tło)", [(-r, -r, -2.5), (r, -r, -2.5), (r, r, -2.5), (-r, r, -2.5)],
                  [(0, 1, 2, 3)], [_mat("posadzka_tlo", (0.8, 0.8, 0.78))])
    tlo["opis"] = "tło – poza polem symulacji"
    v, f, idx = [], [], []
    for x, y, z in d["mapa"]:
        vv, ff = _kula(x + gx, y + gy, z + 2.5, 2.5)
        f += [tuple(i + len(v) for i in t) for t in ff]
        idx += [kosz(z)] * len(ff)
        v += vv
    mapa = _obiekt(kol_pos, f"mapa – {len(d['mapa'])} punktów sondy", v, f, mats_r, idx)
    mapa["opis"] = "punkty pomiaru sondą (położenie stopki), wysokość posadzki z mapy; pojawiają się w kolejności skanu"
    skan = next(fa for fa in d["fazy"] if fa["nazwa"] == "skan")
    b = mapa.modifiers.new("kolejnosc_skanu", "BUILD")
    b.frame_start, b.frame_duration = os_(skan["t0"]), max(1.0, os_(skan["t1"]) - os_(skan["t0"]))

    # ---------------- ścieżka (cały grawer) i rowki rosnące razem z frezem
    gr = [r for r in rz if r[6] == "grawer"]
    cu = bpy.data.curves.new("sciezka_grawer", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.4
    sp = cu.splines.new("POLY")
    sp.points.add(len(gr) - 1)
    for i, r in enumerate(gr):
        sp.points[i].co = (*m_xyz(r[1], r[2], r[3]), 1.0)
    cu.materials.append(_mat("sciezka", (0.25, 0.25, 0.28), 0.35))
    sc_ob = bpy.data.objects.new("ścieżka frezu po korekcie (grawer)", cu)
    kol_sym.objects.link(sc_ob)
    mat_rowek = _mat("rowek", (0.08, 0.08, 0.09))
    for n, rw in enumerate(d["rowki"]):
        P = np.array([[q[0], q[1]] for q in rw])
        v, f = [], []
        for i, (x, y) in enumerate(P):
            a = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            nrm = np.array([-a[1], a[0]]) / (np.linalg.norm(a) + 1e-9) * 3.0      # frez Ø6
            z = rw[i][2] + 0.15
            v += [(x + nrm[0] + gx, y + nrm[1] + gy, z), (x - nrm[0] + gx, y - nrm[1] + gy, z)]
            if i:
                f.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
        ob = _obiekt(kol_sym, f"rowek {n + 1} (frez Ø6, gł. {d['wyniki']['gleb_cel']} mm)", v, f, [mat_rowek])
        b = ob.modifiers.new("frezowanie", "BUILD")
        b.frame_start = os_(rw[0][3])
        b.frame_duration = max(1.0, os_(rw[-1][3]) - os_(rw[0][3]))
    wej = next(fa for fa in d["fazy"] if fa["nazwa"] == "wejscia")
    mat_ok, mat_zle = _mat("wejscie_ok", (0.16, 0.6, 0.3)), _mat("wejscie_blokada", (0.85, 0.15, 0.1))
    for i, (x, y, z, ok) in enumerate(d["wejscia"]):
        v, f = _walec(x + gx, y + gy, z, z + 3.0, 4.0)
        ob = _obiekt(kol_sym, f"punkt wejścia {i + 1} ({'OK' if ok else 'BLOKADA'})", v, f, [mat_ok if ok else mat_zle])
        _widocznosc(ob, [(1, True), (os_(wej["t0"]), False)])

    # ---------------- akcesoria pomiarowe (geometria.py; w modelu 1:1 ich nie ma – są w modelu uproszczonym)
    kol_ak = _kolekcja(sc, "akcesoria pomiarowe (geometria.py)")
    ak = d["akcesoria"]
    czer = _mat("akcesoria", (0.8, 0.12, 0.1))
    for nazwa, a in (("czujnik długości", ak["czujnik_dlugosci"]), ("podkładka odniesienia", ak["podkladka_odniesienia"])):
        v, f = _walec(a["xy"][0] + gx, a["xy"][1] + gy, 0.0, a["h"], a["r"])
        ob = _obiekt(kol_ak, nazwa, v, f, [czer])
        ob["opis"] = f"G54 X {a['xy'][0]:g} Y {a['xy'][1]:g}, wierzch {a['h']:g} mm nad posadzką (geometria.py, docs/16)"
    # S7 i S7b (drugi wzorzec – obrót ramy, docs/15 rozdz. 5); starszy cykl.json ma tylko pierwszy
    for klucz, nazwa in (("wzorzec_poslizgu", "S7"), ("wzorzec_poslizgu_2", "S7b")):
        if klucz not in ak:
            continue
        pol, skos, h = ak[klucz]["wym"]
        wx, wy = ak[klucz]["xy"][0] + gx, ak[klucz]["xy"][1] + gy
        v = [(wx - pol, wy - pol, 0), (wx + pol + skos, wy - pol, 0), (wx + pol + skos, wy + pol + skos, 0),
             (wx - pol, wy + pol + skos, 0), (wx - pol, wy - pol, h), (wx + pol, wy - pol, h), (wx + pol, wy + pol, h),
             (wx - pol, wy + pol, h)]
        f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        ob = _obiekt(kol_ak, f"wzorzec poślizgu {nazwa} (uproszczony)", v, f, [czer])
        ob["opis"] = (f"G54 X {ak[klucz]['xy'][0]:g} Y {ak[klucz]['xy'][1]:g}; wierzch 4×4 mm na 10 mm, skosy 45° "
                      "od +X i +Y (nadzor.WzorzecPosadzki); kształt uproszczony")

    # ---------------- opisy przypięte do kamery: faza (lewy górny róg) i tablica stanu (prawa strona)
    kol_op = _kolekcja(sc, "opisy")
    kamera(sc)
    kam = sc.camera
    for fa in d["fazy"]:
        t = _tekst(kol_op, f"faza {fa['nazwa']}", f"{fa['opis']}\nczas wg posuwów: {fa['t0'] / 60:.1f}–{fa['t1'] / 60:.1f} min",
                   -920.0, 570.0, 30.0, (0.08, 0.08, 0.1), czcionka, kam)
        _widocznosc(t, [(1, True), (os_(fa["t0"]), False), (os_(fa["t1"]) + 0.5, True)])
    w = d["wyniki"]
    tab = (
        "STAN PROJEKTU – czy gotowe?\n"
        "\n"
        "ZROBIONE (model i symulacja):\n"
        f"• model 1:1, kolizje w ruchu:\n   {w['kolizje_1do1']}\n"
        f"• mapa {w['mapa_pkt']} pkt, punkty wejścia {w['wejscia_n']} (max Δ {w['wejscia_max_delta']:.3f} mm)\n"
        f"• oz z czujnika {w['oz']:.3f} mm\n"
        f"• rowki {w['gleb_min']:.3f}–{w['gleb_max']:.3f} mm (cel {w['gleb_cel']} mm);\n"
        f"   bez mapy {w['bez_mapy_min']:.2f}–{w['bez_mapy_max']:.2f} mm\n"
        f"• cykl wg posuwów G-code: {w['czas_s'] / 60:.0f} min\n"
        "\n"
        "NIEZWERYFIKOWANE / NIEZROBIONE:\n"
        "• maszyna nie zbudowana, nic nie kupione\n"
        "• grblHAL nie wgrany, $ z docs/04\n   nie sprawdzone na płytce\n"
        "• siły skrawania betonu – założenia\n   (docs/02), pomiar T-4\n"
        "• wysięg frezu i stopka sondy przyjęte\n"
        "• brak programu operatora\n   (python -m grawerka)\n"
        "• brak oceny zgodności UE / CE (docs/14)\n"
        "\n"
        "SYMULACJA – nie dowód, że maszyna działa."
    )
    _tekst(kol_op, "tablica stanu", tab, 470.0, 570.0, 19.0, (0.08, 0.08, 0.1), czcionka, kam)
    for fa in d["fazy"]:
        sc.timeline_markers.new(fa["nazwa"], frame=int(os_(fa["t0"])))
    sc["dziennik_symulacji"] = "\n".join(d["dziennik"])
    sc["uwaga"] = d["uwaga"]
    return sc, obiekty, os_


def kamera(sc):
    SZ._kamera(sc, (-60.0, -60.0, 120.0), 1900.0, -62.0, 28.0)


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--cykl", type=Path, default=OUT / "blender_cykl" / "cykl.json")
    ap.add_argument("--blend", type=Path, default=OUT / "blender_cykl" / "grawerka_cykl.blend")
    ap.add_argument("--obrazy", type=Path, default=None)
    a = ap.parse_args(argv)
    d = json.loads(a.cykl.read_text(encoding="utf-8"))
    kin_man = json.loads((OUT / "blender_1do1_ruch" / "manifest.json").read_text(encoding="utf-8"))
    kin_npz = np.load(OUT / "blender_1do1_ruch" / "siatki.npz")
    sc, obiekty, os_ = zbuduj(d, kin_man, kin_npz)
    SZ._ustaw_render(sc, "workbench")
    print(f"scena: {len(bpy.data.objects)} obiektów, klatki 1…{sc.frame_end} ({sc.frame_end / FPS:.0f} s przy {FPS} kl/s)")
    if a.obrazy:
        a.obrazy.mkdir(parents=True, exist_ok=True)
        for nazwa in ("skan", "czujnik", "grawer"):
            fa = next(f for f in d["fazy"] if f["nazwa"] == nazwa)
            t = fa["t0"] + 0.6 * (fa["t1"] - fa["t0"]) if nazwa != "grawer" else fa["t1"]
            sc.frame_set(int(os_(t)))
            sc.render.filepath = str(a.obrazy / f"cykl_{nazwa}.jpg")
            bpy.ops.render.render(write_still=True)
            print(f"  render cykl_{nazwa}.jpg (klatka {sc.frame_current})")
    sc.frame_set(1)
    a.blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.blend.resolve()), compress=True)
    print(f"zapisano {a.blend} ({a.blend.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
