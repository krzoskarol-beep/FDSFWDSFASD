# Test kolizji w Blenderze – cnc-drewno (generowane: `make blender`)

Blender 4.3.2 (moduł bpy, bez okna). Model z `cad/model.py` (uproszczony – jak STEP), tessellacja 0,05 mm. Kinematyka każdej części wyznaczona z modelu (`cad/blender/eksport.py`), nie wpisana ręcznie. Styki zamierzone (kółko–szyna, nakrętka–śruba itp.) **nie są pomijane**: każda para ma jawny limit zagłębienia (`cad/model.py` STYKI, `cad/szczegoly.py` STYKI_1DO1), przekroczenie o > 0,1 mm = KOLIZJA. Pominięte tylko pary nieruchome ramy (sprawdza je B-rep w `cad/model.py`). **To symulacja na modelu, nie pomiar na maszynie.**

**Wynik: OK – brak kolizji** w 6330 położeniach trajektorii; kontrola detektora OK, liczba klatek kontrolnych: 3 (celowo poza oknem ruchu albo z dawną wersją części). Pary poniżej wymaganego minimum po uwzględnieniu wyjątków: 0; 2–3 mm (UWAGA – sprawdzić przy montażu): 12.

Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna modyfikatorem Boolean EXACT (> 1 mm³ = kolizja); bez przecięcia – test „część w części” (promień) i najmniejszy prześwit; posadzka Z = 0 (frez i sonda mogą zejść niżej).

Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ 3 mm OK, 2–3 mm UWAGA, < 2 mm błąd poza jawnymi wyjątkami. Uzasadnienie: cięcie profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.

## Odcinki trajektorii

| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |
|---|---:|---:|---:|---|
| t=0 mm: obwód okna frezu, Z dół | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: obwód okna frezu, Z góra | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: raster wzdłuż X, Z dół | 125 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: raster wzdłuż Y, Z dół | 160 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: ruch Z w narożnikach i środku | 95 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: sonda rozłożona – obwód pola sondowania | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: sonda rozłożona – obwód pola sondowania, dotyk stopki | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: położenia skrajne z cad/model.py (sonda) | 4 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=0 mm: położenia skrajne z cad/model.py (frez przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: obwód okna frezu, Z dół | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: obwód okna frezu, Z góra | 441 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: raster wzdłuż X, Z dół | 125 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: raster wzdłuż Y, Z dół | 160 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: ruch Z w narożnikach i środku | 95 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: sonda rozłożona – obwód pola sondowania | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=19 mm: sonda rozłożona – obwód pola sondowania, dotyk stopki | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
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
| t=40 mm: sonda rozłożona – obwód pola sondowania, dotyk stopki | 417 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: położenia skrajne z cad/model.py (frez) | 8 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: położenia skrajne z cad/model.py (sonda) | 4 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |
| t=40 mm: położenia skrajne z cad/model.py (frez przy stopce środkowej) | 2 | 0 | 1,1 | tor_X_2080 × plyta_wozka_X |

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
| frez_diamentowy_6mm | material_deska | 1,0 | 1,0 |
| belka_rura_1x2 | sruba_X | 0,0 | 0,0 |
| belka_rura_1x2 | tor_X_2080 | 0,0 | 0,0 |
| frezarka_RT0701C | krociec_odciagu | 0,0 | 11,0 |
| frezarka_RT0701C | oslona_odciag | 0,0 | 3,0 |
| frezarka_RT0701C | tulejka_nakretka | 0,0 | 22,0 |
| jarzmo_nakretki_X | katownik_jarzma_1 | 0,0 | 0,0 |

Prześwity dopuszczone poniżej 2 mm (jawna lista `LUZY_PONIZEJ_MIN`, z dolną granicą): plyta_wozka_X × tor_X_2080 ≥ 1,0 mm, plyta_wozka_Y_L × szyna_Y_L ≥ 1,0 mm, plyta_wozka_Y_L × szyna_Y_R ≥ 1,0 mm, plyta_wozka_Y_R × szyna_Y_L ≥ 1,0 mm, plyta_wozka_Y_R × szyna_Y_R ≥ 1,0 mm.

## Kontrola detektora (kolizja oczekiwana)

| klatka | położenie | wykryte |
|---:|---|---|
| 4221 | kontrola detektora: Y o 40 mm za oknem (przód) – 0,0, −428,0, 18,0 | poprzeczka_P × tulejka_nakretka (przenikanie, 801 mm³); poprzeczka_P × oslona_odciag (przenikanie, 7349 mm³); poprzeczka_P × sonda_schowana (przenikanie, 40 mm³) |
| 4222 | kontrola detektora: Y o 40 mm za oknem (tył) – 0,0, 272,0, 18,0 | poprzeczka_T × kolo_Y_-1_+60_44 (przenikanie, 4330 mm³); poprzeczka_T × kolo_Y_+1_+60_44 (przenikanie, 4330 mm³); plyta_narozna_-1+1 × kolo_Y_-1_+60_44 (przenikanie, 303 mm³); lozysko_KP08_-1+1 × katownik_nakretki_Y_-1 (przenikanie, 24 mm³) |
| 4223 | kontrola detektora: śruba Y 985 mm z dawnej listy cięcia (przed poprawką) – 0,0, −78,0, 39,0 | silnik_Y_L × sruba_Y_L (przenikanie, 1532 mm³); silnik_Y_R × sruba_Y_R (przenikanie, 1532 mm³) |

## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż 15 mm)

| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |
|---:|---|---|---|---:|---|---|
| 1,1 | WYJĄTEK | tor_X_2080 | plyta_wozka_X | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,0 | UWAGA | oslona_odciag | material_deska | 2114 | −225,0, −388,0, 18,0 | t=19 mm: obwód okna frezu, Z dół |
| 2,0 | UWAGA | poprzeczka_P | oslona_odciag | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,2 | UWAGA | wspornik_stopki_+1 | plyta_wozka_X | 153 | 240,0, −108,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,2 | UWAGA | wspornik_stopki_-1 | plyta_wozka_X | 378 | −240,0, −73,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,3 | UWAGA | tor_X_2080 | jarzmo_nakretki_X | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,5 | UWAGA | stol_Z_SFU1605 | oslona_odciag | 442 | −240,0, −388,0, 35,0 | t=0 mm: obwód okna frezu, Z góra |
| 2,6 | UWAGA | poprzeczka_T | plyta_wozka_Y_L | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,6 | UWAGA | poprzeczka_T | plyta_wozka_Y_R | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,7 | UWAGA | plyta_narozna_+1+1 | plyta_wozka_Y_R | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,7 | UWAGA | plyta_narozna_-1+1 | plyta_wozka_Y_L | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,9 | UWAGA | zderzak_krancowki_Y_+1 | plyta_wozka_Y_R | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 2,9 | UWAGA | zderzak_krancowki_Y_-1 | plyta_wozka_Y_L | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 3,1 | OK | poprzeczka_T | kolo_Y_+1_+60_44 | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 3,1 | OK | poprzeczka_T | kolo_Y_-1_+60_44 | 221 | 240,0, 232,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_+1 | kolo_Y_+1_+60_44 | 134 | 240,0, −203,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_+1 | kolo_Y_+1_-60_44 | 158 | 240,0, −83,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_-1 | kolo_Y_-1_+60_44 | 134 | 240,0, −203,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 4,0 | OK | wspornik_stopki_-1 | kolo_Y_-1_-60_44 | 158 | 240,0, −83,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |
| 5,0 | OK | szyna_Y_L | plyta_wozka_X | 1 | −240,0, −388,0, −1,0 | t=0 mm: obwód okna frezu, Z dół |

Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.

## Pary nieruchome względem siebie (ta sama część złożenia)

Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< 1 mm³), par: 0 – brak. Najbliższe bez styku: nakretka_X × katownik_jarzma_2 3,0 mm, plyta_narozna_+1-1 × sprzeglo_Y_R 5,5 mm, plyta_narozna_-1-1 × sprzeglo_Y_L 5,5 mm, pret_M8_+1 × silnik_X 5,7 mm, pret_M8_-1 × silnik_X 5,7 mm, belka_rura_1x2 × silnik_X 6,4 mm.

**Zgodność z `cad/model.py`:** 42 położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w Blenderze wszystkie bez kolizji, zgodnie.

Plik `cad/out/blender/cnc-drewno_ruch.blend` (tworzy go `make blender`): animacja 6333 klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.
