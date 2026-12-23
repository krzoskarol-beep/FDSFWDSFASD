#!/usr/bin/env python3
"""Obrazy v9 do raportu:  python3 obrazy_v9.py <katalog_v9> <katalog_obrazów>"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import render  # noqa: E402

v9, out = sys.argv[1:3]
t, z = f'{v9}/przyczepa_v9_transport.glb', f'{v9}/przyczepa_v9_zaladunek.glb'
NOWE = ('NAJAZD', 'KLIN', 'BLOKADA', 'PODPORA', 'STEZENIE', 'TABLICA')
render(t, f'{out}/v9_iso.png', 'iso', 'v9 – transport', highlight=NOWE)
render(z, f'{out}/v9_zaladunek_iso.png', 'iso', 'v9 – załadunek, podpory opuszczone', highlight=NOWE)
render(z, f'{out}/v9_bok.png', 'bok', 'v9 – załadunek z boku', highlight=NOWE)
render(t, f'{out}/v9_rama.png', 'gora', 'v9 – rama z góry bez podłogi',
       skip=('MOTOCYKL', 'P1#1', 'SRUBY_W14', 'KL1#1', 'KL1#2', 'KL2#1', 'NAJAZD', 'KUPNE_ucha', 'K-UCHO'))
render(t, f'{out}/v9_tyl.png', 'tyl', 'v9 – tył, tablica i blokada', highlight=('TABLICA', 'BLOKADA', 'KUPNE'))
