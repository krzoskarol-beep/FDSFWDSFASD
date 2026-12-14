# Model 1:1 – grawerka do betonu (generowane: `make szczegoly`)

> Wygenerowano z bieżącego stanu repozytorium (`python cad/dok_1do1.py`); testów pytest w `tests/`: 368 (zebrane przez pytest, jak README; docs/19 podaje stan ze swojego dnia).

Model szczegółowy zbudowany z modelu uproszczonego (`cad/model.py`) i rysunków płaskich (`cad/plaskie.py`): każda płyta ma otwory z rysunku DXF, każde połączenie ma śrubę o długości z typoszeregu ISO (dobraną do grubości pakietu i długości gwintu), podkładki i nakrętki, części kupne mają wymiary z ofert. Skrzynka elektroniki i przewody z trasami. **To model i symulacja – nie pomiar na maszynie.** Wymiary części kupnych do sprawdzenia suwmiarką po dostawie (docs/07 drewno, docs/06 beton).

## Wynik

- detale: **275** (+ 12 przewodów), drobne złączne i kupne: **426 szt.**
- kolizje montażowe (objętość wspólna > 1 mm³, także każda śruba): **0** w położeniu odniesienia (0.0, -78.0, 25.0) i **0** w 8 położeniach skrajnych (narożniki okna × Z dół / Z bazowania)
- krańcówki: **4/4** – w położeniu bazowania nic nie dotyka rolki, po nadjeździe 3 mm rolka styka się z celem
- przewód E6: potrzeba **22,93 m** do cięcia, w BOM 30,48 m = 2 × szpula 50 ft (wystarcza; jedna szpula 15,24 m – za mało)
- test kolizji w ruchu (Blender, model 1:1): **OK – brak kolizji** w 1150 położeniach trajektorii; kontrola detektora OK, liczba klatek kontrolnych: 1 (celowo poza oknem ruchu albo z dawną wersją części). Pary poniżej wymaganego minimum po uwzględnieniu wyjątków: 0; 2–3 mm (UWAGA – sprawdzić przy montażu): 44. – [raport](../cad/out/kolizje_blender_1do1.md)

Pliki: `cad/out/grawerka_1do1.step.zip` (STEP, kolory części), `cad/out/blender_1do1/model_1do1.blend` (Blender: kolekcje wg zespołów, materiały PBR, w każdym obiekcie właściwości `bom`, `opis`, `material`, `zespol`, `sztuki`), `cad/out/model_1do1.json` (pełne zestawienie).

## Widoki

**całość – rama, brama, wózek X, oś Z, skrzynka elektroniki i przewody**

![calosc](img/model_1do1_calosc.jpg)

**narożnik przedni: silnik Y, sprzęgło, KP08, uchwyt N8 pod płytą, stopka M10**

![naroznik_y](img/model_1do1_naroznik_y.jpg)

**wózek Y: płyta, kółka V z tulejkami mimośrodowymi, nakrętka Y na kątowniku, krańcówka Y**

![wozek_y](img/model_1do1_wozek_y.jpg)

**wózek X: jarzmo (płytki + kątowniki k1/k2), nakrętka X na kątowniku, kółka X, krańcówka X**

![wozek_x](img/model_1do1_wozek_x.jpg)

**oś Z: stół SFU1605, silnik Z, uchwyt frezarki, krańcówka Z i zderzak, osłona i króciec odciągu**

![os_z](img/model_1do1_os_z.jpg)

**jednostka centralna: puszka ABS 300×200×130, SKR Pico, zasilacz LRS-150-24, K1/K2 na szynie DIN, START/STOP/SA1, IoT Relay, dławnice**

![elektronika](img/model_1do1_elektronika.jpg)

**okablowanie: trasy przewodów silników, krańcówek, sondy i frezarki**

![okablowanie](img/model_1do1_okablowanie.jpg)

**prowadniki kablowe 15×30 R38: łańcuch Y na posadzce przy prawej szynie, łańcuch X na korytku za belką, wsporniki z płaskownika i płytka na jarzmie, wiązki w łańcuchach**

![prowadniki](img/model_1do1_prowadniki.jpg)

## Ustalenia z modelu 1:1 (obliczone na modelu)

| co | ustalenie |
|---|---|
| Śruba Y | 930 mm (nie 940): 12 mm w sprzęgle 5–8, 3 mm za tylnym KP08; sprzęgło 8,5 mm od czoła silnika. |
| Śruba X | 685 mm (nie 720): KFL08 na lewej płycie, sprzęgło X wewnątrz prawej płyty. |
| Bloki N4 | Trzy bloki 34 × 33 × 12 na jarzmie X i kątownikach Y. Pod nakrętki M5 po jednym pierścieniu 7,6 × 5,3 × 2,5 mm. Potwierdzić docisk i utrzymanie nakrętek w gniazdach na prototypie. |
| Mocowanie przy szynach | Łby stożkowe M5 kątowników Y i stołu Z wpuszczone o 1,3 mm. Dystanse wsporników 5 mm, złożone z tulejki R10 i podkładki M5 na śrubę M3. |
| Płyta narożna | 100 × 57,5 mm (było 75): wewnętrzna krawędź w licu poprzeczki. Przy Y max dolne koło Y wjeżdżało 2,8 mm w płytę – reguła „koło–płyta” była dozwolona dla płyty wózka i maskowała płytę narożną (teraz „koło–płyta_wozka”). Wykryte kontrolą 1:1 w położeniach skrajnych. |
| Krańcówki | Y: na zewn. ścianie płyty wózka Y, tył-dół, na podkładce 6,35 mm (ścinek R3), rolka na ucho tylnego KP08. X: na wsporniku z pasa R4 przy prawej płycie, rolka na blok nakrętki X. Z: na górnym bloku stołu Z, zderzak na wózku Z, zadziała przy Z = Z_BAZA. |
| Śruby stołu Z | M5 ISO 10642 (łeb stożkowy) wpuszczone od strony toru X – łeb walcowy był 0,75 mm od toru 2080 (test ruchu 1:1, drewno); otwory trasowane z części i fazowane 90° do Ø13,8. |
| Kółka dolne Y | śruby z łbem grzybkowym ISO 7380 (łeb walcowy wchodził pod krańcówkę). |
| Króciec odciągu | z kolankiem – prosty przecinał pierścień obejmy (1,6 mm). |
| Przewód E6 | trasy z modelu w 8 położeniach skrajnych (+15 % i 0,3 m na zakończenia) – patrz tabela przewodów; jedna szpula 50 ft (15,24 m) nie wystarcza. |
| Nakrętka antyluzowa | korpus Ø13 wg ofert; gwinty M3 na PCD 16 zostawiają ~0 mm ścianki do otworu Ø13,5 – zmierzyć nakrętkę po dostawie, potem trasować otwory (największe ryzyko geometrii). |
| Skrzynka (E14) | 300×200×130 z szyną DIN: K1 (E7) + LADN11 (E17), K2 (E9), START/STOP (E10), SA1 (E11), Q1 (E13), F1/F2 i listwa (E15) – układ z docs/13 sprawdzony kontrolą montażową. Poprzednia puszka 250×180×110 bez K1/K2 była nieaktualna względem BOM i została zastąpiona. |
| Balast | worki 25 lb przewieszone przez poprzeczki na zewnątrz ramy, w X między stopkami kotwiącymi. Worek na środku poprzeczki wchodził we frezarkę (przód) i w tor X (tył) przy skrajnym Y – kolizję wykrył model po dodaniu balastu do złożenia; prześwity liczy geometria.balast_bilans. |
| Akcesoria i posadzka w 1:1 | czujnik długości (z mikrołącznikiem BL), podkładka, wzorzec poślizgu, posadzka i balast są w złożeniu 1:1 (przez cad/model.py zloz). Test ruchu ma klatki sondy rozłożonej w dotyku (frez Z 15, stopka na posadzce), nie tylko w przejeździe Z 20. |
| Przewody ruchome | zamiast masztu z balanserami (commit 5c0cda8) dwa prowadniki kablowe 15×30 R38 (rozdz. „Prowadniki kablowe”): wiązka głowicy w łańcuchu X, wszystkie przewody bramy w łańcuchu Y. Łańcuch jest bryłą 1:1 w każdym położeniu (odcinek górny, łuk 180°, odcinek dolny), trasy przewodów biegną w jego wnętrzu i są sprawdzane z częściami w położeniu odniesienia i w 8 skrajnych. Wąż odciągu nie jest częścią modelu (osłona z króćcem zostaje; odkurzacz i blokada prądowa odciągu bez zmian). |

- **uchwyt silnika Y**: podstawa uchwytu N8 musi leżeć POD płytą narożną (oś silnika 15 mm nad płytą = wysokość osi KP08; zwykły uchwyt na płycie dałby oś ~25 mm wyżej) i być skrócona do 22 mm – inaczej trafia w dolną nakrętkę stopki M10

## Jednostka centralna (elektronika)

Puszka ABS 300×200×130 (E14) przy narożniku przednim prawym; w środku SKR Pico (grblHAL), zasilacz LRS-150-24, stycznik K1 z blokiem LADN11 i przekaźnik zaniku sieci K2 na szynie DIN, listwa zaciskowa, bezpieczniki F1/F2, gniazdo Q1 z wyłącznikiem głównym; na pokrywie E-stop, START, STOP i przełącznik PRACA/POMIAR; przekaźnik IoT Relay (frezarka – gniazdo normally OFF) na zewnątrz przy puszce, dławnice PG7 w ściance. Układ i sekwencje: docs/13 (beton).

| element | materiał | BOM | opis |
|---|---|---|---|
| skrzynka_korpus | ABS szary (puszka sterownika) – półprzezroczysty na renderach | E14 | puszka ABS 300 × 200 × 130 |
| skrzynka_pokrywa | ABS szary (puszka sterownika) – półprzezroczysty na renderach | E14 | pokrywa z otworami Ø22,5 na E-stop, START, STOP i przełącznik PRACA/POMIAR |
| skrzynka_zasilacz_LRS-150-24 | stal ocynkowana (obudowa zasilacza LRS-150-24) | E2 | Mean Well LRS-150-24 (159 × 97 × 30), 24 V 6,5 A |
| skrzynka_SKR_Pico | laminat FR4, maska czarna (SKR Pico) | E1 | BTT SKR Pico 85 × 56 (grblHAL), 4 × TMC2209 |
| skrzynka_SKR_Pico_elementy | aluminium – pokrywy silnika | E1 | radiatory sterowników, tuleje |
| skrzynka_listwa_zaciskowa | tworzywo białe (listwa zaciskowa) | E15 | złączki 10 tor (24 V, GND, łańcuch E-stop → S_stow → przekaźnik) |
| skrzynka_szyna_DIN | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | E15 | szyna DIN 35 mm pod K1 i K2 |
| skrzynka_K1_stycznik | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E7 | K1 stycznik Schneider LC1D09BD (cewka 24 V DC) na szynie DIN – gabaryt katalogowy |
| skrzynka_K1a_LADN11 | tworzywo białe (listwa zaciskowa) | E17 | K1a blok pomocniczy LADN11 (53-54 NO do wejścia E-stop grblHAL) |
| skrzynka_K2_przekaznik | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E9 | K2 przekaźnik zaniku sieci TE KUP-11A55 w gnieździe DIN – gabaryt przybliżony |
| skrzynka_bezpieczniki_F1_F2 | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E15 | oprawki bezpieczników F1 T 1 A (K1) i F2 T 0,5 A (hamulec Z) |
| skrzynka_gniazdo_Q1 | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E13 | Q1 gniazdo IEC C14 z wyłącznikiem głównym i bezpiecznikiem (ścianka +X) |
| skrzynka_START | tworzywo zielone (przycisk START) | E10 | SB1 przycisk START (zielony, NO) – załącza K1 (docs/13) |
| skrzynka_STOP | tworzywo czerwone (grzybek E-stop) | E10 | SB2 przycisk STOP (czerwony, NC) – w łańcuchu cewki K1 |
| skrzynka_przelacznik_SA1 | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E11 | SA1 przełącznik PRACA/POMIAR (bloki E11 + E16) |
| skrzynka_E-stop | tworzywo czerwone (grzybek E-stop) | E4 | wyłącznik awaryjny grzybkowy, 2 styki NC (kanał 1 → cewka K1, kanał 2 → wejście E-stop grblHAL przez K1a, docs/13) |
| skrzynka_E-stop_tabliczka | tworzywo żółte (tabliczka E-stop) | E4 | tabliczka E-stop |
| skrzynka_dlawnice | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E8 | 10 × dławnica PG7 |
| przekaznik_IoT | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E3 | IoT Power Relay (~140 × 75 × 55, wymiar przybliżony): wejście 3–48 V DC, gniazda: normally OFF – frezarka, always ON – odkurzacz |

## Okablowanie

Długość z modelu = najdłuższa trasa w 8 położeniach skrajnych; do cięcia = ×1,15 + 0,3 m.

| przewód | od | do | BOM | trasa | z modelu [m] | do cięcia [m] |
|---|---|---|---|---|---:|---:|
| przewod_silnik_Y_L | silnik Y L | SKR Pico – sterownik Y | E6 | po posadzce przed ramą i przed workiem balastu (osłona przejazdowa / taśma), dławnica | 1,25 | 1,74 |
| przewod_silnik_Y_R | silnik Y R | SKR Pico – sterownik E (Y2) | E6 | po posadzce przed ramą i przed workiem balastu (osłona przejazdowa / taśma), dławnica | 0,19 | 0,52 |
| przewod_24V_przekaznik | listwa: łańcuch E-stop → S_stow | IoT Relay wejście „+/−” (− do FAN1/GPIO17) | E7 | z dławnicy po posadzce do przekaźnika | 0,28 | 0,62 |
| przewod_siec_zasilacz | zasilacz LRS-150-24 (przez bezpiecznik) | gniazdo sieciowe (z RCD) | E7 | osobna dławnica w ściance +X | 0,17 | 0,49 |
| przewod_silnik_Z | silnik Z | SKR Pico – sterownik Z | E6 | łańcuch X i Y, po posadzce do własnej dławnicy | 2,76 | 3,47 |
| przewod_krancowka_Z | krańcówka Z | SKR Pico Z-STOP | E6 | łańcuch X i Y, po posadzce do własnej dławnicy | 2,84 | 3,56 |
| przewod_sonda | sonda | SKR Pico probe GPIO22 + S_stow w łańcuchu 24 V | E6 | łańcuch X i Y, po posadzce do własnej dławnicy | 3,09 | 3,85 |
| przewod_frezarka | frezarka (przewód fabryczny 2,5 m) | IoT Relay – gniazdo normally OFF | W1 | łańcuch X i Y, po posadzce do gniazda przekaźnika (w łańcuchach obok E6 – E6 ekranowane; przegroda w łańcuchu NIEZWERYFIKOWANE) | 2,82 | 3,55 |
| przewod_silnik_X | silnik X | SKR Pico – sterownik X | E6 | łańcuch Y, po posadzce do własnej dławnicy | 1,57 | 2,11 |
| przewod_krancowka_X | krańcówka X | SKR Pico X-STOP | E6 | łańcuch Y, po posadzce do własnej dławnicy | 1,73 | 2,29 |
| przewod_krancowka_Y_R | krańcówka Y R | SKR Pico E0-STOP (Y2) | E6 | łańcuch Y, po posadzce do własnej dławnicy | 1,68 | 2,23 |
| przewod_krancowka_Y_L | krańcówka Y L | SKR Pico Y-STOP | E6 | łańcuch Y, po posadzce do własnej dławnicy | 2,48 | 3,16 |

## Prowadniki kablowe (łańcuchy)

Dwa łańcuchy 15 × 30 R38 (R13, wnętrze wysokość × szerokość; zewn. 19 × 40). Każdy w modelu: odcinek górny przy końcu ruchomym, łuk 180°, odcinek dolny przy końcu stałym; łuk przesuwa się o połowę ruchu końca. Maszt z balanserami i wąż odciągu usunięto z projektu 2026-12-07 (ostatnia wersja z masztem: commit 5c0cda8).

| łańcuch | gdzie | koniec ruchomy | koniec stały | długość między złączami [mm] | przewodów | przekrój przewodów [mm²] | zapełnienie wnętrza |
|---|---|---|---|---:|---:|---:|---:|
| X | za belką, na korytku z kątownika 2" (R4c) między płytami wózków Y, Z 125,9–220,9 | płytka na jarzmie wózka X (2 × M4 kątownika k2) | korytko, X −19 (środek ruchu końca) | 360 | 4 | 102 | 23 % |
| Y | na posadzce przy prawej szynie, X 420–460 (poza stopkami narożnymi) | wspornik gięty na zewn. ścianie płyty wózka Y R (R14, 2 × M5) | wspornik gięty w rowku szyny Y R (R14, 2 × M3 + nakrętki T R6b, dystanse R10) | 451 | 8 | 187 | 42 % |

- dlaczego 15 × 30, a nie 10 × 15: w łańcuchu Y jest 8 przewodów o łącznym przekroju 187 mm² – więcej niż całe wnętrze 10 × 15 (150 mm²); przy 15 × 30 zapełnienie 42 %. Wiązka Y leży w dwóch warstwach (zewnętrzna: frezarka i głowica + silnik X; wewnętrzna: krańcówki X, Y R, Y L), żeby ominąć łby śrub języków złączy.
- przewód frezarki 230 V leży w obu łańcuchach obok E6 (E6 – przewód ekranowany). Przegroda w łańcuchu (separator) – w ofertach nie ma; potrzeba wg oceny elektryka – **NIEZWERYFIKOWANE**.
- promień R38 przyjęto jako promień osi łańcucha; czy oferta podaje promień osi czy wewnętrzny – **NIEZWERYFIKOWANE** (gdy to promień wewnętrzny, odstęp odcinków rośnie o wysokość ogniwa, ~19 mm: sprawdzić przed wierceniem wsporników).
- R38 to mniej niż 7,5 × Ø przewodu frezarki (typowe minimum dla przewodów do pracy w łańcuchu) – trwałość przewodu przy zginaniu **NIEZWERYFIKOWANE**; przewód frezarki nie jest przewodem do łańcuchów.
- wymiary i otwory końcówek (złączy) są w modelu bryłą zastępczą (korpus 20 mm, język 18 mm, 2 × M4 ± 16 mm) – **NIEZWERYFIKOWANE**; otwory wsporników trasować z końcówki po dostawie.
- odcinek górny łańcucha X wisi nad korytkiem bez podparcia na długości do ~240 mm (łańcuch samonośny) – ugięcie **NIEZWERYFIKOWANE**; korytko nie ma tylnej burty (łańcuch prowadzony tylko spodem).
- kontrola przewodów (odcinek po odcinku: objętość wspólna z częścią > 0,5 mm³; pomijane tylko złącze na początku i dławnica / gniazdo na końcu): **0** przenikań w położeniu odniesienia i w 8 położeniach skrajnych

## Krańcówki (test na modelu)

| krańcówka | oś | styk w bazie | styk po nadjeździe 3 mm | wynik |
|---|---|---|---|---|
| krancowka_X | X | – | nakretka_X | OK |
| krancowka_Y_L | Y | – | zderzak_krancowki_Y_-1 | OK |
| krancowka_Y_R | Y | – | zderzak_krancowki_Y_+1 | OK |
| krancowka_Z | Z | – | stol_Z_SFU1605_wozek | OK |

## Złączne i drobne kupne (z modelu – każda sztuka ma bryłę)

| pozycja | szt. |
|---|---:|
| dławnica PG7 (E8) | 10 |
| krańcówka mechaniczna (E5) | 4 |
| kątownik narożny 2020 (R9) | 10 |
| nakrętka M10 ISO 4032 | 10 |
| nakrętka M3 samokontrująca ISO 7040 | 2 |
| nakrętka M4 samokontrująca ISO 7040 | 16 |
| nakrętka M5 samokontrująca ISO 7040 | 47 |
| nakrętka M8 ISO 4032 | 4 |
| nakrętka T M3 do V-slot | 10 |
| nakrętka T M5 do V-slot | 32 |
| pierścień N4 Ø7,6/5,3 × 2,5 mm | 6 |
| podkładka M10 ISO 7089 | 4 |
| podkładka M3 ISO 7089 | 2 |
| podkładka M4 ISO 7089 | 16 |
| podkładka M5 ISO 7089 | 86 |
| podkładka M8 ISO 7089 | 4 |
| tulejka Al Ø10 × 4 (dystans wspornika) | 10 |
| tulejka dystansowa 6 mm (N1) | 6 |
| tulejka mimośrodowa 6 mm (N1) | 6 |
| wkręt do betonu 7,5×60 (R12) | 4 |
| worek piasku 25 lb (P2) | 2 |
| śruba M3×10 ISO 10642 (imbus, łeb stożkowy) | 4 |
| śruba M3×12 ISO 4762 (imbus, łeb walcowy) | 2 |
| śruba M3×12 ISO 7380 (imbus, łeb grzybkowy) | 10 |
| śruba M3×16 ISO 4762 (imbus, łeb walcowy) | 6 |
| śruba M3×6 ISO 4762 (imbus, łeb walcowy) | 8 |
| śruba M3×8 ISO 4762 (imbus, łeb walcowy) | 2 |
| śruba M4×12 ISO 7380 (imbus, łeb grzybkowy) | 6 |
| śruba M4×16 ISO 10642 (imbus, łeb stożkowy) | 2 |
| śruba M4×16 ISO 7380 (imbus, łeb grzybkowy) | 6 |
| śruba M4×25 ISO 7380 (imbus, łeb grzybkowy) | 2 |
| śruba M5×10 ISO 10642 (imbus, łeb stożkowy) | 4 |
| śruba M5×10 ISO 7380 (imbus, łeb grzybkowy) | 8 |
| śruba M5×12 ISO 7380 (imbus, łeb grzybkowy) | 8 |
| śruba M5×14 ISO 7380 (imbus, łeb grzybkowy) | 2 |
| śruba M5×16 ISO 10642 (imbus, łeb stożkowy) | 4 |
| śruba M5×20 ISO 10642 (imbus, łeb stożkowy) | 4 |
| śruba M5×20 ISO 4762 (imbus, łeb walcowy) | 12 |
| śruba M5×20 ISO 7380 (imbus, łeb grzybkowy) | 8 |
| śruba M5×25 ISO 4762 (imbus, łeb walcowy) | 2 |
| śruba M5×25 ISO 7380 (imbus, łeb grzybkowy) | 2 |
| śruba M5×30 ISO 4762 (imbus, łeb walcowy) | 12 |
| śruba M5×30 ISO 7380 (imbus, łeb grzybkowy) | 4 |
| śruba M5×35 ISO 4762 (imbus, łeb walcowy) | 1 |
| śruba M5×8 ISO 7380 (imbus, łeb grzybkowy) | 16 |

## Części i materiały

### rama (89)

| detal | materiał | BOM | opis |
|---|---|---|---|
| poprzeczka_P | aluminium 6063-T5 anodowane (profil V-slot) | R1 | profil 2040 V-slot, 680 mm, oś X |
| szyna_Y_L | aluminium 6063-T5 anodowane (profil V-slot) | R1 | profil 2040 V-slot, 950 mm, oś Y |
| poprzeczka_T | aluminium 6063-T5 anodowane (profil V-slot) | R1 | profil 2040 V-slot, 680 mm, oś X |
| szyna_Y_R | aluminium 6063-T5 anodowane (profil V-slot) | R1 | profil 2040 V-slot, 950 mm, oś Y |
| plyta_narozna_-1-1 | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta narożna 100 × 57.5 (plaskie.plyta_narozna, DXF) |
| katowniki_narozne_-1-1 | aluminium – odlew (obejma, kątowniki narożne) | R9 | kątownik narożny 20×20×20 (2 na złącze) |
| stopka_-1-1_guma | guma (podstawy stopek, podkładki) | R5 | podstawa gumowa stopki |
| stopka_-1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R5 | stopka poziomująca M10, talerz Ø36 z przegubem, guma Ø40 (R5) |
| plyta_narozna_-1+1 | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta narożna 100 × 57.5 (plaskie.plyta_narozna, DXF) |
| katowniki_narozne_-1+1 | aluminium – odlew (obejma, kątowniki narożne) | R9 | kątownik narożny 20×20×20 (2 na złącze) |
| stopka_-1+1_guma | guma (podstawy stopek, podkładki) | R5 | podstawa gumowa stopki |
| stopka_-1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R5 | stopka poziomująca M10, talerz Ø36 z przegubem, guma Ø40 (R5) |
| plyta_narozna_+1-1 | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta narożna 100 × 57.5 (plaskie.plyta_narozna, DXF) |
| katowniki_narozne_+1-1 | aluminium – odlew (obejma, kątowniki narożne) | R9 | kątownik narożny 20×20×20 (2 na złącze) |
| stopka_+1-1_guma | guma (podstawy stopek, podkładki) | R5 | podstawa gumowa stopki |
| stopka_+1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R5 | stopka poziomująca M10, talerz Ø36 z przegubem, guma Ø40 (R5) |
| plyta_narozna_+1+1 | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta narożna 100 × 57.5 (plaskie.plyta_narozna, DXF) |
| katowniki_narozne_+1+1 | aluminium – odlew (obejma, kątowniki narożne) | R9 | kątownik narożny 20×20×20 (2 na złącze) |
| stopka_+1+1_guma | guma (podstawy stopek, podkładki) | R5 | podstawa gumowa stopki |
| stopka_+1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R5 | stopka poziomująca M10, talerz Ø36 z przegubem, guma Ø40 (R5) |
| zderzak_krancowki_Y_-1 | aluminium 6061-T6, kątownik 1/8" | R4 | zderzak krańcówki Y: kątownik 1,5" × 1/8" odcinek 12 mm, półka pozioma przycięta (plaskie: zderzak_krancowki_Y) |
| zderzak_krancowki_Y_+1 | aluminium 6061-T6, kątownik 1/8" | R4 | zderzak krańcówki Y: kątownik 1,5" × 1/8" odcinek 12 mm, półka pozioma przycięta (plaskie: zderzak_krancowki_Y) |
| stopka_srodkowa_-1_guma | guma (podstawy stopek, podkładki) | R5 | podstawa gumowa stopki |
| stopka_srodkowa_-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R5 | stopka M10 pod osią szyny (kontra pod półką wspornika) |
| wspornik_stopki_-1 | aluminium 6061-T6, kątownik 1/8" | R4b | wspornik stopki środkowej – kątownik 2" |
| stopka_srodkowa_+1_guma | guma (podstawy stopek, podkładki) | R5 | podstawa gumowa stopki |
| stopka_srodkowa_+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R5 | stopka M10 pod osią szyny (kontra pod półką wspornika) |
| wspornik_stopki_+1 | aluminium 6061-T6, kątownik 1/8" | R4b | wspornik stopki środkowej – kątownik 2" |
| kotwa_katownik_-1-1 | stal S235 – kątownik 60×60×5 (stopki kotwiące, BOM R11), malowana | R11 | stopka kotwiąca – kątownik 60×60×5 × 60 (plaskie.kotwa_katownik, DXF; opcja – tylko gdy zlecenie wymaga kotwienia) |
| kotwa_wkret_-1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R12 | wkręt do betonu 7.5×60 z łbem sześciokątnym i kołnierzem (otwór Ø6, głęb. ≥ 65 mm) |
| kotwa_katownik_+1-1 | stal S235 – kątownik 60×60×5 (stopki kotwiące, BOM R11), malowana | R11 | stopka kotwiąca – kątownik 60×60×5 × 60 (plaskie.kotwa_katownik, DXF; opcja – tylko gdy zlecenie wymaga kotwienia) |
| kotwa_wkret_+1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R12 | wkręt do betonu 7.5×60 z łbem sześciokątnym i kołnierzem (otwór Ø6, głęb. ≥ 65 mm) |
| kotwa_katownik_-1+1 | stal S235 – kątownik 60×60×5 (stopki kotwiące, BOM R11), malowana | R11 | stopka kotwiąca – kątownik 60×60×5 × 60 (plaskie.kotwa_katownik, DXF; opcja – tylko gdy zlecenie wymaga kotwienia) |
| kotwa_wkret_-1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R12 | wkręt do betonu 7.5×60 z łbem sześciokątnym i kołnierzem (otwór Ø6, głęb. ≥ 65 mm) |
| kotwa_katownik_+1+1 | stal S235 – kątownik 60×60×5 (stopki kotwiące, BOM R11), malowana | R11 | stopka kotwiąca – kątownik 60×60×5 × 60 (plaskie.kotwa_katownik, DXF; opcja – tylko gdy zlecenie wymaga kotwienia) |
| kotwa_wkret_+1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R12 | wkręt do betonu 7.5×60 z łbem sześciokątnym i kołnierzem (otwór Ø6, głęb. ≥ 65 mm) |
| posadzka | beton |  | posadzka betonowa – płaszczyzna odniesienia Z = 0 (nierówności poza modelem; stopki z regulacją 25–60 mm, przyjęto 35 mm) |
| balast_P | piasek w worku PP (balast P2) | P2 | worek piasku 25 lb przewieszony przez poprzeczkę na zewnątrz ramy (docs/15 rozdz. 2) |
| balast_T | piasek w worku PP (balast P2) | P2 | worek piasku 25 lb przewieszony przez poprzeczkę na zewnątrz ramy (docs/15 rozdz. 2) |
| czujnik_dlugosci_korpus | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | S2 | korpus czujnika z tulejką brąz 6×10×10 (rysunek cad/czujnik_dlugosci.py) |
| czujnik_dlugosci_mikrolacznik | laminat FR4 zielony / tworzywo mikrołącznika | S5 | mikrołącznik BL pod tłoczkiem (docs/13, docs/16) – położenie przybliżone, aktuator trasować po zbudowaniu czujnika |
| czujnik_dlugosci_tloczek | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | S1 | tłoczek Ø6 h6 czujnika długości |
| czujnik_dlugosci_kapturek | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | S1 | kapturek tłoczka – frez dotyka jego wierzchu |
| czujnik_dlugosci_wspornik | aluminium 6061-T6, kątownik 1/8" | S2 | wspornik czujnika długości (rysunek cad/czujnik_dlugosci.py, DXF) |
| podkladka_odniesienia | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | S6 | podkładka odniesienia: trzpień wzorcowy Ø6 czołem do góry, wierzch 8 mm nad posadzką |
| podkladka_wspornik | aluminium 6061-T6, kątownik 1/8" | S6 | wspornik podkładki odniesienia do szyny Y |
| wzorzec_poslizgu | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | S7 | wzorzec poślizgu na posadzce (kostka stalowa, przyklejona taśmą VHB – warstwa kleju poza modelem) |
| wzorzec_poslizgu_2 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | S7 | wzorzec poślizgu na posadzce (kostka stalowa, przyklejona taśmą VHB – warstwa kleju poza modelem) |
| sruby_plyta_narozna_-1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_plyta_narozna_-1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_katowniki_narozne_-1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_katowniki_narozne_-1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_plyta_narozna_-1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_plyta_narozna_-1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_katowniki_narozne_-1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_katowniki_narozne_-1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_plyta_narozna_+1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_plyta_narozna_+1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_katowniki_narozne_+1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_katowniki_narozne_+1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_plyta_narozna_+1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_plyta_narozna_+1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_katowniki_narozne_+1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_katowniki_narozne_+1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_wspornik_stopki_-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_wspornik_stopki_-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| tulejki_wspornik_stopki_-1 | aluminium 6061-T6, kątownik 1/8" | R4b | złączne |
| sruby_wspornik_stopki_+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_wspornik_stopki_+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| tulejki_wspornik_stopki_+1 | aluminium 6061-T6, kątownik 1/8" | R4b | złączne |
| sruby_kotwa_katownik_-1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_kotwa_katownik_-1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_kotwa_katownik_+1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_kotwa_katownik_+1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_kotwa_katownik_-1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_kotwa_katownik_-1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_kotwa_katownik_+1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_kotwa_katownik_+1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_prowadnik_Y_zlacze_stale | stal 10.9 czerniona (śruby imbusowe) | R13 | złączne |
| nakretki_prowadnik_Y_zlacze_stale | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R13 | złączne |
| sruby_wspornik_prowadnika_Y_staly | stal 10.9 czerniona (śruby imbusowe) | R6b | złączne |
| nakretki_wspornik_prowadnika_Y_staly | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6b | złączne |
| tulejki_wspornik_prowadnika_Y_staly | aluminium 6061-T6, kątownik 1/8" | R10 | złączne |
| sruby_czujnik_dlugosci_wspornik | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_czujnik_dlugosci_wspornik | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| tulejki_czujnik_dlugosci_wspornik | aluminium 6061-T6, kątownik 1/8" | R10 | złączne |
| sruby_podkladka_wspornik | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_podkladka_wspornik | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| tulejki_podkladka_wspornik | aluminium 6061-T6, kątownik 1/8" | R10 | złączne |

### napędy (52)

| detal | materiał | BOM | opis |
|---|---|---|---|
| lozysko_KP08_-1-1 | stop cynku ZAMAK – odlew (obudowy KP08, KFL08) | N5 | KP08 – oprawa stojąca, wys. osi 15 |
| lozysko_KP08_-1-1_wkladka | stal łożyskowa 100Cr6 (łożyska, wkładki) | N5 | wkładka łożyska 608 z wkrętami |
| lozysko_KP08_-1+1 | stop cynku ZAMAK – odlew (obudowy KP08, KFL08) | N5 | KP08 – oprawa stojąca, wys. osi 15 |
| lozysko_KP08_-1+1_wkladka | stal łożyskowa 100Cr6 (łożyska, wkładki) | N5 | wkładka łożyska 608 z wkrętami |
| lozysko_KP08_+1-1 | stop cynku ZAMAK – odlew (obudowy KP08, KFL08) | N5 | KP08 – oprawa stojąca, wys. osi 15 |
| lozysko_KP08_+1-1_wkladka | stal łożyskowa 100Cr6 (łożyska, wkładki) | N5 | wkładka łożyska 608 z wkrętami |
| lozysko_KP08_+1+1 | stop cynku ZAMAK – odlew (obudowy KP08, KFL08) | N5 | KP08 – oprawa stojąca, wys. osi 15 |
| lozysko_KP08_+1+1_wkladka | stal łożyskowa 100Cr6 (łożyska, wkładki) | N5 | wkładka łożyska 608 z wkrętami |
| sruba_Y_L | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N2 | śruba trapezowa Tr8x8 (4-zwojna), 930.0 mm |
| sprzeglo_Y_L | aluminium – pokrywy silnika | N7 | sprzęgło spiralne 5–8 Ø19 × 25 (wałek 12 mm, śruba 12 mm) |
| silnik_Y_L | blachy elektrotechniczne lakierowane (stojan NEMA 17) | N9 | 17HS19-2004S1 42,3 × 48, 0,59 N·m, 2,0 A |
| silnik_Y_L_pokrywy | aluminium – pokrywy silnika | N9 | pokrywy aluminiowe silnika |
| silnik_Y_L_walek | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N9 | wałek Ø5 × 24 z płaskiem |
| silnik_Y_L_zlacze | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | N9 | złącze JST PH 6 pin (przewód 1 m w komplecie) |
| uchwyt_silnika_Y_L | stal 3 mm czarna (uchwyt NEMA 17, BOM N8) | N8 | uchwyt NEMA 17 – podstawa pod płytą narożną, skrócona do 22.0 mm (nakrętka stopki) |
| sruba_Y_R | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N2 | śruba trapezowa Tr8x8 (4-zwojna), 930.0 mm |
| sprzeglo_Y_R | aluminium – pokrywy silnika | N7 | sprzęgło spiralne 5–8 Ø19 × 25 (wałek 12 mm, śruba 12 mm) |
| silnik_Y_R | blachy elektrotechniczne lakierowane (stojan NEMA 17) | N9 | 17HS19-2004S1 42,3 × 48, 0,59 N·m, 2,0 A |
| silnik_Y_R_pokrywy | aluminium – pokrywy silnika | N9 | pokrywy aluminiowe silnika |
| silnik_Y_R_walek | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N9 | wałek Ø5 × 24 z płaskiem |
| silnik_Y_R_zlacze | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | N9 | złącze JST PH 6 pin (przewód 1 m w komplecie) |
| uchwyt_silnika_Y_R | stal 3 mm czarna (uchwyt NEMA 17, BOM N8) | N8 | uchwyt NEMA 17 – podstawa pod płytą narożną, skrócona do 22.0 mm (nakrętka stopki) |
| sruba_X | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N3 | śruba trapezowa Tr8x8, 684.9 mm (lista cięcia przed modelem 1:1: 720 mm) |
| sprzeglo_X | aluminium – pokrywy silnika | N7 | sprzęgło spiralne 5–8 – wewnątrz prawej płyty |
| lozysko_KFL08 | stop cynku ZAMAK – odlew (obudowy KP08, KFL08) | N6 | KFL08 na zewnętrznej ścianie lewej płyty |
| lozysko_KFL08_wkladka | stal łożyskowa 100Cr6 (łożyska, wkładki) | N6 | wkładka 608 z wkrętami |
| pierscien_ustalajacy_X | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N6 | pierścień ustalający Ø8 z wkrętem |
| pret_M8_-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R8 | pręt gwintowany M8 × 719 (ściąga belkę) |
| pret_M8_-1_nakretki | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R8 | 2 × podkładka + 2 × nakrętka M8 |
| pret_M8_+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R8 | pręt gwintowany M8 × 719 (ściąga belkę) |
| pret_M8_+1_nakretki | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R8 | 2 × podkładka + 2 × nakrętka M8 |
| silnik_X | blachy elektrotechniczne lakierowane (stojan NEMA 17) | N9 | 17HS19-2004S1 42,3 × 48, 0,59 N·m, 2,0 A |
| silnik_X_pokrywy | aluminium – pokrywy silnika | N9 | pokrywy aluminiowe silnika |
| silnik_X_walek | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N9 | wałek Ø5 × 24 z płaskiem |
| silnik_X_zlacze | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | N9 | złącze JST PH 6 pin (przewód 1 m w komplecie) |
| stol_Z_SFU1605 | aluminium 6061-T6, blacha 1/4" (6,35 mm) | N10 | stół Z SFU1605 skok 100 – korpus Al (płyta tylna, bloki łożysk) |
| stol_Z_SFU1605_prowadnice | stal łożyskowa 100Cr6 (łożyska, wkładki) | N10 | 2 wałki prowadzące Ø12 h6 |
| stol_Z_SFU1605_sruba_kulowa | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N10 | śruba kulowa SFU1605 |
| silnik_Z | blachy elektrotechniczne lakierowane (stojan NEMA 17) | N9b | 17HS19-2004D-B070 42,3 × 79 z hamulcem rozwiernym 24 V 0.7 N·m (W6) |
| silnik_Z_pokrywy | aluminium – pokrywy silnika | N9b | pokrywy aluminiowe silnika |
| silnik_Z_walek | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N9b | wałek Ø5 × 24 z płaskiem |
| silnik_Z_zlacze | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | N9b | złącze JST PH 6 pin (przewód 1 m w komplecie) |
| sruby_lozysko_KP08_-1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_lozysko_KP08_-1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_lozysko_KP08_-1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_lozysko_KP08_-1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_lozysko_KP08_+1-1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_lozysko_KP08_+1-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_lozysko_KP08_+1+1 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_lozysko_KP08_+1+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_silnik_Y_L | stal 10.9 czerniona (śruby imbusowe) | N8 | złączne |
| sruby_silnik_Y_R | stal 10.9 czerniona (śruby imbusowe) | N8 | złączne |

### prowadniki kablowe (12)

| detal | materiał | BOM | opis |
|---|---|---|---|
| prowadnik_X_ogniwa | poliamid czarny (prowadnik kablowy 15 × 30) | R13 | prowadnik kablowy 15 × 30 R38 (oś X): odcinki proste 241 mm + łuk 180° = 360 mm między złączami (ogniwa w modelu jako rura – podziałka NIEZWERYFIKOWANE) |
| prowadnik_X_zlacze_ruchome | poliamid czarny (prowadnik kablowy 15 × 30) | R13 | złącze końcowe prowadnika (oś X, ruchome) – bryła zastępcza: korpus 20 + język 18 z 2 × Ø4,5 (wymiary złącza NIEZWERYFIKOWANE – trasować z części) |
| prowadnik_X_zlacze_stale | poliamid czarny (prowadnik kablowy 15 × 30) | R13 | złącze końcowe prowadnika (oś X, stałe) – bryła zastępcza: korpus 20 + język 18 z 2 × Ø4,5 (wymiary złącza NIEZWERYFIKOWANE – trasować z części) |
| wspornik_prowadnika_X | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | wspornik złącza ruchomego łańcucha X – płytka Al 1/4" 40 × 94.2 na jarzmie (plaskie.wspornik_prowadnika_X, DXF), dociśnięta śrubami k2 jarzma |
| korytko_X | aluminium 6061-T6, kątownik 1/8" | R4c | korytko łańcucha X – kątownik Al 2" × 2" × 1/8", 678 mm (plaskie.korytko_X, DXF): półka pozioma pod łańcuchem, pionowa z przodu |
| katownik_korytka_X_-1 | aluminium – odlew (obejma, kątowniki narożne) | R9 | kątownik narożny 20×20×20 – korytko X ↔ płyta wózka Y |
| katownik_korytka_X_+1 | aluminium – odlew (obejma, kątowniki narożne) | R9 | kątownik narożny 20×20×20 – korytko X ↔ płyta wózka Y |
| prowadnik_Y_ogniwa | poliamid czarny (prowadnik kablowy 15 × 30) | R13 | prowadnik kablowy 15 × 30 R38 (oś Y): odcinki proste 331 mm + łuk 180° = 451 mm między złączami (ogniwa w modelu jako rura – podziałka NIEZWERYFIKOWANE) |
| prowadnik_Y_zlacze_ruchome | poliamid czarny (prowadnik kablowy 15 × 30) | R13 | złącze końcowe prowadnika (oś Y, ruchome) – bryła zastępcza: korpus 20 + język 18 z 2 × Ø4,5 (wymiary złącza NIEZWERYFIKOWANE – trasować z części) |
| prowadnik_Y_zlacze_stale | poliamid czarny (prowadnik kablowy 15 × 30) | R13 | złącze końcowe prowadnika (oś Y, stałe) – bryła zastępcza: korpus 20 + język 18 z 2 × Ø4,5 (wymiary złącza NIEZWERYFIKOWANE – trasować z części) |
| wspornik_prowadnika_Y_ruchomy | aluminium 6061-T6, kątownik 1/8" | R14 | wspornik złącza ruchomego łańcucha Y – płaskownik Al 38.1 × 3.18 gięty 90° (plaskie.wspornik_prowadnika_Y_ruchomy, DXF): pion 2 × M5 na płycie wózka Y R, ramię nad łańcuchem |
| wspornik_prowadnika_Y_staly | aluminium 6061-T6, kątownik 1/8" | R14 | wspornik złącza stałego łańcucha Y – płaskownik Al 38.1 × 3.18 gięty 90° (plaskie.wspornik_prowadnika_Y_staly, DXF): pion 2 × M3 + nakrętka T na szynie Y R, półka pod kółkami |

### brama (oś Y) (55)

| detal | materiał | BOM | opis |
|---|---|---|---|
| plyta_wozka_Y_L | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta wózka Y L 146 × 150 (plaskie, DXF) |
| kolo_Y_-1_-60_44 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_-1_-60_44_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_Y_-1_-60_106 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_-1_-60_106_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_Y_-1_+60_44 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_-1_+60_44_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_Y_-1_+60_106 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_-1_+60_106_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| nakretka_Y_-1 | POM – nakrętka antyluzowa (kolor złoty wg oferty) | N4 | blok nakrętki antyluzowej Tr8x8 (OpenBuilds/Rat Rig HW1021GC) 34 × 33 × 12, 2 × M5, gniazda na nakrętki |
| katownik_nakretki_Y_-1 | aluminium 6061-T6, kątownik 1/8" | R4b | kątownik nakrętki Y 2" × 2" × 1/8", 38 mm: półka pionowa na płycie (2 × M5 stożkowe), pozioma nad śrubą Y – blok pod nią |
| plyta_wozka_Y_R | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta wózka Y R 146 × 150 (plaskie, DXF) |
| kolo_Y_+1_-60_44 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_+1_-60_44_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_Y_+1_-60_106 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_+1_-60_106_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_Y_+1_+60_44 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_+1_+60_44_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_Y_+1_+60_106 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_Y_+1_+60_106_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| nakretka_Y_+1 | POM – nakrętka antyluzowa (kolor złoty wg oferty) | N4 | blok nakrętki antyluzowej Tr8x8 (OpenBuilds/Rat Rig HW1021GC) 34 × 33 × 12, 2 × M5, gniazda na nakrętki |
| katownik_nakretki_Y_+1 | aluminium 6061-T6, kątownik 1/8" | R4b | kątownik nakrętki Y 2" × 2" × 1/8", 38 mm: półka pionowa na płycie (2 × M5 stożkowe), pozioma nad śrubą Y – blok pod nią |
| belka_rura_1x2 | stal A500 – rura 1"×2"×14 ga (2,1 mm), surowa | R2 | rura 1"×2"×14 ga, 682.2 mm, końce planowane |
| tor_X_2080 | aluminium 6063-T5 anodowane (profil V-slot) | R1 | profil 2080 V-slot, 620 mm, oś X |
| sruby_prowadnik_X_zlacze_stale | stal 10.9 czerniona (śruby imbusowe) | R13 | złączne |
| nakretki_prowadnik_X_zlacze_stale | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R13 | złączne |
| sruby_katownik_korytka_X_-1 | stal 10.9 czerniona (śruby imbusowe) | R9 | złączne |
| nakretki_katownik_korytka_X_-1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R9 | złączne |
| sruby_katownik_korytka_X_+1 | stal 10.9 czerniona (śruby imbusowe) | R9 | złączne |
| nakretki_katownik_korytka_X_+1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R9 | złączne |
| sruby_prowadnik_Y_zlacze_ruchome | stal 10.9 czerniona (śruby imbusowe) | R13 | złączne |
| nakretki_prowadnik_Y_zlacze_ruchome | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R13 | złączne |
| sruby_wspornik_prowadnika_Y_ruchomy | stal 10.9 czerniona (śruby imbusowe) | R14 | złączne |
| nakretki_wspornik_prowadnika_Y_ruchomy | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R14 | złączne |
| sruby_plyta_wozka_Y_L_N6 | stal 10.9 czerniona (śruby imbusowe) | N6 | złączne |
| nakretki_plyta_wozka_Y_L_N6 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N6 | złączne |
| sruby_krancowka_Y_L | stal 10.9 czerniona (śruby imbusowe) | E5 | złączne |
| sruby_plyta_wozka_Y_L_N1 | stal 10.9 czerniona (śruby imbusowe) | N1 | złączne |
| nakretki_plyta_wozka_Y_L_N1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N1 | złączne |
| tulejki_plyta_wozka_Y_L | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N1 | złączne |
| sruby_katownik_nakretki_Y_-1_N4 | stal 10.9 czerniona (śruby imbusowe) | N4 | złączne |
| nakretki_katownik_nakretki_Y_-1_N4 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N4 | złączne |
| sruby_katownik_nakretki_Y_-1_R6 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_katownik_nakretki_Y_-1_R6 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_plyta_wozka_Y_R_N9 | stal 10.9 czerniona (śruby imbusowe) | N9 | złączne |
| sruby_krancowka_Y_R | stal 10.9 czerniona (śruby imbusowe) | E5 | złączne |
| sruby_krancowka_X | stal 10.9 czerniona (śruby imbusowe) | E5 | złączne |
| nakretki_krancowka_X | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | E5 | złączne |
| sruby_plyta_wozka_Y_R_N1 | stal 10.9 czerniona (śruby imbusowe) | N1 | złączne |
| nakretki_plyta_wozka_Y_R | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N1 | złączne |
| tulejki_plyta_wozka_Y_R | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N1 | złączne |
| sruby_katownik_nakretki_Y_+1_N4 | stal 10.9 czerniona (śruby imbusowe) | N4 | złączne |
| nakretki_katownik_nakretki_Y_+1_N4 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N4 | złączne |
| sruby_katownik_nakretki_Y_+1_R6 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_katownik_nakretki_Y_+1_R6 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |

### wózek X (26)

| detal | materiał | BOM | opis |
|---|---|---|---|
| plyta_wozka_X | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płyta wózka X 150 × 150 (plaskie, DXF) |
| kolo_X_-50_97 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_X_-50_97_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_X_-50_198 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_X_-50_198_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_X_+50_97 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_X_+50_97_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| kolo_X_+50_198 | POM (poliacetal) – kółka V | N1 | kółko V Ø24,4 × 10,2 POM |
| kolo_X_+50_198_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N1 | 2 × łożysko 625-2RS |
| nakretka_X | POM – nakrętka antyluzowa (kolor złoty wg oferty) | N4 | blok nakrętki antyluzowej Tr8x8 (OpenBuilds/Rat Rig HW1021GC) 34 × 33 × 12, 2 × M5, gniazda na nakrętki |
| jarzmo_nakretki_X | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | jarzmo nakrętki X: płytka pozioma nad rurą/torem i pionowa za nakrętką, Al 1/4" |
| katownik_jarzma_1 | aluminium 6061-T6, kątownik 1/8" | R4 | kątowniki jarzma 1,5" × 1" (odcinki 30 mm): k1 – płyta X ↔ płytka pozioma, k2 – płytka pozioma ↔ płytka pionowa |
| katownik_jarzma_2 | aluminium 6061-T6, kątownik 1/8" | R4 | kątowniki jarzma 1,5" × 1" (odcinki 30 mm): k1 – płyta X ↔ płytka pozioma, k2 – płytka pozioma ↔ płytka pionowa |
| sruby_prowadnik_X_zlacze_ruchome | stal 10.9 czerniona (śruby imbusowe) | R13 | złączne |
| nakretki_prowadnik_X_zlacze_ruchome | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R13 | złączne |
| sruby_plyta_wozka_X_R6 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_plyta_wozka_X_R6 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_plyta_wozka_X_N10 | stal 10.9 czerniona (śruby imbusowe) | N10 | złączne |
| sruby_plyta_wozka_X_N1 | stal 10.9 czerniona (śruby imbusowe) | N1 | złączne |
| nakretki_plyta_wozka_X_N1 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N1 | złączne |
| tulejki_plyta_wozka_X | stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki) | N1 | złączne |
| sruby_jarzmo_X_N4 | stal 10.9 czerniona (śruby imbusowe) | N4 | złączne |
| nakretki_jarzmo_X_N4 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | N4 | złączne |
| sruby_jarzmo_X_R6 | stal 10.9 czerniona (śruby imbusowe) | R6 | złączne |
| nakretki_jarzmo_X_R6 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | R6 | złączne |
| sruby_krancowka_Z | stal 10.9 czerniona (śruby imbusowe) | E5 | złączne |

### oś Z i frezarka (15)

| detal | materiał | BOM | opis |
|---|---|---|---|
| frezarka_RT0701C | aluminium – korpus silnika frezarki | W1 | frezarka 1,25 KM – korpus Ø65 (w obejmie), kształt przybliżony |
| frezarka_RT0701C_pokrywa | tworzywo – pokrywa frezarki | W1 | pokrywa z pokrętłem obrotów, włącznik, wyjście przewodu |
| uchwyt_65 | aluminium – odlew (obejma, kątowniki narożne) | W2 | obejma 65 mm z kołnierzem i uchem zaciskowym |
| uchwyt_65_dystans | aluminium 6061-T6, blacha 1/4" (6,35 mm) | R3 | płytka dystansowa 15 mm (2 × 1/4" + podkładki albo blok 15 mm) – osłona Ø90 mija korpus stołu Z |
| stol_Z_SFU1605_wozek | aluminium 6061-T6, blacha 1/4" (6,35 mm) | N10 | wózek stołu Z z zderzakiem krańcówki Z 6,4 × 4 × 6 (faza 45° od góry – najazd na rolkę; propozycja) |
| stol_Z_SFU1605_lozyska | stal łożyskowa 100Cr6 (łożyska, wkładki) | N10 | łożyska liniowe i nakrętka kulowa |
| tulejka_nakretka | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | W1 | nakrętka tulejki zaciskowej 1/4" (6,35) – tulejka 6 mm |
| frez_diamentowy_6mm | stal + spiek diamentowy (frez) | W3 | frez diamentowy lutowany, trzpień 6 mm |
| oslona_odciag | poliwęglan przezroczysty (osłona odciągu) | W4 | osłona odciągu 65 mm |
| oslona_odciag_szczotka | włosie nylonowe (szczotka osłony) | W4 | szczotka 15 mm |
| krociec_odciagu | PVC (króciec odciągu) | W4 | króciec odciągu Ø32 z kolanem (wąż 1¼") – omija obejmę |
| sonda_schowana | aluminium 6061-T6, blacha 1/4" (6,35 mm) | S1–S5 | sonda (bryła z modelu: rysunki wspornik_sondy, ramie_sondy) |
| sruby_uchwyt_65_W2 | stal 10.9 czerniona (śruby imbusowe) | W2 | złączne |
| nakretki_uchwyt_65 | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | W2 | złączne |
| sruby_uchwyt_65_N10 | stal 10.9 czerniona (śruby imbusowe) | N10 | złączne |

### krańcówki (7)

| detal | materiał | BOM | opis |
|---|---|---|---|
| krancowka_Y_L | laminat FR4 zielony / tworzywo mikrołącznika | E5 | krańcówka Y (bazowanie +Y, auto-squaring) – rolka najeżdża na zderzak (kątownik na uchu tylnego KP08) 0,5 mm za Y max |
| krancowka_podkladka_Y_L | aluminium 6061-T6, kątownik 1/8" | R4 | podkładka krańcówki Y: ścinek płyty Al 1/4" (6.35 mm) 14 × 20 |
| krancowka_Y_R | laminat FR4 zielony / tworzywo mikrołącznika | E5 | krańcówka Y (bazowanie +Y, auto-squaring) – rolka najeżdża na zderzak (kątownik na uchu tylnego KP08) 0,5 mm za Y max |
| krancowka_podkladka_Y_R | aluminium 6061-T6, kątownik 1/8" | R4 | podkładka krańcówki Y: ścinek płyty Al 1/4" (6.35 mm) 14 × 20 |
| krancowka_X | laminat FR4 zielony / tworzywo mikrołącznika | E5 | krańcówka X (bazowanie +X) – rolka na czole bloku nakrętki X przy X ≈ +242 |
| krancowka_X_wspornik | aluminium 6061-T6, kątownik 1/8" | R4 | wspornik krańcówki X: płaskownik Al 1/8" × 3/4" gięty 90° (pas + stopa na prawej płycie) |
| krancowka_Z | laminat FR4 zielony / tworzywo mikrołącznika | E5 | krańcówka Z (bazowanie +Z) – rolka na występie wózka stołu Z |

### elektronika (19)

| detal | materiał | BOM | opis |
|---|---|---|---|
| skrzynka_korpus | ABS szary (puszka sterownika) – półprzezroczysty na renderach | E14 | puszka ABS 300 × 200 × 130 |
| skrzynka_pokrywa | ABS szary (puszka sterownika) – półprzezroczysty na renderach | E14 | pokrywa z otworami Ø22,5 na E-stop, START, STOP i przełącznik PRACA/POMIAR |
| skrzynka_zasilacz_LRS-150-24 | stal ocynkowana (obudowa zasilacza LRS-150-24) | E2 | Mean Well LRS-150-24 (159 × 97 × 30), 24 V 6,5 A |
| skrzynka_SKR_Pico | laminat FR4, maska czarna (SKR Pico) | E1 | BTT SKR Pico 85 × 56 (grblHAL), 4 × TMC2209 |
| skrzynka_SKR_Pico_elementy | aluminium – pokrywy silnika | E1 | radiatory sterowników, tuleje |
| skrzynka_listwa_zaciskowa | tworzywo białe (listwa zaciskowa) | E15 | złączki 10 tor (24 V, GND, łańcuch E-stop → S_stow → przekaźnik) |
| skrzynka_szyna_DIN | stal 8.8 ocynkowana (pręty, nakrętki, podkładki) | E15 | szyna DIN 35 mm pod K1 i K2 |
| skrzynka_K1_stycznik | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E7 | K1 stycznik Schneider LC1D09BD (cewka 24 V DC) na szynie DIN – gabaryt katalogowy |
| skrzynka_K1a_LADN11 | tworzywo białe (listwa zaciskowa) | E17 | K1a blok pomocniczy LADN11 (53-54 NO do wejścia E-stop grblHAL) |
| skrzynka_K2_przekaznik | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E9 | K2 przekaźnik zaniku sieci TE KUP-11A55 w gnieździe DIN – gabaryt przybliżony |
| skrzynka_bezpieczniki_F1_F2 | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E15 | oprawki bezpieczników F1 T 1 A (K1) i F2 T 0,5 A (hamulec Z) |
| skrzynka_gniazdo_Q1 | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E13 | Q1 gniazdo IEC C14 z wyłącznikiem głównym i bezpiecznikiem (ścianka +X) |
| skrzynka_START | tworzywo zielone (przycisk START) | E10 | SB1 przycisk START (zielony, NO) – załącza K1 (docs/13) |
| skrzynka_STOP | tworzywo czerwone (grzybek E-stop) | E10 | SB2 przycisk STOP (czerwony, NC) – w łańcuchu cewki K1 |
| skrzynka_przelacznik_SA1 | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E11 | SA1 przełącznik PRACA/POMIAR (bloki E11 + E16) |
| skrzynka_E-stop | tworzywo czerwone (grzybek E-stop) | E4 | wyłącznik awaryjny grzybkowy, 2 styki NC (kanał 1 → cewka K1, kanał 2 → wejście E-stop grblHAL przez K1a, docs/13) |
| skrzynka_E-stop_tabliczka | tworzywo żółte (tabliczka E-stop) | E4 | tabliczka E-stop |
| skrzynka_dlawnice | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E8 | 10 × dławnica PG7 |
| przekaznik_IoT | tworzywo czarne (złącza, dławnice, przekaźnik IoT) | E3 | IoT Power Relay (~140 × 75 × 55, wymiar przybliżony): wejście 3–48 V DC, gniazda: normally OFF – frezarka, always ON – odkurzacz |
