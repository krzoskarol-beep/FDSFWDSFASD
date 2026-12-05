# 08. Lista cięcia i wiercenia – wariant do drewna (generowana: `python cad/plaskie.py`)

Wszystkie płaskie części są wspólne z `../cnc-beton` (jedno źródło wymiarów: `../cnc-beton/geometria.py`); tu wygenerowane ponownie, żeby komplet był w jednym miejscu. Jedyna różnica: gniazdo GX16 w płycie wózka X. Pliki: DXF do cięcia `cad/dxf/*.dxf` (obrys + otwory), rysunki z wymiarami `cad/out/rysunki_wymiary.pdf`, szablony 1:1 `cad/out/szablony_1do1.pdf`.

## Profile i pręty

| element | materiał | długość [mm] | szt. | obróbka | zmiana vs PR #17 |
|---|---|---:|---:|---|---|
| szyna Y | 2040 V-slot | 950 | 2 | końce gwintować M5; planować do 90° | bez zmian |
| poprzeczka | 2040 V-slot | 680 | 2 | jw. | bez zmian |
| tor X | **2080** V-slot | 620 | 1 | 6× Ø5,5 przez rdzeń w osi rowka (rząd w osi belki), rozstaw 110 mm od środka | 2080 × 620 zamiast 2040 × 660 |
| belka | rura stal 1"×2"×14 ga | 682.2 | 1 | końce prostopadle ±0,1 mm; 6× Ø7,0 pod nitonakrętki M5 współosiowo z torem | bez zmian |
| pręty ściągające | M8 ocynk | 719 | 2 | + 4 nakrętki, 4 podkładki | bez zmian |
| śruba Y | Tr8x8 | 930 | 2 | czop Ø8 pod KP08 i sprzęgło (12 mm w sprzęgle) | jak PR #17 (model 1:1) |
| śruba X | Tr8x8 | 685 | 1 | z pręta 800 mm; sprzęgło wewnątrz prawej płyty | jak PR #17 (model 1:1) |
| wspornik stopki | kątownik Al 2"×2" (R4b) | 38 | 2 | półkę poziomą przyciąć do 27.2 mm, pionową do 45 mm; stopka pod osią szyny Y | od K1 także w bazie |
| kątownik nakrętki Y | kątownik Al 2"×2" (R4b) | 38 | 2 | otwory podłużne wg rysunku | blok nakrętki (W7) – jak baza |

### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)

- sztaba 1: szyna Y 2040 950 → reszta 47 mm
- sztaba 2: szyna Y 2040 950 → reszta 47 mm
- sztaba 3: poprzeczka 2040 680 → reszta 317 mm
- sztaba 4: poprzeczka 2040 680 → reszta 317 mm

Potrzeba sztab 2040: **4** z 5 w zestawie R1 (piąta – zapas). Tor 2080: 1 sztaba 1000 mm → 620 mm + reszta 377 mm.

## Płyty i kątowniki

Rysunki: `docs/img/plaska_*.png`; DXF: `cad/dxf/*.dxf`; szablony 1:1: `cad/out/szablony_1do1.pdf`.

| część | wymiar [mm] | szt. | materiał | otwory (wiercone) | trasowane z części | źródło |
|---|---|---:|---|---:|---:|---|
| plyta_wozka_Y_R | 146 × 150 | 1 | Al 6061 1/4" | 17 | 0 | jak beton |
| plyta_wozka_Y_L | 146 × 150 | 1 | Al 6061 1/4" | 13 | 0 | jak beton |
| plyta_wozka_X | 150 × 150 | 1 | Al 6061 1/4" | 7 | 4 | beton + gniazdo GX16 |
| plyta_narozna | 100 × 57.5 | 4 | Al 6061 1/4" | 5 | 2 | jak beton |
| jarzmo_X_poziome | 76.85 × 30 | 1 | Al 6061 1/4" | 4 | 0 | jak beton |
| jarzmo_X_pionowe | 30 × 64 | 1 | Al 6061 1/4" | 4 | 0 | jak beton |
| katownik_jarzma_k1 | 30 × 60 | 1 | kątownik Al 1,5"×1/8" (R4) | 4 | 0 | jak beton |
| katownik_jarzma_k2 | 30 × 52 | 1 | kątownik Al 1,5"×1/8" (R4) | 4 | 0 | jak beton |
| katownik_nakretki_Y | 38 × 101.6 | 2 | kątownik Al 2"×2"×1/8" (R4b) | 4 | 0 | jak beton |
| wspornik_krancowki_X | 19.05 × 91.92 | 1 | pas 19 mm z półki kątownika R4 (1/8"), gięty 90° | 4 | 0 | jak beton |
| podkladka_krancowki_Y | 14 × 20 | 2 | ścinek płyty Al 6061 1/4" (R3) | 2 | 0 | jak beton |
| zderzak_krancowki_Y | 12 × 54.28 | 2 | kątownik Al 1,5"×1/8" (R4) | 1 | 0 | jak beton |
| wspornik_stopki_srodkowej | 38 × 72.2 | 2 | kątownik Al 2"×2"×1/8" (R4b) | 3 | 0 | jak beton |
| wspornik_sondy | 60 × 100 | 1 | Al 6061 1/4" | 6 | 2 | jak beton (tylko opcja: mapa) |
| ramie_sondy | 120 × 40 | 1 | Al 6061 1/4" | 5 | 0 | jak beton (tylko opcja: mapa) |

Płyty Al 1/4": łącznie 1043 cm² – 2 arkusze 12"×12" (2 × 929 cm²) z R3 wystarczają: arkusz 1 – płyty wózków Y i X; arkusz 2 – 4 płyty narożne, jarzmo, (opcja) wspornik i ramię sondy.

## Kontrola DFM

| część | materiał | najmniejszy mostek [mm] | gdzie | wynik (≥ 3 mm) |
|---|---|---:|---|---|
| plyta_wozka_Y_R | Al 6061 1/4" | 4,4 | 'silnik X – M3 łeb stożkowy od wewnątrz (fazować 90° do Ø6,7)' (119.2, | OK |
| plyta_wozka_Y_L | Al 6061 1/4" | 5,4 | 'kółko dolne, M5 ISO 7380 (łeb grzybkowy) + tulejka 6 mm' (13.0,8.0) Ø | OK |
| plyta_wozka_X | Al 6061 1/4" | 9,5 | 'kątownik jarzma k1 (M4)' (68.0,135.9) – 'kątownik jarzma k1 (M4)' (82 | OK |
| plyta_narozna | Al 6061 1/4" | 6,75 | 'stopka M10 + nakrętka kontrująca' (88.0,32.0) Ø10.5 – krawędź | OK |
| jarzmo_X_poziome | Al 6061 1/4" | 5,75 | 'kątownik k1 (M4; nakrętka pod płytką – za torem, nad rurą)' (32.0,8.0 | OK |
| jarzmo_X_pionowe | Al 6061 1/4" | 5,75 | 'blok nakrętki X (M5) – podłużny' (8.5,12.0) Ø5.5 – krawędź | OK |
| katownik_jarzma_k1 | kątownik Al 1,5"×1/8" (R4) | 3,75 | 'M4 → płytka pozioma' (8.0,6.0) Ø4.5 – krawędź | OK |
| katownik_jarzma_k2 | kątownik Al 1,5"×1/8" (R4) | 5,75 | 'M4 → płytka pozioma' (8.0,10.0) Ø4.5 – krawędź | OK |
| katownik_nakretki_Y | kątownik Al 2"×2"×1/8" (R4b) | 7,25 | 'M5 → płyta wózka Y – podłużny' (10.0,31.8) Ø5.5 – krawędź | OK |
| wspornik_krancowki_X | pas 19 mm z półki kątownika R4 (1/8"), gięty 90° | 3 | 'M3 → płyta wózka Y (R)' (4.7,86.7) Ø3.4 – krawędź | OK |
| podkladka_krancowki_Y | ścinek płyty Al 6061 1/4" (R3) | 3,45 | 'M3 → płyta wózka Y (gwint)' (7.0,5.2) Ø3.4 – krawędź | OK |
| zderzak_krancowki_Y | kątownik Al 1,5"×1/8" (R4) | 3,25 | 'M5 → ucho KP08 i płyta narożna' (6.0,6.5) Ø5.5 – krawędź | OK |
| wspornik_stopki_srodkowej | kątownik Al 2"×2"×1/8" (R4b) | 3,3 | 'M3 + nakrętka T M3, rowek Z 65' (9.0,67.2) Ø3.4 – krawędź | OK |
| wspornik_sondy | Al 6061 1/4" | 3,9 | 'łącznik S_stow M2' (52.0,95.0) Ø2.2 – krawędź | OK |
| ramie_sondy | Al 6061 1/4" | 3,5 | 'gniazdo zatrzasku – schowana (nakiełek 90°, gł. 1 mm)' (20.0,35.0) Ø3 | OK |

Wiercenie: nakiełek przez przyklejony szablon 1:1, wiertło Ø3 na wiertarce stołowej, potem docelowe. Ø7,2 (tulejki mimośrodowe) i Ø10 – wiertło o 0,1 mm mniejsze + rozwiertak. Gniazdo GX16: wiertło stopniowe do Ø16.
