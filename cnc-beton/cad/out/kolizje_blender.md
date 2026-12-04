# Test kolizji w Blenderze – cnc-beton (generowane: `make blender`)

Blender 5.0.1 (moduł bpy, bez okna). Model z `cad/model.py` (uproszczony – jak STEP), tessellacja 0,05 mm. Kinematyka każdej części wyznaczona z modelu (`cad/blender/eksport.py`), nie wpisana ręcznie. Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) pominięte – te same reguły co `cad/model.py`. **To symulacja na modelu, nie pomiar na maszynie.**

**Wynik: OK – brak kolizji** w 1783 położeniach trajektorii; detektor wykrył kolizji we wszystkich 4 klatkach kontrolnych (celowo poza oknem ruchu albo z dawną wersją części). Pary ruchome z prześwitem < 1 mm: 0; 1–2 mm (UWAGA – sprawdzić przy montażu): 4.

Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna modyfikatorem Boolean EXACT (> 1 mm³ = kolizja); bez przecięcia – test „część w części” (promień) i najmniejszy prześwit; posadzka Z = 0 (frez i sonda mogą zejść niżej).

Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ 2 mm OK, 1–2 mm UWAGA, < 1 mm błąd. Uzasadnienie: cięcie profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.

## Odcinki trajektorii

| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |
|---|---:|---:|---:|---|
| obwód okna frezu, Z dół | 441 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| obwód okna frezu, Z góra | 441 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| raster wzdłuż X, Z dół | 125 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| raster wzdłuż Y, Z dół | 160 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| ruch Z w narożnikach i środku | 165 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| sonda rozłożona – obwód pola sondowania | 441 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| położenia skrajne z cad/model.py (sonda) | 2 | 0 | 1,2 | poprzeczka_T × plyta_wozka_Y_L |
| kontrola detektora: Y o 40 mm za oknem (przód) | 1 | 1 (oczekiwane) | 4,9 | belka_rura_1x2 × kolo_X_-50_117 |
| kontrola detektora: Y o 40 mm za oknem (tył) | 1 | 1 (oczekiwane) | 0,5 | lozysko_KP08_-1+1 × plyta_wozka_Y_L |
| kontrola detektora: Z 30 mm pod posadzką | 1 | 1 (oczekiwane) | 4,9 | belka_rura_1x2 × kolo_X_-50_117 |
| kontrola detektora: śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką) | 1 | 1 (oczekiwane) | 4,9 | belka_rura_1x2 × kolo_X_-50_117 |

## Kontrola detektora (kolizja oczekiwana)

| klatka | położenie | wykryte |
|---:|---|---|
| 1784 | Y o 40 mm za oknem (przód) – 0,0, −428,0, −3,0 | poprzeczka_P × frezarka_RT0701C (przenikanie, 15683 mm³); poprzeczka_P × tulejka_nakretka (przenikanie, 330 mm³); poprzeczka_P × oslona_odciag (przenikanie, 6246 mm³); poprzeczka_P × krociec_odciagu (przenikanie, 2297 mm³) |
| 1785 | Y o 40 mm za oknem (tył) – 0,0, 272,0, −3,0 | poprzeczka_T × kolo_Y_-1_+60_44 (przenikanie, 4330 mm³); poprzeczka_T × kolo_Y_+1_+60_44 (przenikanie, 4330 mm³); plyta_narozna_-1+1 × kolo_Y_-1_+60_44 (przenikanie, 303 mm³); plyta_narozna_+1+1 × kolo_Y_+1_+60_44 (przenikanie, 303 mm³) |
| 1786 | Z 30 mm pod posadzką – 0,0, −78,0, −30,0 | tulejka_nakretka × posadzka (pod posadzką, 10,0 mm) |
| 1787 | śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką) – 0,0, −78,0, 20,0 | silnik_Y_L × sruba_Y_L (przenikanie, 1532 mm³); silnik_Y_R × sruba_Y_R (przenikanie, 1532 mm³) |

## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż 15 mm)

| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |
|---:|---|---|---|---:|---|---|
| 1,2 | UWAGA | poprzeczka_T | plyta_wozka_Y_L | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,2 | UWAGA | poprzeczka_T | plyta_wozka_Y_R | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,4 | UWAGA | plyta_narozna_+1+1 | plyta_wozka_Y_R | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,4 | UWAGA | plyta_narozna_-1+1 | plyta_wozka_Y_L | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 2,0 | OK | poprzeczka_P | oslona_odciag | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 2,5 | OK | stol_Z_SFU1605 | oslona_odciag | 442 | −240,0, −388,0, 60,0 | obwód okna frezu, Z góra |
| 3,1 | OK | poprzeczka_T | kolo_Y_+1_+60_44 | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 3,1 | OK | poprzeczka_T | kolo_Y_-1_+60_44 | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 3,9 | OK | lozysko_KP08_+1+1 | plyta_wozka_Y_R | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 3,9 | OK | lozysko_KP08_-1+1 | plyta_wozka_Y_L | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 4,9 | OK | belka_rura_1x2 | kolo_X_+50_117 | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 4,9 | OK | belka_rura_1x2 | kolo_X_+50_178 | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 4,9 | OK | belka_rura_1x2 | kolo_X_-50_117 | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 4,9 | OK | belka_rura_1x2 | kolo_X_-50_178 | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 5,0 | OK | szyna_Y_L | plyta_wozka_X | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 5,0 | OK | szyna_Y_R | plyta_wozka_X | 97 | 240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 5,8 | OK | plyta_narozna_+1+1 | kolo_Y_+1_+60_44 | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 5,8 | OK | plyta_narozna_-1+1 | kolo_Y_-1_+60_44 | 221 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 7,5 | OK | tor_X_2040 | jarzmo_nakretki_X | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 8,3 | OK | belka_rura_1x2 | jarzmo_nakretki_X_katowniki | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |

Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.

## Pary nieruchome względem siebie (ta sama część złożenia)

Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< 1 mm³), par: 1 – uchwyt_65 × sonda_schowana. Najbliższe bez styku: plyta_narozna_+1-1 × sprzeglo_Y_R 5,5 mm, plyta_narozna_-1-1 × sprzeglo_Y_L 5,5 mm, pret_M8_+1 × silnik_X 5,7 mm, pret_M8_-1 × silnik_X 5,7 mm, jarzmo_nakretki_X × stol_Z_SFU1605 6,4 mm, jarzmo_nakretki_X_katowniki × stol_Z_SFU1605 6,4 mm.

**Zgodność z `cad/model.py`:** 10 położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w Blenderze wszystkie bez kolizji, zgodnie.

![blender_widok](../../docs/img/blender_widok.png)

*cnc-beton: położenie 945 z 1787 (frez X 0,0, Y −78,0, Z −3,0) – render Blender Workbench*

![blender_najmniejszy_przeswit](../../docs/img/blender_najmniejszy_przeswit.png)

*najmniejszy prześwit par ruchomych: poprzeczka_T × plyta_wozka_Y_L = 1,2 mm (położenie 221: frez X 240,0, Y 232,0, Z −3,0); obie części na czerwono, reszta półprzezroczysta*

![blender_kp08_y_max](../../docs/img/blender_kp08_y_max.png)

*łożysko KP08 i płyta wózka Y przy Y max po poprawce KP08_DY (położenie 221: frez X 240,0, Y 232,0, Z −3,0); części wyróżnione na czerwono; prześwity: lozysko_KP08_+1+1 × plyta_wozka_Y_R 3,9 mm*

![blender_kontrola_okno](../../docs/img/blender_kontrola_okno.png)

*klatka kontrolna 1784 (Y o 40 mm za oknem (przód)): wykryte poprzeczka_P × frezarka_RT0701C 15683 mm³ – kolizja celowa, sprawdza detektor*

![blender_kontrola_sruba_Y_985](../../docs/img/blender_kontrola_sruba_Y_985.png)

*klatka kontrolna 1787 (śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką)): wykryte silnik_Y_L × sruba_Y_L 1532 mm³ – kolizja celowa, sprawdza detektor*

Plik `cad/out/blender/cnc-beton_ruch.blend` (tworzy go `make blender`): animacja 1787 klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.
