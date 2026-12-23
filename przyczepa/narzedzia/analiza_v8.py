#!/usr/bin/env python3
"""Masa, nacisk na hak, kolizje brył, lista cięcia i obliczenia belkowe v8.
   python3 analiza_v8.py <katalog_v8> <wynik.json>
Metoda i założenia jak w obliczenia.py (belki, nie MES; 47,5% masy motocykla na przednim kole - PRZYJĘTE)."""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analiza as an  # noqa: E402
import obliczenia as ob  # noqa: E402
import occ  # noqa: E402
import sruby  # noqa: E402

G, FB = 9.81, ob.FB


def main(kat, out):
    S = occ.read_named(f'{kat}/przyczepa_v8_zlozenie.step')
    M = an.meshes_from_glb(f'{kat}/przyczepa_v8_transport.glb')
    N = json.load(open(f'{kat}/najazd_v8.json', encoding='utf-8'))
    R = {'kolizje_bryl': an.static_clashes(S), 'bryl': len(S)}
    xo = float(M['KUPNE_opony'][0][:, 0].mean())
    R['os_x'] = round(xo, 1)
    m, c, g = an.mass_budget({k: v for k, v in M.items() if not k.startswith('NAJAZD')})
    mn, xn = N['masa_kg'], 883 + 1200.0
    mc = (m * c[0] + mn * xn) / (m + mn)
    L = xo - ob.KULA_X
    hak0 = (m + mn) * (xo - mc) / L
    R.update(masa_grupy={k: round(v, 1) for k, v in g.items()} | {'najazd': mn}, masa_wlasna=round(m, 1), masa_z_najazdem=round(m + mn, 1),
             srodek_ciezkosci_X=round(mc), nacisk_pusta=round(hak0, 1))
    hak = hak0 + FB['m'] * (xo - ob.FB_CG) / L
    R['fat_boy'] = ob.dyszel(hak, m + mn + FB['m'], 2030.0, 80)
    # podłużnice za osią, obie razem
    x0 = 2091.0
    q = (0.75 * g['rama'] + g['sklejka'] + 0.7 * g['sruby'] + mn) / 2425.0
    Mr = FB['m'] * (1 - FB['przod']) * (FB['x_przod'] + FB['wb'] - x0) + 12 * (3340 - x0) + q * (3300 - x0) ** 2 / 2
    R['podluznice_R2_dyn_MPa'] = round(ob.KDYN * Mr * G / 2 / ob.W['R2/R3/R4 ceownik 120x50x3'])
    # poprzeczki: tylne koło w środku jednej poprzeczki (bez pomocy sklejki), droga 2,5
    kolo = FB['m'] * (1 - FB['przod']) * G
    R['poprzeczka_R5_dyn_MPa'] = round(ob.KDYN * kolo * (900 / 4 - 200 / 8) / ob.W['R5 ceownik 80x40x3'])
    # sklejka: koło w środku najdłuższego pola przy wjeździe, belka ciągła (0,8), pas 400 mm
    xs = sorted(round((occ.bbox(S[n])[0] + occ.bbox(S[n])[3]) / 2) for n in S if n.startswith(('R5', 'R4', 'R3')))
    pole = max(np.diff(xs))
    R['poprzeczki_X'] = xs
    R['sklejka_najdluzsze_pole_mm'] = int(pole)
    R['sklejka_MPa'] = round((kolo * 1.3 + .65 * 100 * G * 1.3) * 0.8 * pole / 4 / (400 * 18 ** 2 / 6), 1)
    # najazd: tylne koło w środku, 2 szyny 60x40x2, sklejka pominięta
    Ln = N['dlugosc_mm'] * np.cos(np.radians(N['kat_st']))
    for k, p in (('prowadzony obok', kolo * 1.3), ('z kierowcą 100 kg', (kolo + 65 * G) * 1.3)):
        I = ob.W['T1 rura 60x40x2 (rampa)'] * 30
        R.setdefault('najazd', {})[k] = dict(sigma_MPa=round(p * Ln / 4 / 2 / ob.W['T1 rura 60x40x2 (rampa)']),
                                             ugiecie_mm=round(p * Ln ** 3 / 48 / 210000 / 2 / I, 1),
                                             przeswit_mm=ob.przeswit(2400, 0 if 'obok' in k else 20))
    R['najazd']['zaczep_150x6_MPa'] = round((kolo + 65 * G) * 1.3 * 47 / (260 * 36 / 6))
    # podrywanie zaczepu przy wjeździe pustą przyczepą
    w = []
    for xf in np.arange(1200, 5700, 10.0):
        t = m * (xo - c[0])
        for mm, x in ((FB['m'] * FB['przod'], xf), (FB['m'] * (1 - FB['przod']), xf + FB['wb'])):
            k = 1.0 if x <= 3303 else max(0.0, 1 - (x - 3303) / Ln)
            t += mm * k * (xo - min(x, 3303))
        w.append(t / L)
    R['podrywanie_zaczepu_przy_wjezdzie_kg'] = round(-min(w))
    s = {k: len([1 for _ in v]) for k, v in {'otwory': [h for n in S for h in sruby.holes(S[n])]}.items()}
    R['otwory'] = s['otwory']
    cut = {}
    for n in S:
        b = occ.bbox(S[n])
        cut[n] = [round(b[i + 3] - b[i], 1) for i in range(3)] + [len(sruby.holes(S[n])), round(occ.volume(S[n])[0] * 7.85e-6, 2)]
    R['czesci_dx_dy_dz_otw_kg'] = cut
    json.dump(R, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in R.items() if k != 'czesci_dx_dy_dz_otw_kg'}, ensure_ascii=False, indent=1))
    for n, v in sorted(cut.items()):
        print(n, v)


if __name__ == '__main__':
    main(*sys.argv[1:3])
