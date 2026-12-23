#!/usr/bin/env python3
"""Koszt przyczepy v8 z konkretnych ofert (brutto, sprawdzone 23.12.2026).  python3 koszt_v8.py wyniki
Zero lasera, cięcie szlifierką i wiercenie samemu, farba zamiast cynku. Bez dostaw i bez rejestracji."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from koszt_oferty import O, P as P7, S  # noqa: E402

STAL = [
    ('Ceownik 120x50x3: 6 m + 3 m (R2, R3, R4)', 9, 33.21, O, 'hutniczy.pl'),
    ('Ceownik 80x40x3 (R5: 5 x 894 mm), m', 5, 21.00, O, 'gab-steel.pl'),
    ('Profil 100x80x4, odcinek 2 m (dyszel D1, 1750 mm)', 1, 161.46, O, 'Allegro'),
    ('Profil 60x40x2 (S2: 410 i 529 mm), m', 1, 16.43, O, 'gab-steel.pl'),
    ('Profil 60x60x4, 1 m (D2, 340 mm)', 1, 46.87, O, 'e-metalzbyt.pl'),
    ('Profil 40x40x4, 1 m (D3, 2 x 160 mm)', 1, 20.00, O, 'stawex.com.pl, zł/m'),
    ('Kątownik 100x50x6, 1 m (K1: 12 x 73 mm)', 1, 55.30, O, 'Allegro'),
    ('Kątownik 50x50x5, 3 m (K2, KL3, KL4, B2)', 1, 95.85, O, 'e-metalzbyt.pl'),
    ('Kątownik 200x100x10, 0,42 m (W6)', 0.42, 1095.63 / 6, S, 'atreon.pl 1095,63 zł / 6 m; odcinka nie znalazłem'),
    ('Płaskownik 150x6: 2 m + 2 m + 1 m (G1, KL1, KL2, B1, S1, S3)', 1, 100 + 100 + 54.0, O, 'Allegro, Centrum Stali Łuków'),
    ('Formatka 6x200x500 (N1)', 2, 54.60, O, 'Allegro; cena z lipca, sprawdź'),
    ('Płaskownik 50x10, 1 m (N2: 4 x 140 mm)', 1, 36.00, O, 'Allegro; starsza cena, sprawdź'),
]
ZMIANA = {'Uchwyt mocowania ładunku 2 t': 6}
P = [('Stal', *p) for p in STAL]
for p in P7:
    if p[0] in ('Stal', 'Laser'):
        continue
    if p[0] == 'Śruby':
        p = ('Śruby', 'Komplet 203 śrub', 1, round(388 * 203 / 331), S,
             'proporcjonalnie do v7 (331 szt. = 388 zł)')
    elif p[1] in ZMIANA:
        p = (*p[:2], ZMIANA[p[1]], *p[3:])
    P.append(p)
NAJAZDY = [
    ('A. Bezpieczniej: szyna Acebikes Ramp Pro 2230x280, 680 kg, 12 kg + chodnik 340 kg', 1209.69 + 249.90, 'zibimoto.com (na zamówienie) + Allegro'),
    ('B. Taniej, na styk: dwie szyny po 340 kg, ok. 7 kg każda', 2 * 249.90, 'Allegro; Fat Boy waży 317 kg, więc tylko prowadzony, bez kierowcy'),
]
BRAK = ['uchwyt tablicy rejestracyjnej', 'tarcze do cięcia', 'dostawy (przy stali w odcinkach mogą być spore, najtaniej odbiór w lokalnym składzie)', 'rejestracja']


def main(out):
    g, L = {}, []
    for gr, n, q, c, r, z in P:
        k = round(q * c, 2)
        g[gr] = round(g.get(gr, 0) + k, 2)
        L.append(f'| {gr} | {n} | {q} | {c:.2f} | {k:.2f} | {r} | {z} |')
    s, o = sum(g.values()), sum(round(p[2] * p[3], 2) for p in P if p[4] == O)
    s7 = sum(round(p[2] * p[3], 2) for p in P7)
    osz = 2 * (230 - 75) + g['Wiertła']
    H = ['# Przyczepa v8: koszt z konkretnych ofert (23.12.2026)', '',
         f'**Sama przyczepa {s:.0f} zł brutto**, z tego {o:.0f} zł wprost z ofert. Wersja v7 z ciężką rampą na stałe: {s7:.0f} zł.', '',
         f'Z używanymi kołami (ok. 75 zł/szt.) i własnymi wiertłami: ok. **{round((s - osz) / 10) * 10:.0f} zł**.', '',
         '## Najazdy (do doliczenia)', '', '| Wariant | Najazdy | Razem z przyczepą | Źródło |', '|---|---:|---:|---|'] + [
         f'| {n} | {k:.2f} | **{s + k:.0f}** | {z} |' for n, k, z in NAJAZDY] + ['', '## Przyczepa', '',
         '| Grupa | zł |', '|---|---:|'] + [f'| {k} | {v:.2f} |' for k, v in g.items()] + ['', '## Pozycje', '',
         '| Grupa | Pozycja | Ilość | Cena jedn. | Razem | Rodzaj | Źródło |', '|---|---|---:|---:|---:|---|---|'] + L
    H += ['', '## Nie wliczone', ''] + [f'- {b}' for b in BRAK]
    open(f'{out}/koszt_v8.md', 'w', encoding='utf-8').write('\n'.join(H) + '\n')
    print([round(s + k) for _, k, _ in NAJAZDY], round(s, 2), round(o, 2), round(s7, 2), round(s - osz), g)


if __name__ == '__main__':
    main(sys.argv[1])
