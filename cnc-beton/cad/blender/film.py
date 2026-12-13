"""Film z animacji ruchu (plik .blend z kolizje.py) – render Blender Workbench do MP4.

    python cad/blender/film.py cad/out/blender/cnc-beton_ruch.blend [--co 4] [--wyjscie film.mp4] [--opis tekst]

Klatka filmu = co N-te położenie trajektorii (--co). Kamera ortograficzna obejmuje całą maszynę.
Na każdej klatce: numer położenia i opis (stamp Blendera).
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("EGL_PLATFORM", "surfaceless")

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402


def main(argv=None):
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("blend", type=Path)
    ap.add_argument("--co", type=int, default=4, help="co które położenie trajektorii")
    ap.add_argument("--wyjscie", type=Path)
    ap.add_argument("--opis", default="")
    ap.add_argument("--szer", type=int, default=1280)
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args(argv)
    bpy.ops.wm.open_mainfile(filepath=str(a.blend.resolve()))
    sc = bpy.context.scene

    # kadr: rzut narożników gabarytów części w kilku położeniach (bez posadzki) na płaszczyznę kamery
    az, el = math.radians(-58.0), math.radians(26.0)
    kier = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    rot = (-kier).to_track_quat("-Z", "Y")
    prawo, gora = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0))
    pkt = []
    krok = max(1, (sc.frame_end - sc.frame_start) // 12)
    for f in range(sc.frame_start, sc.frame_end + 1, krok):
        sc.frame_set(f)
        for ob in sc.objects:
            if ob.type != "MESH" or ob.name == "posadzka" or ob.hide_render:
                continue
            pkt += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    u = [p.dot(prawo) for p in pkt]
    v = [p.dot(gora) for p in pkt]
    sr = sum(pkt, Vector()) / len(pkt)
    srodek = sr + prawo * ((max(u) + min(u)) / 2 - sr.dot(prawo)) + gora * ((max(v) + min(v)) / 2 - sr.dot(gora))
    proporcja = 16 / 9

    cam = bpy.data.objects.new("kamera_film", bpy.data.cameras.new("kamera_film"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.clip_end = "ORTHO", 1e5
    cam.data.ortho_scale = 1.06 * max(max(u) - min(u), (max(v) - min(v)) * proporcja)
    cam.location = srodek + kier * 5000.0
    cam.rotation_euler = rot.to_euler()
    sc.camera = cam
    sc.world = sc.world or bpy.data.worlds.new("tlo")
    sc.world.color = (0.82, 0.84, 0.87)

    r = sc.render
    r.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_cavity, sh.show_object_outline, sh.show_shadows = True, True, True
    r.resolution_x, r.resolution_y, r.resolution_percentage = a.szer, a.szer * 9 // 16, 100
    r.fps = a.fps
    sc.frame_step = max(1, a.co)
    r.use_stamp = True
    r.use_stamp_date = r.use_stamp_time = r.use_stamp_render_time = r.use_stamp_camera = False
    r.use_stamp_lens = r.use_stamp_scene = r.use_stamp_filename = r.use_stamp_memory = False
    r.use_stamp_hostname = r.use_stamp_marker = False
    r.use_stamp_frame = True
    r.use_stamp_note = bool(a.opis)
    r.stamp_note_text = a.opis
    r.stamp_font_size = 18
    if hasattr(r.image_settings, "media_type"):     # Blender ≥ 5.0: najpierw rodzaj wyjścia
        r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    r.ffmpeg.constant_rate_factor = "MEDIUM"
    out = a.wyjscie or a.blend.with_suffix(".mp4")
    r.filepath = str(out.resolve())
    n = (sc.frame_end - sc.frame_start) // sc.frame_step + 1
    print(f"render {n} klatek ({sc.frame_start}–{sc.frame_end} co {sc.frame_step}) -> {out}", flush=True)
    bpy.ops.render.render(animation=True)
    # Blender dopisuje do nazwy zakres klatek, gdy ścieżka nie kończy się rozszerzeniem – tu kończy się .mp4
    print("zapisano", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
