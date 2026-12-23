#!/usr/bin/env python3
"""Obrazy v7 do raportu:  python3 obrazy_v7.py <katalog_v6> <katalog_v7> <katalog_obrazów>"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glbio import load  # noqa: E402
from render import render  # noqa: E402
from ruch_pelny import MID, rot  # noqa: E402

ZM = ('D1#', 'D3#', 'G1#', 'S1#', 'S2#', 'SRUBY_W21-2100', 'KUPNE_pret', 'KUPNE_blokada', 'T8-',
      'TRAP_tr_T3', 'TRAP_tr_T4', 'TRAP_tr_T6', 'TRAP_zal_T3', 'TRAP_zal_T4', 'TRAP_zal_T6')


def zawias(ax, glb, kat, tytul):
    """Widok z boku na zawias środkowy wewnętrzny (Z 95..125) przy złożeniu o podany kąt."""
    T = rot(MID, -kat)
    for p in load(glb)[1]:
        n = p['name']
        if not n.startswith('TRAP_zal') or 'SIATKA' in n:
            continue
        V = p['V'] * 1000.0
        tri = V[p['F']]
        z = tri[:, :, 2]
        tri = tri[(z.max(1) > 100.5) & (z.min(1) < 125)] if 'SRUBY' in n or 'T3' in n or 'T4' in n else tri[(z.min(1) > 59) & (z.max(1) < 101)]
        if not len(tri):
            continue
        xy = tri[:, :, :2]
        if n.split('#')[1][0] == '2':
            xy = xy @ T[:2, :2].T + T[:2, 3]
        kol, a = (('#111', 1.0) if 'SRUBY' in n else ('#c92a2a', .75) if 'T3#' in n else ('#1864ab', .75) if 'T4#' in n
                  else ('#2b8a3e', .8) if ('T3P' in n or 'T4P' in n) else ('#ced4da', .9))
        ax.add_collection(PolyCollection(xy, facecolors=kol, edgecolors='none', alpha=a, zorder={'#111': 5, '#c92a2a': 4}.get(kol, 2)))
    ax.set_xlim(MID[0] - 260, MID[0] + 260)
    ax.set_ylim(MID[1] - 190, MID[1] + 190)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_title(tytul, fontsize=12)


def main(v6, v7, out):
    z6, z7 = os.path.join(v6, 'przyczepa_v6_zaladunek.glb'), os.path.join(v7, 'przyczepa_v7_zaladunek.glb')
    t7 = os.path.join(v7, 'przyczepa_v7_transport.glb')
    render(t7, f'{out}/v7_iso.png', 'iso', 'v7 – transport (na czerwono części zmienione względem v6)', highlight=ZM)
    render(z7, f'{out}/v7_zaladunek_iso.png', 'iso', 'v7 – rampa rozłożona', highlight=ZM)
    render(t7, f'{out}/v7_bok.png', 'bok', 'v7 – widok z boku', highlight=ZM, skip=('MOTOCYKL',))
    render(t7, f'{out}/v7_spod.png', 'gora', 'v7 – rama bez podłogi', highlight=ZM,
           skip=('MOTOCYKL', 'P1#1', 'SRUBY_W14', 'KL1#1', 'KL1#2', 'KL2#1'))
    fig, axs = plt.subplots(2, 3, figsize=(16, 9), dpi=100)
    for r, (g, t) in enumerate(((z6, 'v6'), (z7, 'v7'))):
        for a, k in zip(axs[r], (0, 126, 180)):
            zawias(a, g, k, f'{t}: rampa złożona o {k}°')
    fig.suptitle('Zawias środkowy: czerwona blacha T3 ze stopką, niebieska T4, czarne śruby. '
                 'W v6 stopka wchodzi w śruby, w v7 przechodzi obok.', fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, .95))
    fig.savefig(f'{out}/v7_zawias.png', facecolor='white')


if __name__ == '__main__':
    main(*sys.argv[1:4])
