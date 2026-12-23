#!/usr/bin/env python3
"""Realny koszt budowy przyczepy v7 (Polska, ceny brutto, grudzień 2026).  python3 koszt_realny.py <katalog_wyników>

min   - najtańsze oferty, otwory w profilach wiercisz sam, malowanie zamiast cynku,
real  - zakupy w 2-3 sklepach, profile z otworami z lasera, cynk ogniowy,
max   - detal, wszystko zlecone, markowe części.
Ilości z v7/przyczepa_v7_zlozenie.step. "szac." = brak oferty na dokładnie ten wymiar, cena z podobnego wyrobu.
"""
import csv
import os
import sys

DATA = '23.12.2026'
P = [  # (grupa, pozycja, ilość, min, real, max, źródło)
    ('Stal', 'Ceownik 120x50x3 (R2, R3, R4)', '7 m', 260, 315, 420, 'szac. z atreon.pl 120x50x4: 324-394 zł / 6 m'),
    ('Stal', 'Ceownik 80x40x3 (R5)', '8 m', 168, 185, 240, 'gab-steel.pl 21,00 zł/m; bat.pl 21,90; centrobud.pl 22,90; Allegro 29,98'),
    ('Stal', 'Profil 100x80x4 (dyszel)', '2 m', 200, 320, 447, 'atreon.pl 447,14 zł / 6 m; mizopol.pl 945 zł / 6 m w odcinkach'),
    ('Stal', 'Profil 60x40x2 (rampa, belka świateł)', '2 x 6 m', 130, 165, 220, 'szac. z e-metalzbyt.pl 60x40x3 3 m = 45,12 zł'),
    ('Stal', 'Profile 60x60x4 i 40x40x4', '0,35 + 0,35 m', 30, 50, 80, 'szac., odcinki'),
    ('Stal', 'Kątowniki 100x100, 100x50, 80x80, 50x50', '1,1 + 1,2 + 0,2 + 2,6 m', 150, 250, 360, 'metallco.pl 100x100x10 95,03 zł/m; reszta szac.'),
    ('Stal', 'Płaskowniki 50x5 i 50x10', '3,6 + 0,6 m', 50, 75, 110, 'szac.'),
    ('Stal', 'Blacha 6 i 8 mm z odpadem', '47 kg netto, ok. 63 kg', 320, 400, 500, 'szac. 5-8 zł/kg'),
    ('Stal', 'Siatka cięto-ciągniona (rampa)', '1,1 m2', 160, 260, 480, 'Allegro arkusz 1250x2500 399 zł; 150-250 zł/m2'),
    ('Stal', 'Sworzeń fi20 S355, tuleje, sworznie fi12, zawleczki', 'kpl.', 40, 75, 130, 'szac.'),
    ('Laser', 'Wycięcie 30 blach', '28,9 m cięcia', 300, 430, 620, 'ilaser.site 5-6 mm 10-14 zł/m; techno-weld.pl 5 mm 8-12 zł/m netto'),
    ('Laser', 'Otwory i cięcie profili (ok. 330 otworów)', '3 przekroje (max: 4)', 0, 1845, 2460, 'ciecielaser.pl 500 zł netto za jeden rodzaj profilu; min = wiercisz sam'),
    ('Podwozie', 'Półosie skrętne 750 kg', 'para', 630, 700, 950, 'sklep.kubix.pl 2 x 350 zł (oferta sprzed ok. 2 lat, sprawdź)'),
    ('Podwozie', 'Koła 155/80 R13 4x100', '2 szt.', 460, 555, 920, 'otomoto 230 zł/szt.; unitrailer.pl komplet 553,70 zł; protrailer24 461,15 zł/szt.'),
    ('Podwozie', 'Zaczep kulowy AL-KO AK7 kwadrat 60', '1 szt.', 52, 75, 120, 'unifarmer.pl 67,19 zł'),
    ('Podwozie', 'Koło podporowe z obejmą', '1 szt.', 100, 154, 270, 'WilTec 153,99 zł'),
    ('Podwozie', 'Błotniki 13 cali', '2 szt.', 72, 95, 192, 'unitrailer 35,99; AL-KO 46,69; 725/230 95,99 zł/szt.'),
    ('Zabudowa', 'Sklejka antypoślizgowa 18 mm 1250x2500', '1 arkusz', 340, 370, 460, 'sklejki24.pl i drewno24.pl 370 zł'),
    ('Zabudowa', 'Ucha mocujące', '10 szt.', 60, 110, 200, 'szac.'),
    ('Światła', 'Lampy tylne, obrysowe, odblaski', 'kpl.', 135, 260, 490, 'wycena trapu S5 z 19.12.2026 + obrysowe szac.'),
    ('Światła', 'Wiązka z wtyczką', 'kpl.', 50, 100, 160, 'szac.'),
    ('Śruby', '331 śrub M8-M16 kl. 8.8 z nakrętkami i podkładkami', 'ok. 21 kg', 310, 390, 600, 'na kg: awamet.pl M10 11,62-12,80 zł/kg, sklepmetalzbyt.pl M12 15,95 zł/kg; olmet24.pl M12x35 100 szt. 91,14 zł; nakrętki i podkładki częściowo szac.'),
    ('Ochrona', 'Cynk ogniowy (min: farba)', 'ok. 200 kg', 250, 1300, 1970, 'arf.pl 3-8 zł/kg netto; min = podkład i farba'),
    ('Inne', 'Wiertła, tarcze, chemia', '', 60, 130, 250, 'szac.'),
    ('Inne', 'Transport', '', 100, 300, 500, 'szac.'),
]
REJ = (2500, 4500, 7000, 'badanie, dopuszczenie jednostkowe TDT, tablice: unitrailer.pl 2500-3500 zł; blyss.pl 5000-7000 zł '
       '(oba źródła to producenci przyczep; potwierdź w TDT)')


# Wariant garażowy: laser tylko na blachy o trudnym kształcie (N1, G1, KL1, S1, T3, T4, T6), reszta cięta szlifierką
# i wiercona na wiertarce stołowej, bez cynku. Zamienniki kolumn min/real/max:
GARAZ = {
    'Wycięcie 30 blach': ('Laser: tylko blachy o trudnym kształcie', '19 blach', 200, 300, 420),
    'Otwory i cięcie profili (ok. 330 otworów)': ('Wiercenie profili na wiertarce stołowej', 'własna praca', 0, 0, 0),
    'Cynk ogniowy (min: farba)': ('Podkład i farba', 'kpl.', 200, 300, 400),
    'Wiertła, tarcze, chemia': ('Wiertła HSS-Co, tarcze, chłodziwo', 'więcej wiercenia', 120, 200, 300),
}


def garaz():
    return [(p[0], *GARAZ[p[1]], p[6] if p[1] not in GARAZ else 'wariant garażowy') if p[1] in GARAZ else p for p in P]


def main(out):
    s = [sum(p[i] for p in P) for i in (3, 4, 5)]
    r = [s[i] + REJ[i] for i in range(3)]
    g = {}
    for p in P:
        v = g.setdefault(p[0], [0, 0, 0])
        for k in range(3):
            v[k] += p[3 + k]
    with open(os.path.join(out, 'koszt_v7.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(['grupa', 'pozycja', 'ilość', 'min zł', 'realnie zł', 'max zł', f'źródło ({DATA})'])
        w.writerows(P)
        w.writerow(['RAZEM budowa', '', '', *s, ''])
        w.writerow(['Rejestracja SAM', '', '', *REJ])
        w.writerow(['RAZEM', '', '', *r, ''])
    L = [f'# Przyczepa v7: realny koszt (brutto, {DATA})', '',
         f'**Realnie ok. {r[1]} zł**: budowa {s[1]} zł + rejestracja {REJ[1]} zł. Zakres {r[0]}-{r[2]} zł. Bez Twojej robocizny.', '',
         '| Grupa | min | realnie | max |', '|---|---:|---:|---:|']
    L += [f'| {k} | {v[0]} | {v[1]} | {v[2]} |' for k, v in g.items()]
    L += [f'| **Budowa razem** | {s[0]} | **{s[1]}** | {s[2]} |', f'| Rejestracja SAM | {REJ[0]} | {REJ[1]} | {REJ[2]} |',
          f'| **Razem** | {r[0]} | **{r[1]}** | {r[2]} |', '', f'Rejestracja: {REJ[3]}. Wartość „realnie” to środek zakresu.', '',
          '## Pozycje', '', '| Pozycja | Ilość | min | realnie | max | Źródło |', '|---|---|---:|---:|---:|---|']
    L += [f'| {p[1]} | {p[2]} | {p[3]} | {p[4]} | {p[5]} | {p[6]} |' for p in P]
    q = [sum(x[i] for x in garaz()) for i in (3, 4, 5)]
    L += ['', '## Wariant garażowy', '', 'Laser tylko na blachy o trudnym kształcie, reszta cięta i wiercona samemu, farba zamiast cynku.', '',
          '| | min | realnie | max |', '|---|---:|---:|---:|', f'| Budowa | {q[0]} | **{q[1]}** | {q[2]} |',
          f'| Z rejestracją SAM | {q[0] + REJ[0]} | **{q[1] + REJ[1]}** | {q[2] + REJ[2]} |']
    gg = {}
    for x in garaz():
        v = gg.setdefault(x[0], [0, 0, 0])
        for k in range(3):
            v[k] += x[3 + k]
    print('GARAZ', q, gg)
    L += ['', '## Porównanie', '', 'Gotowa przyczepa na 1 motocykl z homologacją i najazdem 1,5 m (UNITRAILER MOTO 1, DMC 750 kg): '
          '3749-3849 zł + 120 zł rejestracji.', '', '„szac.” = brak oferty na dokładnie ten wymiar. Przed zakupem weź wycenę z hurtowni i lasera.']
    open(os.path.join(out, 'koszt_v7.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print(s, r, g)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'wyniki')
