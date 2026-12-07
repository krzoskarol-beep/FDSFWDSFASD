"""Brakujący moduł autolevel dla grawerki do betonu (grblHAL).

Co robi, a czego nie robią gotowe narzędzia (stan sprawdzony 2026-12-03,
szczegóły w docs/03_autolevel.md):

* generuje program sondowania siatki z przesunięciem sondy X/Y względem frezu,
  dwustopniowe G38.2, zakres szukania ograniczony tak, by zacięta sonda nie
  wbiła frezu w beton, powtórny pomiar pierwszego punktu (dryft/przesunięcie);
* czyta wyniki `[PRB:...]` z logu konsoli grblHAL (lub mapę zapisaną przez ioSender);
* waliduje mapę: brakujące punkty, punkty odstające, nachylenie, zakres, powtarzalność;
* proponuje zagęszczenie siatki tam, gdzie interpolacja jest niepewna;
* kalibruje przesunięcie Z sonda–frez po wymianie narzędzia;
* koryguje Z ścieżki: interpolacja dwuliniowa bez ekstrapolacji (błąd poza mapą),
  przejazdy płasko nad maksimum mapy, ochrona przed podwójną korektą, blokada
  „sonda schowana” przed każdym M3/M4;
* weryfikuje mapę po przestawieniu ramy (kilka punktów kontrolnych).
"""

__version__ = "1.0.0"
MARKER = "ALCNC-CORRECTED"
