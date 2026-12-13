# Test kolizji w Blenderze – cnc-beton (model 1:1) (generowane: `make blender-1do1`)

Blender 4.3.2 (moduł bpy, bez okna). Model 1:1 z `cad/szczegoly.py` (śruby, nakrętki, podkładki, krańcówki, skrzynka elektroniki; bez przewodów – giętkie), tessellacja 0,05 mm. Kinematyka każdej części wyznaczona z modelu (`cad/blender/eksport.py`), nie wpisana ręcznie. Styki zamierzone (kółko–szyna, nakrętka–śruba itp.) **nie są pomijane**: każda para ma jawny limit zagłębienia (`cad/model.py` STYKI, `cad/szczegoly.py` STYKI_1DO1), przekroczenie o > 0,1 mm = KOLIZJA. Pominięte tylko pary nieruchome ramy (sprawdza je B-rep w `cad/model.py`). **To symulacja na modelu, nie pomiar na maszynie.**

**Wynik: OK – brak kolizji** w 1150 położeniach trajektorii; kontrola detektora OK, liczba klatek kontrolnych: 1 (celowo poza oknem ruchu albo z dawną wersją części). Pary poniżej wymaganego minimum po uwzględnieniu wyjątków: 0; 2–3 mm (UWAGA – sprawdzić przy montażu): 44.

Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna modyfikatorem Boolean EXACT (> 1 mm³ = kolizja); bez przecięcia – test „część w części” (promień) i najmniejszy prześwit; posadzka Z = 0 (frez, sonda, szczotka, posadzka i kotwa_wkret mogą zejść niżej).

Sprawdzane tylko pary, które poruszają się względem siebie – pary nieruchome (śruba w swojej płycie, nakrętka na wsporniku) sprawdza dokładnie (B-rep) `cad/szczegoly.py` w położeniu odniesienia i 8 skrajnych. Styki zamierzone nie są pomijane: mają limit zagłębienia (rolka krańcówki ↔ cel 3 mm, osłona ↔ szczotka 5 mm, reszta z S.STYKI_1DO1); przekroczenie = KOLIZJA.

Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ 3 mm OK, 2–3 mm UWAGA, < 2 mm błąd poza jawnymi wyjątkami. Uzasadnienie: cięcie profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.

## Odcinki trajektorii

| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |
|---|---:|---:|---:|---|
| obwód pola graweru, Z dół | 209 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| obwód okna frezu, Z góra | 221 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| sonda rozłożona – obwód pola sondowania, przejazd | 209 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| sonda rozłożona – obwód pola sondowania, dotyk | 209 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| sonda rozłożona – obwód okna, przejazd nad akcesoriami | 221 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| raster wzdłuż X, Z dół | 36 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| ruch Z w narożnikach do bazowania Z | 44 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| bazowanie (X max, Y max, Z_BAZA) | 1 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| kontrola detektora: Y o 40 mm za oknem (tył) | 1 | 1 (oczekiwane) | 0,0 | poprzeczka_T × nakretki_plyta_wozka_Y_L_N1 |

## Styki zamierzone – największe zagłębienie w całym ruchu

| część | część | zagłębienie [mm] | limit [mm] |
|---|---|---:|---:|
| posadzka | frez_diamentowy_6mm | 3,0 | 3,0 |
| stol_Z_SFU1605 | stol_Z_SFU1605_lozyska | 2,0 | 2,0 |
| frezarka_RT0701C | oslona_odciag | 0,0 | 0,0 |
| nakretka_X | krancowka_X | 0,0 | 3,0 |
| oslona_odciag | krociec_odciagu | 0,0 | 0,0 |
| oslona_odciag | oslona_odciag_szczotka | 0,0 | 5,0 |
| oslona_odciag | sonda_schowana | 0,0 | 0,0 |
| posadzka | sonda_stopka | 0,0 | 0,0 |
| posadzka | sonda_trzpien | 0,0 | 0,0 |
| silnik_Z_walek | stol_Z_SFU1605_lozyska | 0,0 | 5,0 |
| silnik_Z_walek | stol_Z_SFU1605_wozek | 0,0 | 5,0 |
| sruba_X | nakretka_X | 0,0 | 0,0 |
| sruba_Y_L | nakretka_Y_-1 | 0,0 | 0,0 |
| sruba_Y_R | nakretka_Y_+1 | 0,0 | 0,0 |
| stol_Z_SFU1605 | stol_Z_SFU1605_wozek | 0,0 | 0,0 |
| stol_Z_SFU1605_prowadnice | stol_Z_SFU1605_lozyska | 0,0 | 2,0 |
| stol_Z_SFU1605_prowadnice | stol_Z_SFU1605_wozek | 0,0 | 0,0 |
| stol_Z_SFU1605_sruba_kulowa | stol_Z_SFU1605_lozyska | 0,0 | 2,0 |
| stol_Z_SFU1605_wozek | krancowka_Z | 0,0 | 3,0 |
| szyna_Y_L | kolo_Y_-1_+60_106 | 0,0 | 0,0 |
| szyna_Y_L | kolo_Y_-1_+60_44 | 0,0 | 0,0 |
| szyna_Y_L | kolo_Y_-1_-60_106 | 0,0 | 0,0 |
| szyna_Y_L | kolo_Y_-1_-60_44 | 0,0 | 0,0 |
| szyna_Y_R | kolo_Y_+1_+60_106 | 0,0 | 0,0 |
| szyna_Y_R | kolo_Y_+1_+60_44 | 0,0 | 0,0 |
| szyna_Y_R | kolo_Y_+1_-60_106 | 0,0 | 0,0 |
| szyna_Y_R | kolo_Y_+1_-60_44 | 0,0 | 0,0 |
| tor_X_2080 | kolo_X_+50_198 | 0,0 | 0,0 |
| tor_X_2080 | kolo_X_+50_97 | 0,0 | 0,0 |
| tor_X_2080 | kolo_X_-50_198 | 0,0 | 0,0 |
| tor_X_2080 | kolo_X_-50_97 | 0,0 | 0,0 |
| zderzak_krancowki_Y_+1 | krancowka_Y_R | 0,0 | 3,0 |
| zderzak_krancowki_Y_-1 | krancowka_Y_L | 0,0 | 3,0 |

Prześwity dopuszczone poniżej 2 mm (jawna lista `LUZY_PONIZEJ_MIN`, z dolną granicą): plyta_wozka_X × tor_X_2080 ≥ 1,0 mm, plyta_wozka_Y_L × szyna_Y_L ≥ 1,0 mm, plyta_wozka_Y_L × szyna_Y_R ≥ 1,0 mm, plyta_wozka_Y_R × szyna_Y_L ≥ 1,0 mm, plyta_wozka_Y_R × szyna_Y_R ≥ 1,0 mm.

## Kontrola detektora (kolizja oczekiwana)

| klatka | położenie | wykryte |
|---:|---|---|
| 1151 | Y o 40 mm za oknem (tył) – 0,0, 272,0, 60,0 | poprzeczka_T × kolo_Y_-1_+60_44 (przenikanie, 1067 mm³); poprzeczka_T × kolo_Y_-1_+60_44_lozyska (przenikanie, 1291 mm³); poprzeczka_T × kolo_Y_+1_+60_44 (przenikanie, 1067 mm³); poprzeczka_T × kolo_Y_+1_+60_44_lozyska (przenikanie, 1291 mm³) |

## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż 15 mm)

| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |
|---:|---|---|---|---:|---|---|
| 1,1 | WYJĄTEK | szyna_Y_L | plyta_wozka_Y_L | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 1,1 | WYJĄTEK | szyna_Y_R | plyta_wozka_Y_R | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 1,1 | WYJĄTEK | tor_X_2080 | plyta_wozka_X | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,0 | UWAGA | poprzeczka_P | oslona_odciag | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | czujnik_dlugosci_wspornik | plyta_wozka_X | 407 | −240,0, −158,0, 60,0 | obwód okna frezu, Z góra |
| 2,2 | UWAGA | plyta_wozka_X | tulejki_wspornik_prowadnika_Y_staly | 76 | 240,0, −58,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | plyta_wozka_X | tulejki_wspornik_stopki_+1 | 72 | 240,0, −98,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | plyta_wozka_X | tulejki_wspornik_stopki_-1 | 399 | −240,0, −78,0, 60,0 | obwód okna frezu, Z góra |
| 2,2 | UWAGA | podkladka_wspornik | plyta_wozka_X | 64 | 240,0, −178,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | wspornik_prowadnika_Y_staly | plyta_wozka_X | 75 | 240,0, −68,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | wspornik_stopki_+1 | plyta_wozka_X | 71 | 240,0, −108,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | wspornik_stopki_-1 | plyta_wozka_X | 399 | −240,0, −78,0, 60,0 | obwód okna frezu, Z góra |
| 2,2 | UWAGA | plyta_wozka_X | tulejki_czujnik_dlugosci_wspornik | 409 | −240,0, −178,0, 60,0 | obwód okna frezu, Z góra |
| 2,2 | UWAGA | plyta_wozka_X | tulejki_podkladka_wspornik | 64 | 240,0, −178,0, −3,0 | obwód pola graweru, Z dół |
| 2,2 | UWAGA | czujnik_dlugosci_mikrolacznik | frez_diamentowy_6mm | 816 | −240,0, −68,0, 15,0 | sonda rozłożona – obwód pola sondowania, dotyk |
| 2,3 | UWAGA | sruba_Y_L | nakretki_katownik_nakretki_Y_-1_N4 | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,3 | UWAGA | sruba_Y_R | nakretki_katownik_nakretki_Y_+1_N4 | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,3 | UWAGA | sruba_X | nakretki_jarzmo_X_N4 | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,3 | UWAGA | tor_X_2080 | jarzmo_nakretki_X | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |
| 2,4 | UWAGA | szyna_Y_L | sruby_katownik_nakretki_Y_-1_R6 | 1 | −180,0, −388,0, −3,0 | obwód pola graweru, Z dół |

Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.

## Pary nieruchome względem siebie (ta sama część złożenia)

Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< 1 mm³), par: 0 – brak. 

**Zgodność z `cad/model.py`:** 0 położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w Blenderze wszystkie bez kolizji, zgodnie.

Plik `cad/out/blender/cnc-beton (model 1:1)_ruch.blend` (tworzy go `make blender`): animacja 1151 klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.
