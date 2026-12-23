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
    an.RHO['alu'] = 2.7 / 7.85 * an.RHO['ocynk']
    S = occ.read_named(f'{kat}/przyczepa_v8_zlozenie.step')
    M = an.meshes_from_glb(f'{kat}/przyczepa_v8_transport.glb')
    R = {'kolizje_bryl': an.static_clashes(S), 'bryl': len(S)}
    xo = float(M['KUPNE_opony'][0][:, 0].mean())
    R['os_x'] = round(xo, 1)
    R['kat_najazdu'] = 10.5
    m, c, g = an.mass_budget(M)
    mn, mc = 0.0, c[0]
    L = xo - ob.KULA_X
    hak0 = (m + mn) * (xo - mc) / L
    R.update(masa_grupy={k: round(v, 1) for k, v in g.items()}, masa_wlasna=round(m, 1),
             srodek_ciezkosci_X=round(mc), nacisk_pusta=round(hak0, 1))
    hak = hak0 + FB['m'] * (xo - ob.FB_CG) / L
    R['fat_boy'] = ob.dyszel(hak, m + mn + FB['m'], 2030.0, 80)
    # podłużnice za osią, obie razem
    x0 = 2091.0
    q = (0.75 * g['rama'] + g['sklejka'] + 0.7 * g['sruby'] + mn) / 2425.0
    Mr = FB['m'] * (1 - FB['przod']) * (FB['x_przod'] + FB['wb'] - x0) + 12 * (3340 - x0) + 34 * (3370 - x0) + q * (3300 - x0) ** 2 / 2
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
    import popraw_v8 as pv
    naj = {k: v for k, v in M.items() if 'NAJAZD' in k and 'ucho' not in k and 'pret' not in k and 'rama' not in k}
    mr, cr, _ = an.mass_budget(naj)
    wys = cr[1] - pv.ZY                                  # ramię środka masy nad zawiasem (pion)
    sA = np.radians(R['kat_najazdu'])
    Ln = pv.NL * np.cos(sA)
    xk = pv.ZX + Ln + 50 * np.sin(sA)
    xk = pv.ZX + 1810 * np.cos(sA) + 58 * np.sin(sA)
    pr = [(-2000, 350), (3300, 350)] + [(pv.ZX + q * np.cos(sA) + 58 * np.sin(sA), pv.ZY - q * np.sin(sA) + 58 * np.cos(sA)) for q in (25, 1810)] + [(xk + 1, 0), (12000, 0)]
    WS = ob.W['T1 rura 60x40x2 (rampa)']
    WSn = WS * 0.8                                       # osłabienie otworami fi9
    v = 80 / 3.6
    bz = pv.N_Z[1] - pv.N_Z[0]
    n_sc = len(pv.N_SC)
    Aw = (n_sc * 30 * bz + 3 * 40 * (pv.NL - n_sc * 30) + 60 * (990 - 3 * 40)) / 1e6       # powierzchnia czołowa ażuru [m2]
    Fw = 0.6 * v * v * 2.0 * Aw                          # wiatr przy 80 km/h, pręty: Cd 2,0 (z zapasem) [N]
    Fp = 0.6 * v * v * 1.2 * 1.26                        # dla porównania pełna płyta 68x182 cm, Cd 1,2
    Wsz = (30 * 20 ** 3 - 26 * 16 ** 3) / 12 / 10        # szczebel 30x20x2 na płask [mm3]
    Fh = mr * G                                          # hamowanie 1 g
    LO, cx = np.hypot(pv.ZX - 5 - pv.RO_X, 800 - pv.RO_Y), pv.ZX - 5 - pv.RO_X
    ax = lambda F: F * wys / pv.N_S0 / 2 * LO / cx       # siła w jednym odciągu
    I = 50 * 5 ** 3 / 12  # plaskownik 50x5; potwierdzic zgodnosc z CAD
    p1, p2 = kolo * 1.3, (kolo + 65 * G) * 1.3
    R['najazd'] = dict(masa_kg=round(mr, 1), podnoszenie_na_koncu_kg=round(mr * wys / pv.NL, 1), wysokosc_w_pionie_mm=round(pv.ZY + pv.NL),
                       szyny_prowadzony_MPa=round(p1 * Ln / 4 / 2 / WSn), szyny_z_kierowca_MPa=round(p2 * Ln / 4 / 2 / WSn),
                       powierzchnia_azur_m2=round(Aw, 2), powierzchnia_plyta_m2=1.26, wiatr_azur_N=round(Fw), wiatr_plyta_N=round(Fp),
                       szczebel_przednie_kolo_MPa=round((FB['m'] * FB['przod'] + 35) * G * 1.3 * (220 / 4 - 160 / 8) / Wsz),
                       szczebel_noga_100kg_MPa=round(1500 * 270 / 4 / Wsz),
                       pret_zawiasu_MPa=round(p2 / 2 / 113), przeswit_prowadzony_mm=ob.przeswit(profil=pr), przeswit_z_kierowca_mm=ob.przeswit(ugiecie=20, profil=pr),
                       odciag_hamowanie_1g_N=round(ax(Fh)), odciag_wiatr_80_N=round(ax(Fw)), odciag_wyboczenie_N=round(np.pi ** 2 * 210000 * I / LO ** 2),
                       tylne_kolo_kg=round(kolo / G))
    # podrywanie zaczepu przy wjeździe pustą przyczepą
    w = []
    for xf in np.arange(1200, 5700, 10.0):
        t = m * (xo - c[0])
        for mm, x in ((FB['m'] * FB['przod'], xf), (FB['m'] * (1 - FB['przod']), xf + FB['wb'])):
            k = 1.0 if x <= pv.ZX else max(0.0, 1 - (x - pv.ZX) / Ln)
            t += mm * k * (xo - min(x, pv.ZX))
        w.append(t / L)
    R['podrywanie_zaczepu_przy_wjezdzie_kg'] = round(max(0, -min(w)))
    # Osobny przypadek z kierowcą 100 kg, rozkład 35/65 (założenie).
    w_driver = []
    for xf in np.arange(1200, 5700, 10.0):
        t = m * (xo - c[0])
        for mm, x in ((FB['m'] * FB['przod'] + 35, xf), (FB['m'] * (1 - FB['przod']) + 65, xf + FB['wb'])):
            k = 1.0 if x <= pv.ZX else max(0.0, 1 - (x - pv.ZX) / Ln)
            t += mm * k * (xo - min(x, pv.ZX))
        w_driver.append(t / L)
    R['podrywanie_zaczepu_z_kierowca_kg'] = round(max(0, -min(w_driver)))
    R['status_produkcji'] = 'NO-GO: brak walidacji MES, polaczen i prob fizycznych'
    s = {k: len([1 for _ in v]) for k, v in {'otwory': [h for n in S for h in sruby.holes(S[n])]}.items()}
    R['otwory'] = s['otwory']
    cut = {}
    for n in S:
        b = occ.bbox(S[n])
        cut[n] = [round(b[i + 3] - b[i], 1) for i in range(3)] + [len(sruby.holes(S[n])), round(occ.volume(S[n])[0] * an.RHO[M[n][2]], 2) if n in M and M[n][2] in an.RHO else None]
    R['czesci_dx_dy_dz_otw_kg'] = cut
    json.dump(R, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in R.items() if k != 'czesci_dx_dy_dz_otw_kg'}, ensure_ascii=False, indent=1))
    for n, v in sorted(cut.items()):
        print(n, v)


if __name__ == '__main__':
    main(*sys.argv[1:3])
