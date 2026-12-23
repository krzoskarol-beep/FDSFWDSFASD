#!/usr/bin/env python3
"""Lista cięcia i wiercenia v9 ze STEP.  python3 lista_ciecia_v9.py <katalog_v9> <wynik.md>"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import occ  # noqa: E402
import sruby  # noqa: E402

MAT = {
    'R2': 'C 120x50x3', 'R3': 'C 120x50x3', 'R4': 'C 120x50x3', 'R5': 'C 80x40x3',
    'D1': 'profil 100x80x4', 'D2': 'profil 60x60x4', 'D3': 'profil 40x40x4',
    'G1': 'płaskownik 150x6', 'KL1': 'płaskownik 150x6', 'KL2': 'płaskownik 150x6',
    'B1': 'płaskownik 150x6', 'S1': 'płaskownik 150x6', 'S3': 'płaskownik 150x6',
    'N1': 'blacha 6, 200 mm', 'N2': 'płaskownik 50x10', 'K1': 'L 100x50x6',
    'K2': 'L 50x50x5', 'KL3': 'L 50x50x5', 'KL4': 'L 50x50x5', 'B2': 'L 50x50x5',
    'W6': 'L 200x100x10', 'S2': 'profil 60x40x2', 'szyna': 'profil 60x40x2',
    'belka': 'profil 60x40x2', 'szczebel': 'profil aluminiowy 30x20x2',
    'ucho': 'L 100x50x6', 'koncowka': 'L 50x50x5', 'odciag': 'płaskownik 50x5',
    'pret': 'pręt gładki fi12', 'P1': 'sklejka 18',
    'KLIN': 'płaskownik 150x6 albo klocek stalowy',
    'STEZENIE': 'płaskownik 40x5',
    'BLOKADA': 'płaskownik 50x6, jarzmo',
    'BLOKADA-sworzen': 'pręt fi12',
    'PODPORA': 'profil 40x40x3',
    'PODPORA-ucho': 'płaskownik 50x6',
    'PODPORA-stopa': 'płaskownik 50x6',
    'TABLICA': 'blacha 3 mm, uchwyt tablicy',
}
OS = 'XYZ'


def grupa(n):
    if n.startswith('NAJAZD'):
        return n.split('#')[0].split('-')[1]
    if n.startswith('KUPNE'):
        return 'KUPNE'
    return n.split('#')[0]


def main(kat, out):
    S = occ.read_named(f'{kat}/przyczepa_v9_zlozenie.step')
    grupy = {}
    for n in sorted(S):
        if n.startswith('KUPNE'):
            continue
        b = np.array(occ.bbox(S[n]))
        w = b[3:] - b[:3]
        H = []
        for p, a, r in sruby.holes(S[n]):
            k = int(np.argmax(np.abs(a)))
            q = np.array(p, float) - b[:3]
            H.append((OS[k], round(2 * r, 1), *(round(float(q[i]), 1) for i in range(3) if i != k)))
        key = (grupa(n), tuple(np.round(w, 1)), tuple(sorted(H, key=str)))
        grupy.setdefault(key, []).append(n)
    L = ['# v9: lista cięcia i wiercenia', '',
         'Wygenerowana z pliku STEP v9. X = wzdłuż przyczepy (do tyłu), Y = w górę, Z = w poprzek.',
         'Pozycje otworów w mm od narożnika części o najmniejszych X, Y, Z.',
         'Najpierw złóż na sucho jedną stronę. Nie tnij z listy v8: doszły klin, stężenia, blokada, podpory i uchwyt tablicy.',
         'Podpory w STEP są złożone do jazdy. Przy załadunku opuszcza się je do ziemi.', '']
    ile = 0
    for (g, w, H), nn in sorted(grupy.items()):
        ile += len(H) * len(nn)
        L += [f'## {", ".join(nn)} ({len(nn)} szt.)',
              f'{MAT.get(g, "?")}, gabaryt X {w[0]:g} × Y {w[1]:g} × Z {w[2]:g} mm', '']
        po = {}
        for h in H:
            po.setdefault((h[0], h[1]), []).append(h[2:])
        for (o, d), q in sorted(po.items(), key=str):
            L.append(f'- Oś {o}: {d:g} @ ' + ', '.join(f'{a:g} / {b_:g}' for a, b_ in sorted(q)))
        L.append('')
    open(out, 'w', encoding='utf-8').write('\n'.join(L))
    print(len(grupy), 'typów', len(S), 'części', ile, 'otworów')


if __name__ == '__main__':
    main(*sys.argv[1:3])
