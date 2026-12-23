#!/usr/bin/env python3
"""Szacunkowe obliczenia wytrzymałościowe dyszla, ramy i rampy (belkowo) dla v5, v6 i v7.

    python3 obliczenia.py wyniki/analiza_v5.json wyniki/analiza_v6.json wyniki/analiza_v7.json wyniki/obliczenia.json

To NIE zastępuje MES ani próby. Założenia:
  * rama to ceowniki OTWARTE gr. 3 mm (R2/R3/R4 120x50x3, R5 80x40x3) - tak jest w STEP; do v6 liczono je
    błędnie jako rury zamknięte gr. 2 mm,
  * motocykl: Harley-Davidson Fat Boy 317 kg, rozstaw osi 1665 mm, prześwit 115 mm, opony 160/60R18 i 240/40R18
    (dane producenta); oś przedniego koła w łapie KL na X = 1200; na przód 47,5% masy (PRZYJĘTE, sprawdzić na wadze);
    dla porównania motocykl 300 kg ze środkiem ciężkości X = 1890 (najgorszy przypadek z analiza_v*.json),
  * współczynnik dynamiczny pionowy 2,5 w drodze, 1,3 dla koła na rampie, 1,5 dla stopy kierowcy,
  * siła pozioma na zaczepie D = g*T*R/(T+R), T = 1500 kg (auto), R = masa przyczepy z motocyklem,
    na mimośrodzie kula (Y 392) - oś dyszla,
  * zmęczenie dyszla: siły zmienne +/-0,6*D i +/-0,6*S (jak w badaniach urządzeń sprzęgających), zakres naprężeń
    porównany z kategorią 90 (blacha z otworem, 2 mln cykli) / 1,35.
"""
import json
import sys

import numpy as np

G, KDYN, T_AUTO = 9.81, 2.5, 1500.0
KULA_X, KULA_Y, X_R51, SPAN = -75.0, 392.0, 950.0, 900.0
FB = dict(m=317.0, wb=1665.0, x_przod=1200.0, przod=0.475, r=324.6, przeswit=115.0, dl=2370.0)
FB_CG = FB['x_przod'] + (1 - FB['przod']) * FB['wb']
KIEROWCA = 100.0


def W_rura(b, h, t):
    return (b * h ** 3 - (b - 2 * t) * (h - 2 * t) ** 3) / 6.0 / h


def W_ceownik(b, h, t):
    return (b * h ** 3 - (b - t) * (h - 2 * t) ** 3) / 6.0 / h


W = {'D1 100x40x4 (v5/v6)': W_rura(100, 40, 4), 'D1 100x80x4 (v7)': W_rura(100, 80, 4),
     'R2/R3/R4 ceownik 120x50x3': W_ceownik(50, 120, 3), 'R5 ceownik 80x40x3': W_ceownik(40, 80, 3),
     'T1 rura 60x40x2 (rampa)': W_rura(40, 60, 2), 'T2 płaskownik 50x5': 50 * 25 / 6.0,
     'sworzeń fi20': np.pi * 20 ** 3 / 32}


def dyszel(hak, masa, x_last, h):
    w = W['D1 100x80x4 (v7)'] if h == 80 else W['D1 100x40x4 (v5/v6)']
    T, D = KDYN * hak * G, G * T_AUTO * masa / (T_AUTO + masa)
    e = KULA_Y - (252.0 - h / 2)
    a, b = X_R51 - KULA_X, x_last - X_R51
    M = T * a + D * e
    otw = 4 * 11 * 4 * (h / 2 - 2) ** 2                       # 4 otwory fi11 w półkach (śruby W20)
    M800 = T * (800 - KULA_X) + D * e
    zakres = 2 * 0.6 * (hak * G * a + D * e) / w
    R51 = T * (1 + a / b) + D * e / b
    return dict(hak_kg=round(hak, 1), masa_kg=round(masa), M_Nm=round(M / 1000), sigma_D1_MPa=round(M / w),
                sigma_D1_netto_X800_MPa=round(M800 / (w - otw / (h / 2))), zapas_do_Re235=round(235 * w / M, 2),
                zakres_zmeczeniowy_MPa=round(zakres), dopuszczalny_zakres_MPa=round(90 / 1.35),
                sigma_R51_MPa=round(R51 * SPAN / 4 / W['R5 ceownik 80x40x3']))


def rama(A):
    """Zginanie obu podłużnic R2 tuż za mocowaniem półosi (X = 2161), motocykl na pokładzie."""
    x0 = 2161.0
    tyl = FB['m'] * (1 - FB['przod']) * (FB['x_przod'] + FB['wb'] - x0)
    g = A['masa_grupy']
    q = (0.75 * g['rama'] + g['sklejka'] + 0.7 * g['sruby']) / 2425.0
    M = tyl + g['rampa'] * (3395 - x0) + 12.0 * (3340 - x0) + q * (3300 - x0) ** 2 / 2
    return dict(M_stat_Nm=round(M * G / 1000), sigma_dyn_MPa=round(KDYN * M * G / 2 / W['R2/R3/R4 ceownik 120x50x3']))


def rampa():
    L = 880.0
    kolo = (FB['m'] * (1 - FB['przod']) + 0.65 * KIEROWCA) * G * 1.3
    stopa = KIEROWCA * G * 1.5
    # v6: szyna zewnętrzna trzyma się tylko szczebli #11 (X 3410) i #12 (X 3768); stopa przy zawiasie (X 4150)
    n = (4150 - 3410) / (3768 - 3410)
    return dict(
        kolo_tylne_na_2_szynach_wewn_MPa=round(kolo / 2 * L / 4 / W['T1 rura 60x40x2 (rampa)']),
        stopa_na_szynie_zewn_v6_szczebel_50x5_MPa=round(n * stopa * 180 / W['T2 płaskownik 50x5']),
        stopa_na_szynie_zewn_v7_szyna_MPa=round(stopa * L / 4 / W['T1 rura 60x40x2 (rampa)']),
        sworzen_ucho_wewn_MPa=round(kolo / 2 * 50 / W['sworzeń fi20']),
        sworzen_ucho_zewn_v7_MPa=round(stopa * (257 - 153) / W['sworzeń fi20']))


def zaladunek(A):
    """Największa siła podrywająca zaczep podczas wjazdu (kg); szyna rampy 1 oparta na sworzniu i stopce."""
    m, xc, xo = A['masa_wlasna'], A['srodek_ciezkosci'][0], A['os_x']
    mf, mr = FB['m'] * FB['przod'] + 0.35 * KIEROWCA, FB['m'] * (1 - FB['przod']) + 0.65 * KIEROWCA

    def udzial(x):                         # (siła na przyczepę, X działania)
        return (1.0, x) if x <= 3330 else (max(0.0, 1 - (x - 3345) / 850.0), 3345.0)
    w = []
    for xf in np.arange(1200, 4200, 10.0):
        t = m * (xo - xc)
        for mm, x in ((mf, xf), (mr, xf + FB['wb'])):
            k, xx = udzial(x)
            t += mm * k * (xo - xx)
        w.append(t / (xo - KULA_X))
    return round(-min(w))


def przeswit(L_rampy=None, ugiecie=0.0, profil=None):
    """Najmniejszy luz [mm] między spodem motocykla (środkowe 60% rozstawu osi) a krawędzią rampy."""
    H, x0 = 345.0, 3362.0
    dx0 = 1701.0 if L_rampy is None else np.sqrt(L_rampy ** 2 - H ** 2)
    p = np.array([(-2000, 350), (3329, 350), (3330, 360), (3388, 360), (3392, 349), (x0 + dx0, 5), (x0 + dx0 + 28, 0), (12000, 0)])
    if profil is not None:                   # własny profil toru jazdy [(x, y), ...]
        p = np.array(profil, float)
    xs = np.arange(-1500, 9000, 1.0)
    h = np.interp(xs, p[:, 0], p[:, 1])
    r, wb = FB['r'], FB['wb']
    yc = np.full(len(xs), -1e9)
    for d in range(-int(r) + 1, int(r)):
        yc = np.maximum(yc, np.roll(h, -d) + np.sqrt(r * r - d * d))
    best = 1e9
    for i in range(1200, len(xs) - int(wb) - 1200, 5):
        k = np.arctan2(yc[i + int(wb)] - yc[i], wb)
        n = int(round(wb * np.cos(k)))
        s = np.arange(int(.2 * n), int(.8 * n))
        spod = yc[i] + (yc[i + n] - yc[i]) * s / n - (r - FB['przeswit'] + ugiecie) / np.cos(k)
        best = min(best, (spod - h[i + s]).min())
    return round(float(best))


def main(a5, a6, a7, out):
    A = {t: json.load(open(p, encoding='utf-8')) for t, p in (('v5', a5), ('v6', a6), ('v7', a7))}
    res = {'zalozenia': __doc__, 'W_mm3': {k: round(v) for k, v in W.items()}, 'fat_boy_srodek_ciezkosci_X': round(FB_CG)}
    for t, xl, h in (('v5', 1806.0, 40), ('v6', 2100.0, 40), ('v7', 2100.0, 80)):
        a = A[t]
        hak = a['nacisk_pusta'] + FB['m'] * (a['os_x'] - FB_CG) / (a['os_x'] - KULA_X)
        gorszy = [r for r in a['nacisk_z_motocyklem'] if r['moto_kg'] == 300][0]
        res[t] = dict(masa_wlasna=a['masa_wlasna'], fat_boy=dyszel(hak, a['masa_wlasna'] + FB['m'], xl, h),
                      moto_300kg_przesuniete_do_przodu=dyszel(gorszy['hak_kg'], gorszy['dmc'], xl, h))
    res['v7']['podluznice_R2'] = rama(A['v7'])
    res['v7']['podrywanie_zaczepu_przy_wjezdzie_kg'] = zaladunek(A['v7'])
    res['rampa'] = rampa()
    res['przeswit_pod_fat_boyem_mm'] = {
        ('obecna rampa 1,73 m' if L is None else f'rampa {L / 1000:.1f} m'):
        {'prowadzony obok': przeswit(L), 'z kierowcą (zawieszenie -20 mm)': przeswit(L, 20.0)} for L in (None, 2000, 2200, 2500)}
    res['luz_za_motocyklem_mm'] = round(3305 - (FB['x_przod'] - FB['r'] + FB['dl']))
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != 'zalozenia'}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:5])
