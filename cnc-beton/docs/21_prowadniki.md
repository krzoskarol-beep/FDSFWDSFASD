# Prowadniki i obciążenia dodatkowe w wersji betonowej

Długość z łukiem wg CAD wynosi 0.360 m dla X i 0.451 m dla Y, bez końcówek.
Warianty obliczeniowe zakładają 0,5 kg/m z przewodami, całą masę obu łańcuchów
na Y i całego łańcucha X na X. Przyspieszenie wynosi 0,2 m/s² jak w mechanika.py.
Wartości wymagają zważenia wiązek i pomiaru oporu na całym skoku.

| Oś | Masa ruchoma z prowadnikiem [kg] | Sztywność [N/mm] | Częstotliwość [Hz] |
|---|---:|---:|---:|
| X | 5.190 | 93.62 | 21.38 |
| Y | 10.272 | 117.64 | 17.03 |

Przybliżenie o jednym stopniu swobody na oś pomija tłumienie, sprzężenia i bezwładność
wirników. Użyto sztywności na końcu frezu. Pełna analiza modalna pozostaje do wykonania.

## Wrażliwość na opór prowadników i luz (wąż odciągu usunięty – opcja na przyszłość)

5000 wspólnych losowań z weryfikacja.monte_carlo, ziarno 4060. Siła skrawania ograniczona
w modelu do 39.00 N. Do każdego kierunku osobno doliczono opór i m·a
w niekorzystnym kierunku. Wynik obejmuje większy z błędów osi i połowę luzu.
Scenariusze są hipotetyczne. Odsetki opisują próbki modelu, a nie niezawodność maszyny.

| Opór [N] | Dodatkowy luz [mm] | 95. percentyl błędu [mm] | W tolerancji XY |
|---:|---:|---:|---:|
| 0 | 0.00 | 0.580 | 82.2% |
| 0 | 0.05 | 0.605 | 76.0% |
| 0 | 0.10 | 0.630 | 68.9% |
| 2 | 0.00 | 0.607 | 76.4% |
| 2 | 0.05 | 0.632 | 69.6% |
| 2 | 0.10 | 0.657 | 62.2% |
| 5 | 0.00 | 0.648 | 66.8% |
| 5 | 0.05 | 0.673 | 59.9% |
| 5 | 0.10 | 0.698 | 53.2% |
| 10 | 0.00 | 0.717 | 51.5% |
| 10 | 0.05 | 0.742 | 44.4% |
| 10 | 0.10 | 0.767 | 37.7% |

Do kalibracji modelu zapisać luz przy zmianie kierunku i opór ruchu przed pracą
oraz po 100, 500 i 1000 godzinach, przed czyszczeniem i po nim. Bez tych pomiarów
nie można przypisać scenariuszy zużycia do liczby godzin ani określić wpływu pyłu.
