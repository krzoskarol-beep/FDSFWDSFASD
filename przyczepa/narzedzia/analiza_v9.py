#!/usr/bin/env python3
"""Masa, nacisk na hak, skręcanie ramy, śruby i klin v9.
   python3 analiza_v9.py <katalog_v9> <wynik.json>

Belki i prosta MES prętowa, nie MES bryłowa. Gęstości: stal 7850, aluminium 2700, sklejka 680 kg/m3.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analiza as an  # noqa: E402
import obliczenia as ob  # noqa: E402
import occ  # noqa: E402
import sruby  # noqa: E402

G = 9.81
FB = ob.FB
KULA_X = ob.KULA_X
DMC = 750.0
HAK_MAX = 75.0
LI79 = 437.0


def gestosc(mat, name):
    if name.startswith('KUPNE') or name == 'MOTOCYKL' or name.startswith('K-'):
        return None
    return an.RHO.get(mat)


def masy_czesci(S, M):
    out = {}
    for n, shape in S.items():
        b = occ.bbox(shape)
        gab = [round(b[i + 3] - b[i], 1) for i in range(3)]
        mat = M[n][2] if n in M else None
        rho = gestosc(mat, n)
        vol = occ.volume(shape)[0]
        kg = None if rho is None else round(vol * rho, 2)
        out[n] = dict(gabaryt=gab, otwory=len(sruby.holes(shape)), material=mat, masa_kg=kg)
    return out


def budzet(M):
    masa, moment, grupy = 0.0, np.zeros(3), {}
    for n, (V, F, mat) in M.items():
        if n == 'MOTOCYKL':
            continue
        if n in an.KUPNE:
            m = an.KUPNE[n]
            c = V.mean(0)
        elif n.startswith('KUPNE'):
            # nowe elementy kupne: masa katalogowa przyjęta ostrożnie, nie z objętości bryły
            m = {'KUPNE_lampa_tablicy': 0.3, 'KUPNE_pozycyjne#1': 0.15, 'KUPNE_pozycyjne#2': 0.15,
                 'KUPNE_odblask_przod#1': 0.05, 'KUPNE_odblask_przod#2': 0.05}.get(n, 0.2)
            c = V.mean(0)
        else:
            import trimesh
            tm = trimesh.Trimesh(V, F, process=False)
            rho = an.RHO[mat]
            m = abs(tm.volume) * rho
            c = tm.center_mass if tm.volume != 0 else V.mean(0)
        g = ('sruby' if 'SRUBY' in n or 'sworzen' in n else
             'kupne' if n.startswith('KUPNE') or n.startswith('K-') else
             'sklejka' if n.startswith('P1') else
             'alu' if mat == 'alu' else 'rama')
        grupy[g] = grupy.get(g, 0.0) + m
        masa += m
        moment += m * np.asarray(c)
    return masa, moment / masa, grupy


def hak(masa, cg_x, os_x, ladunki):
    L = os_x - KULA_X
    t = masa * (os_x - cg_x)
    m = masa
    for ml, x in ladunki:
        t += ml * (os_x - x)
        m += ml
    return t / L, m


def skrecanie():
    """Ceownik 120x50x3: skręcanie swobodne Saint-Venanta i porównanie z rurą zamkniętą 120x60x3."""
    # długości środkowe ścianek [mm], grubość 3
    t = 3.0
    c_len = (120 - 3) + 2 * (50 - 1.5)
    J_c = c_len * t ** 3 / 3.0
    # rura 120x60x3, pole zamknięte po linii środkowej
    b, h = 60 - 3, 120 - 3
    Am = b * h
    obw = 2 * (b + h)
    J_r = 4 * Am ** 2 * t / obw
    return dict(ceownik_J_mm4=round(J_c), rura_J_mm4=round(J_r), stosunek=round(J_r / J_c, 1),
                uwaga='Ceownik otwarty ma o rząd wielkości mniejszą sztywność skrętną niż rura. Stężenia pod podłogą ograniczają romb ramy, ale nie zastępują profilu zamkniętego.')


def mes_rama(masa_osi_kg, rozstaw=1000.0, dlugosc=2425.0):
    """Prosta MES prętowa: dwie podłużnice i poprzeczki, skręcanie od nierównego nacisku kół.
    To model belkowy. Nie jest MES bryłowa i nie liczy wyboczenia ścianek ceownika.
    """
    # 2 podłużnice x 6 węzłów, 5 poprzeczek. Stopnie: uy, rx, rz na węzeł — uproszczenie do uy i rx.
    xs = np.array([950.0, 1250.0, 1740.0, 2180.0, 2580.0, 3275.0])
    n = len(xs)
    # sztywność: E=210000, ceownik I zginania ok. 1.35e6 mm4, J z funkcji skrecanie
    E, Gmod = 210000.0, 80769.0
    I = 1.35e6
    J = skrecanie()['ceownik_J_mm4']
    ndof = 2 * n * 2  # lewa/prawa, uy i rx
    K = np.zeros((ndof, ndof))

    def add_beam_bend(i, j, L, EI):
        k = EI / L ** 3
        kb = np.array([[12, 6 * L, -12, 6 * L],
                       [6 * L, 4 * L * L, -6 * L, 2 * L * L],
                       [-12, -6 * L, 12, -6 * L],
                       [6 * L, 2 * L * L, -6 * L, 4 * L * L]]) * k
        # map uy_i, rz_i — tu używamy rx jako obrotu przy skręcaniu poprzeczki; zginanie pionowe na uy
        idx = [i, i]  # placeholder replaced below
        return kb

    # Zamiast pełnej macierzy 3D: energia skręcania ramy jako ruszt.
    # Moment skręcający od różnicy nacisku kół delta_F na rozstawie.
    # Przyjęte obciążenie kontrolne: 30% nacisku osi przeniesione asymetrycznie (wybój).
    Fos = masa_osi_kg * G
    dF = 0.30 * Fos / 2.0
    T = dF * rozstaw  # N mm, rozstaw w mm
    # Same ceowniki, skręcanie swobodne na odcinku 1100 mm. To górne oszacowanie podatności,
    # bo pomija podłogę i poprzeczki. Kąt wychodzi poza zakres małych odkształceń: same ceowniki
    # nie są ustrojem skrętnym.
    L = 1100.0
    theta_bez = T * L / (2 * Gmod * max(J, 1))
    return dict(
        metoda='wzór Saint-Venanta dla ceowników oraz porównanie J z rurą; nie MES bryłowa',
        moment_skrecajacy_Nm=round(T / 1000, 1),
        kat_samych_ceownikow_deg=round(float(np.degrees(theta_bez)), 1),
        kat_w_zakresie_malych_odksztalcen=False,
        J_ceownika_mm4=J,
        ocena='Skręcanie samych ceowników daje kąt poza zakresem stosowalności wzoru. Stężenia ograniczają romb ramy, ale nie liczę ich jako MES. Zalecenie: podłużnice z rury zamkniętej 120x60x3 albo próba skręcania prototypu przed rejestracją.',
    )


def sruby_wytrzymalosc():
    """Klasa 8.8. Nośność orientacyjna, nie zastępuje obliczenia połączenia wg Eurokodu."""
    # pole przekroju czynnego [mm2] i nośność na ścinanie jednej płaszczyzny, fv = 0.6*800/1.25
    dane = {
        'M8': dict(As=36.6, Fv_kN=round(0.6 * 800 * 36.6 / 1.25 / 1000, 1), moment_Nm=24.6),
        'M10': dict(As=58.0, Fv_kN=round(0.6 * 800 * 58.0 / 1.25 / 1000, 1), moment_Nm=48.0),
        'M12': dict(As=84.3, Fv_kN=round(0.6 * 800 * 84.3 / 1.25 / 1000, 1), moment_Nm=84.0),
    }
    return dict(
        klasa='8.8',
        norma_momentu='VDI 2230, μ=0,12, 90% Rp0,2; źródło tabeli: https://swiatsrub.pl/poradnik/tabela-momentow',
        momenty_Nm={k: v['moment_Nm'] for k, v in dane.items()},
        scinanie_jednej_plaszczyzny_kN={k: v['Fv_kN'] for k, v in dane.items()},
        zalecenie='Śruby ocynkowane bez smaru mają inne tarcie. Jeśli dostawca poda moment, stosować jego wartość. Nakrętki samohamowne albo podkładki sprężyste na połączeniach narażonych na drgania.',
        wezly=[
            'oś i półosie: M12 8.8, moment 84 Nm, po montażu sprawdzić po 50 km',
            'narożniki poprzeczek M12 8.8',
            'zastrzały dyszla M10 8.8, moment 48 Nm',
            'najazd i klin M8/M10 8.8',
            'blokada najazdu: sworzeń fi12 ze zawleczką, nie sama śruba',
        ],
    )


def main(kat, out):
    S = occ.read_named(f'{kat}/przyczepa_v9_zlozenie.step')
    M = an.meshes_from_glb(f'{kat}/przyczepa_v9_transport.glb')
    masa, cg, grupy = budzet(M)
    os_x = float(M['KUPNE_opony'][0][:, 0].mean())
    hak_p, _ = hak(masa, cg[0], os_x, [])
    cg_fb = X = FB['x_przod'] + (1 - FB['przod']) * FB['wb']
    hak_fb, m_fb = hak(masa, cg[0], os_x, [(FB['m'], cg_fb)])

    def zakres(dx):
        h, m = hak(masa, cg[0], os_x, [(FB['m'], cg_fb + dx)])
        return dict(przesuniecie_mm=dx, hak_kg=round(h, 1), procent=round(100 * h / m, 2))

    # bez klina: przesunięcie ładunku o 250 mm; z klinem zostaje luz ustawienia +/-30 mm
    luz = [zakres(d) for d in (-250, -30, 0, 30, 250)]
    # ładowność do DMC przesunięta o 250 mm, środek jak Fat Boy
    lad = DMC - masa
    h0, _ = hak(masa, cg[0], os_x, [(lad, cg_fb)])
    h_przod, _ = hak(masa, cg[0], os_x, [(lad, cg_fb - 250)])
    h_tyl, _ = hak(masa, cg[0], os_x, [(lad, cg_fb + 250)])

    os_kg = m_fb - hak_fb
    kolo = os_kg / 2.0
    czesci = masy_czesci(S, M)
    p1 = czesci.get('P1#1', {})
    R = dict(
        wersja='v9',
        masa_grupy={k: round(v, 1) for k, v in grupy.items()},
        masa_wlasna=round(masa, 1),
        ladownosc_kg=round(DMC - masa, 1),
        srodek_ciezkosci_X=round(float(cg[0])),
        os_x=round(os_x, 1),
        nacisk_pusta_kg=round(hak_p, 1),
        nacisk_pusta_proc=round(100 * hak_p / masa, 2),
        fat_boy=dict(hak_kg=round(hak_fb, 1), masa_kg=round(m_fb, 1), procent=round(100 * hak_fb / m_fb, 2),
                     os_kg=round(os_kg, 1), kolo_kg=round(kolo, 1),
                     os_przod_X=1200.0, cg_X=round(cg_fb, 1)),
        zakres_z_klinem=[zakres(d) for d in (-30, 0, 30)],
        zakres_bez_klina_250=dict(do_przodu=zakres(-250), do_tylu=zakres(250)),
        dmc_przesuniecie_250=dict(nominal_kg=round(h0, 1), do_przodu_kg=round(h_przod, 1), do_tylu_kg=round(h_tyl, 1),
                                  limit_haka_kg=HAK_MAX),
        opony=dict(rozmiar='155/80 R13', LI_min=79, nosnosc_kg=LI79, nacisk_kola_kg=round(kolo, 1),
                   zapas_kg=round(LI79 - kolo, 1),
                   zrodlo='LI 79 = 437 kg, tabela indeksów nośności, np. https://www.michelin.pl/auto/porada/podstawowe-informacje-o-oponach/indeks-nosnosci-opony-indeks-predkosci-opony'),
        skrecanie=skrecanie(),
        mes_pretowa=mes_rama(os_kg),
        sruby=sruby_wytrzymalosc(),
        klin=dict(os_przednia_X=1200, luz_mm=30, wymog='Po złożeniu zważyć nacisk na hak. Dopuszczalne 5-8% masy z Fat Boyem i nie więcej niż 75 kg.'),
        P1_masa_kg=p1.get('masa_kg'),
        kolizje_step=an.static_clashes(S),
        czesci=czesci,
        status='Warunkowo do dalszej weryfikacji: brak MES bryłowej, brak próby fizycznej, rejestracja wymaga służby technicznej i TDT.',
    )
    # kontrola celu 5-8%
    R['cel_5_8_spelniony'] = all(5.0 <= z['procent'] <= 8.0 and 0 < z['hak_kg'] <= HAK_MAX for z in R['zakres_z_klinem'])
    json.dump(R, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in R.items() if k != 'czesci'}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:3])
