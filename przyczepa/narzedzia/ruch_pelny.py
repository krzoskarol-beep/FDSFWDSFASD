#!/usr/bin/env python3
"""Ruch rampy z KOMPLETEM części (śruby, siatki, części kupne), a nie tylko bryłami STEP.

    python3 ruch_pelny.py <zaladunek.glb> [krok_st] [prog_mm3]

1. składanie: segment 2 obraca się 0..-180 st. wokół zawiasu środkowego względem segmentu 1,
2. podnoszenie: złożona rampa obraca się 0..101,67 st. na sworzniu względem całej przyczepy.
Kontakt obecny już w położeniu wyjściowym (śruba we własnym otworze itp.) jest pomijany,
chyba że w ruchu przenikanie rośnie o więcej niż próg.
"""
import os
import sys

import numpy as np
import trimesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glbio import load  # noqa: E402

PIN = np.array([3345.0, 318.0])
MID = np.array([4195.93, 96.65])
KAT = 101.67


def rot(c, deg):
    a = np.radians(deg)
    T = np.eye(4)
    T[:2, :2] = [[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]
    T[:2, 3] = np.asarray(c) - T[:2, :2] @ np.asarray(c)
    return T


def elementy(glb):
    """Każda spójna składowa osobno (śruba, podkładka, nakrętka), nazwa = część:numer."""
    E = {}
    for p in load(glb)[1]:
        m = trimesh.Trimesh(p['V'] * 1000.0, p['F'])
        if 'SRUBY' in p['name']:
            for i, c in enumerate(m.split(only_watertight=False)):
                E[f"{p['name']}:{i}"] = c
        else:
            E[p['name']] = m
    return E


def segment(n):
    if not n.startswith('TRAP_zal'):
        return 0
    return int(n.split('#')[1][0])


def vol(a, b):
    try:
        return abs(trimesh.boolean.intersection([a, b], engine='manifold').volume)
    except Exception:
        return float('nan')


def przebieg(ruchome, stale, c, katy, prog):
    cs = trimesh.collision.CollisionManager()
    for n, m in stale.items():
        cs.add_object(n, m)
    cm = trimesh.collision.CollisionManager()
    for n, m in ruchome.items():
        cm.add_object(n, m)
    _, start = cm.in_collision_other(cs, return_names=True)
    v0 = {}
    for a, b in start:
        v0[(a, b)] = vol(ruchome[a], stale[b])
    wynik = {}
    for k in katy:
        T = rot(c, k)
        for n in ruchome:
            cm.set_transform(n, T)
        _, pary = cm.in_collision_other(cs, return_names=True)
        for a, b in pary:
            m = ruchome[a].copy()
            m.apply_transform(T)
            v = vol(m, stale[b])
            if v > prog and v > v0.get((a, b), 0.0) + prog:
                r = wynik.setdefault((a, b), [k, k, 0.0])
                r[1] = k
                r[2] = max(r[2], v)
    return wynik


def sprawdz(glb, krok=3.0, prog=5.0):
    E = elementy(glb)
    s0 = {n: m for n, m in E.items() if segment(n) == 0 and n != 'KUPNE_pret'}
    s1 = {n: m for n, m in E.items() if segment(n) == 1}
    s2 = {n: m for n, m in E.items() if segment(n) == 2}
    A = przebieg(s2, s1, MID, list(np.arange(-krok, -180.0, -krok)) + [-180.0], prog)
    z = dict(s1)
    T = rot(MID, -180.0)
    for n, m in s2.items():
        m = m.copy()
        m.apply_transform(T)
        z[n] = m
    B = przebieg(z, s0, PIN, list(np.arange(krok, KAT, krok)) + [KAT], prog)
    return A, B


if __name__ == '__main__':
    A, B = sprawdz(sys.argv[1], *(float(x) for x in sys.argv[2:4]))
    for t, R in (('SKŁADANIE', A), ('PODNOSZENIE', B)):
        print(f'== {t}: {len(R)} par w kolizji')
        for (a, b), (k0, k1, v) in sorted(R.items(), key=lambda x: -x[1][2]):
            print(f'  {a} x {b}: {k0:.0f}..{k1:.0f} st., max {v:.0f} mm3')
