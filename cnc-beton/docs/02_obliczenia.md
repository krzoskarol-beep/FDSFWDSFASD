# 02. Obliczenia mechaniczne (wygenerowane)

> Plik generuje `python calc/mechanika.py`. Nie edytuj ręcznie – zmień `parametry.py`.
> **Status:** wszystkie liczby poniżej to obliczenia na modelach uproszczonych. Żadna nie została jeszcze potwierdzona pomiarem na maszynie. Założenia oznaczone **[DO WERYFIKACJI]** mają przypisany test w `docs/06_plan_testow.md`.

## 1. Siły skrawania – warianty jawne

Brak wiarygodnych danych katalogowych dla frezu diamentowego fi 6 mm w betonie, dlatego przyjęto trzy warianty i wszystkie dalsze obliczenia robiono dla każdego. **[DO WERYFIKACJI: T-F1 pomiar mocy frezarki i siły na wadze hakowej]**

| Wariant | Fxy [N] | Fz [N] | Kiedy |
|---|---:|---:|---|
| A lekki | 10 | 5 | płytki przejazd 0,3 mm, ostre narzędzie, gładki beton |
| B nominalny | 30 | 30 | przejazd 0,5 mm, fi 6 mm, 600 mm/min, typowy beton |
| C ciężki | 80 | 60 | trafienie w twarde kruszywo / tępe narzędzie / zbyt głęboki przejazd |

Sprawdzenie rzędu wielkości z energii właściwej (przejazd 0,5 x 6 mm, 600 mm/min, frez fi 6 mm, 25 000 obr/min, Fr/Ft = 1):

| u [J/mm³] | MRR [mm³/s] | v_c [m/s] | moc na narzędziu [W] | Ft [N] | Fxy [N] |
|---:|---:|---:|---:|---:|---:|
| 2 | 30,0 | 7,85 | 60 | 7,6 | 10,8 |
| 8 | 30,0 | 7,85 | 240 | 30,6 | 43,2 |
| 25 | 30,0 | 7,85 | 750 | 95,5 | 135,0 |

Wniosek: wariant B odpowiada u ≈ 8 J/mm³ (szlifowanie małym frezem). Wariant C (u = 25 J/mm³) wymagałby ~750 W na narzędziu – więcej, niż odda frezarka 710 W (wejście). Parametry przejazdu dobiera się tak, by moc mieściła się w ~250 W: przejazdy 0,3–0,5 mm, posuw 400–600 mm/min, ostatni przejazd wykańczający 0,1–0,2 mm.

## 2. Masy

| Zespół bramy | kg |
|---|---:|
| rura belki | 1,62 |
| tor X (2080) | 1,19 |
| płyty wózków Y (2 szt.) | 0,75 |
| płyta wózka X | 0,39 |
| kółka, kątowniki, śruby | 0,80 |
| stół Z SFU1605 100 mm | 1,70 |
| silniki X i Z | 0,72 |
| śruba X Tr8 + nakrętka | 0,35 |
| frezarka Makita RT0701C (bez podstawy) | 1,60 |
| uchwyt 65 mm + osłona z odciągiem | 0,60 |
| sonda | 0,15 |
| **brama razem** | **9,87** |
| (rama) szyny Y 2040 (2 szt.) | 1,84 |
| (rama) poprzeczki 2040 (2 szt.) | 1,32 |
| (rama) płyty narożne (4 szt.) | 0,39 |
| (rama) śruby Y + silniki Y + KP08 | 1,62 |
| (rama) stopki M10 (4 szt.) | 0,48 |
| (rama) stopki środkowe M10 + wsporniki 2" (2 szt.) | 0,36 |
| (rama) skrzynka elektroniki | 1,40 |
| **maszyna razem (bez balastu)** | **17,3** |

## 3. Belka bramy – ugięcie końca frezu w Y przy sile nominalnej

Siła Fy = 30 N działa na końcu frezu, 147 mm pod osią belki, więc skręca belkę momentem 4416 N·mm. Belka jest utwierdzona przeciw obrotowi przez wózki Y, a te przez pary kółek POM o rozstawie 120 mm (k = 1000 N/mm na kółko **[DO WERYFIKACJI T-M1]**).

| Belka | GJ [N·mm²] | EI poziome [N·mm²] | skręcanie [mm] | zginanie [mm] | wózki Y [mm] | **suma [mm]** |
|---|---:|---:|---:|---:|---:|---:|
| 2040 sama | 2.60e+08 | 1.17e+09 | 0,426 | 0,169 | 0,045 | **0,641** |
| 2080 (oszacowanie) | 5.72e+08 | 2.35e+09 | 0,194 | 0,085 | 0,045 | **0,324** |
| rura stal 1x2 14ga + 2040 | 6.19e+09 | 7.65e+09 | 0,018 | 0,026 | 0,045 | **0,089** |
| rura stal 1x2 14ga + 2080 (baza) | 6.51e+09 | 8.82e+09 | 0,017 | 0,022 | 0,045 | **0,085** |

Wybór: **rura stalowa 1"x2" 14 ga (J = 7.51e+04 mm⁴) z przykręconym torem 2080** (od rewizji K1 tor 2080 w bazie: kółka X na ściankach 2080, większy rozstaw pionowy kółek). Profil otwarty skręca się kilkanaście razy łatwiej niż rura zamknięta; rura kosztuje ~10–25 USD i jest w sklepach budowlanych. Po tej zmianie dominuje podatność kółek POM – dlatego wózki Y mają własne płyty z rozstawem kółek 120 mm zamiast gotowych płytek ~60 mm.

## 4. Sztywność w Z (bezpośrednio wpływa na głębokość)

| Element | k [N/mm] | ugięcie przy Fz = 30 N [mm] |
|---|---:|---:|
| belka (zginanie pionowe) | 3663 | 0,008 |
| szyny Y 2040 (2 szt., rozpiętość między podporami 455) | 4571 | 0,007 |
| kółka wózków Y | 4000 | 0,007 |
| kółka wózka X | 2000 | 0,015 |
| oś Z (śruba kulowa, prowadnice) | 50000 | 0,001 |
| uchwyt frezarki i jej łożyska | 3000 | 0,010 |
| **łącznie (szeregowo)** | **627** | **0,048** |

Konsekwencja: sonda mierzy przy ~3 N, frez tnie przy Fz 5–60 N. Różnica sił daje systematycznie płytszy grawer o 0,008–0,096 mm (wariant A–C). Kompensacja: ostatni przejazd wykańczający z małą siłą (0,1–0,2 mm) i korekta głębokości po teście T-G2 (pomiar rzeczywistej głębokości vs zadana).

## 5. Napęd XY: pasek GT2 czy śruba Tr8x8

Pasek GT2 6 mm: EA ≈ 9000 N **[DO WERYFIKACJI – zakres 7–12 kN]**, sztywność k = EA(1/L1 + 1/L2), najgorzej w środku osi. Śruba: rdzeń fi 6,2 mm szeregowo z nakrętką POM i łożyskiem (k_nakrętki ≈ 600 N/mm **[DO WERYFIKACJI T-M1]**).

| Oś | Wariant | F [N] | pasek k [N/mm] | pasek ugięcie [mm] | śruba k [N/mm] | śruba ugięcie [mm] |
|---|---|---:|---:|---:|---:|---:|
| Y (2 napędy) | A lekki | 10 | 94 | 0,107 | 1102 | 0,009 |
| Y (2 napędy) | B nominalny | 30 | 94 | 0,321 | 1102 | 0,027 |
| Y (2 napędy) | C ciężki | 80 | 94 | 0,856 | 1102 | 0,073 |
| X (1 napęd) | A lekki | 10 | 62 | 0,161 | 561 | 0,018 |
| X (1 napęd) | B nominalny | 30 | 62 | 0,483 | 561 | 0,053 |
| X (1 napęd) | C ciężki | 80 | 62 | 1,289 | 561 | 0,143 |

Wniosek: przy sile nominalnej pasek ugina się 0,3–0,6 mm, czyli więcej niż cała tolerancja boczna (0,5 mm), a pod siłą ciężką ponad 1 mm. Śruba Tr8x8 ugina się kilkanaście razy mniej i daje przełożenie, które pozwala zostać przy NEMA 17 (rozdz. 6). Prędkość nie jest tu ograniczeniem – grawer w betonie idzie 300–600 mm/min. **Wybór: śruba Tr8x8 + nakrętka antyluzowa POM w X i Y (Y – dwie śruby, dwa silniki), śruba kulowa 1605 w Z.** Wada śruby: pył krzemionkowy ściera nakrętkę POM – nakrętki to część eksploatacyjna (~3 USD/szt.), osłonięte szczotką/mieszkiem.

Budżet luzów (wartości typowe):

| Element | luz min [mm] | luz max [mm] |
|---|---:|---:|
| nakrętka Tr8 antyluzowa (sprężyna) | 0,02 | 0,05 |
| nakrętka Tr8 mosiężna bez kasowania | 0,10 | 0,25 |
| łożysko KP08 bez docisku osiowego | 0,03 | 0,10 |
| KP08 + 2 pierścienie zaciskowe (docisk) | 0,00 | 0,02 |
| sprzęgło kłowe/spiralne 5x8 | 0,00 | 0,03 |
| pasek GT2 + koło 20T (luz zęba) | 0,05 | 0,10 |
| SFU1605 (oś Z, klasa C7) | 0,01 | 0,03 |

Przyjęta konfiguracja (nakrętka antyluzowa + KP08 dociśnięte pierścieniami + sprzęgło) daje luz 0,02–0,10 mm na oś – poniżej tolerancji bocznej. **[DO WERYFIKACJI T-M3: czujnik zegarowy, zmiana kierunku]**

## 6. Momenty silników (NEMA 17 17HS19-2004S1 sprawdzony, nie założony)

Dostępny moment z przybliżonej krzywej T(n) = 0,85·0,59/(1+n/600) N·m przy 24 V **[DO WERYFIKACJI T-M4]**. Wymagany: T = F·p/(2π·η), p = 8 mm, η = 0,55 (Z: p = 5 mm, η = 0,85). F zawiera siłę skrawania, opór kółek 5 N i bezwładność przy 200 mm/s².

| Oś | Przypadek | F na silnik [N] | obr/min | T wymagany [N·m] | T dostępny [N·m] | zapas |
|---|---|---:|---:|---:|---:|---:|
| X | A lekki | 16,0 | 75 | 0,037 | 0,446 | 12,0 |
| X | B nominalny | 36,0 | 75 | 0,083 | 0,446 | 5,3 |
| X | C ciężki | 86,0 | 75 | 0,199 | 0,446 | 2,2 |
| X | przejazd 3000 mm/min | 6,0 | 375 | 0,014 | 0,309 | 22,2 |
| Y | A lekki | 8,5 | 75 | 0,020 | 0,446 | 22,7 |
| Y | B nominalny | 18,5 | 75 | 0,043 | 0,446 | 10,4 |
| Y | C ciężki | 43,5 | 75 | 0,101 | 0,446 | 4,4 |
| Y | przejazd 3000 mm/min | 3,5 | 375 | 0,008 | 0,309 | 38,2 |
| Z | A lekki | 33,9 | 60 | 0,032 | 0,456 | 14,3 |
| Z | B nominalny | 58,9 | 60 | 0,055 | 0,456 | 8,3 |
| Z | C ciężki | 88,9 | 60 | 0,083 | 0,456 | 5,5 |

Dla porównania: NEMA 17 z paskiem GT2/20T w Y przy wariancie C potrzebuje 0,271 N·m na silnik przy dostępnych 0,489 N·m (zapas 1,8) – działałby, ale ugięcie paska (rozdz. 5) i tak go dyskwalifikuje.

Prędkość krytyczna śruby Y (fi rdzenia 6,2 mm, 890,0 mm między osiami łożysk z `geometria.py` – ta sama liczba co w CAD, podparcie–podparcie): **931 obr/min**; przy 80 % to 5958 mm/min.
Prędkość krytyczna śruby X (fi rdzenia 6,2 mm, 700,7 mm między osiami łożysk z `geometria.py` – ta sama liczba co w CAD, podparcie–podparcie): **1502 obr/min**; przy 80 % to 9613 mm/min.

Ustawienie `$110/$111` max 3000 mm/min (375 obr/min) jest poniżej 80 % prędkości krytycznej obu śrub. Do rewizji K1 obliczenia przyjmowały 760 mm (Y) i 720 mm (X) – CAD ma 890 i 700,65 mm; test `tests/test_geometria.py` wykrywa przyszły rozjazd.

### Oś Z po E-stopie i zaniku zasilania (przegląd W6)

Zespół Z 3,35 kg → 32,9 N w dół. Śruba kulowa SFU1605 (p = 5 mm) jest odwracalna: moment cofający 0,0183–0,0235 N·m (sprawność wsteczna 0,70–0,90 [oszac.]). Silnik bez prądu trzyma tylko momentem zaczepowym 0,008–0,025 N·m [oszac., karta go nie podaje] – **nie da się wykluczyć opadania**. Dlatego silnik Z ma hamulec rozwierny: **17HS19-2004D-B070** (0,52 N·m, hamulec 24 V 0,70 N·m = 30 × moment cofający).

Masa zastępcza (masa + wirnik i śruba sprowadzone na oś): 28,3 kg → przyspieszenie swobodnego opadania ≤ 1,16 m/s² (bez tarcia i zaczepu – zachowawczo).

| układ | czas ruchu bez trzymania [s] | opadanie [mm] | ≤ 0,1 mm? |
|---|---:|---:|---|
| A: bez hamulca, zanik zasilania | do końca skoku | do 100 (do dołu) | NIE |
| B: hamulec na tym samym 24 V co sterowniki | 0,040 | 0,93 | NIE |
| C: cewka hamulca przez styk przekaźnika z cewką AC (zanik sieci) i łańcuch E-stop | 0,044 | 1,13 | NIE – zależy od czasów, T-Z1 |
| D: C + przeciwwaga McMaster 9293K119, sprężyna ≥ ciężaru, wyważona do ±0,5 N | 0,044 | 0,017 | TAK |
| **D najgorzej (wybrane): najsłabsza sprężyna 31,7 N < ciężar – masy nie da się ująć, zostaje 1,16 N w dół** | 0,044 | 0,040 | TAK |
| E-stop bez zaniku sieci (sterowniki trzymają, hamulec dodatkowo) | 0 | 0 | TAK |

**Wniosek: sam hamulec nie spełnia ≤ 0,1 mm (B, C), więc przeciwwaga jest w wersji bazowej.** Sprężyna o stałej sile 35,2 N ±10 % (31,7–38,8 N) na bębnie przy płycie Z, taśma do wózka stołu Z; masa wyważająca na wózku 0–0,7 kg (dla najsilniejszej sprężyny potrzeba 0,60 kg – mieści się). Wyważenie przy uruchomieniu: hamulec zwolniony, silnik bez prądu, dynamometr T4 na wózku – siła potrzebna do ruszenia w górę i w dół różni się o ≤ 2 × 0,5 N; jeśli sprężyna jest słabsza od ciężaru (trym 0 kg), zmierzone niewyważenie w dół ma być ≤ 1,16 N, inaczej wymiana sprężyny. Zaczep silnika trzyma na osi ≥ 10,1 N [oszac.] – więcej niż niewyważenie, więc po wyważeniu oś nie rusza nawet bez hamulca; liczba w tabeli pomija zaczep i tarcie. **Serwis:** bez frezarki sprężyna podnosi wózek siłą do 21,6 N – frezarkę wyjmować tylko przy zaciągniętym hamulcu (zasilanie wyłączone) i z wózkiem opartym na ograniczniku górnym.

Układ C: podtrzymanie 24 V zasilacza LRS-150-24 16 ms przy pełnym obciążeniu (przy postoju obciążenie jest małe – podtrzymanie dłuższe); hamulec zaczyna hamować po odpadzie przekaźnika AC (20 ms [oszac.]) + czasie zadziałania (40 ms [oszac.]). Wynik zależy od czasów, których karty nie podają – **NIEZWERYFIKOWANE**; rozstrzyga test T-Z1 (czujnik zegarowy pod uchwytem, wyciągnięcie wtyczki i E-stop w 5 wysokościach, ≤ 0,1 mm). Sprężyna gazowa odrzucona: siła zmienia się o 20–30 % na skoku, niewyważenie kilka N w części skoku.

## 7. Przekoszenie bramy

Wózek X przy jednej szynie: 90 % siły Fy idzie na bliższy napęd.

| Napęd | przesunięcie bliższej strony [mm] | dalszej [mm] | kąt [mm/m] |
|---|---:|---:|---:|
| śruba Tr8x8 | 0,049 | 0,005 | 0,066 |
| pasek GT2 6 mm | 0,578 | 0,064 | 0,778 |

Prostokątność po bazowaniu (dwie krańcówki Y, auto-squaring grblHAL, powtarzalność 0,05 mm): odchyłka 0,045 mm na 600 mm. Stosunek bazy kółek do rozstawu szyn = 0,18 (< 1/3) – przy jednym napędzie brama by się klinowała; dlatego Y ma dwa silniki. Ryzyko: jeśli jeden silnik zgubi kroki, brama się przekosi i zaklinuje. Ochrona: zapas momentu (rozdz. 6), bazowanie przed każdym zadaniem i kontrola pozycji po zadaniu.

## 8. Szyny Y i wpływ przesunięcia sondy

- ugięcie szyny pod ciężarem bramy (48 N na szynę): 0,021 mm – stałe dla danej pozycji Y, więc mapa wysokości je mierzy i kompensuje (sonda ma DY = 0, brama jest w tym samym Y przy pomiarze i frezowaniu);
- zmiana od Fz = 30 N: 0,007 mm (nie jest kompensowana, wchodzi do budżetu Z);
Rozpiętość szyny między podporami: 455 mm (stopki środkowe pod osią szyn – rewizja K1).
- ugięcie boczne obu szyn od Fx = 30 N: 0,025 mm (oś słaba 2040) – mieści się w tolerancji bocznej 0,5 mm; to największy składnik błędu w X;
- przesunięcie sondy o 60 mm w X zmienia ugięcie belki pod wózkiem X o 0,0008 mm – pomijalne.

## 9. Przyczepność podstawy (bez wiercenia)

Masa maszyny 17,3 kg. Siła tarcia = μ·(m·g − Fz). μ gumy na betonie: 0,60 czysty, 0,35 zapylony **[DO WERYFIKACJI T-B1: ciągnięcie ramy wagą hakową]**.

| Balast [kg] | Posadzka | Wariant | Tarcie [N] | Fxy [N] | Zapas |
|---:|---|---|---:|---:|---:|
| 0,0 | czysta | A lekki | 99 | 10 | 9,87 |
| 0,0 | czysta | B nominalny | 84 | 30 | 2,79 |
| 0,0 | czysta | C ciężki | 66 | 80 | 0,82 |
| 0,0 | zapylona | A lekki | 58 | 10 | 5,76 |
| 0,0 | zapylona | B nominalny | 49 | 30 | 1,63 |
| 0,0 | zapylona | C ciężki | 38 | 80 | 0,48 |
| 22,7 | czysta | A lekki | 232 | 10 | 23,23 |
| 22,7 | czysta | B nominalny | 217 | 30 | 7,24 |
| 22,7 | czysta | C ciężki | 199 | 80 | 2,49 |
| 22,7 | zapylona | A lekki | 136 | 10 | 13,55 |
| 22,7 | zapylona | B nominalny | 127 | 30 | 4,23 |
| 22,7 | zapylona | C ciężki | 116 | 80 | 1,45 |

Masa całkowita potrzebna do zapasu 2 na zapylonej posadzce:

| Wariant | masa min [kg] | balast ponad maszynę [kg] |
|---|---:|---:|
| A lekki | 6,3 | 0,0 |
| B nominalny | 20,5 | 3,2 |
| C ciężki | 52,7 | 35,4 |

Rozwiązanie: stopki z gumą + **2 worki piasku po 25 lb (22,7 kg)** na poprzeczkach. Pełny zapas 2 dla wariantu C wymagałby ~50 kg balastu – zamiast tego druga linia obrony:

**Reguła „silnik utknie, zanim rama się przesunie”.** Z balastem rama ślizga się przy 116 N (wariant C, zapylona). Dwa silniki Y przy pełnym prądzie pchają 510 N przy postoju (moment trzymający; w ruchu 75 obr/min 385 N) – przy zakleszczeniu frezu ruszyłaby rama, a tego nie da się potem odtworzyć. Ograniczenie prądu silników Y do ~0,37 A (18 % nominalnego) daje maks. 93 N (80 % progu poślizgu) i nadal zapas 2,0 dla wariantu B oraz 0,8 dla C – **wariant C w osi Y silnik zatrzyma** (utknięcie zamiast poślizgu), więc C tylko z mniejszym posuwem / głębokością albo z nadzorem siły (docs/10). Zgubione kroki da się naprawić ponownym bazowaniem; przesuniętej ramy – nie. Ustawienie prądu TMC2209 w grblHAL: `$140`/`$141` (mA) – patrz `docs/04_montaz_ustawienie_kalibracja.md`.

## 10. Co musi potwierdzić test fizyczny

| Założenie | Wartość przyjęta | Test |
|---|---|---|
| siły skrawania (warianty A/B/C) | 10/30/80 N | T-F1 |
| sztywność kółka POM | 1000 N/mm | T-M1 |
| sztywność nakrętki POM + KP08 | 600 N/mm | T-M1 |
| przekrój 2040 (I, J) | ±20 % | T-M2 |
| luz osi | 0,02–0,10 mm | T-M3 |
| krzywa momentu silnika | model 0,85·T/(1+n/600) | T-M4 |
| μ guma–beton zapylony | 0,35 | T-B1 |
| podatność w Z (głębokość) | 627 N/mm | T-G2 |

