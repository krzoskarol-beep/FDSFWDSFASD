# Test kolizji w Blenderze – cnc-beton (generowane: `make blender`)

Blender 5.0.1 (moduł bpy, bez okna). Model z `cad/model.py` (uproszczony – jak STEP), tessellacja 0,05 mm. Kinematyka każdej części wyznaczona z modelu (`cad/blender/eksport.py`), nie wpisana ręcznie. Styki zamierzone (kółko–szyna, nakrętka–śruba itp.) **nie są pomijane**: każda para ma jawny limit zagłębienia (`cad/model.py` STYKI, `cad/szczegoly.py` STYKI_1DO1), przekroczenie o > 0,1 mm = KOLIZJA. Pominięte tylko pary nieruchome ramy (sprawdza je B-rep w `cad/model.py`). **To symulacja na modelu, nie pomiar na maszynie.**

**Wynik: OK – brak kolizji** w 2582 położeniach trajektorii; detektor wykrył kolizji we wszystkich 4 klatkach kontrolnych (celowo poza oknem ruchu albo z dawną wersją części). Pary ruchome z prześwitem < 1 mm: 0; 1–2 mm (UWAGA – sprawdzić przy montażu): 0.

Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna modyfikatorem Boolean EXACT (> 1 mm³ = kolizja); bez przecięcia – test „część w części” (promień) i najmniejszy prześwit; posadzka Z = 0 (frez, sonda, posadzka i kotwa_wkret mogą zejść niżej).

Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ 2 mm OK, 1–2 mm UWAGA, < 1 mm błąd. Uzasadnienie: cięcie profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.

## Odcinki trajektorii

| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |
|---|---:|---:|---:|---|
| obwód pola graweru, Z dół | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| obwód okna frezu, Z góra | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| raster wzdłuż X, Z dół | 110 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| raster wzdłuż Y, Z dół | 160 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| ruch Z w narożnikach i środku | 165 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| sonda rozłożona – obwód pola sondowania | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| sonda rozłożona – obwód pola sondowania, dotyk stopki | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| sonda rozłożona – obwód okna, przejazd nad akcesoriami | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| położenia skrajne z cad/model.py (sonda) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| położenia skrajne z cad/model.py (frez przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| położenia skrajne z cad/model.py (sonda przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| kontrola detektora: Y o 40 mm za oknem (przód) | 1 | 1 (oczekiwane) | 2,0 | balast_P × oslona_odciag |
| kontrola detektora: Y o 40 mm za oknem (tył) | 1 | 1 (oczekiwane) | 0,5 | lozysko_KP08_-1+1 × plyta_wozka_Y_L |
| kontrola detektora: Z 30 mm pod posadzką | 1 | 1 (oczekiwane) | 2,3 | tor_X_2080 × jarzmo_nakretki_X |
| kontrola detektora: śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką) | 1 | 1 (oczekiwane) | 2,3 | tor_X_2080 × jarzmo_nakretki_X |

## Styki zamierzone – największe zagłębienie w całym ruchu

| część | część | zagłębienie [mm] | limit [mm] |
|---|---|---:|---:|
| frezarka_RT0701C | uchwyt_65 | 40,0 | 40,0 |
| uchwyt_65 | krociec_odciagu | 11,0 | 32,0 |
| belka_rura_1x2 | pret_M8_+1 | 8,0 | 8,0 |
| belka_rura_1x2 | pret_M8_-1 | 8,0 | 8,0 |
| lozysko_KP08_+1+1 | sruba_Y_R | 8,0 | 8,0 |
| lozysko_KP08_+1-1 | sruba_Y_R | 8,0 | 8,0 |
| lozysko_KP08_-1+1 | sruba_Y_L | 8,0 | 8,0 |
| lozysko_KP08_-1-1 | sruba_Y_L | 8,0 | 8,0 |
| sruba_X | nakretka_X | 8,0 | 8,0 |
| sruba_Y_L | nakretka_Y_-1 | 8,0 | 8,0 |
| sruba_Y_L | sprzeglo_Y_L | 8,0 | 8,0 |
| sruba_Y_R | nakretka_Y_+1 | 8,0 | 8,0 |
| sruba_Y_R | sprzeglo_Y_R | 8,0 | 8,0 |
| plyta_wozka_Y_L | pret_M8_+1 | 6,4 | 6,4 |
| plyta_wozka_Y_L | pret_M8_-1 | 6,4 | 6,4 |
| plyta_wozka_Y_R | pret_M8_+1 | 6,4 | 6,4 |
| plyta_wozka_Y_R | pret_M8_-1 | 6,4 | 6,4 |
| sonda_trzpien | sonda_ramie | 5,0 | 12,0 |
| sonda_trzpien | sonda_stopka | 5,0 | 12,0 |
| lozysko_KP08_+1+1 | zderzak_krancowki_Y_+1 | 3,2 | 3,2 |
| lozysko_KP08_-1+1 | zderzak_krancowki_Y_-1 | 3,2 | 3,2 |
| posadzka | frez_diamentowy_6mm | 3,0 | 3,0 |
| tor_X_2080 | kolo_X_+50_97 | 1,6 | 1,7 |
| tor_X_2080 | kolo_X_-50_97 | 1,6 | 1,7 |
| szyna_Y_L | kolo_Y_-1_+60_106 | 1,6 | 1,7 |
| szyna_Y_L | kolo_Y_-1_+60_44 | 1,6 | 1,7 |
| szyna_Y_L | kolo_Y_-1_-60_106 | 1,6 | 1,7 |
| szyna_Y_L | kolo_Y_-1_-60_44 | 1,6 | 1,7 |
| szyna_Y_R | kolo_Y_+1_+60_106 | 1,6 | 1,7 |
| szyna_Y_R | kolo_Y_+1_+60_44 | 1,6 | 1,7 |
| szyna_Y_R | kolo_Y_+1_-60_106 | 1,6 | 1,7 |
| szyna_Y_R | kolo_Y_+1_-60_44 | 1,6 | 1,7 |
| tor_X_2080 | kolo_X_+50_198 | 1,6 | 1,7 |
| tor_X_2080 | kolo_X_-50_198 | 1,6 | 1,7 |
| belka_rura_1x2 | sruba_X | 0,0 | 0,0 |
| belka_rura_1x2 | tor_X_2080 | 0,0 | 0,0 |
| frezarka_RT0701C | krociec_odciagu | 0,0 | 11,0 |
| frezarka_RT0701C | oslona_odciag | 0,0 | 3,0 |
| frezarka_RT0701C | tulejka_nakretka | 0,0 | 22,0 |
| jarzmo_nakretki_X | katownik_jarzma_1 | 0,0 | 0,0 |

Prześwity dopuszczone poniżej 1 mm (jawna lista `LUZY_PONIZEJ_MIN`, z dolną granicą): plyta_wozka_X × tor_X_2080 ≥ 1,0 mm, plyta_wozka_Y_L × szyna_Y_L ≥ 1,0 mm, plyta_wozka_Y_L × szyna_Y_R ≥ 1,0 mm, plyta_wozka_Y_R × szyna_Y_L ≥ 1,0 mm, plyta_wozka_Y_R × szyna_Y_R ≥ 1,0 mm.

## Kontrola detektora (kolizja oczekiwana)

| klatka | położenie | wykryte |
|---:|---|---|
| 2583 | Y o 40 mm za oknem (przód) – 0,0, −428,0, −3,0 | poprzeczka_P × frezarka_RT0701C (przenikanie, 15683 mm³); poprzeczka_P × tulejka_nakretka (przenikanie, 330 mm³); poprzeczka_P × oslona_odciag (przenikanie, 6246 mm³); poprzeczka_P × krociec_odciagu (przenikanie, 2297 mm³) |
| 2584 | Y o 40 mm za oknem (tył) – 0,0, 272,0, −3,0 | poprzeczka_T × kolo_Y_-1_+60_44 (przenikanie, 4330 mm³); poprzeczka_T × kolo_Y_+1_+60_44 (przenikanie, 4330 mm³); plyta_narozna_-1+1 × kolo_Y_-1_+60_44 (przenikanie, 303 mm³); lozysko_KP08_-1+1 × katownik_nakretki_Y_-1 (przenikanie, 24 mm³) |
| 2585 | Z 30 mm pod posadzką – 0,0, −78,0, −30,0 | tulejka_nakretka × posadzka (pod posadzką, 10,0 mm); posadzka × tulejka_nakretka (przenikanie, 3798 mm³) |
| 2586 | śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką) – 0,0, −78,0, 20,0 | silnik_Y_L × sruba_Y_L (przenikanie, 1532 mm³); silnik_Y_R × sruba_Y_R (przenikanie, 1532 mm³) |

## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż 15 mm)

| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |
|---:|---|---|---|---:|---|---|
| 1,1 | UWAGA | tor_X_2080 | plyta_wozka_X | 84 | 235,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,0 | OK | poprzeczka_P | oslona_odciag | 2 | −175,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | OK | czujnik_dlugosci_wspornik | plyta_wozka_X | 812 | −240,0, −158,0, 60,0 | obwód okna frezu, Z góra |
| 2,2 | OK | podkladka_wspornik | plyta_wozka_X | 127 | 240,0, −178,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | OK | wspornik_prowadnika_Y_staly | plyta_wozka_X | 149 | 240,0, −68,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | OK | wspornik_stopki_+1 | plyta_wozka_X | 141 | 240,0, −108,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | OK | wspornik_stopki_-1 | plyta_wozka_X | 795 | −240,0, −73,0, 60,0 | obwód okna frezu, Z góra |
| 2,3 | OK | tor_X_2080 | jarzmo_nakretki_X | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,5 | OK | stol_Z_SFU1605 | oslona_odciag | 418 | −240,0, −388,0, 60,0 | obwód okna frezu, Z góra |
| 2,6 | OK | poprzeczka_T | plyta_wozka_Y_L | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |
| 2,6 | OK | poprzeczka_T | plyta_wozka_Y_R | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |
| 2,7 | OK | plyta_narozna_+1+1 | plyta_wozka_Y_R | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |
| 2,7 | OK | plyta_narozna_-1+1 | plyta_wozka_Y_L | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |
| 2,9 | OK | zderzak_krancowki_Y_+1 | plyta_wozka_Y_R | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |
| 2,9 | OK | zderzak_krancowki_Y_-1 | plyta_wozka_Y_L | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |
| 3,0 | OK | czujnik_dlugosci_kapturek | frez_diamentowy_6mm | 2063 | −240,0, −68,0, 15,0 | sonda rozłożona – obwód pola sondowania, dotyk stopki |
| 3,0 | OK | czujnik_dlugosci_kapturek | oslona_odciag | 355 | −180,0, −78,0, −3,0 | obwód pola graweru, Z dół |
| 3,0 | OK | czujnik_dlugosci_korpus | oslona_odciag | 355 | −180,0, −78,0, −3,0 | obwód pola graweru, Z dół |
| 3,0 | OK | posadzka | oslona_odciag | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 3,1 | OK | poprzeczka_T | kolo_Y_+1_+60_44 | 209 | 240,0, 232,0, −3,0 | obwód pola graweru, Z dół |

Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.

## Pary nieruchome względem siebie (ta sama część złożenia)

Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< 1 mm³), par: 0 – brak. Najbliższe bez styku: wspornik_prowadnika_X × katownik_jarzma_1 2,1 mm, korytko_X × plyta_wozka_Y_L 2,1 mm, korytko_X × plyta_wozka_Y_R 2,1 mm, nakretka_X × katownik_jarzma_2 3,0 mm, korytko_X × kolo_Y_+1_+60_106 4,9 mm, korytko_X × kolo_Y_-1_+60_106 4,9 mm.

**Zgodność z `cad/model.py`:** 14 położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w Blenderze wszystkie bez kolizji, zgodnie.

![blender_widok](../../docs/img/blender_widok.png)

*cnc-beton: położenie 912 z 2586 (frez X 0,0, Y −78,0, Z −3,0) – render Blender Workbench*

![blender_najmniejszy_przeswit](../../docs/img/blender_najmniejszy_przeswit.png)

*najmniejszy prześwit par ruchomych: tor_X_2080 × plyta_wozka_X = 1,1 mm (położenie 84: frez X 235,0, Y −388,0, Z −3,0); obie części na czerwono, reszta półprzezroczysta*

![blender_kp08_y_max](../../docs/img/blender_kp08_y_max.png)

*łożysko KP08 i płyta wózka Y przy Y max po poprawce KP08_DY (położenie 209: frez X 240,0, Y 232,0, Z −3,0); części wyróżnione na czerwono; prześwity: lozysko_KP08_+1+1 × plyta_wozka_Y_R 5,9 mm*

![blender_kontrola_okno](../../docs/img/blender_kontrola_okno.png)

*klatka kontrolna 2583 (Y o 40 mm za oknem (przód)): wykryte poprzeczka_P × frezarka_RT0701C 15683 mm³ – kolizja celowa, sprawdza detektor*

![blender_kontrola_sruba_Y_985](../../docs/img/blender_kontrola_sruba_Y_985.png)

*klatka kontrolna 2586 (śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką)): wykryte silnik_Y_L × sruba_Y_L 1532 mm³ – kolizja celowa, sprawdza detektor*

Plik `cad/out/blender/cnc-beton_ruch.blend` (tworzy go `make blender`): animacja 2586 klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.
