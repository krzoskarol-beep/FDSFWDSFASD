#!/usr/bin/env python3
"""Koszt przyczepy v7 z konkretnych ofert (brutto, sprawdzone 23.12.2026).  python3 koszt_oferty.py wyniki
Wariant: laser tylko na 19 blach, reszta wiercona samemu, farba zamiast cynku. Bez dostaw i bez rejestracji.
Zastąpił koszt_realny.py, który miał dużo szacunków i błędnie podane kątowniki (jest L200x100x10 i L150x100x10)."""
import sys
O = 'oferta'
S = 'przeliczenie z oferty'
P = [  # grupa, pozycja, ilość, cena jedn., rodzaj, źródło / uwaga
    ('Stal', 'Ceownik 120x50x3: 6 m + 3 m (R2, R3, R4)', 9, 33.21, O, 'hutniczy.pl, zł/m (pełna długość lub połowa)'),
    ('Stal', 'Ceownik 80x40x3 (R5), m', 8, 21.00, O, 'gab-steel.pl, cięcie gratis'),
    ('Stal', 'Profil 100x80x4, odcinek 2 m (dyszel)', 1, 161.46, O, 'Allegro'),
    ('Stal', 'Profil 60x40x2 (rampa, S2), m', 8, 16.43, O, 'gab-steel.pl, cięcie gratis'),
    ('Stal', 'Kątownik 100x50x6: 1 m + 0,5 m (K1)', 1, 55.30 + 27.70, O, 'Allegro'),
    ('Stal', 'Kątownik 50x50x5, 3 m (K2, KL3, KL4, B2)', 1, 95.85, O, 'e-metalzbyt.pl'),
    ('Stal', 'Kątownik 150x100x10, 1,5 m (W7, także T5)', 1, 216.00, O, 'Allegro / taniomania.pl'),
    ('Stal', 'Kątownik 200x100x10, 0,42 m (W6)', 0.42, 1095.63 / 6, S, 'atreon.pl 1095,63 zł / 6 m; odcinka nie znalazłem'),
    ('Stal', 'Płaskownik 50x5 (T2), m', 4, 12.69, O, 'gab-steel.pl, cięcie gratis'),
    ('Stal', 'Blacha 6 mm 1000x2000 (wszystkie blachy; KL1 z 6 zamiast 8 mm)', 1, 475.52, O, 'marketstal.pl'),
    ('Stal', 'Siatka cięto-ciągniona 1000x2000', 1, 200 * 1.23, O, 'OLX CL-MET 200 zł netto, blacha 1,5 mm: potwierdź nośność'),
    ('Podwozie', 'Półoś skrętna 750 kg', 2, 350.00, O, 'sklep.kubix.pl; sklep prosi o potwierdzenie ceny i nośności'),
    ('Podwozie', 'Koło 155/80 R13 4x100 nowe', 2, 230.00, O, 'otomoto.pl'),
    ('Podwozie', 'Zaczep AL-KO AK7 kwadrat 60', 1, 67.19, O, 'unifarmer.pl'),
    ('Podwozie', 'Koło podporowe z obejmą', 1, 81.99, O, 'unifarmer.pl'),
    ('Podwozie', 'Błotnik 13 cali', 2, 35.99, O, 'Unitrailer / Ceneo'),
    ('Podłoga', 'Sklejka antypoślizgowa 18 mm 1250x2500', 1, 370.00, O, 'sklejki24.pl'),
    ('Podłoga', 'Uchwyt mocowania ładunku 2 t', 10, 5.89, O, 'rolkidonaczep.pl'),
    ('Światła', 'Lampy tylne + wiązka 7,5 m + wtyczka, homologacja', 1, 105.28, O, 'sklep.webtruck.pl'),
    ('Światła', 'Obrysówka biała FT-001B', 2, 9.99, O, 'bmefekt.pl'),
    ('Światła', 'Odblask boczny pomarańczowy', 2, 2.14, O, 'unitrailer.pl'),
    ('Światła', 'Trójkąty odblaskowe, para', 1, 5.90, O, 'Allegro Wital (19.12.2026)'),
    ('Śruby', 'Komplet 331 śrub z nakrętkami i podkładkami', 1, 388.00, S, 'ceny na kg i za setkę; nakrętki i podkładki częściowo szacunek'),
    ('Laser', 'Cięcie 19 blach, m', 20.3, 12 * 1.23, S, 'ilaser.site 10-14 zł/m netto dla 5-6 mm, przyjęty środek'),
    ('Farba', 'Podkład epoksydowy Almadur 5 l', 1, 196.80, O, 'global-rk.pl'),
    ('Farba', 'Emalia KE30', 2, 54.50, O, 'mojefarby.pl'),
    ('Wiertła', 'HSS-Co fi13', 3, 29.99, O, 'Allegro'),
    ('Wiertła', 'HSS-Co fi11', 2, 30.90, O, 'narzedziaokazje.pl'),
    ('Wiertła', 'HSS-Co fi9', 2, 20.00, O, 'narzedziaokazje.pl'),
]
BRAK = ['profil 60x60x4, 0,35 m', 'profil 40x40x4, 0,35 m', 'płaskownik 50x10, 0,6 m', 'pręt fi20 S355 0,56 m, tuleje fi30/21, sworznie fi12',
        'uchwyt tablicy rejestracyjnej', 'tarcze do cięcia', 'dostawy', 'rejestracja (cena urzędowa niepotwierdzona)']


def main(out):
    g, L = {}, []
    for gr, n, q, c, r, z in P:
        k = round(q * c, 2)
        g[gr] = round(g.get(gr, 0) + k, 2)
        L.append(f'| {gr} | {n} | {q} | {c:.2f} | {k:.2f} | {r} | {z} |')
    s = sum(g.values())
    o = sum(round(p[2] * p[3], 2) for p in P if p[4] == O)
    H = ['# Przyczepa v7: koszt z konkretnych ofert (23.12.2026)', '', f'**Razem {s:.0f} zł brutto**, z tego {o:.0f} zł wprost z ofert.', '',
         '| Grupa | zł |', '|---|---:|'] + [f'| {k} | {v:.2f} |' for k, v in g.items()] + ['', '## Pozycje', '',
         '| Grupa | Pozycja | Ilość | Cena jedn. | Razem | Rodzaj | Źródło |', '|---|---|---:|---:|---:|---|---|'] + L
    H += ['', '## Bez ceny (nie wliczone)', ''] + [f'- {b}' for b in BRAK]
    open(f'{out}/koszt_oferty.md', 'w', encoding='utf-8').write('\n'.join(H) + '\n')
    print(round(s, 2), round(o, 2), g)


if __name__ == '__main__':
    main(sys.argv[1])
