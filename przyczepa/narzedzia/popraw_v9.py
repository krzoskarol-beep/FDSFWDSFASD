#!/usr/bin/env python3
"""Generuje przyczepę v9 z plików v8.   python3 popraw_v9.py <katalog_v8> <katalog_v9>

v9 nie zmienia ramy nośnej v8. Dodaje klin przedniego koła, niezależną blokadę najazdu,
tylne podpory, stężenia ramy, uchwyt i lampę tablicy, przednie światła pozycyjne i odblaski.
Poprawia też śruby szczebli, których łby wchodziły w aluminium, oraz siatkę podłogi z otworami.
Układ jak w v5-v8: X do tyłu, Y w górę, Z w poprzek; STEP w mm, GLB w metrach.
"""
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import occ  # noqa: E402
from glbio import load as load_glb  # noqa: E402
from popraw_v7 import COL, cyl, shape_mesh  # noqa: E402
import popraw_v8 as pv  # noqa: E402

# klin przedniego koła Fat Boya: oś koła zostaje na X = 1200, tak jak w obliczeniach v8
X_OS_PRZOD = 1200.0
KLIN_Z = (-95.0, 95.0)
# blokada najazdu: sworzeń przez szynę środkową i jarzmo na R3, niezależnie od odciągów
BLOK_S = 220.0
# podpory tylne
POD_X, POD_Z = 3180.0, 430.0


def sruba(p, ax, L, d, leb, nak):
    ax = np.asarray(ax, float)
    T = trimesh.geometry.align_vectors([0, 0, 1], ax)
    w = []
    for r_, h, c, n_ in ((d / 2, L, 0, 24), (0.85 * d, 0.6 * d, leb, 24), (0.9 * d, 0.8 * d, -nak, 6)):
        m = trimesh.creation.cylinder(radius=r_, height=h, sections=n_)
        m.apply_translation([0, 0, c])
        m.apply_transform(T)
        m.apply_translation(p)
        w.append(m)
    return w


def dziuruj_podloge(V, F, otwory):
    """Wycina w siatce podłogi otwory pod wkręty. STEP już je ma; GLB v8 był pełną płytą."""
    plyta = trimesh.Trimesh(V, F, process=False)
    tools = []
    for x, z, d in otwory:
        c = trimesh.creation.cylinder(radius=d / 2 + 0.2, height=40, sections=16)
        c.apply_translation([x, 341.0, z])
        tools.append(c)
    if not tools:
        return V, F
    wyciete = trimesh.boolean.difference([plyta, trimesh.util.concatenate(tools)], engine='manifold')
    return np.asarray(wyciete.vertices), np.asarray(wyciete.faces)


def main(v8, out):
    os.makedirs(out, exist_ok=True)
    S = occ.read_named(f'{v8}/przyczepa_v8_zlozenie.step')
    j, parts = load_glb(f'{v8}/przyczepa_v8_transport.glb')
    jz, parts_z = load_glb(f'{v8}/przyczepa_v8_zaladunek.glb')
    gm = {m['name']: m for m in j['materials']}
    G = {p['name']: dict(V=p['V'] * 1000.0, F=p['F'].astype(np.int64), mat=p['mat']) for p in parts}
    GZ = {p['name']: dict(V=p['V'] * 1000.0, F=p['F'].astype(np.int64), mat=p['mat']) for p in parts_z}
    zm = []

    def dodaj(n, shape, mat='rama_czarna'):
        S[n] = shape
        V, F = shape_mesh(shape)
        G[n] = dict(V=V, F=F, mat=mat)
        zm.append(n)

    # --- klin: przedni ogranicznik zostaje KL2, dochodzi tylny klocek
    # Fat Boy, opona przednia ok. 160 mm, oś na X=1200. Klocek tylny zaczyna się za oponą.
    tyl = occ.box(1455, 350, -95, 1475, 470, 95)
    for z in (-70.0, 70.0):
        tyl = occ.cut(tyl, cyl((1465, 410, z), (0, 1, 0), 5.5, 140))
        S['P1#1'] = occ.cut(S['P1#1'], cyl((1465, 341, z), (0, 1, 0), 5.5, 30))
    dodaj('KLIN#1', tyl)
    # siatka klina z otworami; śruba M10 ma przejść przez otwór fi11, nie przez pełną płytę
    klin_mesh = trimesh.Trimesh(G['KLIN#1']['V'], G['KLIN#1']['F'], process=False)
    narz = []
    for z in (-70.0, 70.0):
        c = trimesh.creation.cylinder(radius=5.6, height=160, sections=20)
        c.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], [0, 1, 0]))
        c.apply_translation([1465, 410, z])
        narz.append(c)
    klin_mesh = trimesh.boolean.difference([klin_mesh, trimesh.util.concatenate(narz)], engine='manifold')
    G['KLIN#1'].update(V=np.asarray(klin_mesh.vertices), F=np.asarray(klin_mesh.faces))
    zm.append('P1#1')

    # --- podłoga GLB: otwory zgodne ze STEP, żeby wkręty nie przenikały pełnej płyty
    import sruby
    G['P1#1']['V'], G['P1#1']['F'] = shape_mesh(S['P1#1'])
    otw = []
    for p, a, r in sruby.holes(S['P1#1']):
        if abs(a[1]) > 0.9:
            otw.append((p[0], p[2], 2 * r))
    V, F = dziuruj_podloge(G['P1#1']['V'], G['P1#1']['F'], otw)
    G['P1#1'].update(V=V, F=F)
    GZ['P1#1'] = dict(G['P1#1'])
    zm.append('P1#1-otwory-GLB')

    # śruby klina
    klin_sr = []
    for z in (-70.0, 70.0):
        # łeb nad klockiem (Y 470), nakrętka pod podłogą
        klin_sr += sruba((1465, 405, z), (0, 1, 0), 150, 10, 72, 68)
    m = trimesh.util.concatenate(klin_sr)
    G['SRUBY_KLIN'] = dict(V=np.asarray(m.vertices), F=np.asarray(m.faces), mat='ocynk')
    GZ['SRUBY_KLIN'] = G['SRUBY_KLIN']

    # --- stężenia: płaskownik 40x5 pod podłogą, dwa krzyże między poprzeczkami
    # nie wchodzą w oś (X 2180) ani w półosie
    def stezenie(x0, z0, x1, z1, n, y0):
        dx, dz = x1 - x0, z1 - z0
        L = float(np.hypot(dx, dz))
        ang = np.degrees(np.arctan2(dz, dx))
        b = occ.box(0, y0, -20, L, y0 + 5, 20)
        from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
        from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
        t = gp_Trsf()
        t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0)), -np.radians(ang))
        b = BRepBuilderAPI_Transform(b, t, True).Shape()
        b = occ.translate(b, x0, 0, z0)
        for s in (30.0, L - 30.0):
            px = x0 + s * dx / L
            pz = z0 + s * dz / L
            b = occ.cut(b, cyl((px, y0 + 2.5, pz), (0, 1, 0), 5.5, 20))
        dodaj(n, b)

    # krótkie krzyże w polach między poprzeczkami, na dwóch wysokościach, żeby się nie przecinały
    stezenie(1320, -400, 1660, 400, 'STEZENIE#1', 318)
    stezenie(1320, 400, 1660, -400, 'STEZENIE#2', 310)
    stezenie(2660, -400, 2840, 400, 'STEZENIE#3', 318)
    stezenie(2660, 400, 2840, -400, 'STEZENIE#4', 310)

    # --- blokada najazdu w pozycji transportowej
    # jarzmo na tylnej poprzeczce i sworzeń fi12 przez szynę środkową
    # jarzmo obok szyny środkowej, nie w jej świetle; sworzeń przechodzi przez szynę
    jarzmo = occ.box(3338, 500, 136, 3374, 548, 168)
    jarzmo = occ.cut(jarzmo, cyl((3356, 524, 152), (0, 0, 1), 6.5, 50))
    for x in (3346.0, 3366.0):
        jarzmo = occ.cut(jarzmo, cyl((x, 512, 152), (0, 1, 0), 5.5, 30))
    dodaj('BLOKADA#1', jarzmo)
    S['NAJAZD-szyna#2'] = occ.cut(S['NAJAZD-szyna#2'], cyl((3356, 524, 110), (0, 0, 1), 6.5, 80))
    dodaj('BLOKADA-sworzen#1', cyl((3356, 524, 140), (0, 0, 1), 6.0, 70), 'ocynk')
    G['NAJAZD-szyna#2']['V'], G['NAJAZD-szyna#2']['F'] = shape_mesh(S['NAJAZD-szyna#2'])
    zm.append('R3#1')
    zm.append('NAJAZD-szyna#2')
    G['R3#1']['V'], G['R3#1']['F'] = shape_mesh(S['R3#1'])

    # --- podpory tylne: w transporcie złożone wzdłuż podłużnic, przy załadunku opuszczone
    for i, sg in ((1, 1), (2, -1)):
        z0, z1 = sorted((sg * 400, sg * 440))
        # transport: rura złożona pod podłogą, wewnątrz podłużnic, Y 168-208
        rura = occ.cut(occ.box(3000, 168, z0, 3280, 208, z1), occ.box(3003, 171, z0 + 3, 3277, 205, z1 - 3))
        rura = occ.cut(rura, cyl((3030, 188, sg * 420), (0, 0, 1), 6.5, 60))
        dodaj(f'PODPORA#{i}', rura)
        ucho = occ.box(3015, 188, min(sg * 442, sg * 450), 3045, 250, max(sg * 442, sg * 450))
        ucho = occ.cut(ucho, cyl((3030, 188, sg * 446), (0, 0, 1), 6.5, 24))
        dodaj(f'PODPORA-ucho#{i}', ucho)
        stopa = occ.box(3248, 156, z0, 3280, 168, z1)
        dodaj(f'PODPORA-stopa#{i}', stopa)

    # --- tablica rejestracyjna i jej lampa, z tyłu pośrodku, między lampami
    # nad opuszczonym najazdem i za najazdem w pionie
    uchwyt = occ.box(3400, 560, -250, 3406, 700, 250)
    for z in (-200.0, 200.0):
        uchwyt = occ.cut(uchwyt, cyl((3403, 580, z), (1, 0, 0), 4.5, 20))
    dodaj('TABLICA#1', uchwyt)
    lampa = occ.box(3406, 702, -45, 3436, 728, 45)
    G['KUPNE_lampa_tablicy'] = dict(V=shape_mesh(lampa)[0], F=shape_mesh(lampa)[1], mat='lampa')
    S['KUPNE_lampa_tablicy'] = lampa
    zm.append('KUPNE_lampa_tablicy')

    # --- przednie światła pozycyjne i przednie odblaski (szerokość 1720 mm >= 1600 mm)
    for i, sg in ((1, 1), (2, -1)):
        lamp = occ.box(840, 400, min(sg * 510, sg * 545), 875, 440, max(sg * 510, sg * 545))
        n = f'KUPNE_pozycyjne#{i}'
        S[n] = lamp
        V, F = shape_mesh(lamp)
        G[n] = dict(V=V, F=F, mat='obrysowa')
        zm.append(n)
        odb = occ.box(830, 300, min(sg * 520, sg * 532), 838, 340, max(sg * 520, sg * 532))
        n = f'KUPNE_odblask_przod#{i}'
        S[n] = odb
        V, F = shape_mesh(odb)
        G[n] = dict(V=V, F=F, mat='odblask')
        zm.append(n)

    # --- śruby szczebli: łeb ma leżeć na aluminium, a nie wchodzić w nie o 1,5 mm
    def popraw_sruby(mesh_dict, pion):
        m = trimesh.Trimesh(mesh_dict['SRUBY_NAJAZD']['V'], mesh_dict['SRUBY_NAJAZD']['F'], process=False)
        cz = []
        for c in m.split(only_watertight=False):
            b = c.bounds
            # łeb albo nakrętka: krótki element przy powierzchni szczebla
            if pion and b[1, 0] - b[0, 0] < 8 and b[0, 0] < 3308:
                c = c.copy()
                c.apply_translation([-2.0, 0, 0])
            cz.append(c)
        z = trimesh.util.concatenate(cz)
        mesh_dict['SRUBY_NAJAZD'] = dict(V=np.asarray(z.vertices), F=np.asarray(z.faces), mat='ocynk')

    popraw_sruby(G, True)
    # w załadunku najazd leży, łeb jest nad szczeblem w osi Y lokalnej; przesuwamy łby w górę od szyny
    m = trimesh.Trimesh(GZ['SRUBY_NAJAZD']['V'], GZ['SRUBY_NAJAZD']['F'], process=False)
    cz = []
    for c in m.split(only_watertight=False):
        b = c.bounds
        if b[1, 1] - b[0, 1] < 10 and b[0, 1] > 340:
            c = c.copy()
            c.apply_translation([0, 4.0, 0])
        cz.append(c)
    z = trimesh.util.concatenate(cz)
    GZ['SRUBY_NAJAZD'] = dict(V=np.asarray(z.vertices), F=np.asarray(z.faces), mat='ocynk')
    zm.append('SRUBY_NAJAZD-lby')

    # podpory w GLB załadunku: opuszczone do ziemi
    for i, sg in ((1, 1), (2, -1)):
        z0, z1 = sorted((sg * 400, sg * 440))
        dol = occ.cut(occ.box(3010, 8, z0, 3050, 250, z1), occ.box(3013, 11, z0 + 3, 3047, 247, z1 - 3))
        V, F = shape_mesh(dol)
        GZ[f'PODPORA#{i}'] = dict(V=V, F=F, mat='rama_czarna')
        GZ[f'PODPORA-ucho#{i}'] = G[f'PODPORA-ucho#{i}']
        stopa = occ.box(3000, 0, min(sg * 390, sg * 450), 3060, 8, max(sg * 390, sg * 450))
        V, F = shape_mesh(stopa)
        GZ[f'PODPORA-stopa#{i}'] = dict(V=V, F=F, mat='rama_czarna')

    # części wspólne z transportu do załadunku
    for n in list(G):
        if n not in GZ and not n.startswith('NAJAZD') and n != 'MOTOCYKL':
            GZ[n] = G[n]
    # najazd w załadunku zostaje z v8, z poprawionymi śrubami; szyna środkowa dostaje otwór blokady w układzie opuszczonym
    # otwór blokady jest tylko w pozycji pionowej; w załadunku sworzeń jest wyjęty
    GZ.pop('BLOKADA-sworzen#1', None)

    order = sorted(S)
    occ.write_step_named([(n, S[n], COL.get(G.get(n, {}).get('mat', 'rama_czarna'), COL['rama_czarna'])) for n in order],
                         f'{out}/przyczepa_v9_zlozenie.step', 'przyczepa_v9')

    def material(name, mats):
        src = mats.get(name, mats.get('rama_czarna'))
        p = src.get('pbrMetallicRoughness', {})
        return trimesh.visual.material.PBRMaterial(
            name=name, baseColorFactor=[int(round(255 * c)) for c in p.get('baseColorFactor', [1, 1, 1, 1])],
            metallicFactor=p.get('metallicFactor', 0.5), roughnessFactor=p.get('roughnessFactor', 0.5),
            alphaMode=src.get('alphaMode', 'OPAQUE'), doubleSided=src.get('doubleSided', False))

    def zapisz(plik, parts, mats, bez_moto):
        sc = trimesh.Scene()
        for n, d in parts.items():
            if bez_moto and n == 'MOTOCYKL':
                continue
            t = trimesh.Trimesh(np.asarray(d['V']) / 1000.0, d['F'], process=False)
            t.visual = trimesh.visual.TextureVisuals(material=material(d['mat'], mats))
            sc.add_geometry(t, node_name=n, geom_name=n)
        sc.export(plik)

    zapisz(f'{out}/przyczepa_v9_transport.glb', G, gm, False)
    zapisz(f'{out}/przyczepa_v9_zaladunek.glb', GZ, {m['name']: m for m in jz['materials']}, True)
    trimesh.util.concatenate([trimesh.Trimesh(d['V'], d['F'], process=False) for n, d in G.items() if n != 'MOTOCYKL']
                             ).export(f'{out}/przyczepa_v9.stl')
    json.dump(sorted(set(zm)), open(f'{out}/zmiany_v9.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(S), 'części STEP', len(G), 'części GLB transport')


if __name__ == '__main__':
    main(*sys.argv[1:3])
