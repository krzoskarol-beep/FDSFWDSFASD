# Test kolizji w Blenderze – cnc-drewno (generowane: `make blender`)

Blender 5.0.1 (moduł bpy, bez okna). Model z `cad/model.py` (uproszczony – jak STEP), tessellacja 0,05 mm. Kinematyka każdej części wyznaczona z modelu (`cad/blender/eksport.py`), nie wpisana ręcznie. Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) pominięte – te same reguły co `cad/model.py`. **To symulacja na modelu, nie pomiar na maszynie.**

**Wynik: OK – brak kolizji** w 5079 położeniach trajektorii; detektor wykrył kolizji we wszystkich 3 klatkach kontrolnych (celowo poza oknem ruchu albo z dawną wersją części). Pary ruchome z prześwitem < 1 mm: 0; 1–2 mm (UWAGA – sprawdzić przy montażu): 5.

Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna modyfikatorem Boolean EXACT (> 1 mm³ = kolizja); bez przecięcia – test „część w części” (promień) i najmniejszy prześwit; posadzka Z = 0 (frez i sonda mogą zejść niżej).

Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ 2 mm OK, 1–2 mm UWAGA, < 1 mm błąd. Uzasadnienie: cięcie profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.

## Odcinki trajektorii

| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |
|---|---:|---:|---:|---|
| t=0 mm: obwód okna frezu, Z dół | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: obwód okna frezu, Z góra | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: raster wzdłuż X, Z dół | 125 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: raster wzdłuż Y, Z dół | 160 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: ruch Z w narożnikach i środku | 95 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: sonda rozłożona – obwód pola sondowania | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: położenia skrajne z cad/model.py (sonda) | 4 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: położenia skrajne z cad/model.py (frez przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: obwód okna frezu, Z dół | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: obwód okna frezu, Z góra | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: raster wzdłuż X, Z dół | 125 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: raster wzdłuż Y, Z dół | 160 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: ruch Z w narożnikach i środku | 95 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: sonda rozłożona – obwód pola sondowania | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: położenia skrajne z cad/model.py (sonda) | 4 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: położenia skrajne z cad/model.py (frez przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: kontrola detektora: Y o 40 mm za oknem (przód) | 1 | 1 (oczekiwane) | 2,0 | oslona_odciag × material_deska |
| t=19 mm: kontrola detektora: Y o 40 mm za oknem (tył) | 1 | 1 (oczekiwane) | 0,5 | lozysko_KP08_-1+1 × plyta_wozka_Y_L |
| t=19 mm: kontrola detektora: śruba Y 985 mm z dawnej listy cięcia (przed poprawką) | 1 | 1 (oczekiwane) | 2,3 | tor_X_2080 × jarzmo_nakretki_X |
| t=40 mm: obwód okna frezu, Z dół | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: obwód okna frezu, Z góra | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: raster wzdłuż X, Z dół | 125 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: raster wzdłuż Y, Z dół | 160 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: ruch Z w narożnikach i środku | 95 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: sonda rozłożona – obwód pola sondowania | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: położenia skrajne z cad/model.py (sonda) | 4 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: położenia skrajne z cad/model.py (frez przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |

## Kontrola detektora (kolizja oczekiwana)

| klatka | położenie | wykryte |
|---:|---|---|
| 3387 | kontrola detektora: Y o 40 mm za oknem (przód) – 0,0, −428,0, 18,0 | poprzeczka_P × tulejka_nakretka (przenikanie, 801 mm³); poprzeczka_P × oslona_odciag (przenikanie, 7349 mm³); poprzeczka_P × sonda_schowana (przenikanie, 40 mm³) |
| 3388 | kontrola detektora: Y o 40 mm za oknem (tył) – 0,0, 272,0, 18,0 | poprzeczka_T × kolo_Y_-1_+60_44 (przenikanie, 4330 mm³); poprzeczka_T × kolo_Y_+1_+60_44 (przenikanie, 4330 mm³); plyta_narozna_-1+1 × kolo_Y_-1_+60_44 (przenikanie, 303 mm³); plyta_narozna_+1+1 × kolo_Y_+1_+60_44 (przenikanie, 303 mm³) |
| 3389 | kontrola detektora: śruba Y 985 mm z dawnej listy cięcia (przed poprawką) – 0,0, −78,0, 39,0 | silnik_Y_L × sruba_Y_L (przenikanie, 1532 mm³); silnik_Y_R × sruba_Y_R (przenikanie, 1532 mm³) |

## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż 15 mm)

| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |
|---:|---|---|---|---:|---|---|
| 1,1 | UWAGA | tor_X_2080 | plyta_wozka_X | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 1,2 | UWAGA | poprzeczka_T | plyta_wozka_Y_L | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 1,2 | UWAGA | poprzeczka_T | plyta_wozka_Y_R | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 1,4 | UWAGA | plyta_narozna_+1+1 | plyta_wozka_Y_R | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 1,4 | UWAGA | plyta_narozna_-1+1 | plyta_wozka_Y_L | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,0 | OK | oslona_odciag | material_deska | 1697 | −225,0, −388,0, 18,0 | t=19 mm: obwód okna frezu, Z dół |
| 2,0 | OK | poprzeczka_P | oslona_odciag | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,2 | OK | wspornik_stopki_+1 | plyta_wozka_X | 153 | 240,0, −108,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,2 | OK | wspornik_stopki_-1 | plyta_wozka_X | 378 | −240,0, −73,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,3 | OK | tor_X_2080 | jarzmo_nakretki_X | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,5 | OK | stol_Z_SFU1605 | oslona_odciag | 442 | −240,0, −388,0, 35,0 | t=0 mm: obwód okna frezu, Z góra |
| 3,1 | OK | poprzeczka_T | kolo_Y_+1_+60_44 | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 3,1 | OK | poprzeczka_T | kolo_Y_-1_+60_44 | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 3,9 | OK | lozysko_KP08_+1+1 | plyta_wozka_Y_R | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 3,9 | OK | lozysko_KP08_-1+1 | plyta_wozka_Y_L | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_+1 | kolo_Y_+1_+60_44 | 134 | 240,0, −203,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_+1 | kolo_Y_+1_-60_44 | 158 | 240,0, −83,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_-1 | kolo_Y_-1_+60_44 | 134 | 240,0, −203,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_-1 | kolo_Y_-1_-60_44 | 158 | 240,0, −83,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 5,0 | OK | sonda_stopka | material_deska | 2956 | −240,0, −388,0, 39,0 | t=19 mm: sonda rozłożona – obwód pola sondowania |

Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.

## Pary nieruchome względem siebie (ta sama część złożenia)

Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< 1 mm³), par: 1 – uchwyt_65 × sonda_schowana. Najbliższe bez styku: nakretka_X × katownik_jarzma_2 5,0 mm, plyta_narozna_+1-1 × sprzeglo_Y_R 5,5 mm, plyta_narozna_-1-1 × sprzeglo_Y_L 5,5 mm, pret_M8_+1 × silnik_X 5,7 mm, pret_M8_-1 × silnik_X 5,7 mm, stol_Z_SFU1605 × jarzmo_nakretki_X 6,4 mm.

**Zgodność z `cad/model.py`:** 42 położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w Blenderze wszystkie bez kolizji, zgodnie.

![blender_widok](../../docs/img/blender_widok.png)

*cnc-drewno: położenie 945 z 5082 (frez X 0,0, Y −78,0, Z −1,0) – render Blender Workbench*

![blender_najmniejszy_przeswit](../../docs/img/blender_najmniejszy_przeswit.png)

*najmniejszy prześwit par ruchomych: tor_X_2080 × plyta_wozka_X = 1,1 mm (położenie 1: frez X −240,0, Y −388,0, Z −1,0); obie części na czerwono, reszta półprzezroczysta*

![blender_stopka_srodkowa](../../docs/img/blender_stopka_srodkowa.png)

*stopka środkowa pod szyną Y po poprawce – frez X +240, Y 0, rama na materiale (t = 0) (położenie 1693: frez X 240,0, Y 0,0, Z −1,0); części wyróżnione na czerwono; prześwity: wspornik_stopki_+1 × sonda_schowana 7,8 mm*

![blender_kontrola_okno](../../docs/img/blender_kontrola_okno.png)

*klatka kontrolna 3387 (kontrola detektora: Y o 40 mm za oknem (przód)): wykryte poprzeczka_P × tulejka_nakretka 801 mm³ – kolizja celowa, sprawdza detektor*

![blender_kontrola_sruba_Y_985](../../docs/img/blender_kontrola_sruba_Y_985.png)

*klatka kontrolna 3389 (kontrola detektora: śruba Y 985 mm z dawnej listy cięcia (przed poprawką)): wykryte silnik_Y_L × sruba_Y_L 1532 mm³ – kolizja celowa, sprawdza detektor*

Plik `cad/out/blender/cnc-drewno_ruch.blend` (tworzy go `make blender`): animacja 5082 klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.
