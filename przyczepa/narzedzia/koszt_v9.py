#!/usr/bin/env python3
"""Koszt v9. Ceny v8 zostają tam, gdzie było źródło. Nowe pozycje bez źródła: do wyceny.
   python3 koszt_v9.py wyniki
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from koszt_v8 import P as P8, BRAK as BRAK8  # noqa: E402

NOWE = [
    ('Stal', 'Płaskownik 40x5, 4 stężenia po ok. 1,1 m', 5, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Stal', 'Profil 40x40x3, 2 podpory tylne', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Stal', 'Jarzmo i sworzeń fi12 blokady najazdu', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Stal', 'Klocek klina tylnego przedniego koła', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Wyposażenie', 'Uchwyt tablicy rejestracyjnej', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Światła', 'Lampa oświetlenia tablicy rejestracyjnej, znak homologacji', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Światła', 'Światła pozycyjne przednie białe, para, szerokość > 1,6 m', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Światła', 'Odblaski przednie białe, para', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Elektryka', 'Wtyczka 7 pin ISO 1724; adapter jeśli auto ma 13 pin', 1, None, 'do wyceny', 'brak sprawdzonej oferty'),
    ('Opony', 'Dopłata albo potwierdzenie LI min. 79 przy 155/80 R13', 2, None, 'do wyceny', 'oferta v8 nie podaje indeksu'),
]
BRAK = [b for b in BRAK8 if b != 'uchwyt tablicy rejestracyjnej'] + [
    'pozycje do wyceny z tabeli powyżej',
    'badanie w służbie technicznej i świadectwo TDT',
]


def main(out):
    g, L = {}, []
    for gr, n, q, c, r, z in P8:
        k = round(q * c, 2)
        g[gr] = round(g.get(gr, 0) + k, 2)
        L.append(f'| {gr} | {n} | {q} | {c:.2f} | {k:.2f} | {r} | {z} |')
    for gr, n, q, c, r, z in NOWE:
        L.append(f'| {gr} | {n} | {q} | — | — | {r} | {z} |')
    s = sum(g.values())
    H = ['# Przyczepa v9: koszt', '',
         f'**Suma pozycji z ceną źródłową: {s:.0f} zł brutto.** To koszt v8. Nowe części v9 są oznaczone „do wyceny” i nie wchodzą do sumy.',
         '',
         '| Grupa | Pozycja | Ilość | Cena jedn. | Razem | Rodzaj | Źródło |',
         '|---|---|---:|---:|---:|---|---|'] + L
    H += ['', '## Nie wliczone', ''] + [f'- {b}' for b in BRAK]
    open(f'{out}/koszt_v9.md', 'w', encoding='utf-8').write('\n'.join(H) + '\n')
    print(round(s, 2), 'pozycji do wyceny', len(NOWE))


if __name__ == '__main__':
    main(sys.argv[1])
