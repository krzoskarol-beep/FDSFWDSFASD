"""Analiza wrażliwości. Uruchom z cnc-beton przez python calc/prowadniki.py."""
import math
import numpy as np
import weryfikacja as W


def raport():
    g = W.GE
    lx, ly = [(l + math.pi * g.PROW_R) / 1000 for l in (g.PROW_X_L, g.PROW_Y_L)]
    baza = W.ocena()
    sym = W.monte_carlo(n=5000, seed=4060, f_max=W.f_dop_pracy())
    print("# Prowadniki i obciążenia dodatkowe w wersji betonowej\n")
    print(f"Długość z łukiem wg CAD wynosi {lx:.3f} m dla X i {ly:.3f} m dla Y, bez końcówek.")
    print("Warianty obliczeniowe zakładają 0,5 kg/m z przewodami, całą masę obu łańcuchów")
    print("na Y i całego łańcucha X na X. Przyspieszenie wynosi 0,2 m/s² jak w mechanika.py.")
    print("Wartości wymagają zważenia wiązek i pomiaru oporu na całym skoku.\n")
    print("| Oś | Masa ruchoma z prowadnikiem [kg] | Sztywność [N/mm] | Częstotliwość [Hz] |")
    print("|---|---:|---:|---:|")
    masy = {"X": 1.7 + 0.36 + 1.6 + 0.6 + 0.15 + 0.6 + lx * 0.5,
            "Y": W.M.masy()[1] + (lx + ly) * 0.5}
    for os, m in masy.items():
        k = baza["k" + os.lower()]
        print(f"| {os} | {m:.3f} | {k:.2f} | {math.sqrt(k * 1000 / m) / (2 * math.pi):.2f} |")
    print("\nPrzybliżenie o jednym stopniu swobody na oś pomija tłumienie, sprzężenia i bezwładność")
    print("wirników. Użyto sztywności na końcu frezu. Pełna analiza modalna pozostaje do wykonania.\n")
    print("## Wrażliwość na opór prowadników i luz (wąż odciągu usunięty – opcja na przyszłość)\n")
    print("5000 wspólnych losowań z weryfikacja.monte_carlo, ziarno 4060. Siła skrawania ograniczona")
    print(f"w modelu do {W.f_dop_pracy():.2f} N. Do każdego kierunku osobno doliczono opór i m·a")
    print("w niekorzystnym kierunku. Wynik obejmuje większy z błędów osi i połowę luzu.")
    print("Scenariusze są hipotetyczne. Odsetki opisują próbki modelu, a nie niezawodność maszyny.\n")
    print("| Opór [N] | Dodatkowy luz [mm] | 95. percentyl błędu [mm] | W tolerancji XY |")
    print("|---:|---:|---:|---:|")
    for opor in (0, 2, 5, 10):
        for luz in (0, 0.05, 0.10):
            b = np.maximum.reduce([sym["d"+o] * (1 + (opor + m * 0.2) / sym["F"])
                                   + (sym["luz"+o] + luz) / 2 for o, m in masy.items()])
            print(f"| {opor} | {luz:.2f} | {np.percentile(b, 95):.3f} | {100*np.mean(b <= W.P.TOL_BOK):.1f}% |")
    print("\nDo kalibracji modelu zapisać luz przy zmianie kierunku i opór ruchu przed pracą")
    print("oraz po 100, 500 i 1000 godzinach, przed czyszczeniem i po nim. Bez tych pomiarów")
    print("nie można przypisać scenariuszy zużycia do liczby godzin ani określić wpływu pyłu.")


if __name__ == "__main__":
    raport()
