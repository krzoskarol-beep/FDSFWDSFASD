# 08. Lista cięcia i wiercenia (generowana: `python cad/plaskie.py`)

Wszystkie wymiary z `geometria.py` (to samo źródło co obliczenia i model 3D). Pliki: **DXF do cięcia** `cad/dxf/*.dxf` (tylko obrys i otwory przelotowe, mm, zamknięte kontury), **rysunki wykonawcze z wymiarami i tolerancjami** `cad/out/rysunki_wymiary.pdf` (i `docs/img/plaska_*.png`), **szablony wiercenia 1:1** `cad/out/szablony_1do1.pdf` (linia kontrolna 100 mm).

## Profile i pręty

| element | materiał | długość [mm] | szt. | obróbka |
|---|---|---:|---:|---|
| szyna Y | 2040 V-slot | 950 | 2 | końce gwintować M5 (otwory centralne); planować do kąta 90° |
| poprzeczka | 2040 V-slot | 680 | 2 | jw. |
| tor X | **2080** V-slot | 620 | 1 | 6× Ø5,5 na wylot przez rdzeń w osi środkowego rowka, rozstaw 110 mm od środka |
| belka | rura stal 1"×2"×14 ga (A500) | 682,2 | 1 | końce planować prostopadle (±0,1 mm – od tego zależy prostopadłość bramy); 6× Ø7,0 w ścianie przedniej pod nitonakrętki M5 (współosiowo z otworami toru X) |
| pręty ściągające | pręt gwintowany M8 ocynk | 719 | 2 | + 4 nakrętki M8 + 4 podkładki |
| śruba Y | Tr8x8 | 930 | 2 | czop Ø8 pod KP08 i sprzęgło 5–8 – zamówić cięcie na wymiar; w sprzęgle 12 mm (sprzęgło 8,5 mm od czoła silnika); podpory KP08 oś–oś 890 mm |
| śruba X | Tr8x8 | 685 | 1 | z pręta 800 mm; sprzęgło X wewnątrz prawej płyty (silnik na jej zewn. ścianie) |
| wspornik stopki środkowej | kątownik Al 2"×2"×1/8" (R4b) | 38 | 2 | półki przyciąć wg rysunku; 2 tulejki Al Ø10 × 4 i 2 podkładki 1 mm na wspornik |
| kątownik nakrętki Y | kątownik Al 2"×2"×1/8" (R4b) | 38 | 2 | otwory podłużne wg rysunku |
| korytko łańcucha X | kątownik Al 2"×2"×1/8"×36" (R4c) | 678 | 1 | otwory wg rysunku korytko_X (2 × Ø4,5 złącze stałe – trasować ze złącza, 2 × Ø5,5 kątowniki R9) |
| wsporniki łańcucha Y | płaskownik Al 1,5"×1/8" (R14) | 180 + 214 | 1 + 1 | z naddatkiem 10 mm na gięcie (rysunki wspornik_prowadnika_Y_*) |
| stopka kotwiąca (opcja) | kątownik stal S235 60×60×5 (R11) | 60 | 4 | odcinki z 1 m kątownika; otwory wg rysunku (1 × Ø8,5, 2 × podłużny Ø5,5); tylko gdy zlecenie wymaga kotwienia |
| oś sondy | pręt stal Ø6 h6 | 40 | 1 | |
| trzpień sondy | pręt stal Ø6 h6 | 70 | 1 | koniec M6 pod nakrętkę kołpakową (stopka Ø10) |
| blok trzpienia | Al 25×25 | 40 | 1 | Ø10 na wylot wzdłuż (2 tulejki brąz 6×10×10), 2× M4 do ramienia |

### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)

- sztaba 1: szyna Y 2040 950 → reszta 47 mm
- sztaba 2: szyna Y 2040 950 → reszta 47 mm
- sztaba 3: poprzeczka 2040 680 → reszta 317 mm
- sztaba 4: poprzeczka 2040 680 → reszta 317 mm

Potrzeba sztab 2040: **4** (zestaw 5 × 1000 mm z BOM). Tor 2080: 1 sztaba 1000 mm → 620 mm + reszta 377 mm.

## Płyty, kątowniki i płaskowniki

Kątowniki rysowane w rozwinięciu (półki obok siebie).

| część | materiał | wymiar [mm] | szt. | otwory (cięte/wiercone) | w tym podłużne | trasowane z części |
|---|---|---|---:|---:|---:|---:|
| plyta_wozka_Y_R | Al 6061 1/4" | 146 × 150 | 1 | 20 | 0 | 0 |
| plyta_wozka_Y_L | Al 6061 1/4" | 146 × 150 | 1 | 14 | 0 | 0 |
| plyta_wozka_X | Al 6061 1/4" | 150 × 150 | 1 | 6 | 0 | 4 |
| plyta_narozna | Al 6061 1/4" | 100 × 57,5 | 4 | 5 | 0 | 2 |
| wspornik_sondy | Al 6061 1/4" | 60 × 100 | 1 | 6 | 0 | 2 |
| ramie_sondy | Al 6061 1/4" | 120 × 40 | 1 | 5 | 0 | 0 |
| jarzmo_X_poziome | Al 6061 1/4" | 76,85 × 30 | 1 | 4 | 2 | 0 |
| jarzmo_X_pionowe | Al 6061 1/4" | 30 × 64 | 1 | 4 | 2 | 0 |
| katownik_jarzma_k1 | kątownik Al 1,5"×1/8" (R4) | 30 × 60 | 1 | 4 | 0 | 0 |
| katownik_jarzma_k2 | kątownik Al 1,5"×1/8" (R4) | 30 × 52 | 1 | 4 | 0 | 0 |
| katownik_nakretki_Y | kątownik Al 2"×2"×1/8" (R4b) | 38 × 101,6 | 2 | 4 | 4 | 0 |
| wspornik_krancowki_X | pas 19 mm z półki kątownika R4 (1/8"), gięty 90° | 19,05 × 91,92 | 1 | 4 | 0 | 0 |
| podkladka_krancowki_Y | ścinek płyty Al 6061 1/4" (R3) | 14 × 20 | 2 | 2 | 0 | 0 |
| zderzak_krancowki_Y | kątownik Al 1,5"×1/8" (R4) | 12 × 54,28 | 2 | 1 | 0 | 0 |
| wspornik_stopki_srodkowej | kątownik Al 2"×2"×1/8" (R4b) | 38 × 73,2 | 2 | 3 | 0 | 0 |
| wspornik_prowadnika_X | Al 6061 1/4" | 40 × 94,2 | 1 | 4 | 2 | 0 |
| korytko_X | kątownik Al 2"×2"×1/8"×36" (R4c) | 678 × 101,6 | 1 | 4 | 0 | 0 |
| wspornik_prowadnika_Y_ruchomy | płaskownik Al 1,5"×1/8" (R14) | 169,73 × 38,1 | 1 | 4 | 0 | 0 |
| wspornik_prowadnika_Y_staly | płaskownik Al 1,5"×1/8" (R14) | 204,18 × 38,1 | 1 | 4 | 0 | 0 |
| kotwa_katownik | kątownik stal S235 60×60×5 (R11) | 60 × 120 | 4 | 3 | 2 | 0 |

Kątowniki R4 / płaskownik: łącznie katownik_jarzma_k1 30×1 + katownik_jarzma_k2 30×1 + zderzak_krancowki_Y 12×2 = **84 mm** długości (+ rzazy).

Łączna powierzchnia płyt 1081 cm² – mieści się na 2 arkuszach 12"×12" (2 × 929 cm²) przy cięciu ręcznym; zalecane rozmieszczenie: arkusz 1 – 3 płyty wózków; arkusz 2 – 4 płyty narożne, jarzmo, wspornik i ramię sondy, wspornik łańcucha X.

Wiercenie: otwór nakiełkiem przez szablon 1:1 (przyklejony), wiertło Ø3 na wiertarce stołowej, potem docelowe. Otwory pod tulejki mimośrodowe Ø7,2 i tulejki brąz Ø10 – rozwiertak lub wiertło o 0,1 mm mniejsze + rozwiercanie. Otwory podłużne: dwa otwory na końcach + pilnik (albo frez Ø5,5). Gwint M8 zatrzasku: wiertło 6,8.

## Kontrola DFM (wytwarzalność)

Kryterium: mostek otwór–otwór i otwór–krawędź ≥ 3 mm (≈ ½ grubości płyty 1/4"); otwory podłużne liczone jako kapsuły, otwory trasowane z części kupnych pominięte (położenie po dostawie). Sprawdza `sprawdz()` przy każdym `make cad` i test `tests/test_plaskie.py`.

| część | materiał | najmniejszy mostek [mm] | gdzie | wynik (≥ 3 mm) |
|---|---|---:|---|---|
| plyta_wozka_Y_R | Al 6061 1/4" | 4,4 | 'silnik X – M3 łeb stożkowy od wewnątrz (fazować 90° do Ø6,7)' (119.2, | OK |
| plyta_wozka_Y_L | Al 6061 1/4" | 5,07 | 'kątownik narożny korytka X (R9) – M5' (138.2,99.5) Ø5.5 – krawędź | OK |
| plyta_wozka_X | Al 6061 1/4" | 9,5 | 'kątownik jarzma k1 (M4)' (68.0,135.9) – 'kątownik jarzma k1 (M4)' (82 | OK |
| plyta_narozna | Al 6061 1/4" | 6,75 | 'stopka M10 + nakrętka kontrująca' (88.0,32.0) Ø10.5 – krawędź | OK |
| wspornik_sondy | Al 6061 1/4" | 3,9 | 'łącznik S_stow M2' (52.0,95.0) Ø2.2 – krawędź | OK |
| ramie_sondy | Al 6061 1/4" | 3,5 | 'gniazdo zatrzasku – schowana (nakiełek 90°, gł. 1 mm)' (20.0,35.0) Ø3 | OK |
| jarzmo_X_poziome | Al 6061 1/4" | 5,75 | 'kątownik k1 (M4; nakrętka pod płytką – za torem, nad rurą)' (32.0,8.0 | OK |
| jarzmo_X_pionowe | Al 6061 1/4" | 5,75 | 'blok nakrętki X (M5) – podłużny' (8.5,12.0) Ø5.5 – krawędź | OK |
| katownik_jarzma_k1 | kątownik Al 1,5"×1/8" (R4) | 3,75 | 'M4 → płytka pozioma' (8.0,6.0) Ø4.5 – krawędź | OK |
| katownik_jarzma_k2 | kątownik Al 1,5"×1/8" (R4) | 5,75 | 'M4 → płytka pozioma' (8.0,10.0) Ø4.5 – krawędź | OK |
| katownik_nakretki_Y | kątownik Al 2"×2"×1/8" (R4b) | 7,25 | 'M5 → płyta wózka Y – podłużny' (10.0,31.8) Ø5.5 – krawędź | OK |
| wspornik_krancowki_X | pas 19 mm z półki kątownika R4 (1/8"), gięty 90° | 3 | 'M3 → płyta wózka Y (R)' (4.7,86.7) Ø3.4 – krawędź | OK |
| podkladka_krancowki_Y | ścinek płyty Al 6061 1/4" (R3) | 3,45 | 'M3 → płyta wózka Y (gwint)' (7.0,5.2) Ø3.4 – krawędź | OK |
| zderzak_krancowki_Y | kątownik Al 1,5"×1/8" (R4) | 3,25 | 'M5 → ucho KP08 i płyta narożna' (6.0,6.5) Ø5.5 – krawędź | OK |
| wspornik_stopki_srodkowej | kątownik Al 2"×2"×1/8" (R4b) | 3,3 | 'M3 + nakrętka T M3, rowek Z 65' (9.0,68.2) Ø3.4 – krawędź | OK |
| wspornik_prowadnika_X | Al 6061 1/4" | 5,75 | 'złącze ruchome łańcucha X – M4 (rozstaw TRASUJ ze złącza)' (30.0,86.2 | OK |
| korytko_X | kątownik Al 2"×2"×1/8"×36" (R4c) | 5,15 | 'kątownik narożny R9 – M5' (7.9,64.0) Ø5.5 – krawędź | OK |
| wspornik_prowadnika_Y_ruchomy | płaskownik Al 1,5"×1/8" (R14) | 6,75 | 'złącze ruchome łańcucha Y – M4 (rozstaw TRASUJ ze złącza)' (160.7,9.1 | OK |
| wspornik_prowadnika_Y_staly | płaskownik Al 1,5"×1/8" (R14) | 3,3 | 'M3 + nakrętka T M3, rowek Z 65' (5.0,9.1) Ø3.4 – krawędź | OK |
| kotwa_katownik | kątownik stal S235 60×60×5 (R11) | 7,25 | 'M5 + nakrętka T, boczny rowek poprzeczki – podłużny' (12.0,105.0) Ø5. | OK |
