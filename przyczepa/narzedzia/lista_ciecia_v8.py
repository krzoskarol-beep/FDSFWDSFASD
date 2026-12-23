#!/usr/bin/env python3
"""Lista cięcia i wiercenia v8 ze STEP.  python3 lista_ciecia_v8.py <katalog_v8> <wynik.md>"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import occ  # noqa: E402
import sruby  # noqa: E402

MAT = {'R2': 'C 120x50x3', 'R3': 'C 120x50x3', 'R4': 'C 120x50x3', 'R5': 'C 80x40x3', 'D1': 'profil 100x80x4', 'D2': 'profil 60x60x4',
       'D3': 'profil 40x40x4', 'G1': 'płaskownik 150x6', 'KL1': 'płaskownik 150x6', 'KL2': 'płaskownik 150x6', 'B1': 'płaskownik 150x6',
       'S1': 'płaskownik 150x6 (pasek 50)', 'S3': 'płaskownik 150x6', 'N1': 'blacha 6, 200 mm', 'N2': 'płaskownik 50x10',
       'K1': 'L 100x50x6', 'K2': 'L 50x50x5', 'KL3': 'L 50x50x5', 'KL4': 'L 50x50x5', 'B2': 'L 50x50x5', 'W6': 'L 200x100x10',
       'S2': 'profil 60x40x2', 'szyna': 'profil 60x40x2', 'belka': 'profil 60x40x2', 'szczebel': 'profil aluminiowy 30x20x2', 'ucho': 'L 100x50x6', 'koncowka': 'L 50x50x5',
       'odciag': 'płaskownik 50x5', 'pret': 'pręt gładki fi12', 'P1': 'sklejka 18'}
OS = 'XYZ'


def main(kat, out):
    import popraw_v8 as pv
    LO0 = round(float(np.hypot(pv.ZX - 5 - pv.RO_X, pv.ZY + pv.N_S0 - pv.RO_Y)))
    LO = LO0 + 50
    S = occ.read_named(f'{kat}/przyczepa_v8_zlozenie.step')
    grupy = {}
    for n in sorted(S):
        b = np.array(occ.bbox(S[n]))
        w = b[3:] - b[:3]
        H = []
        for p, a, r in sruby.holes(S[n]):
            k = int(np.argmax(np.abs(a)))
            q = np.array(p, float) - b[:3]
            if n.startswith('G1'):                    # wzdłuż osi płaskownika, od środka otworów w dyszlu
                kat_ = np.arctan2(473.0, 275.0)
                sg = 1 if b[5] > 1 else -1
                s = (p[0] - 680) * np.cos(kat_) + sg * p[2] * np.sin(kat_)
                t = -(p[0] - 680) * np.sin(kat_) + sg * p[2] * np.cos(kat_)
                H.append(('oś', round(2 * r, 1), round(float(s), 1), round(float(t), 1)))
            else:
                H.append((OS[k], round(2 * r, 1), *(round(float(q[i]), 1) for i in range(3) if i != k)))
        key = (n.split('#')[0].split('-')[1] if n.startswith('NAJAZD') else n.split('#')[0].split('-')[0], tuple(np.round(w, 1)), tuple(sorted(H, key=str)))
        grupy.setdefault(key, []).append(n)
    L = ['# v8: lista cięcia i wiercenia', '',
         'Wygenerowana z pliku STEP. X = wzdłuż przyczepy (do tyłu), Y = w górę, Z = w poprzek (w lewo, patrząc w kierunku jazdy).',
         '**Litery P i L w nazwach są nadane patrząc od przodu:** część „P” jest po LEWEJ stronie w kierunku jazdy, „L” po PRAWEJ.',
         'Pozycje otworów w mm **od narożnika części o najmniejszych X, Y, Z** (tak jak część leży w przyczepie).',
         '„Oś Z: 13 @ 827 / 96” to otwór fi13 wiercony wzdłuż Z, w punkcie X = 827, Y = 96 (dwa pozostałe kierunki w kolejności XYZ).',
         'Dla G1 podane są odległości wzdłuż i w poprzek osi płaskownika, liczone od punktu na osi przyczepy; końce ścięte równolegle do osi dyszla.', '',
         'Części NAJAZD są podane tak, jak stoją w pionie: Y to długość najazdu od dołu. Dolny koniec szyny jest przy zawiasie, górny ścięty na skos pod kątem 10,5° (skos ok. 320 mm), żeby leżał płasko na ziemi.',
         f'Odciągi mają {LO} mm długości i dwa otwory fi11 co {LO0} mm.', '',
         '**Najpierw wytnij i złóż na sucho jedną stronę, potem wierć resztę.** Otwory w dwóch łączonych częściach najlepiej wiercić razem.', '']
    ile = 0
    for (g, w, H), nn in sorted(grupy.items()):
        ile += len(H) * len(nn)
        L += [f'## {", ".join(nn)} ({len(nn)} szt.)', f'{MAT.get(g, "?")}, gabaryt X {w[0]:g} × Y {w[1]:g} × Z {w[2]:g} mm', '']
        po = {}
        for h in H:
            po.setdefault((h[0], h[1]), []).append(h[2:])
        for (o, d), q in sorted(po.items(), key=str):
            L.append(f'- {"Oś " + o if o != "oś" else "Wzdłuż/w poprzek"}: {d:g} @ ' + ', '.join(f'{a:g} / {b_:g}' for a, b_ in sorted(q)))
        L.append('')
    open(out, 'w', encoding='utf-8').write('\n'.join(L))
    print(len(grupy), 'typów', len(S), 'części', ile, 'otworów')


if __name__ == '__main__':
    main(*sys.argv[1:3])
