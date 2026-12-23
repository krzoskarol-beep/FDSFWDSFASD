#!/usr/bin/env python3
"""Obrazy v8 do raportu:  python3 obrazy_v8.py <katalog_v8> <katalog_obrazów>"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import render  # noqa: E402

v8, out = sys.argv[1:3]
t, z = f'{v8}/przyczepa_v8_transport.glb', f'{v8}/przyczepa_v8_zaladunek.glb'
NAJ = ('NAJAZD',)
render(t, f'{out}/v8_iso.png', 'iso', 'v8 – transport, najazd (czerwony) leży obok motocykla', highlight=NAJ)
render(z, f'{out}/v8_zaladunek_iso.png', 'iso', 'v8 – załadunek', highlight=NAJ)
render(z, f'{out}/v8_bok.png', 'bok', 'v8 – załadunek z boku', highlight=NAJ)
render(t, f'{out}/v8_rama.png', 'gora', 'v8 – rama z góry bez podłogi', skip=('MOTOCYKL', 'P1#1', 'SRUBY_W14', 'KL1#1', 'KL1#2', 'KL2#1', 'NAJAZD', 'KUPNE_ucha', 'K-UCHO'))
