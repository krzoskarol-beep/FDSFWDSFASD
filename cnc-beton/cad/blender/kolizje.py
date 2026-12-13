"""Test kolizji w Blenderze: ruch maszyny po trajektorii z cad/blender/eksport.py.

Uruchom (Python z modułem bpy = Blender 5.x, np. venv z `pip install bpy` na Pythonie 3.11):
    python cad/blender/kolizje.py cad/out/blender [--blend plik.blend] [--raport plik.md] [--obrazy katalog]
albo w Blenderze:  blender -b -P cad/blender/kolizje.py -- cad/out/blender ...

W każdej klatce:
1. położenie każdej części = siatka z eksportu + przesunięcie wynikające z kinematyki (X, Y, Z),
2. pary części (bez par nieruchomych ramy – te sprawdza B-rep cad/model.py) z nakładającymi się
   prostopadłościanami otaczającymi -> drzewa BVH (mathutils.bvhtree) -> przecięcie trójkątów,
3. przecięcie -> objętość wspólna liczona modyfikatorem Boolean EXACT (Intersect) Blendera;
   > 1 mm³ = KOLIZJA, mniej = styk; pary z jawnej listy styków (manifest "styki": para + maks. zagłębienie) –
   KOLIZJA, gdy zagłębienie (najmniejszy wymiar części wspólnej) przekracza limit o > TOL_GLEB (siatka),
4. brak przecięcia, ale gabaryty się nakładają -> test „część w części” (parzystość przecięć promienia),
5. brak kolizji -> najmniejszy prześwit (wierzchołki jednej siatki do powierzchni drugiej, oba kierunki),
6. posadzka: nic poza frezem i sondą poniżej Z = 0.
Klatki „kontrola detektora” (celowo poza oknem ruchu) MUSZĄ pokazać kolizję – inaczej test nie przechodzi.
Wynik: raport .md, plik .blend z animacją całego ruchu (klatka = położenie z trajektorii), obrazy.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import runpy
import sys
import time
from collections import defaultdict
from pathlib import Path

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("EGL_PLATFORM", "surfaceless")   # render bez okna (Mesa EGL)

import bpy  # noqa: I001 – bpy przed bmesh/mathutils (moduły Blendera dostępne dopiero po nim)
import bmesh
import numpy as np
from bpy_extras import anim_utils
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TOL_OBJ = 1.0        # mm³ – jak cad/model.py
MARGINES = 15.0      # mm – prześwity liczone dla par bliżej niż to
POSADZKA_TOL = 1e-3  # mm
# Wspólny próg z modelem B-rep, niezależnie od katalogu uruchomienia Blendera.
PRZESWIT_MIN = runpy.run_path(str(Path(__file__).resolve().parents[2] / "parametry.py"))["LUZ_MIN"]
PRZESWIT_UWAGA = PRZESWIT_MIN + 1.0
TOL_GLEB = 0.1       # mm – dokładność zagłębienia liczonego na siatkach (cięciwa 0,05 mm z obu stron)


# ------------------------------------------------------------------ dane
class Obiekt:
    def __init__(self, d, v, f):
        self.d = d
        self.id, self.nazwa, self.grupa = d["id"], d["nazwa"], d["grupa"]
        self.wsp = np.array(d["wsp"], float)
        self.h = np.array(d["h"], float)
        # tessellacja CadQuery ma osobne wierzchołki na każdej ścianie – scalenie (siatka zamknięta dla Boolean)
        bm = bmesh.new()
        for p in v:
            bm.verts.new(p)
        bm.verts.ensure_lookup_table()
        for t in f:
            try:
                bm.faces.new([bm.verts[i] for i in t])
            except ValueError:
                pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bm.verts.ensure_lookup_table()
        self.v = np.array([x.co[:] for x in bm.verts], float)
        self.f = [[x.index for x in fa.verts] for fa in bm.faces]
        self.zamknieta = all(e.is_manifold for e in bm.edges)
        bm.free()
        self.bb = np.concatenate([self.v.min(0), self.v.max(0)])
        self.mesh = None
        self.ob = None
        self._ruch = {}

    zastapione = {}   # wariant konstrukcji -> nazwy części, które zastępuje

    def widoczny(self, k):
        if self.d["sonda"] != k["sonda"] or self.d["t"] != k["t"]:
            return False
        if self.d["tylko_tz"] is not None and abs(self.d["tylko_tz"] - k["tz"]) > 1e-9:
            return False
        kk, ko = k.get("konstr"), self.d.get("konstr")
        if ko is not None:
            return ko == kk
        return kk is None or self.nazwa not in Obiekt.zastapione.get(kk, ())

    def ruchoma_wzgledem(self, b):
        """Czy położenie względne zależy od X, Y, Z (albo kształt od Z – osłona z odciągiem)."""
        if b.id not in self._ruch:
            self._ruch[b.id] = (not np.allclose(self.wsp, b.wsp) or self.d["tylko_tz"] is not None
                                or b.d["tylko_tz"] is not None)
        return self._ruch[b.id]

    def przes(self, k):
        return self.wsp * (np.array([k["tx"], k["ty"], k["tz"]]) - self.h)


def wczytaj(katalog: Path):
    man = json.loads((katalog / "manifest.json").read_text(encoding="utf-8"))
    npz = np.load(katalog / "siatki.npz")
    ob = [Obiekt(d, npz[f"v{d['id']}"], npz[f"f{d['id']}"]) for d in man["obiekty"]]
    Obiekt.zastapione = defaultdict(set)
    for o in ob:
        if o.d.get("konstr"):
            Obiekt.zastapione[o.d["konstr"]].add(o.nazwa)
    return man, ob


# ------------------------------------------------------------------ geometria
_bvh_cache = {}


def bvh(o: Obiekt, p):
    klucz = (o.id, tuple(np.round(p, 6)))
    t = _bvh_cache.get(klucz)
    if t is None:
        if len(_bvh_cache) > 4000:
            _bvh_cache.clear()
        t = BVHTree.FromPolygons([Vector(x) for x in (o.v + p)], o.f, all_triangles=True)
        _bvh_cache[klucz] = t
    return t


def wewnatrz(punkt, drzewo, bb):
    """Parzystość przecięć promienia w +X (z lekkim skosem, żeby nie trafić w krawędź)."""
    if np.any(punkt < bb[:3]) or np.any(punkt > bb[3:]):
        return False
    kier = Vector((1.0, 0.0123, 0.0071)).normalized()
    o = Vector(punkt)
    n = 0
    for _ in range(64):
        hit, _, _, d = drzewo.ray_cast(o, kier)
        if hit is None:
            break
        n += 1
        o = hit + kier * 1e-4
    return n % 2 == 1


def odleglosc(oa, pa, ob, pb, bb_b):
    """Najmniejsza odległość wierzchołki A -> powierzchnia B (tylko wierzchołki w pobliżu B)."""
    va = oa.v + pa
    m = np.all((va > bb_b[:3] - MARGINES) & (va < bb_b[3:] + MARGINES), axis=1)
    if not m.any():
        return math.inf, None
    tb = bvh(ob, pb)
    best, gdzie = math.inf, None
    for x in va[m]:
        r = tb.find_nearest(Vector(x), MARGINES)
        if r[0] is not None and r[3] < best:
            best, gdzie = r[3], (tuple(x), tuple(r[0]))
    return best, gdzie


_obj_cache = {}


def objetosc_wspolna(oa, pa, ob, pb):
    """(objętość części wspólnej, zagłębienie = najmniejszy wymiar jej prostopadłościanu) – Boolean EXACT."""
    klucz = (oa.id, ob.id, tuple(np.round(pb - pa, 6)))
    if klucz in _obj_cache:
        return _obj_cache[klucz]
    sc = bpy.context.scene
    tmp = []
    for o, p in ((oa, pa), (ob, pb)):
        me = bpy.data.meshes.new("tmp")
        me.from_pydata([tuple(x) for x in o.v + p], [], o.f)
        x = bpy.data.objects.new("tmp", me)
        sc.collection.objects.link(x)
        tmp.append(x)
    mod = tmp[0].modifiers.new("b", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "INTERSECT", "EXACT", tmp[1]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = tmp[0].evaluated_get(dg)
    bm = bmesh.new()
    bm.from_mesh(ev.to_mesh())
    v = abs(bm.calc_volume()) if bm.faces else 0.0
    g = 0.0
    if bm.verts and v > 0:
        xyz = np.array([tuple(x.co) for x in bm.verts])
        g = float(np.min(xyz.max(axis=0) - xyz.min(axis=0)))
    bm.free()
    ev.to_mesh_clear()
    for x in tmp:
        me = x.data
        bpy.data.objects.remove(x)
        bpy.data.meshes.remove(me)
    _obj_cache[klucz] = (v, g)
    return v, g


def _wolne(nazwa, prefiksy):
    return nazwa.startswith(tuple(prefiksy))


def sprawdz_klatke(k, ob_wid, pomijane, wolno_pod, rel_cache, tylko_ruchome=False, styki=None):
    """Zwraca (kolizje [(a, b, rodzaj, wartość)], prześwity {(a, b): (d, punkt, ruchoma)},
    styki zamierzone {(a, b): zagłębienie})."""
    kol, prz, sty = [], {}, {}
    styki = styki or {}
    P = {o.id: o.przes(k) for o in ob_wid}
    BB = {o.id: o.bb + np.tile(P[o.id], 2) for o in ob_wid}
    for o in ob_wid:
        if BB[o.id][2] < -POSADZKA_TOL and not _wolne(o.nazwa, wolno_pod):
            kol.append((o.nazwa, "posadzka", "pod posadzką", -BB[o.id][2]))
    # Najpierw wszystkie obwiednie w NumPy. Zachowaj kolejność par i dokładnie
    # ten sam margines. Szczegółowe testy BVH i Boolean wykonuj jak dotąd.
    if not ob_wid:
        return kol, prz, sty
    granice = np.array([BB[o.id] for o in ob_wid])
    blisko = np.ones((len(ob_wid), len(ob_wid)), dtype=bool)
    for wymiar in range(3):
        blisko &= granice[:, None, wymiar] <= granice[None, :, wymiar + 3] + MARGINES
    for i, j in zip(*np.nonzero(np.triu(blisko & blisko.T, k=1))):
        a, b = ob_wid[i], ob_wid[j]
        if frozenset((a.nazwa, b.nazwa)) in pomijane or a.nazwa == b.nazwa:
            continue
        if tylko_ruchome and not a.ruchoma_wzgledem(b):
            continue
        A, B = BB[a.id], BB[b.id]
        lim = styki.get(frozenset((a.nazwa, b.nazwa)))
        klucz = (a.id, b.id, tuple(np.round(P[b.id] - P[a.id], 6)))
        if lim is not None:
            if klucz not in rel_cache:
                g = 0.0
                if not (np.any(A[:3] > B[3:]) or np.any(B[:3] > A[3:])) and \
                        bvh(a, P[a.id]).overlap(bvh(b, P[b.id])):
                    v, g = objetosc_wspolna(a, P[a.id], b, P[b.id])
                    g = g if v > TOL_OBJ else 0.0
                rel_cache[klucz] = ("styk zamierzony", g)
            g = rel_cache[klucz][1]
            if g > lim + TOL_GLEB:
                kol.append((a.nazwa, b.nazwa, f"zagłębienie ponad styk (limit {lim:g} mm)", g))
            else:
                sty[(a.nazwa, b.nazwa)] = g
            continue
        if klucz in rel_cache:            # ta sama względna pozycja już sprawdzona
            wyn = rel_cache[klucz]
        else:
            wyn = None
            nakladaja = not (np.any(A[:3] > B[3:]) or np.any(B[:3] > A[3:]))
            if nakladaja:
                ta, tb = bvh(a, P[a.id]), bvh(b, P[b.id])
                if ta.overlap(tb):
                    v, _ = objetosc_wspolna(a, P[a.id], b, P[b.id])
                    wyn = ("przenikanie", v) if v > TOL_OBJ else ("styk", v)
                elif wewnatrz(a.v[0] + P[a.id], tb, B) or wewnatrz(b.v[0] + P[b.id], ta, A):
                    wyn = ("część w części", math.nan)
            if wyn is None or wyn[0] == "styk":
                d1, g1 = odleglosc(a, P[a.id], b, P[b.id], B)
                d2, g2 = odleglosc(b, P[b.id], a, P[a.id], A)
                d, g = (d1, g1) if d1 <= d2 else (d2, g2)
                if wyn is None:
                    wyn = ("prześwit", d, g)
                else:
                    wyn = ("styk", wyn[1], d, g)
            rel_cache[klucz] = wyn
        if wyn[0] in ("przenikanie", "część w części"):
            kol.append((a.nazwa, b.nazwa, wyn[0], wyn[1]))
        elif wyn[0] == "prześwit" and math.isfinite(wyn[1]):
            prz[(a.nazwa, b.nazwa)] = (wyn[1], wyn[2], a.ruchoma_wzgledem(b))
        elif wyn[0] == "styk":
            prz[(a.nazwa, b.nazwa)] = (0.0, wyn[3], a.ruchoma_wzgledem(b))
    return kol, prz, sty


# ------------------------------------------------------------------ scena Blendera
def _material(nazwa, kolor, alfa=1.0):
    m = bpy.data.materials.new(nazwa)
    m.diffuse_color = (*kolor, alfa)                 # Workbench / widok bryłowy
    m.use_nodes = True                               # EEVEE / Cycles
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*kolor, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6
    return m


def _nazwa_ob(o):
    d = o.d
    return o.nazwa + (f"@z{d['tylko_tz']:g}" if d["tylko_tz"] is not None else "") + \
        ("@sonda" if d["sonda"] else "") + (f"@t{d['t']:g}" if d["t"] is not None else "") + \
        (f"@{d['konstr']}" if d.get("konstr") else "")


def scena(man, obiekty, klatki):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length, sc.unit_settings.length_unit = "METRIC", 0.001, "MILLIMETERS"
    mats = {}
    kol_cz = bpy.data.collections.new(man["projekt"])
    sc.collection.children.link(kol_cz)
    for o in obiekty:
        kolor = tuple(o.d["kolor"])
        if kolor not in mats:
            mats[kolor] = _material(f"kolor_{len(mats)}", kolor)
        me = bpy.data.meshes.new(o.nazwa)
        me.from_pydata([tuple(x) for x in o.v], [], o.f)
        me.materials.append(mats[kolor])
        x = bpy.data.objects.new(_nazwa_ob(o), me)
        kol_cz.objects.link(x)
        x["grupa"], x["kinematyka_XYZ"] = o.grupa, list(o.wsp)
        o.ob = x
    # posadzka
    me = bpy.data.meshes.new("posadzka")
    r = 900.0
    me.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(_material("posadzka", (0.55, 0.55, 0.52)))
    sc.collection.objects.link(bpy.data.objects.new("posadzka", me))
    # animacja: klatka n = położenie n z trajektorii (szybkie wpisywanie kluczy przez foreach_set)
    sc.frame_start, sc.frame_end = 1, len(klatki)
    T = np.array([[k["tx"], k["ty"], k["tz"]] for k in klatki])
    for o in obiekty:
        wid = np.array([o.widoczny(k) for k in klatki])
        loc = o.wsp * (T - o.h)
        if wid.any():       # poza klatkami, w których część istnieje, zostaje w ostatnim położeniu (i jest ukryta)
            loc = loc[np.maximum.accumulate(np.where(wid, np.arange(len(wid)), 0))]
        x = o.ob
        x.location = loc[int(np.argmax(wid))] if wid.any() else (0, 0, 0)
        x.keyframe_insert("location", frame=1)
        x.keyframe_insert("hide_viewport", frame=1)
        x.keyframe_insert("hide_render", frame=1)
        cb = (anim_utils.action_get_channelbag_for_slot(x.animation_data.action, x.animation_data.action_slot)
              if hasattr(anim_utils, "action_get_channelbag_for_slot") else x.animation_data.action)
        for fc in cb.fcurves:
            wart = loc[:, fc.array_index] if fc.data_path == "location" else (~wid).astype(float)
            # tylko klatki, w których wartość się zmienia (interpolacja stała)
            idx = [0] + [i for i in range(1, len(klatki)) if wart[i] != wart[i - 1]]
            fc.keyframe_points.clear()
            fc.keyframe_points.add(len(idx))
            co = np.empty(2 * len(idx))
            co[0::2] = np.array(idx) + 1
            co[1::2] = wart[idx]
            fc.keyframe_points.foreach_set("co", co)
            fc.keyframe_points.foreach_set("interpolation", [0] * len(idx))   # CONSTANT
            fc.update()
    sc.frame_set(1)


# ------------------------------------------------------------------ raport
def _f(x, n=1):
    return f"{x:.{n}f}".replace(".", ",").replace("-", "−")


def ocena(d, para, luzy):
    limit = luzy.get(frozenset(para), PRZESWIT_MIN)
    if d < limit - 1e-6:
        return "BŁĄD"
    if limit < PRZESWIT_MIN and d < PRZESWIT_MIN:
        return "WYJĄTEK"
    return "UWAGA" if d < PRZESWIT_UWAGA else "OK"


def podsumuj(klatki, wyniki):
    normalne = [i for i, k in enumerate(klatki) if not k["oczekiwana"]]
    naj, styki = {}, {}
    for i in normalne:
        for para, (d, g, ruch) in wyniki[i][1].items():
            if not ruch:            # para nieruchoma względem siebie: prześwit stały, styk = złożenie
                if para not in styki or d < styki[para][0]:
                    styki[para] = (d, i, g)
            elif para not in naj or d < naj[para][0]:
                naj[para] = (d, i, g)
    return naj, styki


def _wolno(prefiksy):
    """„frez i sonda”, „frez, sonda, szczotka i kotwa_wkret” – części, które mogą zejść pod posadzkę."""
    p = list(prefiksy)
    return p[0] if len(p) == 1 else ", ".join(p[:-1]) + " i " + p[-1]


def raport(man, klatki, wyniki, sciezka: Path, obrazy=()):
    L = []
    a = L.append
    normalne = [i for i, k in enumerate(klatki) if not k["oczekiwana"]]
    kontrolne = [i for i, k in enumerate(klatki) if k["oczekiwana"]]
    kol_norm = [(i, c) for i in normalne for c in wyniki[i][0]]
    kontrola_ok = all(wyniki[i][0] for i in kontrolne) and bool(kontrolne)
    naj, styki = podsumuj(klatki, wyniki)
    luzy = {frozenset((x, y)): d for x, y, d in man.get("luzy", [])}
    za_male = {p: v for p, v in naj.items() if ocena(v[0], p, luzy) == "BŁĄD"}
    uwaga = {p: v for p, v in naj.items() if ocena(v[0], p, luzy) == "UWAGA"}
    ok = not kol_norm and kontrola_ok and not za_male
    a(f"# Test kolizji w Blenderze – {man['projekt']} (generowane: `make {'blender-1do1' if '1:1' in man['projekt'] else 'blender'}`)\n")
    model = ("Model 1:1 z `cad/szczegoly.py` (śruby, nakrętki, podkładki, krańcówki, skrzynka elektroniki; bez "
             "przewodów – giętkie)" if "1:1" in man["projekt"] else "Model z `cad/model.py` (uproszczony – jak STEP)")
    a(f"Blender {bpy.app.version_string} (moduł bpy, bez okna). {model}, "
      f"tessellacja {_f(man['tol_cieciwy'], 2)} mm. Kinematyka każdej części wyznaczona z modelu "
      "(`cad/blender/eksport.py`), nie wpisana ręcznie. Styki zamierzone (kółko–szyna, nakrętka–śruba itp.) **nie są "
      "pomijane**: każda para ma jawny limit zagłębienia (`cad/model.py` STYKI, `cad/szczegoly.py` STYKI_1DO1), "
      f"przekroczenie o > {_f(TOL_GLEB, 1)} mm = KOLIZJA. Pominięte tylko pary nieruchome ramy (sprawdza je B-rep w "
      "`cad/model.py`). **To symulacja na modelu, nie pomiar na maszynie.**\n")
    wynik = "OK – brak kolizji" if ok else ("KOLIZJA" if kol_norm else
                                             ("ZA MAŁY PRZEŚWIT" if za_male else "BŁĄD DETEKTORA"))
    a(f"**Wynik: {wynik}** w {len(normalne)} położeniach trajektorii; "
      f"kontrola detektora {'OK' if kontrola_ok else 'NIEUDANA'}, liczba klatek kontrolnych: {len(kontrolne)} "
      f"(celowo poza oknem ruchu albo z dawną wersją części). Pary poniżej wymaganego minimum po uwzględnieniu wyjątków: "
      f"{len(za_male)}; {_f(PRZESWIT_MIN, 0)}–{_f(PRZESWIT_UWAGA, 0)} mm (UWAGA – sprawdzić przy montażu): {len(uwaga)}.\n")
    a("Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna "
      f"modyfikatorem Boolean EXACT (> {_f(TOL_OBJ, 0)} mm³ = kolizja); bez przecięcia – test „część w części” "
      f"(promień) i najmniejszy prześwit; posadzka Z = 0 ({_wolno(man['pod_posadzka_wolno'])} mogą zejść niżej).\n")
    if man.get("uzasadnienie"):
        a(man["uzasadnienie"] + "\n")
    a(f"Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ {_f(PRZESWIT_UWAGA, 0)} mm OK, "
      f"{_f(PRZESWIT_MIN, 0)}–{_f(PRZESWIT_UWAGA, 0)} mm UWAGA, < {_f(PRZESWIT_MIN, 0)} mm błąd poza jawnymi wyjątkami. Uzasadnienie: cięcie "
      "profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.\n")
    a("## Odcinki trajektorii\n")
    a("| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |")
    a("|---|---:|---:|---:|---|")
    odc = defaultdict(list)
    for i, k in enumerate(klatki):
        odc[k["odc"]].append(i)
    for nazwa, idx in odc.items():
        nk = sum(1 for i in idx if wyniki[i][0])
        best = (math.inf, None)
        for i in idx:
            for para, (d, _, ruch) in wyniki[i][1].items():
                if ruch and d < best[0]:
                    best = (d, para)
        a(f"| {nazwa} | {len(idx)} | {nk}{' (oczekiwane)' if klatki[idx[0]]['oczekiwana'] else ''} | "
          f"{_f(best[0]) if math.isfinite(best[0]) else '> ' + _f(MARGINES, 0)} | "
          f"{' × '.join(best[1]) if best[1] else '–'} |")
    a("")
    if kol_norm:
        a("## KOLIZJE\n")
        a("| klatka | X, Y, Z frezu | część | z czym | rodzaj | objętość / głębokość |")
        a("|---:|---|---|---|---|---:|")
        for i, (ca, cb, rodzaj, w) in kol_norm[:60]:
            k = klatki[i]
            a(f"| {i + 1} | {_f(k['tx'])}, {_f(k['ty'])}, {_f(k['tz'])} | {ca} | {cb} | {rodzaj} | "
              f"{_f(w) if math.isfinite(w) else '–'} |")
        a("")
    sty_max = {}
    for i in normalne:
        for para, g in wyniki[i][2].items():
            sty_max[para] = max(sty_max.get(para, 0.0), g)
    lim = {frozenset((x, y)): g for x, y, g in man.get("styki", [])}
    if sty_max:
        a("## Styki zamierzone – największe zagłębienie w całym ruchu\n")
        a("| część | część | zagłębienie [mm] | limit [mm] |")
        a("|---|---|---:|---:|")
        for para, g in sorted(sty_max.items(), key=lambda x: (-x[1], x[0]))[:40]:
            a(f"| {para[0]} | {para[1]} | {_f(g)} | {_f(lim.get(frozenset(para), math.nan))} |")
        a("")
    if luzy:
        a("Prześwity dopuszczone poniżej " + _f(PRZESWIT_MIN, 0) + " mm (jawna lista `LUZY_PONIZEJ_MIN`, z dolną "
          "granicą): " + ", ".join(f"{' × '.join(sorted(p))} ≥ {_f(d)} mm" for p, d in luzy.items()) + ".\n")
    a("## Kontrola detektora (kolizja oczekiwana)\n")
    a("| klatka | położenie | wykryte |")
    a("|---:|---|---|")
    for i in kontrolne:
        k = klatki[i]
        w = "; ".join(f"{x} × {y} ({r}{', ' + _f(v, 0) + ' mm³' if r == 'przenikanie' else ''}"
                      f"{', ' + _f(v) + ' mm' if r == 'pod posadzką' else ''})" for x, y, r, v in wyniki[i][0][:4])
        a(f"| {i + 1} | {k['odc'].split(': ', 1)[-1]} – {_f(k['tx'])}, {_f(k['ty'])}, {_f(k['tz'])} | "
          f"{w or '**NIE – błąd detektora**'} |")
    a("")
    a(f"## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż {_f(MARGINES, 0)} mm)\n")
    a("| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |")
    a("|---:|---|---|---|---:|---|---|")
    for para, (d, i, g) in sorted(naj.items(), key=lambda x: (round(x[1][0], 6), x[0]))[:20]:
        k = klatki[i]
        a(f"| {_f(d)} | {ocena(d, para, luzy)} | {para[0]} | {para[1]} | {i + 1} | {_f(k['tx'])}, {_f(k['ty'])}, {_f(k['tz'])} | "
          f"{k['odc']} |")
    a("")
    a("Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.\n")
    zero = sorted(p for p, v in styki.items() if v[0] < 1e-3)
    blisko = sorted((v[0], p) for p, v in styki.items() if v[0] >= 1e-3)
    a("## Pary nieruchome względem siebie (ta sama część złożenia)\n")
    a(f"Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< {_f(TOL_OBJ, 0)} mm³), par: {len(zero)} – "
      + (", ".join(f"{x} × {y}" for x, y in zero) or "brak") + ". "
      + ("Najbliższe bez styku: " + ", ".join(f"{x} × {y} {_f(d)} mm" for d, (x, y) in blisko[:6]) + "."
         if blisko else "") + "\n")
    skr = [i for i, k in enumerate(klatki) if "położenia skrajne" in k["odc"]]
    a(f"**Zgodność z `cad/model.py`:** {len(skr)} położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w "
      f"Blenderze {'wszystkie bez kolizji, zgodnie' if all(not wyniki[i][0] for i in skr) else 'NIE wszystkie OK – niezgodność'}.\n")
    for o, opis in obrazy:
        a(f"![{o.stem}]({os.path.relpath(o, sciezka.parent).replace(os.sep, '/')})\n")
        a(f"*{opis}*\n")
    a(f"Plik `cad/out/blender/{man['projekt']}_ruch.blend` (tworzy go `make blender`): animacja "
      f"{len(klatki)} klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.")
    sciezka.write_text("\n".join(L) + "\n", encoding="utf-8")
    return ok, naj, uwaga, za_male


# ------------------------------------------------------------------ obrazy
def _widok(k, obiekty, wyroznij=(), srodek=None, promien=None, przezroczyste=False, alfa_wyr=1.0):
    """Ustawia scenę na położenie k; zwraca punkty widocznych części (do kadrowania)."""
    pkt = []
    for o in obiekty:
        wid = o.widoczny(k)
        x = o.ob
        p = o.przes(k)
        if x.animation_data:
            x.animation_data_clear()        # .blend z animacją już zapisany
        x.location = p
        blisko = True
        if srodek is not None and wid:
            bb = o.bb + np.tile(p, 2)
            blisko = not (np.any(bb[:3] > srodek + promien) or np.any(bb[3:] < srodek - promien))
        x.hide_render = not (wid and blisko)
        if wid and blisko:
            pkt.append(o.bb + np.tile(p, 2))
        kolor = (0.95, 0.12, 0.08) if o.nazwa in wyroznij else tuple(o.d["kolor"])
        alfa = alfa_wyr if o.nazwa in wyroznij else (0.18 if przezroczyste else 1.0)
        x.material_slots[0].material = _material_wspolny(kolor, alfa)
    return np.array(pkt)


_mat_cache = {}


def _material_wspolny(kolor, alfa):
    klucz = (tuple(round(c, 4) for c in kolor), alfa)
    if klucz not in _mat_cache:
        m = _material(f"widok_{len(_mat_cache)}", kolor, alfa)
        if alfa < 1.0:
            if hasattr(m, "surface_render_method"):
                m.surface_render_method = "BLENDED"
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is not None:
                bsdf.inputs["Alpha"].default_value = alfa
        _mat_cache[klucz] = m
    return _mat_cache[klucz]


def _kamera(sc, srodek, rozpietosc, azym=-58.0, elew=24.0):
    cam = bpy.data.objects.get("kamera")
    if cam is None:
        cam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
        sc.collection.objects.link(cam)
        sun = bpy.data.objects.new("slonce", bpy.data.lights.new("slonce", "SUN"))
        sun.data.energy = 3.0
        sun.rotation_euler = (math.radians(40), math.radians(10), math.radians(-30))
        sc.collection.objects.link(sun)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = rozpietosc
    cam.data.clip_end = 1e5
    az, el = math.radians(azym), math.radians(elew)
    kier = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    cam.location = Vector(srodek) + kier * 5000.0
    cam.rotation_euler = (-kier).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam


def _render(sc, plik: Path):
    sc.render.filepath = str(plik)
    bpy.ops.render.render(write_still=True)
    return plik.exists()


def obrazy_blender(man, obiekty, klatki, wyniki, naj, katalog: Path, prefiks: str):
    """Rendery z Blendera (Workbench: kolory materiałów, cienie). Zwraca [(plik, opis)]."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_cavity, sh.show_object_outline, sh.show_shadows = True, True, True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1200, 800, 100
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("tlo")
    sc.world.color = (0.82, 0.84, 0.87)
    sc.render.image_settings.file_format = "PNG"
    out = []
    katalog.mkdir(parents=True, exist_ok=True)
    srodkowa = min((i for i, k in enumerate(klatki) if not k["oczekiwana"]),
                   key=lambda i: abs(klatki[i]["tx"]) + abs(klatki[i]["ty"] - np.mean(man["okno"]["y"])))
    # 1. widok ogólny
    k = klatki[srodkowa]
    bb = _widok(k, obiekty)
    lo, hi = bb[:, :3].min(0), bb[:, 3:].max(0)
    _kamera(sc, (lo + hi) / 2, float(np.max(hi - lo)) * 1.15)
    sh.show_xray = False
    p = katalog / f"{prefiks}_widok.png"
    if _render(sc, p):
        out.append((p, f"{man['projekt']}: położenie {srodkowa + 1} z {len(klatki)} (frez X {_f(k['tx'])}, "
                        f"Y {_f(k['ty'])}, Z {_f(k['tz'])}) – render Blender Workbench"))
    # 2. najmniejszy prześwit pary ruchomej
    if naj:
        para, (d, i, g) = min(naj.items(), key=lambda x: (round(x[1][0], 6), x[0]))
        k = klatki[i]
        c = (np.array(g[0]) + np.array(g[1])) / 2
        _widok(k, obiekty, wyroznij=para, srodek=c, promien=160.0, przezroczyste=True)
        _kamera(sc, c, 280.0, azym=-58.0, elew=28.0)
        p = katalog / f"{prefiks}_najmniejszy_przeswit.png"
        if _render(sc, p):
            out.append((p, f"najmniejszy prześwit par ruchomych: {para[0]} × {para[1]} = {_f(d)} mm "
                            f"(położenie {i + 1}: frez X {_f(k['tx'])}, Y {_f(k['ty'])}, Z {_f(k['tz'])}); "
                            "obie części na czerwono, reszta półprzezroczysta"))
    # 3. widoki wybranych miejsc (manifest: widoki) – najbliższa klatka trajektorii
    for w in man.get("widoki", []):
        kand = [i for i, k in enumerate(klatki) if not k["oczekiwana"] and k["t"] == w["t"] and k["sonda"] == w["sonda"]]
        if not kand:
            continue
        i = min(kand, key=lambda i: abs(klatki[i]["tx"] - w["tx"]) + abs(klatki[i]["ty"] - w["ty"])
                + abs(klatki[i]["tz"] - w["tz"]))
        k = klatki[i]
        wyr = set(w["czesci"])
        pb = np.array([o.bb + np.tile(o.przes(k), 2) for o in obiekty if o.widoczny(k) and o.nazwa in wyr])
        if not len(pb):
            continue
        c = (pb[:, :3].min(0) + pb[:, 3:].max(0)) / 2
        r = float(np.max(pb[:, 3:].max(0) - pb[:, :3].min(0))) * 0.6
        _widok(k, obiekty, wyroznij=wyr, srodek=c, promien=r * 1.3, przezroczyste=True, alfa_wyr=0.8)
        _kamera(sc, c, r * 2.2)
        prz = sorted((d, a, b) for (a, b), (d, _, _) in wyniki[i][1].items() if a in wyr and b in wyr)
        p = katalog / f"{prefiks}_{w['nazwa']}.png"
        if _render(sc, p):
            out.append((p, f"{w['opis']} (położenie {i + 1}: frez X {_f(k['tx'])}, Y {_f(k['ty'])}, Z {_f(k['tz'])}); "
                            "części wyróżnione na czerwono; prześwity: "
                            + (", ".join(f"{a} × {b} {_f(d)} mm" for d, a, b in prz[:3]) or f"> {_f(MARGINES, 0)} mm")))
    # 4. klatki kontrolne – kolizja celowa
    for i in [i for i, k in enumerate(klatki) if k["oczekiwana"]][:1] + \
             [i for i, k in enumerate(klatki) if k["oczekiwana"] and k.get("konstr")][:1]:
        kol = [c for c in wyniki[i][0] if c[1] != "posadzka"]
        if not kol:
            continue
        k = klatki[i]
        para = (kol[0][0], kol[0][1])
        bb = _widok(k, obiekty, wyroznij=para)
        pb = np.array([o.bb + np.tile(o.przes(k), 2) for o in obiekty if o.widoczny(k) and o.nazwa in para])
        lo, hi = pb[:, :3].max(0), pb[:, 3:].min(0)       # część wspólna prostopadłościanów
        c = (lo + hi) / 2
        _widok(k, obiekty, wyroznij=para, srodek=c, promien=180.0, przezroczyste=True, alfa_wyr=0.55)
        _kamera(sc, c, 300.0)
        nazwa = "kontrola_" + (k.get("konstr") or "okno")
        p = katalog / f"{prefiks}_{nazwa}.png"
        if _render(sc, p):
            out.append((p, f"klatka kontrolna {i + 1} ({k['odc'].split(': ', 1)[-1]}): wykryte {para[0]} × {para[1]} "
                            f"{_f(kol[0][3], 0)} mm³ – kolizja celowa, sprawdza detektor"))
    return out


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("katalog", type=Path)
    ap.add_argument("--raport", type=Path)
    ap.add_argument("--blend", type=Path)
    ap.add_argument("--obrazy", type=Path, help="katalog na rendery (domyślnie docs/img projektu)")
    ap.add_argument("--bez-obrazow", action="store_true")
    ap.add_argument("--klatki", type=int, default=0, help="tylko pierwsze N klatek (próba)")
    a = ap.parse_args(argv)
    t0 = time.time()
    man, obiekty = wczytaj(a.katalog)
    klatki = man["klatki"][: a.klatki or None]
    otwarte = [o.nazwa for o in obiekty if not o.zamknieta]
    if otwarte:
        print("UWAGA: siatki niezamknięte (Boolean może być niedokładny):", sorted(set(otwarte)))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pomijane = {frozenset(p) for p in man["pomijane"]}
    styki = {frozenset(p[:2]): float(p[2]) for p in man.get("styki", [])}
    wyniki, rel_cache = [], {}
    for n, k in enumerate(klatki):
        wid = [o for o in obiekty if o.widoczny(k)]
        wyniki.append(sprawdz_klatke(k, wid, pomijane, man["pod_posadzka_wolno"], rel_cache,
                                     man.get("tylko_ruchome", False), styki))
        if n % 200 == 0:
            print(f"  klatka {n + 1}/{len(klatki)}  {time.time() - t0:.0f} s", flush=True)
    rap = a.raport or a.katalog.parent / "kolizje_blender.md"
    blend = a.blend or a.katalog / f"{man['projekt']}_ruch.blend"
    scena(man, obiekty, klatki)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend.resolve()), compress=True)
    naj, _ = podsumuj(klatki, wyniki)
    obr = []
    if not a.bez_obrazow:
        kat = a.obrazy or a.katalog.resolve().parents[2] / "docs" / "img"
        try:
            obr = obrazy_blender(man, obiekty, klatki, wyniki, naj, kat, "blender")
        except Exception as e:  # noqa: BLE001 – brak GPU/EGL: raport bez obrazów
            print(f"UWAGA: render nieudany ({type(e).__name__}: {e}) – raport bez obrazów")
    ok, naj, uwaga, za_male = raport(man, klatki, wyniki, rap, obr)
    print(f"zapisano {rap} i {blend} ({time.time() - t0:.0f} s); obrazy: {[str(p) for p, _ in obr]}")
    for para, (d, i, _) in sorted({**za_male, **uwaga}.items(), key=lambda x: x[1][0]):
        print(f"  {'BŁĄD' if para in za_male else 'UWAGA'}: {para[0]} × {para[1]} {d:.2f} mm (klatka {i + 1})")
    print(f"wynik: {'OK' if ok else 'KOLIZJA / za mały prześwit / błąd detektora'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
