# 08. Lista cięcia i wiercenia – wariant do drewna (generowana: `python cad/plaskie.py`)

Części niezmienione względem PR #17 mają te same rysunki co w `../cnc-beton` (tu wygenerowane ponownie, żeby komplet był w jednym miejscu).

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
| kątownik jarzma | kątownik Al 1,5" | 30 | 2 | półka pionowa przyciąć do 25 mm | nowe |
| wspornik stopki | kątownik Al 2"×2" (R4b) | 38 | 2 | półkę poziomą przyciąć do 27.2 mm, pionową do 45 mm; stopka pod osią szyny Y (test kolizji w Blenderze) | zmienione |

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
| plyta_wozka_X_2080 | 150 × 150 | 1 | Al 6061 1/4" | 7 | 4 | nowa / zmieniona |
| jarzmo_X_poziome | 82.85 × 30 | 1 | Al 6061 1/4" | 4 | 0 | nowa / zmieniona |
| jarzmo_X_pionowe | 30 × 64 | 1 | Al 6061 1/4" | 4 | 0 | nowa / zmieniona |
| katownik_jarzma | 30 × 63 | 2 | kątownik Al 1,5"×1/8" (R4) | 4 | 0 | nowa / zmieniona |
| wspornik_stopki_srodkowej | 38.1 × 72.2 | 2 | kątownik Al 2"×2"×1/8" (R4b) | 3 | 0 | nowa / zmieniona |
| plyta_wozka_Y_R | 150 × 150 | 1 | Al 6061 1/4" | 17 | 0 | PR #17 bez zmian |
| plyta_wozka_Y_L | 150 × 150 | 1 | Al 6061 1/4" | 13 | 0 | PR #17 bez zmian |
| plyta_narozna | 100 × 57.5 | 4 | Al 6061 1/4" | 5 | 2 | PR #17 bez zmian |
| katownik_nakretki_Y | 40 × 76.2 | 2 | kątownik Al 1,5"×1/8" (R4) | 3 | 4 | PR #17 bez zmian |
| katownik_nakretki_X | 36 × 54 | 1 | kątownik Al 1,5"×1/8" (R4) | 3 | 4 | PR #17 bez zmian |
| wspornik_krancowki_X | 19.05 × 93.42 | 1 | pas 19 mm z półki kątownika R4 (1/8"), gięty 90° | 4 | 0 | PR #17 bez zmian |
| podkladka_krancowki_Y | 10 × 20 | 2 | ścinek płyty Al 6061 1/4" (R3) | 0 | 3 | PR #17 bez zmian |
| wspornik_sondy | 60 × 100 | 1 | Al 6061 1/4" | 6 | 2 | PR #17 bez zmian (tylko opcja: mapa) |
| ramie_sondy | 120 × 40 | 1 | Al 6061 1/4" | 5 | 0 | PR #17 bez zmian (tylko opcja: mapa) |

Płyty Al 1/4": łącznie 1057 cm² – 2 arkusze 12"×12" (2 × 929 cm²) z R3 wystarczają: arkusz 1 – płyty wózków Y i X; arkusz 2 – 4 płyty narożne, jarzmo, (opcja) wspornik i ramię sondy.

Wiercenie: nakiełek przez przyklejony szablon 1:1, wiertło Ø3 na wiertarce stołowej, potem docelowe. Ø7,2 (tulejki mimośrodowe) i Ø10 – wiertło o 0,1 mm mniejsze + rozwiertak. Gniazdo GX16: wiertło stopniowe do Ø16.
