#!/usr/bin/env python3
"""Generuje przyczepę v7 z plików v6 (STEP + 2 x GLB). Opis zmian: RAPORT.md, p. 2.

    python3 popraw_v7.py <katalog_v6> <katalog_v7>

Układ współrzędnych jak w v5/v6: X do tyłu, Y w górę (0 = podłoże), Z w poprzek; STEP w mm, GLB w metrach.
Układ lokalny rampy (u, v): początek w osi zawiasu środkowego, u wzdłuż rampy w stronę ziemi, v prostopadle w górę.
"""
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import occ  # noqa: E402
from glbio import load as load_glb  # noqa: E402

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402

# ------------------------------------------------------------------ parametry
PIN = np.array([3345.0, 318.0])      # oś sworznia rampy
MID = np.array([4195.93, 96.65])     # oś zawiasu środkowego
KAT = 101.67                         # kąt podnoszenia rampy [st.]
TH = 11.67                           # pochylenie rampy w położeniu do załadunku [st.]
D1_H = 80.0                          # nowa wysokość dyszla D1 (100 x D1_H x 4), góra zostaje na Y = 252
DZ = 200.0                           # szyna wewnętrzna -> zewnętrzna (Z 60..100 -> 260..300)
U_T3, U_T4, V_SR = (-92.0, -30.0), (115.0, 185.0), 50.0   # śruby zawiasu środkowego (u), wspólne v
OS_OLD, OS_NEW = (2191.5, 2311.5), (2041.5, 2161.5)       # śruby mocowania półosi w R2
BL_OLD, BL_NEW = (2103.0, 2697.0), (1953.0, 2547.0)       # śruby wsporników błotnika w R2
BLOK_Y, BLOK_Z = 445.0, 280.0        # sworzeń blokady rampy

COL = {'rama_czarna': (0.05, 0.05, 0.055), 'ocynk': (0.78, 0.79, 0.80), 'sklejka': (0.11, 0.11, 0.12)}
EU = np.array([np.cos(np.radians(TH)), -np.sin(np.radians(TH))])
EV = np.array([np.sin(np.radians(TH)), np.cos(np.radians(TH))])


def uv(u, v):
    return MID + u * EU + v * EV


def cyl(p, ax, r, L):
    """Walec o środku w p, osi ax, promieniu r i długości L."""
    ax = np.asarray(ax, float) / np.linalg.norm(ax)
    q = np.asarray(p, float) - ax * L / 2
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*q), gp_Dir(*ax)), r, L).Shape()


def box_uv(u0, v0, z0, u1, v1, z1):
    return occ.translate(occ.rotate_z(occ.box(u0, v0, z0, u1, v1, z1), 0, 0, -TH), *MID, 0)


def shape_mesh(s):
    V, F = occ.tessellate(s)
    m = trimesh.Trimesh(np.round(V, 5), F)      # scalone wierzchołki -> bryła zamknięta
    return np.asarray(m.vertices), np.asarray(m.faces)


def odejmij(m, tool):
    """Różnica siatek; siatka cięto-ciągniona z GLB bywa niezamknięta po zapisie float32, stąd scalenie wierzchołków."""
    m = trimesh.Trimesh(np.round(np.asarray(m.vertices), 3), m.faces)
    return trimesh.boolean.difference([m, tool], engine='manifold', check_volume=False)


def main(v6, out):
    os.makedirs(out, exist_ok=True)
    zm = []
    S = {n.replace('RAMPA_', 'TRAP_zal_'): s
         for n, s in occ.read_named(os.path.join(v6, 'przyczepa_v6_zlozenie.step')).items()}
    G, gmats = {}, {}
    for plik in ('zaladunek', 'transport'):
        j, parts = load_glb(os.path.join(v6, f'przyczepa_v6_{plik}.glb'))
        gmats.update({m['name']: m for m in j['materials']})
        for p in parts:
            G.setdefault(p['name'], dict(V=p['V'] * 1000.0, F=p['F'].astype(np.int64), mat=p['mat']))
    zmienione = set()

    # ---------------------------------------------------------------- narzędzia lokalne
    def zaslep(n, p, ax, d, t):
        """Usuwa otwór (nie będzie wycinany): wypełnia ściankę o grubości t."""
        S[n] = occ.fuse(S[n], cyl(p, ax, d / 2 + 0.3, t))
        zmienione.add(n)

    def wierc(n, p, ax, d, L=12.0):
        S[n] = occ.cut(S[n], cyl(p, ax, d / 2, L))
        zmienione.add(n)

    def rozbij(n):
        m = trimesh.Trimesh(G[n]['V'], G[n]['F'])
        return list(m.split(only_watertight=False))

    def zloz(n, cz, mat=None):
        m = trimesh.util.concatenate(cz)
        G[n] = dict(V=np.asarray(m.vertices), F=np.asarray(m.faces), mat=mat or G[n]['mat'])

    def przesun(c, d):
        c = c.copy()
        c.apply_translation(d)
        return c

    # ---------------------------------------------------------------- 1. otwory po przesunięciu osi (błąd v6)
    for r, zs in (('R2-P#1', 1), ('R2-L#1', -1)):
        zw = zs * 498.5
        for x in OS_OLD:
            for y in (247.0, 301.0):
                zaslep(r, (x, y, zw), (0, 0, 1), 13, 3)
        for x in BL_OLD:
            for y in (265.0, 305.0):
                zaslep(r, (x, y, zw), (0, 0, 1), 11, 3)
        for y in (273.0, 308.0):
            zaslep(r, (1980.0, y, zw), (0, 0, 1), 13, 3)
        for x in OS_NEW:
            for y in (247.0, 301.0):
                wierc(r, (x, y, zw), (0, 0, 1), 13)
        for x in BL_NEW:
            for y in (265.0, 305.0):
                wierc(r, (x, y, zw), (0, 0, 1), 11)
        # wkręty podłogi: X 2100 trafiał w kątownik osi W6, X 1200 w śrubę W5-2
        for stary, nowy in ((2100.0, 2230.0), (1200.0, 1290.0)):
            zaslep(r, (stary, 330.5, zs * 474.0), (0, 1, 0), 9, 3)
            wierc(r, (nowy, 330.5, zs * 474.0), (0, 1, 0), 9, 6)
            zaslep('P1#1', (stary, 341, zs * 474.0), (0, 1, 0), 9, 18)
            wierc('P1#1', (nowy, 341, zs * 474.0), (0, 1, 0), 9, 30)
    for z in (-300.0, -150.0, 0.0, 150.0, 300.0):
        zaslep('P1#1', (2028, 341, z), (0, 1, 0), 9, 18)
    for z in (-150.0, 0.0, 150.0):
        zaslep('P1#1', (2275, 341, z), (0, 1, 0), 9, 18)
        wierc('P1#1', (2125, 341, z), (0, 1, 0), 9, 30)
    cz = []
    for c in rozbij('SRUBY_W14'):
        x, z = c.bounds[:, 0].mean(), abs(c.bounds[:, 2].mean())
        d = 130.0 if abs(x - 2100) < 3 and z > 400 else 90.0 if abs(x - 1200) < 3 and z > 400 else 0.0
        cz.append(przesun(c, [d, 0, 0]))
    zloz('SRUBY_W14', cz)
    zm.append("Podłużnice R2-P/R2-L: otwory mocowania półosi (4x fi13), wsporników błotnika (4x fi11) i usuniętej poprzeczki "
              "R5-5 (2x fi13) były w v6 w starych miejscach - przeniesione na X 2041,5/2161,5 oraz 1953/2547, zbędne usunięte.")
    zm.append("Podłoga P1: 8 zbędnych otworów usuniętych, 3 nowe nad R4 (X 2125); wkręty brzegowe X 2100 -> 2230 "
              "(trafiały w kątownik osi W6) i X 1200 -> 1290 (trafiały w śruby W5-2).")

    # ---------------------------------------------------------------- 2. dyszel 100x80x4
    y0, y1 = 252.0 - D1_H, 252.0
    d1 = occ.cut(occ.box(280, y0, -50, 2100, y1, 50), occ.box(279, y0 + 4, -46, 2101, y1 - 4, 46))
    for x in (320, 400, 480, 540, 902, 1202, 1452, 1758, 2072):
        d1 = occ.cut(d1, cyl((x, 232, 0), (0, 0, 1), 6.5, 120))
    for x in (600, 700, 800):
        for z in (-25, 25):
            d1 = occ.cut(d1, cyl((x, (y0 + y1) / 2, z), (0, 1, 0), 5.5, D1_H + 20))
    S['D1#1'] = d1
    dy = -(D1_H - 40.0)
    S['G1#1'] = occ.translate(S['G1#1'], 0, dy, 0)
    zmienione.update(['D1#1', 'G1#1'])
    a = -dy                                        # wysokość podkładki D3 = o ile zeszła blacha G1
    for i, zc in ((1, 473.0), (2, -473.0)):
        s = occ.cut(occ.box(880, 212 - a, zc - 20, 1040, 212, zc + 20), occ.box(879, 216 - a, zc - 16, 1041, 208, zc + 16))
        for x in (900, 960, 1020):
            s = occ.cut(s, cyl((x, 212 - a / 2, zc), (0, 1, 0), 5.5, a + 20))
        S[f'D3#{i}'] = s
        G[f'D3#{i}'] = dict(mat='rama_czarna')
        zmienione.add(f'D3#{i}')
    for g in ('SRUBY_W20', 'SRUBY_W20P', 'SRUBY_W20L'):   # łeb i podkładka schodzą z G1, trzpień dłuższy
        cz = []
        for c in rozbij(g):
            b = c.bounds
            if b[1, 1] - b[0, 1] > 20:
                V = np.asarray(c.vertices).copy()
                V[V[:, 1] < b[:, 1].mean(), 1] += dy
                c = trimesh.Trimesh(V, c.faces, process=False)
            elif b[:, 1].mean() < 209:
                c = przesun(c, [0, dy, 0])
            cz.append(c)
        zloz(g, cz)
    zm.append(f"Dyszel D1: 100x40x4 -> 100x{D1_H:.0f}x4 (góra i szerokość bez zmian, więc N1, K2 i poprzeczki pasują); "
              f"blacha G1 niżej o {a:.0f} mm, podkładki D3 z rury 40x40x4 L=160 między G1 a R2; "
              "śruby W20 M10x110, W20P/L M10x70.")

    # brakujące śruby dyszel - poprzeczka osi R4
    for s in 'PL':
        G[f'SRUBY_W21-2100{s}'] = dict(G[f'SRUBY_W21-1806{s}'])
        G[f'SRUBY_W21-2100{s}']['V'] = G[f'SRUBY_W21-1806{s}']['V'] + [314.0, 0, 0]
    for z in (-78.0, 78.0):
        for y in (272.0, 307.0):
            wierc('R4#1', (2101.5, y, z), (1, 0, 0), 13)
    zm.append("Połączenie dyszla z poprzeczką osi R4: w v6 były same kątowniki K2#5 bez śrub i otworów - dodane "
              "1x M12x140 przez D1 i 4x M12x35 do R4 (W21-2100) razem z otworami.")

    # ---------------------------------------------------------------- 3. zawias środkowy rampy
    #   T4 przylega teraz wprost do szyny (Z 100..106), a T3 ze stopką jest na zewnątrz (Z 106..112).
    #   Śruby T4 leżą poza zasięgiem stopki (promień 99 mm).
    def t4(z0, z1):
        s = occ.fuse(box_uv(0, -22, z0, 60, 74, z1), box_uv(55, 18, z0, 208, 74, z1))
        s = occ.fuse(s, cyl((*MID, (z0 + z1) / 2), (0, 0, 1), 22, z1 - z0))
        s = occ.cut(s, cyl((*MID, (z0 + z1) / 2), (0, 0, 1), 8.5, 40))
        for u in U_T4:
            s = occ.cut(s, cyl((*uv(u, V_SR), (z0 + z1) / 2), (0, 0, 1), 5.5, 40))
        return s

    def t3p(z0, z1):
        s = box_uv(-106, 28, z0, -10, 72, z1)
        for u in U_T3:
            s = occ.cut(s, cyl((*uv(u, V_SR), (z0 + z1) / 2), (0, 0, 1), 5.5, 40))
        return s

    stare3 = np.array([4127.7, 161.8])             # śruba T3 kolidująca ze śrubą szczebla
    stare4 = [np.array([4240.3, 138.5]), np.array([4289.3, 128.4])]
    for n3, n4, sg in (('#11', '#21', 1), ('#12', '#22', -1)):
        t = S['TRAP_zal_T3' + n3]
        t = occ.fuse(t, cyl((*stare3, sg * 103), (0, 0, 1), 5.8, 6))
        t = occ.cut(t, cyl((*uv(U_T3[0], V_SR), sg * 103), (0, 0, 1), 5.5, 40))
        S['TRAP_zal_T3' + n3] = occ.translate(t, 0, 0, sg * 6)
        S['TRAP_zal_T4' + n4] = t4(*sorted((sg * 100, sg * 106)))
        S.pop('TRAP_zal_T4P' + n4)
        for t0 in ('TRAP_zal_T4P', 'TRAP_tr_T4P'):
            G.pop(t0 + n4)
        S['TRAP_zal_T3P' + n3] = t3p(*sorted((sg * 100, sg * 106)))
        G['TRAP_zal_T3P' + n3] = dict(mat='rama_czarna')
        zmienione.update(['TRAP_zal_T3' + n3, 'TRAP_zal_T4' + n4, 'TRAP_zal_T3P' + n3])
        # szyny wewnętrzne: zaślepić stare, wywiercić nowe (przez obie ścianki)
        r1, r2 = 'TRAP_zal_T1-N-1' + n3, 'TRAP_zal_T1-N-2' + n4
        for zz in (61, 99):
            zaslep(r1, (*stare3, sg * zz), (0, 0, 1), 11, 2)
            for p in stare4:
                zaslep(r2, (*p, sg * zz), (0, 0, 1), 11, 2)
        wierc(r1, (*uv(U_T3[0], V_SR), sg * 80), (0, 0, 1), 11, 60)
        for u in U_T4:
            wierc(r2, (*uv(u, V_SR), sg * 80), (0, 0, 1), 11, 60)
    zm.append("Zawias środkowy rampy przebudowany: w v6 stopka blachy T3 uderzała przy składaniu w śruby blachy T4 i w siatkę, "
              "a po wycięciu przekładki T4P jedna z dwóch śrub T4 ściskała pustą szczelinę 6 mm. Teraz T4 przylega do szyny, "
              "T3 jest na zewnątrz na przekładce T3P, śruby T4 są 115 i 185 mm od osi (stopka sięga 99 mm).")
    zm.append("Śruba blachy T3 (X 4128) przechodziła przez śrubę szczebla T2#13 - przesunięta o 12 mm.")

    # ---------------------------------------------------------------- 4. podparcie szyn zewnętrznych
    for a_, b_, sg in (('#11', '#13', 1), ('#12', '#14', -1)):
        n2a, n2b = a_.replace('#1', '#2'), b_.replace('#1', '#2')
        for p, x, y in (('T3', a_, b_), ('T3P', a_, b_), ('T4', n2a, n2b)):
            S[f'TRAP_zal_{p}{y}'] = occ.translate(S[f'TRAP_zal_{p}{x}'], 0, 0, sg * DZ)
            G[f'TRAP_zal_{p}{y}'] = dict(mat='rama_czarna')
            zmienione.add(f'TRAP_zal_{p}{y}')
        S['TRAP_zal_T6' + b_] = occ.translate(S['TRAP_zal_T6' + a_], 0, 0, sg * 154)
        G['TRAP_zal_T6' + b_] = dict(mat='rama_czarna')
        zmienione.add('TRAP_zal_T6' + b_)
        z1, z2 = 'TRAP_zal_T1-Z-1' + a_, 'TRAP_zal_T1-Z-2' + n2a
        for u in U_T3:
            wierc(z1, (*uv(u, V_SR), sg * 280), (0, 0, 1), 11, 60)
        for p in ((3388.3, 314.6), (3447.1, 302.4)):
            wierc(z1, (*p, sg * 280), (0, 0, 1), 11, 60)
        for u in U_T4:
            wierc(z2, (*uv(u, V_SR), sg * 280), (0, 0, 1), 11, 60)
        s = occ.tube_z(*PIN, *sorted((sg * 157, sg * 254)), 15.0, 10.5)
        S['T8-' + ('PZ' if sg > 0 else 'LZ')] = s
        G['T8-' + ('PZ' if sg > 0 else 'LZ')] = dict(mat='ocynk')
        zmienione.add('T8-' + ('PZ' if sg > 0 else 'LZ'))
    zm.append("Szyny zewnętrzne rampy T1-Z wisiały na płaskownikach 50x5 (bez podparcia u góry i w środku). Dodane: uszy T6#13/#14 "
              "na wydłużonym sworzniu fi20 (340 -> 560 mm), tuleje T8-PZ/LZ oraz drugi komplet zawiasu T3/T3P/T4 ze stopkami.")

    # śruby rampy
    nowe1, nowe2 = [], []
    for c in rozbij('TRAP_zal_SRUBY#1'):
        b = c.bounds
        xy, zc = b[:, :2].mean(0), b[:, 2].mean()
        sg = 1 if zc > 0 else -1
        poziome = (b[1] - b[0])[2] > 60 or (abs(zc) < 66 or abs(zc) > 104) and abs(zc) < 130
        dz = 0.0 if abs(zc) < 66 else sg * 6.0                 # nakrętka zostaje przy szynie, łeb idzie za blachą T3
        d, t3 = [0, 0, 0], False
        if poziome and np.linalg.norm(xy - stare3) < 4:
            d, t3 = [*(uv(U_T3[0], V_SR) - stare3), dz], True
        elif poziome and np.linalg.norm(xy - uv(U_T3[1], V_SR)) < 4:
            d, t3 = [0, 0, dz], True
        c = przesun(c, d)
        nowe1.append(c)
        if t3 or np.linalg.norm(xy - MID) < 4:          # T3 i sworzeń zawiasu -> komplet zewnętrzny
            nowe1.append(przesun(c, [0, 0, sg * DZ]))
        elif poziome and min(np.linalg.norm(xy - p) for p in ((3388.3, 314.6), (3447.1, 302.4))) < 4:
            nowe1.append(przesun(c, [0, 0, sg * 194.0]))       # T6#13/#14: łeb na zewnątrz (niski, obok belki S2)
    for c in rozbij('TRAP_zal_SRUBY#2'):
        b = c.bounds
        xy, zc = b[:, :2].mean(0), b[:, 2].mean()
        sg = 1 if zc > 0 else -1
        d = None
        if (b[1] - b[0])[2] > 60 or (abs(zc) < 66 or 104 < abs(zc) < 130):
            for p, u in zip(stare4, U_T4):
                if np.linalg.norm(xy - p) < 4:
                    d = [*(uv(u, V_SR) - p), 0.0 if abs(zc) < 66 else -sg * 6.0]
        c = przesun(c, d or [0, 0, 0])
        nowe2.append(c)
        if d:
            nowe2.append(przesun(c, [0, 0, sg * DZ]))
    zloz('TRAP_zal_SRUBY#1', nowe1)
    zloz('TRAP_zal_SRUBY#2', nowe2)

    # sworzeń główny
    V, F = shape_mesh(cyl((*PIN, 0), (0, 0, 1), 10, 560))
    G['KUPNE_pret'].update(V=V, F=F)

    # wycięcia w siatce segmentu 2 pod przejście stopek wewnętrznych
    sm = trimesh.Trimesh(G['TRAP_zal_SIATKA#2']['V'], G['TRAP_zal_SIATKA#2']['F'])
    for sg in (1, -1):
        V, F = shape_mesh(box_uv(15, 70, min(sg * 102, sg * 116), 78, 110, max(sg * 102, sg * 116)))
        sm = odejmij(sm, trimesh.Trimesh(V, F))
    G['TRAP_zal_SIATKA#2'].update(V=np.asarray(sm.vertices), F=np.asarray(sm.faces))
    zm.append("Siatka segmentu 2: dwa wycięcia 45x14 mm (|Z| 102..116) na przejście stopek przy składaniu.")

    # ---------------------------------------------------------------- 5. blokada rampy w transporcie
    for i, sg in ((1, 1), (2, -1)):
        def bz(y_0, z_0, y_1, z_1):
            return occ.box(3300, y_0, min(sg * z_0, sg * z_1), 3306, y_1, max(sg * z_0, sg * z_1))
        s = occ.fuse(occ.fuse(bz(230, 290, 475, 340), bz(395, 335, 475, 350)), bz(412, 262, 475, 295))
        for y, z in ((255, 315), (300, 315), (415, 326), (445, 326)):
            s = occ.cut(s, cyl((3303, y, sg * z), (1, 0, 0), 5.5, 20))
        S[f'S1#{i}'] = occ.cut(s, cyl((3303, BLOK_Y, sg * BLOK_Z), (1, 0, 0), 6.5, 20))
        s = S[f'S2#{i}']
        for xw in (3307.0, 3345.0):
            for y in (415.0, 445.0):
                s = occ.fuse(s, cyl((xw, y, sg * 320), (1, 0, 0), 5.8, 2))
        s = occ.cut(s, occ.box(3290, 380, min(sg * 290, sg * 311), 3360, 480, max(sg * 290, sg * 311)))
        for y in (415.0, 445.0):
            s = occ.cut(s, cyl((3326, y, sg * 326), (1, 0, 0), 5.5, 80))
        S[f'S2#{i}'] = s
        zmienione.update([f'S1#{i}', f'S2#{i}'])
        g = 'SRUBY_W13' + ('P' if sg > 0 else 'L')
        zloz(g, [przesun(c, [0, 0, sg * 6.0]) if abs(abs(c.bounds[:, 2].mean()) - 320) < 3 and c.bounds[:, 1].mean() > 380
                 else c for c in rozbij(g)])
        # otwór w szynie: położenie transportowe obrócone z powrotem do załadunku
        a_ = np.radians(-KAT)
        R = np.array([[np.cos(a_), -np.sin(a_)], [np.sin(a_), np.cos(a_)]])
        p = R @ (np.array([3339.6, BLOK_Y]) - PIN) + PIN
        d = R @ np.array([1.0, 0.0])
        wierc('TRAP_zal_T1-Z-1' + ('#11' if sg > 0 else '#12'), (*p, sg * BLOK_Z), (*d, 0), 13, 100)
        # siatka pod blachą S1
        q = cyl((*p, sg * BLOK_Z), (*d, 0), 6.5, 100)
        okno = occ.rotate_z(occ.box(3295, 390, min(sg * 258, sg * 310), 3309.6, 480, max(sg * 258, sg * 310)), *PIN, -KAT)
        sm = trimesh.Trimesh(G['TRAP_zal_SIATKA#1']['V'], G['TRAP_zal_SIATKA#1']['F'])
        for t in (q, okno):
            sm = odejmij(sm, trimesh.Trimesh(*shape_mesh(t)))
        G['TRAP_zal_SIATKA#1'].update(V=np.asarray(sm.vertices), F=np.asarray(sm.faces))
    G['KUPNE_belka']['V'] = G['KUPNE_belka']['V'] + [0, 0, -3.0]     # uchwyt tablicy: odsunięty od śruby S1/S2
    V1, F1 = shape_mesh(cyl((3334, BLOK_Y, BLOK_Z), (1, 0, 0), 6, 100))
    V2, F2 = shape_mesh(cyl((3334, BLOK_Y, -BLOK_Z), (1, 0, 0), 6, 100))
    G['KUPNE_blokada'] = dict(V=np.r_[V1, V2], F=np.r_[F1, F2 + len(V1)], mat='ocynk')
    zm.append("Blokada rampy w transporcie (w v5/v6 nic jej nie trzymało): blacha S1 poszerzona, 2 sworznie fi12x100 z zawleczką "
              "przez S1 i szynę zewnętrzną (Y 445, |Z| 280). Belka świateł S2 zaczyna się na |Z| 311 zamiast 300, "
              "bo dotykała szyny rampy.")

    # ---------------------------------------------------------------- 6. siatki, położenie transportowe
    for n in zmienione:
        V, F = shape_mesh(S[n])
        G[n].update(V=V, F=F)
    a1, a2 = np.radians(KAT), np.radians(-180.0)

    def obrot(V, c, a):
        V = V.copy()
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        V[:, :2] = (V[:, :2] - c) @ R.T + c
        return V
    for n in [n for n in G if n.startswith('TRAP_zal')]:
        V = G[n]['V']
        if n.split('#')[1][0] == '2':
            V = obrot(V, MID, a2)
        t = n.replace('_zal_', '_tr_')
        Vt = obrot(V, PIN, a1)
        if t in G and n not in zmienione and 'S' not in n.split('_')[2][:2]:
            assert np.abs(Vt - G[t]['V']).max() < 0.2, (n, np.abs(Vt - G[t]['V']).max())
        G[t] = dict(V=Vt, F=G[n]['F'], mat=G[n]['mat'])

    # ---------------------------------------------------------------- 7. zapis
    order = sorted(S, key=lambda n: (n.startswith('TRAP'), n))
    occ.write_step_named([(n.replace('TRAP_zal_', 'RAMPA_'), S[n], COL.get(G[n]['mat'], COL['rama_czarna'])) for n in order],
                         os.path.join(out, 'przyczepa_v7_zlozenie.step'), 'przyczepa_v7')

    def material(name):
        m = gmats.get(name, gmats['rama_czarna'])
        pbr = m.get('pbrMetallicRoughness', {})
        return trimesh.visual.material.PBRMaterial(
            name=name, baseColorFactor=[int(round(255 * c)) for c in pbr.get('baseColorFactor', [1, 1, 1, 1])],
            metallicFactor=pbr.get('metallicFactor', 0.5), roughnessFactor=pbr.get('roughnessFactor', 0.5),
            alphaMode=m.get('alphaMode', 'OPAQUE'), doubleSided=m.get('doubleSided', False))

    def scena(filtr):
        sc = trimesh.Scene()
        for n, d in G.items():
            if filtr(n):
                tm = trimesh.Trimesh(d['V'] / 1000.0, d['F'], process=False)
                tm.visual = trimesh.visual.TextureVisuals(material=material(d['mat']))
                sc.add_geometry(tm, node_name=n, geom_name=n)
        return sc
    def transport(n):
        return not n.startswith('TRAP_zal')
    scena(transport).export(os.path.join(out, 'przyczepa_v7_transport.glb'))
    scena(lambda n: not n.startswith('TRAP_tr') and n not in ('MOTOCYKL', 'KUPNE_blokada')).export(
        os.path.join(out, 'przyczepa_v7_zaladunek.glb'))
    trimesh.util.concatenate([trimesh.Trimesh(d['V'], d['F'], process=False) for n, d in G.items()
                              if transport(n) and n != 'MOTOCYKL']).export(os.path.join(out, 'przyczepa_v7.stl'))
    json.dump(zm, open(os.path.join(out, 'zmiany_v7.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for c in zm:
        print(' -', c)


if __name__ == '__main__':
    main(*sys.argv[1:3])
