# 08. Lista cięcia i wiercenia (generowana: `python cad/plaskie.py`)

## Profile i pręty

| element | materiał | długość [mm] | szt. | obróbka |
|---|---|---:|---:|---|
| szyna Y | 2040 V-slot | 950 | 2 | końce gwintować M5 (otwory centralne); planować do kąta 90° |
| poprzeczka | 2040 V-slot | 680 | 2 | jw. |
| tor X | 2040 V-slot | 660 | 1 | 6× Ø5,5 na wylot przez rdzeń w osi rowka przedniego, rozstaw 120 mm od środka |
| belka | rura stal 1"×2"×14 ga (A500) | 682.2 | 1 | końce planować prostopadle (±0,1 mm – od tego zależy prostopadłość bramy); 6× Ø7,0 w ścianie przedniej pod nitonakrętki M5 (współosiowo z otworami toru X) |
| pręty ściągające | pręt gwintowany M8 ocynk | 719 | 2 | + 4 nakrętki M8 + 4 podkładki |
| śruba Y | Tr8x8 | 940 | 2 | czop Ø8 pod KP08 i sprzęgło 5–8 – zamówić cięcie na wymiar |
| śruba X | Tr8x8 | 720 | 1 | z pręta 800 mm |
| oś sondy | pręt stal Ø6 h6 | 40 | 1 | |
| trzpień sondy | pręt stal Ø6 h6 | 70 | 1 | koniec M6 pod nakrętkę kołpakową (stopka Ø10) |
| blok trzpienia | Al 25×25 | 40 | 1 | Ø10 na wylot wzdłuż (2 tulejki brąz 6×10×10), 2× M4 do ramienia |

### Plan cięcia sztab 2040 × 1000 mm (rzaz 3 mm)

- sztaba 1: szyna Y 2040 950 → reszta 47 mm
- sztaba 2: szyna Y 2040 950 → reszta 47 mm
- sztaba 3: poprzeczka 2040 680 → reszta 317 mm
- sztaba 4: poprzeczka 2040 680 → reszta 317 mm
- sztaba 5: tor X 2040 660 → reszta 337 mm

Potrzeba sztab: **5** (zestaw 5 × 1000 mm z BOM).

## Płyty (Al 6061 1/4" = 6,35 mm)

Rysunki: `docs/img/plaska_*.png`; DXF: `cad/dxf/*.dxf`; szablony 1:1: `cad/out/szablony_1do1.pdf`.

| część | wymiar [mm] | szt. | otwory (cięte/wiercone) | trasowane z części |
|---|---|---:|---:|---:|
| plyta_wozka_Y_R | 150 × 150 | 1 | 13 | 0 |
| plyta_wozka_Y_L | 150 × 150 | 1 | 11 | 0 |
| plyta_wozka_X | 150 × 150 | 1 | 6 | 4 |
| plyta_narozna | 100 × 75 | 4 | 5 | 2 |
| wspornik_sondy | 60 × 100 | 1 | 6 | 2 |
| ramie_sondy | 120 × 40 | 1 | 5 | 0 |

Łączna powierzchnia płyt 1083 cm² – mieści się na 2 arkuszach 12"×12" (2 × 929 cm²) przy cięciu ręcznym; zalecane rozmieszczenie: arkusz 1 – 3 płyty wózków; arkusz 2 – 4 płyty narożne + wspornik i ramię sondy.

Wiercenie: otwór nakiełkiem przez szablon 1:1 (przyklejony), wiertło Ø3 na wiertarce stołowej, potem docelowe. Otwory pod tulejki mimośrodowe Ø7,2 i tulejki brąz Ø10 – rozwiertak lub wiertło o 0,1 mm mniejsze + rozwiercanie. Gwint M8 zatrzasku: wiertło 6,8.
