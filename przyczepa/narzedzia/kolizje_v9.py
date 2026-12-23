#!/usr/bin/env python3
"""Kolizje GLB v9 z podziałem na błędy modelu i styki części kupnych.
   python3 kolizje_v9.py <plik.glb> [prog_mm3]
"""
import sys

sys.path.insert(0, __file__.rsplit('/', 1)[0])
from kolizje_glb import main as kolizje  # noqa: E402

# Uproszczone bryły kupne nachodzą na siebie w v8 i wcześniej: opona-felga, lampa-mocowanie.
# To nie są nowe kolizje v9. Śruby w otworach po poprawce nie powinny dawać objętości.
STYKI = (
    ('KUPNE_felgi', 'KUPNE_opony'),
    ('KUPNE_felgi', 'KUPNE_polosie'),
    ('KUPNE_kolko', 'SRUBY_W15'),
    ('K-KOLKO#1', 'KUPNE_kolko'),
    ('KUPNE_lampy', 'KUPNE_mocowania'),
    ('KUPNE_mocowania', 'B1#'),
    ('KUPNE_obrysowe', 'B1#'),
    ('KUPNE_mocowania', 'S3#'),
    ('MOTOCYKL', 'SRUBY_W14'),
    ('MOTOCYKL', 'KLIN'),
    ('MOTOCYKL', 'KL'),
    ('MOTOCYKL', 'SRUBY_KLIN'),
    ('P1#1', 'SRUBY_W14'),
    ('P1#1', 'SRUBY_KLIN'),
    ('PODPORA#', 'PODPORA-stopa'),
    ('NAJAZD-szczebel', 'SRUBY_NAJAZD'),
)


def styk(a, b):
    for x, y in STYKI:
        if (a.startswith(x) or x in a) and (b.startswith(y) or y in b):
            return True
        if (a.startswith(y) or y in a) and (b.startswith(x) or x in b):
            return True
    return False


def main(path, thr=10.0):
    out = kolizje(path, thr)
    zle = [r for r in out if not styk(r[1], r[2])]
    print('--- styki części kupnych albo opony z klinem:', len(out) - len(zle))
    print('--- kolizje do wyjaśnienia:', len(zle))
    for v, a, b in zle:
        print(f'{v:8d} mm3  {a} x {b}')
    return zle


if __name__ == '__main__':
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 10.0)
