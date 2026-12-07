"""Scena Blendera modelu 1:1 (cad/szczegoly.py): materiały PBR, kolekcje wg zespołów, właściwości części (BOM, opis,
materiał, sztuki), rendery widoków i plik .blend.

Uruchom (Python z modułem bpy = Blender 5.x):
    python cad/blender/szczegolowy.py cad/out/blender_1do1 --blend cad/out/grawerka_1do1.blend --obrazy docs/img
albo:  blender -b -P cad/blender/szczegolowy.py -- cad/out/blender_1do1 ...

Wejście: manifest.json + siatki.npz z `python cad/szczegoly.py beton|drewno`. W pliku .blend każdy obiekt ma
właściwości (panel Object → Custom Properties): bom, opis, material, zespol, sztuki – kliknięcie śruby pokazuje
jej normę i rozmiar. Kolekcje można wyłączać (np. „przewody”, „elektronika”, złączne w każdym zespole).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("EGL_PLATFORM", "surfaceless")

import bpy  # noqa: I001
import numpy as np
from mathutils import Vector

WIDOKI = [
    # nazwa, opis, filtr nazw (prefiksy / fragmenty) wyznaczający kadr, azymut, elewacja, margines, tryb
    ("calosc", "cała maszyna – położenie odniesienia, skrzynka sterownika i przewody", None, -58, 26, 1.08, "pelny"),
    ("naroznik_y", "narożnik przedni prawy: płyta narożna, KP08, sprzęgło, silnik Y z uchwytem N8 pod płytą, stopka M10",
     ["+1-1", "silnik_Y_R", "uchwyt_silnika_Y_R", "sprzeglo_Y_R"], -35, 22, 1.25, "pelny"),
    ("wozek_y", "wózek Y prawy od zewnątrz: kółka V, mimośrody, kątownik nakrętki Y, krańcówka Y na podkładce, silnik X",
     ["plyta_wozka_Y_R", "katownik_nakretki_Y_+1", "krancowka_Y_R", "krancowka_podkladka_Y_R", "silnik_X"], 25, 18, 1.15,
     "pelny"),
    ("wozek_x", "wózek X od tyłu: jarzmo, kątownik nakrętki X, nakrętka antyluzowa, krańcówka X, kątowniki jarzma",
     ["jarzmo", "katownik_nakretki_X", "nakretka_X", "krancowka_X", "katowniki_jarzma"], 120, 28, 1.6, "pelny"),
    ("os_z", "oś Z od przodu: stół SFU1605, wózek z zderzakiem, krańcówka Z, obejma 65 mm, płytka dystansowa, osłona",
     ["stol_Z", "uchwyt_65", "krancowka_Z", "frezarka", "oslona", "krociec"], -70, 12, 1.12, "pelny"),
    ("elektronika", "skrzynka sterownika (puszka półprzezroczysta): zasilacz 24 V, SKR Pico, listwa, bezpiecznik, "
     "E-stop 2 × NC, dławnice PG7, przekaźnik IoT", ["skrzynka", "przekaznik"], -60, 55, 1.15, "pelny"),
    ("okablowanie", "trasy przewodów (pozostałe części półprzezroczyste): silniki – czarne, krańcówki/sonda – niebieskie, "
     "230 V – białe, 24 V – czerwone", None, -58, 30, 1.08, "przewody"),
    # beton z prowadnikami (tryb "kadr": kadr wg filtru, widać maszynę z przewodami); w drewnie pomijany
    ("prowadniki", "prowadniki kablowe 15×30 R38: łańcuch Y przy prawej szynie, łańcuch X na korytku za belką, "
     "wsporniki i wiązki", ["prowadnik", "korytko", "wspornik_prowadnika", "katownik_korytka"], -40, 28, 1.12, "kadr"),
]


OTOCZENIE = 60.0     # mm – zbliżenia pokazują części w tym otoczeniu kadru


def wczytaj(katalog: Path):
    man = json.loads((katalog / "manifest.json").read_text(encoding="utf-8"))
    npz = np.load(katalog / "siatki.npz")
    return man, npz


def material(nazwa, m):
    mat = bpy.data.materials.new(nazwa)
    r, g, b = m["kolor"]
    a = m["alfa"]
    mat.diffuse_color = (r, g, b, a)
    mat.metallic = m["metal"]
    mat.roughness = m["chropowatosc"]
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        bsdf.inputs["Metallic"].default_value = m["metal"]
        bsdf.inputs["Roughness"].default_value = m["chropowatosc"]
        bsdf.inputs["Alpha"].default_value = a
    if a < 1.0 and hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    mat["opis"] = m["opis"]
    return mat


def scena(man, npz, nazwa_sceny):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = nazwa_sceny
    sc.unit_settings.system, sc.unit_settings.scale_length, sc.unit_settings.length_unit = "METRIC", 0.001, "MILLIMETERS"
    mats = {k: material(k, v) for k, v in man["materialy"].items()}
    kol = {}
    obiekty = []
    for o in man["obiekty"]:
        v, f = npz[f"v{o['id']}"], npz[f"f{o['id']}"]
        me = bpy.data.meshes.new(o["nazwa"])
        me.from_pydata([tuple(map(float, p)) for p in v], [], [tuple(map(int, t)) for t in f])
        me.validate()
        ob = bpy.data.objects.new(o["nazwa"], me)
        ob.data.materials.append(mats[o["mat"]])
        z = o["zespol"] or o["grupa"]
        if z not in kol:
            kol[z] = bpy.data.collections.new(z)
            sc.collection.children.link(kol[z])
        kol[z].objects.link(ob)
        ob["bom"] = o["bom"]
        ob["opis"] = o["opis"]
        ob["material"] = man["materialy"][o["mat"]]["opis"]
        ob["zespol"] = z
        if o["sztuki"]:
            ob["sztuki"] = "; ".join(f"{n} × {k}" for k, n in o["sztuki"].items())
        obiekty.append((ob, o, v))
    return sc, obiekty


def _kamera(sc, srodek, rozp, azym, elew):
    cam = bpy.data.objects.get("kamera")
    if cam is None:
        cam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
        sc.collection.objects.link(cam)
        for i, (rx, rz, e) in enumerate(((40, -30, 3.0), (60, 150, 1.2))):
            sun = bpy.data.objects.new(f"slonce{i}", bpy.data.lights.new(f"slonce{i}", "SUN"))
            sun.data.energy = e
            sun.rotation_euler = (math.radians(rx), 0.0, math.radians(rz))
            sc.collection.objects.link(sun)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = rozp
    cam.data.clip_end = 1e5
    az, el = math.radians(azym), math.radians(elew)
    kier = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    cam.location = Vector(srodek) + kier * 6000.0
    cam.rotation_euler = (-kier).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam


def _ustaw_render(sc, silnik):
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 1000, 100
    sc.render.image_settings.file_format = "JPEG"      # ~10x mniejsze niż PNG przy renderze z cieniowaniem
    sc.render.image_settings.quality = 88
    sc.world = sc.world or bpy.data.worlds.new("tlo")
    sc.world.color = (0.86, 0.87, 0.9)
    if silnik == "eevee":
        sc.render.engine = "BLENDER_EEVEE"
        sc.world.use_nodes = True
        bg = sc.world.node_tree.nodes.get("Background")
        if bg is not None:
            bg.inputs[0].default_value = (0.86, 0.87, 0.9, 1.0)
            bg.inputs[1].default_value = 0.9
        sc.view_settings.view_transform = "Standard"
    else:
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light, sh.color_type = "STUDIO", "MATERIAL"
        sh.show_cavity, sh.show_object_outline, sh.show_shadows = True, True, False
        sh.show_specular_highlight = True


def _pasuje(o, filtr):
    return o["grupa"] != "przewody" and any(f in o["nazwa"] for f in filtr)


def _kadr(obiekty, filtr, az, el):
    pts = []
    for ob, o, v in obiekty:
        if (filtr is None and o["grupa"] != "przewody") or (filtr is not None and _pasuje(o, filtr)):
            pts.append(v.min(axis=0))
            pts.append(v.max(axis=0))
    pts = np.array(pts)
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    srodek = (lo + hi) / 2
    # rozpiętość w płaszczyźnie obrazu (rzut narożników prostopadłościanu)
    a, e = math.radians(az), math.radians(el)
    kier = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    u = np.cross([0, 0, 1], kier)
    u /= np.linalg.norm(u)
    w = np.cross(kier, u)
    rog = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - srodek
    su, sw = np.ptp(rog @ u), np.ptp(rog @ w)
    return srodek, max(su, sw * 1.6)


def rendery(sc, obiekty, katalog: Path, prefiks: str, silnik: str):
    katalog.mkdir(parents=True, exist_ok=True)
    _ustaw_render(sc, silnik)
    mats_pp = {}
    out = []
    for (nazwa, opis, filtr, az, el, marg, tryb) in WIDOKI:
        for ob, o, v in obiekty:
            ob.hide_render = False
            ob.material_slots[0].material = bpy.data.materials[o["mat"]]
            if tryb == "przewody" and o["grupa"] != "przewody":
                k = o["mat"]
                if k not in mats_pp:
                    m = bpy.data.materials[k].copy()
                    m.name = k + "_pp"
                    m.diffuse_color = (*m.diffuse_color[:3], 0.12)
                    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf is not None:
                        bsdf.inputs["Alpha"].default_value = 0.12
                    if hasattr(m, "surface_render_method"):
                        m.surface_render_method = "BLENDED"
                    mats_pp[k] = m
                ob.material_slots[0].material = mats_pp[k]
        if filtr is not None and not any(_pasuje(o, filtr) for ob, o, v in obiekty):
            continue                                    # widok dla części, których w tym projekcie nie ma
        if filtr is not None and tryb != "kadr":        # zbliżenie: tylko części w otoczeniu kadru, bez przewodów
            pts = np.array([q for ob, o, v in obiekty if _pasuje(o, filtr) for q in (v.min(axis=0), v.max(axis=0))])
            lo, hi = pts.min(axis=0) - OTOCZENIE, pts.max(axis=0) + OTOCZENIE
            for ob, o, v in obiekty:
                a0, a1 = v.min(axis=0), v.max(axis=0)
                poza = np.any(a0 > hi) or np.any(a1 < lo)
                elektr = o["nazwa"].startswith(("skrzynka", "przekaznik")) and nazwa != "elektronika"
                ob.hide_render = bool(poza or o["grupa"] == "przewody" or elektr)
            widoczne = {o["nazwa"] for ob, o, v in obiekty if not ob.hide_render}
            for ob, o, v in obiekty:                     # złączne znikają razem z częścią, na której siedzą
                for pre in ("sruby_", "nakretki_", "tulejki_"):
                    if o["nazwa"].startswith(pre):
                        nosnik = o["nazwa"][len(pre):]
                        if o["bom"] and nosnik.endswith("_" + o["bom"]):
                            nosnik = nosnik[: -len(o["bom"]) - 1]
                        istnieje = any(x["nazwa"] == nosnik for _, x, _ in obiekty)
                        if istnieje and nosnik not in widoczne:
                            ob.hide_render = True
        srodek, rozp = _kadr(obiekty, filtr, az, el)
        _kamera(sc, srodek, rozp * marg, az, el)
        plik = katalog / f"{prefiks}_{nazwa}.jpg"
        sc.render.filepath = str(plik)
        bpy.ops.render.render(write_still=True)
        out.append((plik.name, opis))
        print(f"  render {plik.name}")
    for ob, o, v in obiekty:
        ob.material_slots[0].material = bpy.data.materials[o["mat"]]
    return out


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("katalog", type=Path)
    ap.add_argument("--blend", type=Path, default=None)
    ap.add_argument("--obrazy", type=Path, default=None)
    ap.add_argument("--prefiks", default="model_1do1")
    ap.add_argument("--silnik", choices=["workbench", "eevee"], default="workbench")
    a = ap.parse_args(argv)
    man, npz = wczytaj(a.katalog)
    sc, obiekty = scena(man, npz, a.prefiks)
    print(f"scena: {len(obiekty)} obiektów, {len(bpy.data.collections)} kolekcji, {len(man['materialy'])} materiałów")
    lista = []
    if a.obrazy:
        lista = rendery(sc, obiekty, a.obrazy, a.prefiks, a.silnik)
        (a.obrazy / f"{a.prefiks}_widoki.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    if a.blend:
        a.blend.parent.mkdir(parents=True, exist_ok=True)
        _ustaw_render(sc, a.silnik)
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend.resolve()), compress=True)
        print(f"zapisano {a.blend}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
