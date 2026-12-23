#!/usr/bin/env python3
"""Kontrola śrub i otworów: czy każdy trzpień śruby przechodzi przez otwór (a nie przez pełną blachę)
czy śruby nie wchodzą w siebie nawzajem i czy nie ma otworów, których nie używa żadna śruba.

    python3 sruby.py <zlozenie.step> <transport.glb> [wynik.json]

STEP v8/v9 jest w położeniu transportowym (najazd w pionie). Kontrola śrub musi używać
GLB transportowego, zgodnego z tym STEP. GLB załadunku ma najazd opuszczony, więc otwory
najazdu nie pokrywają się ze śrubami ze STEP.

Trzpień = składowa siatki SRUBY_*, która jest walcem fi 6-16 mm o długości >= 20 mm.
Otwór = wewnętrzna powierzchnia walcowa fi 6-22 mm w bryle STEP.
"""
import json
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import occ  # noqa: E402
from glbio import load  # noqa: E402

from OCP.BRepAdaptor import BRepAdaptor_Surface  # noqa: E402
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder  # noqa: E402
from OCP.GeomAbs import GeomAbs_Cylinder  # noqa: E402
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED  # noqa: E402
from OCP.TopExp import TopExp_Explorer  # noqa: E402
from OCP.TopoDS import TopoDS  # noqa: E402
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt  # noqa: E402



def shanks(glb, prefix=('SRUBY', 'TRAP_zal_SRUBY')):
    """Lista trzpieni: (grupa, środek, oś jednostkowa, promień, długość)."""
    out = []
    for p in load(glb)[1]:
        if not p['name'].startswith(prefix):
            continue
        m = trimesh.Trimesh(p['V'] * 1000.0, p['F'])
        for c in m.split(only_watertight=False):
            V = np.asarray(c.vertices)
            ctr = V.mean(0)
            w, U = np.linalg.eigh(np.cov((V - ctr).T))
            ext = [(np.ptp((V - ctr) @ U[:, k]), k) for k in range(3)]
            L, k = max(ext)
            ax = U[:, k]
            t = (V - ctr) @ ax
            r = np.linalg.norm((V - ctr) - np.outer(t, ax), axis=1).max()
            if L >= 20.0 and 2.9 <= r <= 8.2 and L > 2.4 * r:
                out.append((p['name'], ctr + ax * (t.max() + t.min()) / 2, ax, float(r), float(L)))
    return out


def holes(shape):
    """Otwory walcowe: (punkt na osi, oś, promień) bez powtórzeń."""
    out = []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        ex.Next()
        s = BRepAdaptor_Surface(f)
        if s.GetType() != GeomAbs_Cylinder or f.Orientation() != TopAbs_REVERSED:
            continue
        cy = s.Cylinder()
        r = cy.Radius()
        if not 3.0 <= r <= 11.0 or s.LastUParameter() - s.FirstUParameter() < 3.0:
            continue                                  # łuki gięcia i zaokrąglenia pomijamy
        d, l = cy.Axis().Direction(), cy.Axis().Location()
        v = (s.FirstVParameter() + s.LastVParameter()) / 2
        a = np.array([d.X(), d.Y(), d.Z()])
        p = np.array([l.X(), l.Y(), l.Z()]) + a * v
        if not any(np.linalg.norm(p - q) < 0.5 and abs(r - rr) < 0.1 for q, _, rr in out):
            out.append((p, a, r))
    return out


def odleglosc_odcinkow(p0, p1, q0, q1, n=200):
    t = np.linspace(0, 1, n)[:, None]
    P = p0 + (p1 - p0) * t
    d = q1 - q0
    s = np.clip(((P - q0) @ d) / (d @ d), 0, 1)[:, None]
    return float(np.linalg.norm(P - (q0 + d * s), axis=1).min())


def check(step, glb):
    S = occ.read_named(step)
    bb = {n: occ.bbox(s) for n, s in S.items()}
    sh = shanks(glb)
    brak = []
    for g, c, ax, r, L in sh:
        p0 = c - ax * L / 2
        cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*p0), gp_Dir(*ax)), r - 0.3, L).Shape()
        b = occ.bbox(cyl)
        for n, s in S.items():
            if any(b[i] > bb[n][i + 3] or bb[n][i] > b[i + 3] for i in range(3)):
                continue
            v = occ.common_volume(cyl, s)
            if v > 5.0:
                brak.append((g, n, c.round(1).tolist(), round(2 * r, 1), round(v)))
    puste = []
    for n, s in S.items():
        for p, a, r in holes(s):
            ok = False
            for _, c, ax, rs, L in sh:
                if abs(ax @ a) < 0.99:
                    continue
                d = p - c
                t = d @ ax
                if np.linalg.norm(d - t * ax) < r and abs(t) < L / 2 + 12:
                    ok = True
                    break
            if not ok:
                puste.append((n, p.round(1).tolist(), round(2 * r, 1)))
    zderzenia = []
    for i, (g1, c1, a1, r1, L1) in enumerate(sh):
        for g2, c2, a2, r2, L2 in sh[i + 1:]:
            if np.linalg.norm(c1 - c2) > (L1 + L2) / 2 + r1 + r2:
                continue
            d = odleglosc_odcinkow(c1 - a1 * L1 / 2, c1 + a1 * L1 / 2, c2 - a2 * L2 / 2, c2 + a2 * L2 / 2)
            if d < r1 + r2 - 0.2 and np.linalg.norm(c1 - c2) > 0.5:
                zderzenia.append((g1, c1.round(1).tolist(), g2, c2.round(1).tolist(), f'odl. osi {d:.1f} < {r1 + r2:.1f}'))
    return dict(trzpienie=len(sh), sruba_w_pelnym_materiale=brak, sruba_w_srubie=zderzenia, otwor_bez_sruby=puste)


if __name__ == '__main__':
    R = check(sys.argv[1], sys.argv[2])
    if len(sys.argv) > 3:
        json.dump(R, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('trzpienie:', R['trzpienie'])
    for k in ('sruba_w_pelnym_materiale', 'sruba_w_srubie', 'otwor_bez_sruby'):
        print(f'== {k}: {len(R[k])}')
        for x in R[k]:
            print('  ', *x)
