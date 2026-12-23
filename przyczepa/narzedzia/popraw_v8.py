#!/usr/bin/env python3
"""Generuje przyczepę v8 (uproszczoną) z plików v7.   python3 popraw_v8.py <katalog_v7> <katalog_v8>

Założenia v8: zero lasera, blachy z płaskownika 150x6 (N1 z 200x6), mniej poprzeczek i śrub,
zamiast składanej rampy - prosty najazd na zawiasie: 3 profile, szczeble aluminiowe, 1 pręt; w czasie jazdy stoi pionowo.
Układ współrzędnych jak w v5-v7.
"""
import json
import os
import re
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import occ  # noqa: E402
import sruby  # noqa: E402
from glbio import load as load_glb  # noqa: E402
from popraw_v7 import COL, cyl, shape_mesh  # noqa: E402

DX3, DX6, DX8 = 240.0, 130.0, 50.0         # przesunięcia poprzeczek: 1480->1720, 2430->2560, 2830->2880
DXO = -70.0                                # oś i wszystko przy niej: 2250->2180 (bez rampy z tyłu rósł nacisk na hak)
X0_R3 = 3297.0                             # poprzeczka tylna R3: płaszczyzna środnika dla narożników K1
G_D1, G_R2 = (640.0, 720.0), (915.0, 995.0)   # śruby zastrzałów G1: w dyszlu i w podłużnicach
# najazd na zawiasie: układ własny s = wzdłuż najazdu od zawiasu, n = prostopadle (do góry, gdy opuszczony), z = w poprzek
ZX, ZY = 3364.0, 300.0                     # oś zawiasu (pręt fi12)
NL = 1850.0                                # długość od zawiasu do końca
N_SZ = (-110.0, 110.0, 380.0)              # osie trzech szyn 60x40x2
N_Z = (-190.0, 470.0)                      # szczeble 660 mm (3 sztuki z profilu 2 m), z lewej miejsce na nogi
N_SC = tuple(np.linspace(40.0, 1795.0, 15))  # osie szczebli z profilu aluminiowego 30x20x2 (ażur: mało wiatru)
N_S0 = 500.0                               # belka pod szynami, do której idą odciągi
RO_X, RO_Y = 2950.0, 290.0                 # dolny koniec odciągu na podłużnicy R2
DX_BOK = -140.0                            # uchwyty pasów bok1: 1660->1520 (śruby nie wchodzą w narożnik poprzeczki 1720)


def main(v7, out):
    os.makedirs(out, exist_ok=True)
    S = {n: s for n, s in occ.read_named(f'{v7}/przyczepa_v7_zlozenie.step').items() if not n.startswith('RAMPA')}
    j, parts = load_glb(f'{v7}/przyczepa_v7_transport.glb')
    gm = {m['name']: m for m in j['materials']}
    G = {p['name']: dict(V=p['V'] * 1000.0, F=p['F'].astype(np.int64), mat=p['mat']) for p in parts
         if not p['name'].startswith('TRAP')}
    zm = set()

    def usun(*nn):
        for n in nn:
            assert n in S or n in G, n
            S.pop(n, None)
            G.pop(n, None)

    def przesun(n, dx):
        if n in S:
            S[n] = occ.translate(S[n], dx)
        G[n]['V'] = G[n]['V'] + [dx, 0, 0]

    def zaslep(n, filtr):
        """Usuwa z części otwory spełniające warunek filtr(punkt, oś, średnica)."""
        gr = {'R': 3.0, 'P': 18.0}[n[0]]
        k = 0
        for p, a, r in sruby.holes(S[n]):
            if filtr(p, a, 2 * r):
                S[n] = occ.fuse(S[n], cyl(p, a, r + 0.3, gr))
                k += 1
        assert k, n
        zm.add(n)

    def wierc(n, p, ax, d, L=12.0):
        S[n] = occ.cut(S[n], cyl(p, ax, d / 2, L))
        zm.add(n)

    def czesci(n):
        return list(trimesh.Trimesh(G[n]['V'], G[n]['F']).split(only_watertight=False))

    def zloz(n, cz):
        m = trimesh.util.concatenate(cz)
        G[n].update(V=np.asarray(m.vertices), F=np.asarray(m.faces))

    def mv(c, d):
        c = c.copy()
        c.apply_translation(d)
        return c

    # ------------------------------------------------ 1. rampa na stałe, jej zawias i blokada - usunięte
    usun('T5-P#1', 'T5-L#1', 'T8-P', 'T8-L', 'T8-PZ', 'T8-LZ', 'KUPNE_pret', 'KUPNE_blokada', 'SRUBY_W8P', 'SRUBY_W8L',
         'W7#1', 'W7#2', 'SRUBY_W7P', 'SRUBY_W7L')

    # ------------------------------------------------ 2. poprzeczki: z 8 na 5
    usun('R5-3_4#2', 'K1#7', 'K1#8', 'SRUBY_W5-4P', 'SRUBY_W5-4L', 'K2-P#4', 'K2-L#4', 'SRUBY_W21-1806P', 'SRUBY_W21-1806L',
         'R5-5_9#3', 'K1#13', 'K1#14', 'SRUBY_W5-7P', 'SRUBY_W5-7L', 'R5-5_9#5', 'K1#17', 'K1#18', 'SRUBY_W5-9P', 'SRUBY_W5-9L')
    for n in ('R5-3_4#1', 'K1#5', 'K1#6', 'SRUBY_W5-3P', 'SRUBY_W5-3L', 'K2-P#3', 'K2-L#3', 'SRUBY_W21-1500P', 'SRUBY_W21-1500L'):
        przesun(n, DX3)
    for n in ('R5-5_9#2', 'K1#11', 'K1#12', 'SRUBY_W5-6P', 'SRUBY_W5-6L'):
        przesun(n, DX6)
    for n in ('R5-5_9#4', 'K1#15', 'K1#16', 'SRUBY_W5-8P', 'SRUBY_W5-8L'):
        przesun(n, DX8)
    # tylna poprzeczka R3 na takich samych narożnikach jak reszta (zamiast kątownika 150x100x10)
    d3 = X0_R3 - 930.0
    for a, b in (('K1#1', 'K1#19'), ('K1#2', 'K1#20'), ('SRUBY_W5-1P', 'SRUBY_W5-3tP'), ('SRUBY_W5-1L', 'SRUBY_W5-3tL')):
        G[b] = dict(G[a])
        G[b]['V'] = G[a]['V'] + [d3, 0, 0]
        if a in S:
            S[b] = occ.translate(S[a], d3)
    zaslep('R3#1', lambda p, a, d: abs(a[0]) > .9 and (abs(p[2]) > 370 or abs(p[2]) < 200))
    for p, a, r in sruby.holes(S['R5-1#1']):
        if abs(a[0]) > .9 and abs(p[2]) > 380:
            wierc('R3#1', (3298.5, p[1], p[2]), (1, 0, 0), 13)
    stare = (1452, 1758, 2402, 2602, 2802, 3027, 3219, 3259)
    nowe = (1452 + DX3, 2402 + DX6, 2802 + DX8, X0_R3 - 28)
    for r, sg in (('R2-P#1', 1), ('R2-L#1', -1)):
        zaslep(r, lambda p, a, d: abs(a[2]) > .9 and min(abs(p[0] - x) for x in stare) < 2)
        for x in nowe:
            for y in (273.0, 308.0):
                wierc(r, (x, y, sg * 498.5), (0, 0, 1), 13)

    # oś: półosie, koła, błotniki, wsporniki, poprzeczka R4, ostatnie mocowanie dyszla
    for n in (['R4#1', 'K-POL-P#1', 'K-POL-L#1', 'KUPNE_opony', 'KUPNE_felgi', 'KUPNE_polosie', 'KUPNE_blotniki', 'KUPNE_obrysowe',
               'KUPNE_odblaski', 'K2-P#5', 'K2-L#5', 'SRUBY_W21-2100P', 'SRUBY_W21-2100L'] +
              [f'{a}#{i}' for a in ('W6', 'B1', 'B2') for i in range(1, 5)] +
              [f'SRUBY_{a}{s}' for a in ('W6a', 'W6b', 'W12-przód', 'W12-tył') for s in 'PL']):
        przesun(n, DXO)
    zloz('KUPNE_mocowania', [mv(c, [DXO, 0, 0]) if c.bounds[:, 0].mean() < 2700 else c for c in czesci('KUPNE_mocowania')])
    for r in ('R2-P#1', 'R2-L#1'):
        def przy_osi(p, a, d):
            return abs(a[2]) > .9 and min(abs(p[0] - x) for x in (1953, 2042, 2162, 2547)) < 2
        stary = [(p, 2 * q) for p, a, q in sruby.holes(S[r]) if przy_osi(p, a, 0)]
        zaslep(r, przy_osi)
        for p, d in stary:
            wierc(r, (p[0] + DXO, p[1], p[2]), (0, 0, 1), d)

    # ------------------------------------------------ 3. uchwyty pasów: z 10 na 6
    usun('K-UCHO#1', 'K-UCHO#2', 'K-UCHO#7', 'K-UCHO#8', 'SRUBY_W11-kołoP', 'SRUBY_W11-kołoL', 'SRUBY_W11-bok2P', 'SRUBY_W11-bok2L')
    zloz('KUPNE_ucha', [c for c in czesci('KUPNE_ucha')
                        if not (1200 < c.bounds[:, 0].mean() < 1300 or 2480 < c.bounds[:, 0].mean() < 2580)])
    for n in ('R2-P#1', 'R2-L#1'):
        zaslep(n, lambda p, a, d: abs(a[1]) > .9 and min(abs(p[0] - x) for x in (2505, 2555)) < 2)
    def bok1(p, a, d):
        return abs(a[1]) > .9 and d > 10 and min(abs(p[0] - x) for x in (1635, 1685)) < 2 and abs(p[2]) > 450
    for n in ('K-UCHO#5', 'K-UCHO#6', 'SRUBY_W11-bok1P', 'SRUBY_W11-bok1L'):
        przesun(n, DX_BOK)
    zloz('KUPNE_ucha', [mv(c, [DX_BOK, 0, 0]) if 1610 < c.bounds[:, 0].mean() < 1710 else c for c in czesci('KUPNE_ucha')])
    for n in ('R2-P#1', 'R2-L#1', 'P1#1'):
        stary = [(p, 2 * r) for p, a, r in sruby.holes(S[n]) if bok1(p, a, 2 * r)]
        zaslep(n, bok1)
        for p, d in stary:
            wierc(n, (p[0] + DX_BOK, p[1], p[2]), (0, 1, 0), d, 30 if n[0] == 'P' else 12)
    zaslep('R5-2#1', lambda p, a, d: abs(a[1]) > .9 and 200 < abs(p[2]) < 260)

    # ------------------------------------------------ 4. podłoga: otwory i wkręty za poprzeczkami
    def podl(x, z):
        """Nowe X wkrętu podłogi albo None (usunięty)."""
        if abs(z) > 400:
            return None if min(abs(x - 1400), abs(x - 2330)) < 3 else x
        for x0, dx in ((1500, DX3), (1806, None), (2450, DX6), (2650, None), (2125, DXO), (2850, DX8), (3075, None)):
            if abs(x - x0) < 3:
                return None if dx is None else x + dx
        return x
    cz = []
    for c in czesci('SRUBY_W14'):
        m = c.bounds.mean(0)
        x = podl(m[0], m[2])
        if x is not None:
            cz.append(mv(c, [x - m[0], 0, 0]))
    zloz('SRUBY_W14', cz)
    for n in ('R2-P#1', 'R2-L#1'):
        zaslep(n, lambda p, a, d: abs(a[1]) > .9 and min(abs(p[0] - 1400), abs(p[0] - 2330)) < 3)
    do = [(p, podl(p[0], p[2])) for p, a, r in sruby.holes(S['P1#1']) if r < 5]
    zaslep('P1#1', lambda p, a, d: (d < 10 and podl(p[0], p[2]) != p[0]) or
           (d > 10 and (abs(p[0] - 1252) < .6 and 200 < abs(p[2]) < 260 or min(abs(p[0] - 2505), abs(p[0] - 2555)) < 2)))
    for p, x in do:
        if x is not None and x != p[0]:
            wierc('P1#1', (x, 341, p[2]), (0, 1, 0), 9, 30)

    # ------------------------------------------------ 5. dyszel: zastrzały G1 z płaskownika zamiast blachy trójkątnej
    d1 = occ.cut(occ.box(280, 172, -50, 2100 + DXO, 252, 50), occ.box(279, 176, -46, 2101 + DXO, 248, 46))
    for x in (320, 400, 480, 540, 902, 1202, 1452 + DX3, 2072 + DXO):
        d1 = occ.cut(d1, cyl((x, 232, 0), (0, 0, 1), 6.5, 120))
    for x in G_D1:
        for z in (-25, 25):
            d1 = occ.cut(d1, cyl((x, 212, z), (0, 1, 0), 5.5, 100))
    S['D1#1'] = d1
    zm.add('D1#1')
    usun('G1#1')
    kat = np.degrees(np.arctan2(473.0, np.mean(G_R2) - np.mean(G_D1)))       # kierunek zastrzału w planie (X, Z)
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf
    for i, sg in ((1, 1), (2, -1)):
        b = occ.box(-250, 166, -75, 900, 172, 75)
        t = gp_Trsf()
        t.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0)), -sg * np.radians(kat))
        b = BRepBuilderAPI_Transform(b, t, True).Shape()
        b = occ.translate(b, np.mean(G_D1), 0, 0)
        b = occ.cut(b, occ.box(-500, 100, min(0, -sg * 900), 2500, 300, max(0, -sg * 900)))
        b = occ.cut(b, occ.box(-500, 100, min(sg * 500, sg * 1500), 2500, 300, max(sg * 500, sg * 1500)))
        for x in G_D1:
            b = occ.cut(b, cyl((x, 169, sg * 25), (0, 1, 0), 5.5, 30))
        for x in G_R2:
            b = occ.cut(b, cyl((x, 169, sg * 473), (0, 1, 0), 5.5, 30))
        S[f'G1#{i}'] = b
        G[f'G1#{i}'] = dict(mat='rama_czarna')
        s = occ.cut(occ.box(880, 172, sg * 473 - 20, 1040, 212, sg * 473 + 20), occ.box(879, 176, sg * 473 - 16, 1041, 208, sg * 473 + 16))
        for x in G_R2:
            s = occ.cut(s, cyl((x, 192, sg * 473), (0, 1, 0), 5.5, 60))
        S[f'D3#{i}'] = s
        zm.update([f'G1#{i}', f'D3#{i}'])
    for r in ('R2-P#1', 'R2-L#1'):
        zaslep(r, lambda p, a, d: abs(a[1]) > .9 and p[1] < 220)
        for x in G_R2:
            wierc(r, (x, 213.5, 473.0 if r == 'R2-P#1' else -473.0), (0, 1, 0), 11)
    zm_x = {600: G_D1[0], 700: G_D1[1], 800: None}, {900: G_R2[0], 960: None, 1020: G_R2[1]}
    for n, t in (('SRUBY_W20', zm_x[0]), ('SRUBY_W20P', zm_x[1]), ('SRUBY_W20L', zm_x[1])):
        cz = []
        for c in czesci(n):
            x = c.bounds[:, 0].mean()
            k = min(t, key=lambda q: abs(q - x))
            if t[k] is not None:
                cz.append(mv(c, [t[k] - k, 0, 0]))
        zloz(n, cz)

    # ------------------------------------------------ 6. blachy z płaskownika (cięcie proste, szlifierką)
    for n in ('N1-P#1', 'N1-L#1'):                                    # płaskownik 200x6
        S[n] = occ.cut(occ.cut(S[n], occ.box(100, 200, -80, 700, 215, 80)), occ.box(100, 415, -80, 700, 430, 80))
    for i, sg in ((1, 1), (2, -1)):                                   # łapa koła: 420x148x6 zamiast trójkąta 8 mm
        b = occ.box(930, 352, min(sg * 102, sg * 108), 1350, 500, max(sg * 102, sg * 108))
        for x, y in ((958, 425), (958, 475), (1100, 377), (1300, 377)):
            b = occ.cut(b, cyl((x, y, sg * 105), (0, 0, 1), 5.5, 20))
        S[f'KL1#{i}'] = b
        S[f'S1#{i}'] = occ.box(3300, 230, min(sg * 290, sg * 340), 3306, 475, max(sg * 290, sg * 340))
        for y, z in ((255, 315), (300, 315), (415, 326), (445, 326)):
            S[f'S1#{i}'] = occ.cut(S[f'S1#{i}'], cyl((3303, y, sg * z), (1, 0, 0), 5.5, 20))
        S[f'S3#{i}'] = occ.cut(S[f'S3#{i}'], occ.box(3300, 200, min(sg * 805, sg * 900), 3400, 600, max(sg * 805, sg * 900)))
        S[f'S3#{i}'] = occ.cut(S[f'S3#{i}'], occ.box(3300, 200, min(sg * 600, sg * 655), 3400, 600, max(sg * 600, sg * 655)))
    for i in range(1, 5):
        b = occ.bbox(S[f'B1#{i}'])
        S[f'B1#{i}'] = occ.cut(S[f'B1#{i}'], occ.box(b[0] - 5, 200, b[2] - 5, b[3] + 5, 250, b[5] + 5))
        S[f'B1#{i}'] = occ.cut(S[f'B1#{i}'], occ.box(b[0] - 5, 400, b[2] - 5, b[3] + 5, 450, b[5] + 5))
    zm.update(['N1-P#1', 'N1-L#1'] + [f'{p}#{i}' for p in ('KL1', 'S1', 'S3') for i in (1, 2)] + [f'B1#{i}' for i in range(1, 5)])

    # lewe ramię lampy pod zawiasem najazdu, przykręcone wprost do R3 (bez blachy S1)
    usun('S1#1')
    zm.discard('S1#1')
    zaslep('R3#1', lambda p, a, d: abs(a[0]) > .9 and abs(p[2] - 315) < 2)
    Z_S2 = (325.0, 380.0)
    s2 = occ.cut(occ.box(3300, 198, 311, 3340, 258, 840), occ.box(3302, 200, 310, 3338, 256, 841))
    s3 = occ.box(3340, 198, 655, 3346, 485, 805)
    for z in Z_S2:
        wierc('R3#1', (3298.5, 228, z), (1, 0, 0), 11)
        s2 = occ.cut(s2, cyl((3320, 228, z), (1, 0, 0), 5.5, 80))
    for y in (213.0, 243.0):
        s2 = occ.cut(s2, cyl((3320, y, 670), (1, 0, 0), 5.5, 80))
        s3 = occ.cut(s3, cyl((3343, y, 670), (1, 0, 0), 5.5, 80))
    S['S2#1'], S['S3#1'] = s2, s3
    zm.update(['S2#1', 'S3#1'])
    cz = []
    for c in czesci('SRUBY_W13P'):
        x, y, z = c.bounds.mean(0)
        if z < 326 and y < 320:
            continue                                        # śruby usuniętej blachy S1
        if z < 400:                                         # S1-S2 -> R3-S2
            dol = y < 430
            dx = -6.0 if x > 3340 else -3.0
            cz.append(mv(c, [dx, 228 - (415 if dol else 445), (Z_S2[0] if dol else Z_S2[1]) - 326]))
        else:
            cz.append(mv(c, [-6.0, -202, 0]))
    zloz('SRUBY_W13P', cz)
    for n in ('KUPNE_lampy', 'KUPNE_mocowania'):
        zloz(n, [mv(c, [-6.0, 0, 0]) if c.bounds[0, 0] > 3335 and c.bounds[0, 2] > 0 else c for c in czesci(n)])

    # ------------------------------------------------ 7. najazd na zawiasie
    from scipy.optimize import brentq
    A = brentq(lambda t: ZY - NL * np.sin(t) + 38 * np.cos(t), .05, .4)        # kąt, przy którym płyta kończy się na ziemi
    N, GN = {}, {}                                          # części i śruby w układzie własnym (s, n, z)
    ziemia = occ.rotate_z(occ.box(-3000, -900, -900, 3000, 0, 900), 0, 0, np.degrees(A))   # półprzestrzeń pod ziemią
    ziemia = occ.translate(ziemia, ZY * np.sin(A), -ZY * np.cos(A), 0)
    N_SR = (N_SZ[0], N_SZ[2])                               # szczebel przykręcony do skrajnych szyn, na środkowej leży
    for i, z in enumerate(N_SZ, 1):
        q = occ.cut(occ.box(-25, -22, z - 20, NL, 38, z + 20), occ.box(-26, -20, z - 18, NL + 1, 36, z + 18))
        q = occ.cut(q, ziemia)
        q = occ.cut(q, cyl((0, 0, z), (0, 0, 1), 6.5, 80))
        for x in (N_SC if z in N_SR else ()) + (N_S0,):
            q = occ.cut(q, cyl((x, 8, z), (0, 1, 0), 4.5, 100))
        N[f'NAJAZD-szyna#{i}'] = q
    be = occ.cut(occ.box(N_S0 - 30, -62, -495, N_S0 + 30, -22, 495), occ.box(N_S0 - 28, -60, -496, N_S0 + 28, -24, 496))
    for z in N_SZ:
        be = occ.cut(be, cyl((N_S0, -42, z), (0, 1, 0), 4.5, 60))
    for i, sg in ((1, 1), (2, -1)):
        z0, z1 = sorted((sg * 450, sg * 500))
        k = occ.box(N_S0 - 25, -22, z0, N_S0 + 25, 28, z1)
        z0, z1 = sorted((sg * 440, sg * 495))
        k = occ.cut(k, occ.box(N_S0 - 26, -17, z0, N_S0 + 26, 30, z1))
        for d in (-13.0, 13.0):
            k = occ.cut(k, cyl((N_S0 + d, -20, sg * 470), (0, 1, 0), 4.5, 30))
            be = occ.cut(be, cyl((N_S0 + d, -42, sg * 470), (0, 1, 0), 4.5, 60))
        N[f'NAJAZD-koncowka#{i}'] = occ.cut(k, cyl((N_S0, 5, sg * 497), (0, 0, 1), 5.5, 30))
    N['NAJAZD-belka#1'] = be
    for i, x in enumerate(N_SC, 1):
        q = occ.cut(occ.box(x - 15, 38, N_Z[0], x + 15, 58, N_Z[1]), occ.box(x - 13, 40, N_Z[0] - 1, x + 13, 56, N_Z[1] + 1))
        for z in N_SR:
            q = occ.cut(q, cyl((x, 48, z), (0, 1, 0), 4.5, 60))
        N[f'NAJAZD-szczebel#{i}'] = q

    def sruba(p, ax, L, d, leb, nak, stoz=False):
        """Siatka śruby: trzpień o środku p, łeb na końcu +ax, nakrętka na końcu -ax (odległości leb/nak od p)."""
        ax = np.asarray(ax, float)
        T = trimesh.geometry.align_vectors([0, 0, 1], ax)
        w = []
        for r_, h, c, n_ in ((d / 2, L, 0, 24), (.85 * d if not stoz else d * .95, .6 * d if not stoz else 3, leb, 24 if stoz else 6), (.9 * d, .8 * d, -nak, 6)):
            m = trimesh.creation.cylinder(radius=r_, height=h, sections=n_)
            m.apply_translation([0, 0, c])
            m.apply_transform(T)
            m.apply_translation(p)
            w.append(m)
        return w
    M8 = []
    for z in N_SZ:
        for x in (N_SC if z in N_SR else ()):
            dol = max(-22.0, (x * np.sin(A) - ZY) / np.cos(A)) if x < 1515 else 36.0    # na skosie śruba tylko przez górną ściankę
            M8 += sruba((x, (58 + dol) / 2 - 3, z), (0, 1, 0), 58 - dol + 8, 8, (58 - dol) / 2 + 3.9, (58 - dol) / 2 + .4)
        M8 += sruba((N_S0, -14, z), (0, 1, 0), 110, 8, 54.6, 51.3)
    for sg in (1, -1):
        for d in (-13.0, 13.0):
            M8 += sruba((N_S0 + d, -40, sg * 470), (0, 1, 0), 56, 8, 25.4, 25.3)
    GN['SRUBY_NAJAZD'] = trimesh.util.concatenate(M8)

    # część stała: ucha zawiasu, pręt, śruby i otwory w ramie
    wierc_ucha = []
    for i, z in enumerate(N_SZ, 1):
        sg = 1 if i == 1 else -1                            # ucho po wewnętrznej stronie szyny
        zi = z + sg * 20
        a0, a1 = sorted((zi, zi + sg * 6))
        b0, b1 = sorted((zi, zi + sg * 50))
        u = occ.fuse(occ.box(3300, 265, a0, 3400, 320, a1), occ.box(3300, 265, b0, 3306, 320, b1))
        u = occ.cut(u, cyl((ZX, ZY, zi + sg * 3), (0, 0, 1), 6.5, 30))
        zs = zi + sg * 30
        for y in (278.0, 306.0):
            u = occ.cut(u, cyl((3303, y, zs), (1, 0, 0), 5.5, 30))
            wierc('R3#1', (3298.5, y, zs), (1, 0, 0), 11)
            wierc_ucha += sruba((3303, y, zs), (1, 0, 0), 26, 10, 6.2, 10.2)
        S[f'NAJAZD-ucho#{i}'] = u
    S['NAJAZD-pret#1'] = cyl((ZX, ZY, 135), (0, 0, 1), 6.0, 560)
    for i, (r_, sg) in enumerate((('R2-P#1', 1), ('R2-L#1', -1)), 1):
        wierc(r_, (RO_X, RO_Y, sg * 498.5), (0, 0, 1), 11)
        wierc_ucha += sruba((RO_X, RO_Y, sg * 501), (0, 0, sg), 26, 10, 7.3, 8.3)
    m = trimesh.util.concatenate(wierc_ucha)
    G['SRUBY_NAJAZD_rama'] = dict(V=np.asarray(m.vertices), F=np.asarray(m.faces), mat='ocynk')
    LO = float(np.hypot(ZX - 5 - RO_X, ZY + N_S0 - RO_Y))
    KO = float(np.degrees(np.arctan2(ZY + N_S0 - RO_Y, ZX - 5 - RO_X)))
    odc = {}
    for i, sg in ((1, 1), (2, -1)):
        z0, z1 = sorted((sg * 500, sg * 505))
        o = occ.box(-25, -25, z0, LO + 25, 25, z1)
        for x in (0.0, LO):
            o = occ.cut(o, cyl((x, 0, sg * 502.5), (0, 0, 1), 5.5, 20))
        odc[i] = o
    KOLKI = []
    for sg in (1, -1):
        KOLKI += sruba((N_S0, 5, sg * 500), (0, 0, sg), 26, 10, 8.3, 9.3)
    GN['SRUBY_NAJAZD_kolki'] = trimesh.util.concatenate(KOLKI)

    def poza(sh, deg):
        return occ.translate(occ.rotate_z(sh, 0, 0, deg), ZX, ZY, 0)

    def najazd(stan):
        """Części najazdu w układzie przyczepy: 'pion' (jazda) albo 'dol' (załadunek, odciągi złożone wzdłuż najazdu)."""
        deg = 90.0 if stan == 'pion' else -float(np.degrees(A))
        w = {n: poza(x, deg) for n, x in N.items()}
        for i, o in odc.items():
            w[f'NAJAZD-odciag#{i}'] = occ.translate(occ.rotate_z(o, 0, 0, KO), RO_X, RO_Y, 0) if stan == 'pion' else poza(occ.translate(o, N_S0, 5, 0), deg)
        t, c, q = np.radians(deg), None, {}
        c = np.array([[np.cos(t), np.sin(t), 0], [-np.sin(t), np.cos(t), 0], [0, 0, 1]])
        for n, x in GN.items():
            q[n] = (np.asarray(x.vertices) @ c + [ZX, ZY, 0], np.asarray(x.faces))
        return w, q
    for n in list(S):
        if n.startswith('NAJAZD'):
            G[n] = dict(mat='ocynk' if 'pret' in n else 'rama_czarna')
            zm.add(n)
    PION, SR_PION = najazd('pion')
    DOL, SR_DOL = najazd('dol')
    # ruch: co 5 stopni, wszystkie części najazdu z ramą
    stale = {n: S[n] for n in S if n.startswith(('R3', 'R2', 'R5-5', 'S', 'NAJAZD-ucho', 'P1', 'K1#19', 'K1#20'))}
    kol = 0
    for deg in list(np.arange(-np.degrees(A), 90, 5.0)) + [90.0]:
        for n, x in N.items():
            y = poza(x, float(deg))
            b = occ.bbox(y)
            for m_, w in stale.items():
                e = occ.bbox(w)
                if all(b[k] < e[k + 3] and e[k] < b[k + 3] for k in range(3)):
                    v = occ.common_volume(y, w)
                    if v > 1:
                        kol += 1
                        print('KOLIZJA RUCHU', round(float(deg)), n, m_, round(v))
    print('najazd: kąt', round(float(np.degrees(A)), 1), 'odciąg', round(LO), 'mm; kolizje w ruchu:', kol)

    # ------------------------------------------------ 8. zapis
    for n in zm:
        V, F = shape_mesh(S[n])
        G[n].update(V=V, F=F)
    for n, x in PION.items():
        S[n] = x
        G[n] = dict(mat='alu' if 'szczebel' in n else 'rama_czarna')
    order = sorted(S)
    occ.write_step_named([(n, S[n], COL.get(G[n]['mat'], COL['rama_czarna'])) for n in order], f'{out}/przyczepa_v8_zlozenie.step',
                         'przyczepa_v8')

    def material(name):
        m = gm.get('ocynk' if name == 'alu' else name, gm['rama_czarna'])
        p = m.get('pbrMetallicRoughness', {})
        return trimesh.visual.material.PBRMaterial(name=name, baseColorFactor=[int(round(255 * c)) for c in p.get('baseColorFactor', [1] * 4)],
                                                   metallicFactor=p.get('metallicFactor', .5), roughnessFactor=p.get('roughnessFactor', .5),
                                                   alphaMode=m.get('alphaMode', 'OPAQUE'), doubleSided=m.get('doubleSided', False))

    def zapisz(plik, tryb):
        sc = trimesh.Scene()

        def dodaj(n, V, F, mat):
            t = trimesh.Trimesh(np.asarray(V) / 1000.0, F, process=False)
            t.visual = trimesh.visual.TextureVisuals(material=material(mat))
            sc.add_geometry(t, node_name=n, geom_name=n)
        for n, d in G.items():
            if not (tryb == 'zaladunek' and n == 'MOTOCYKL') and n not in PION:
                dodaj(n, d['V'], d['F'], d['mat'])
        cz_, sr_ = (PION, SR_PION) if tryb == 'transport' else (DOL, SR_DOL)
        for n, x in cz_.items():
            dodaj(n, *shape_mesh(x), G[n]['mat'])
        for n, (V, F) in sr_.items():
            dodaj(n, V, F, 'ocynk')
        sc.export(plik)
    zapisz(f'{out}/przyczepa_v8_transport.glb', 'transport')
    zapisz(f'{out}/przyczepa_v8_zaladunek.glb', 'zaladunek')
    print(len(S), 'części ramy')


if __name__ == '__main__':
    main(*sys.argv[1:3])
