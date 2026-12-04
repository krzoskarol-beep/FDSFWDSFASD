# Test kolizji w Blenderze – cnc-beton (model 1:1) (generowane: `make blender-1do1`)

Blender 5.0.1 (moduł bpy, bez okna). Model 1:1 z `cad/szczegoly.py` (śruby, nakrętki, podkładki, krańcówki, skrzynka elektroniki; bez przewodów – giętkie), tessellacja 0,05 mm. Kinematyka każdej części wyznaczona z modelu (`cad/blender/eksport.py`), nie wpisana ręcznie. Pary stykające się z założenia (kółko–szyna, nakrętka–śruba itp.) pominięte – te same reguły co `cad/model.py`. **To symulacja na modelu, nie pomiar na maszynie.**

**Wynik: OK – brak kolizji** w 526 położeniach trajektorii; detektor wykrył kolizji we wszystkich 1 klatkach kontrolnych (celowo poza oknem ruchu albo z dawną wersją części). Pary ruchome z prześwitem < 1 mm: 0; 1–2 mm (UWAGA – sprawdzić przy montażu): 13.

Metoda w każdej klatce: drzewa BVH (`mathutils.bvhtree`) → przecięcie trójkątów → objętość wspólna modyfikatorem Boolean EXACT (> 1 mm³ = kolizja); bez przecięcia – test „część w części” (promień) i najmniejszy prześwit; posadzka Z = 0 (frez i sonda mogą zejść niżej).

Sprawdzane tylko pary, które poruszają się względem siebie – pary nieruchome (śruba w swojej płycie, nakrętka na wsporniku) sprawdza dokładnie (B-rep) `cad/szczegoly.py` w położeniu odniesienia i 8 skrajnych; Boolean na siatkach myli się przy stykających się ścianach. Pominięte styki zamierzone: rolka krańcówki ↔ cel (osobny test krańcówek: brak styku w bazie, styk po nadjeździe 3 mm), osłona ↔ jej szczotka.

Kryterium prześwitu dla par, które poruszają się względem siebie: ≥ 2 mm OK, 1–2 mm UWAGA, < 1 mm błąd. Uzasadnienie: cięcie profili i otwory pod wkręty ±0,5 mm, luz kółek V, ugięcie pod siłą skrawania < 0,5 mm (docs/09) – razem do ~1 mm.

## Odcinki trajektorii

| odcinek | klatki | kolizje | najmniejszy prześwit par ruchomych [mm] | między |
|---|---:|---:|---:|---|
| obwód okna frezu, Z dół | 221 | 0 | 1,1 | szyna_Y_R × plyta_wozka_Y_R |
| obwód okna frezu, Z góra | 221 | 0 | 1,1 | szyna_Y_R × plyta_wozka_Y_R |
| raster wzdłuż X, Z dół | 39 | 0 | 1,1 | szyna_Y_R × plyta_wozka_Y_R |
| ruch Z w narożnikach do bazowania Z | 44 | 0 | 1,1 | szyna_Y_R × plyta_wozka_Y_R |
| bazowanie (X max, Y max, Z_BAZA) | 1 | 0 | 1,1 | szyna_Y_L × plyta_wozka_Y_L |
| kontrola detektora: Y o 40 mm za oknem (tył) | 1 | 1 (oczekiwane) | 0,0 | poprzeczka_T × nakretki_plyta_wozka_Y_L_N1 |

## Kontrola detektora (kolizja oczekiwana)

| klatka | położenie | wykryte |
|---:|---|---|
| 527 | Y o 40 mm za oknem (tył) – 0,0, 272,0, 60,0 | poprzeczka_T × kolo_Y_-1_+60_44 (przenikanie, 1067 mm³); poprzeczka_T × kolo_Y_-1_+60_44_lozyska (przenikanie, 1291 mm³); poprzeczka_T × kolo_Y_+1_+60_44 (przenikanie, 1067 mm³); poprzeczka_T × kolo_Y_+1_+60_44_lozyska (przenikanie, 1291 mm³) |

## Najmniejsze prześwity par ruchomych w całym ruchu (bliżej niż 15 mm)

| prześwit [mm] | ocena | część | część | klatka | X, Y, Z frezu | odcinek |
|---:|---|---|---|---:|---|---|
| 1,1 | UWAGA | szyna_Y_L | plyta_wozka_Y_L | 50 | 240,0, −378,0, −3,0 | obwód okna frezu, Z dół |
| 1,1 | UWAGA | szyna_Y_L | sruby_katownik_nakretki_Y_-1_R6 | 88 | 240,0, 2,0, −3,0 | obwód okna frezu, Z dół |
| 1,1 | UWAGA | szyna_Y_R | plyta_wozka_Y_R | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 1,1 | UWAGA | szyna_Y_R | sruby_katownik_nakretki_Y_+1_R6 | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 1,2 | UWAGA | poprzeczka_T | plyta_wozka_Y_L | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,2 | UWAGA | poprzeczka_T | plyta_wozka_Y_R | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,3 | UWAGA | sruba_Y_L | sruby_katownik_nakretki_Y_-1_N4 | 52 | 240,0, −358,0, −3,0 | obwód okna frezu, Z dół |
| 1,3 | UWAGA | sruba_Y_R | sruby_katownik_nakretki_Y_+1_N4 | 50 | 240,0, −378,0, −3,0 | obwód okna frezu, Z dół |
| 1,3 | UWAGA | sruba_X | sruby_katownik_nakretki_X_N4 | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 1,4 | UWAGA | plyta_narozna_+1+1 | plyta_wozka_Y_R | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,4 | UWAGA | plyta_narozna_-1+1 | plyta_wozka_Y_L | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 1,6 | UWAGA | tor_X_2040 | nakretki_jarzmo_X | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 1,9 | UWAGA | tor_X_2040 | sruby_jarzmo_X | 5 | −200,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 2,0 | OK | poprzeczka_P | oslona_odciag | 1 | −240,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 2,2 | OK | belka_rura_1x2 | nakretki_plyta_wozka_X_N1 | 16 | −90,0, −388,0, −3,0 | obwód okna frezu, Z dół |
| 2,2 | OK | krancowka_Y_L | nakretki_lozysko_KP08_-1+1 | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 2,2 | OK | krancowka_Y_R | nakretki_lozysko_KP08_+1+1 | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 2,5 | OK | poprzeczka_P | oslona_odciag_szczotka | 484 | −240,0, −388,0, 17,0 | ruch Z w narożnikach do bazowania Z |
| 2,5 | OK | plyta_narozna_+1+1 | krancowka_Y_R | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |
| 2,5 | OK | plyta_narozna_-1+1 | krancowka_Y_L | 111 | 240,0, 232,0, −3,0 | obwód okna frezu, Z dół |

Prześwit liczony od wierzchołków siatki do powierzchni – na łukach siatki dokładność ~0,05 mm.

## Pary nieruchome względem siebie (ta sama część złożenia)

Prześwit stały, nie zmienia się w ruchu. Styk ścian bez przenikania (< 1 mm³), par: 0 – brak. 

**Zgodność z `cad/model.py`:** 0 położeń skrajnych kontroli CadQuery (objętość wspólna OCC) – w Blenderze wszystkie bez kolizji, zgodnie.

Plik `cad/out/blender/cnc-beton (model 1:1)_ruch.blend` (tworzy go `make blender`): animacja 527 klatek – klatka = położenie z tabel wyżej; części mają właściwości `grupa` i `kinematyka_XYZ`.
