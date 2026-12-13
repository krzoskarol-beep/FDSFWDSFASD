# BOM – grawerka do betonu (ceny sprawdzone 2026-12-03 – 2026-12-07, USA)

Generowane z `bom/bom.csv` przez `python bom/bom.py`. Status ceny: **sprawdzona** = odczytana ze sklepu w dniu sprawdzenia; **szacunek** / **niejednoznaczna** = do potwierdzenia w koszyku. Ceny bez podatku; wysyłka osobno (niżej).

| id | pozycja | potrzeba | kupić | cena [USD] | koszt [USD] | status | sklep | zamienniki | uwagi |
|---|---|---:|---:|---:|---:|---|---|---|---|
| R1 | Profil 2040 V-slot 1000 mm (5 szt.) | 4 | 1× op. 5 | 59.99 | 59.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09Y1P2TL1) | Iverntech 2× 1000 mm 39,99 (B0DK9FPWZZ) – za mało sztuk | plan cięcia w docs/08: 2 × 950 + 2 × 680 (tor X jest z 2080 – R1b); 5. sztaba zapas |
| R1b | Profil 2080 V-slot 1000 mm (tor X 620 mm) | 1 | 1× op. 1 | 41.23 | 41.23 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0C6FH2F18) | 2× 1000 mm 56,99 (B0DRJXXQ5G) | K1: tor X 2080 w wersji bazowej; reszta 380 mm – zapas |
| R2 | Rura stal A500 1"×2"×14 ga (belka 682 mm) | 1 | 3× op. 1 | 9.13 | 27.39 | niejednoznaczna | [metals4uonline](https://www.metals4uonline.com/steel-square-tube-a500-1x2x14ga_083wall/) | sklep budowlany/stalowy lokalnie | 9,13 USD sprawdzone za odcinek 1 ft – przyjęto 3 × 1 ft jako górny szacunek dla 3 ft; cenę 3 ft potwierdzić w koszyku |
| R3 | Płyta Al 6061 12"×12"×1/4" (2 szt.) | 2 | 1× op. 2 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B098BNB68Z) | cięcie DXF w SendCutSend (wycena po wgraniu cad/dxf) | 6 płyt z cad/dxf + wspornik łańcucha X 40 × 94 ze ścinka (docs/08) |
| R4 | Kątownik Al 1,5"×1/8"×36" | 1 | 1× op. 1 | 20.15 | 20.15 | niejednoznaczna | [Amazon](https://www.amazon.com/dp/B0DF19BW1P) | 25,99 (B0FT2KBL1L) | oferta „pick your length” – 20,15 dla wariantu z tytułu (48"); długość potwierdzić w koszyku; kątowniki krańcówek i wsporników stopek |
| R4b | Kątownik Al 2"×2"×1/8"×12" (6061) | 1 | 1× op. 1 | 19.99 | 19.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0CZL3CF86) | 2 ft 6063 21,99 (B084DQ93S1) | kątowniki bloków nakrętek Y (2 × 38 mm) |
| R4c | Kątownik Al 2"×2"×1/8"×36" (6063-T6, Randall Manufacturing) | 1 | 1× op. 1 | 31.99 | 31.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0FT2LPJMQ) | kątownik 50×50×3 1 mb lokalnie | korytko łańcucha X 678 mm (docs/08); reszta ~236 mm wystarcza też na kątowniki bloków nakrętek Y (R4b, 2 × 38 mm) |
| R14 | Płaskownik Al 6061 1/8"×1-1/2"×36" (Remington Industries) | 1 | 1× op. 1 | 33.19 | 33.19 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08DKHFGJ4) | ta sama oferta 24" 27,78 (wariant Size) – starcza na oba wsporniki (docs/08) | wsporniki łańcucha Y gięte 90°: ruchomy 170 mm + stały 203 mm rozwinięcia (cad/dxf); promień gięcia i odbicie sprężyste – NIEZWERYFIKOWANE |
| R5 | Stopki poziomujące M10 z gumową podstawą (4 szt.) | 6 | 2× op. 4 | 9.39 | 18.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BMV2K8V3) | wzmocnione 21,88 (B0DYYJ7LRX) | 4 narożne + 2 środkowe (K1); gumowa podstawa – tarcie μ do testu T-B1 |
| R6 | Nakrętki T M5 do V-slot – zestaw 120 szt. (+120 śrub M5×8–14, nieliczonych) | 32 | 1× op. 120 | 12.99 | 12.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DMCS8KW4) |  | z zestawu bierzemy tylko nakrętki T (liczba z modelu 1:1); śruby z zestawu to zapas – złączne liczone osobno w pozycjach Z |
| R6b | Nakrętki T M3 do V-slot 2020 (100 szt.) | 10 | 1× op. 100 | 4.99 | 4.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0B1LTNX7F) | 105 szt. 4,99 (B08144SBGQ) | mocowanie krańcówek do profilu + 2 wspornika łańcucha Y w rowku szyny (liczba z modelu 1:1) |
| R7 | Nitonakrętki M5 (100 szt.) | 6 | 1× op. 100 | 6.99 | 6.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B091L1ZVJ7) | osadzanie śrubą M5 + nakrętką (bez narzędzia) | tor X do rury |
| R9 | Kątowniki narożne 2020/2040 z nakrętkami T (10 szt.) | 10 | 1× op. 10 | 9.97 | 9.97 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0F6SWLKBW) |  | szyny Y ↔ poprzeczki (2 na złącze) + 2 korytko łańcucha X ↔ płyty wózków Y (śruba M5 + nakrętka zamiast nakrętki T) |
| R8 | Pręt gwintowany M8 × 1 m | 2 | 2× op. 1 | 15.97 | 31.94 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D2DJM2SN) | 5/16"-18 × 36" w sklepie budowlanym (cena niesprawdzona, zwykle taniej) | 2 pręty ściągające belkę |
| R10 | Tulejka Al M5 5,2×10×4 mm (20 szt.) | 10 | 1× op. 20 | 11.51 | 11.51 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BYT2XZBG) | TOP-VIGOR 10 szt. 10,79 (B0DYDS62QD) | dystanse wsporników (model 1:1): 4 stopki, 2 prowadnik, 2 czujnik, 2 podkładka. Po jednej tulejce i podkładce M5 na śrubę M3 |
| R11 | Kątownik stal A36 2,5"×2,5"×3/16"×24" (MSP Metals) – stopki kotwiące | 1 | 1× op. 1 | 52.59 | 52.59 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0F3FQQHVY) | kątownik 60×60×5 z lokalnego składu stali (cena USA niesprawdzona) | OPCJA – tylko gdy zlecenie wymaga kotwienia; 4 × 60 mm z 610 mm; 63,5×4,76 zamiast 60×5 (model): otwór wkręta 34,1 mm od naroża zamiast 32,5 (trasować), sztywność ramienia ×0,86 (calc/kotwienie.py) |
| R12 | Wkręty do betonu Tapcon 1/4"×2-1/4" łeb 6-kątny z kołnierzem (100 szt. + wiertło 3/16") | 4 | 1× op. 100 | 29.99 | 29.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08BG9MLMS) | mniejsze opakowanie w sklepie budowlanym (cena niesprawdzona) | OPCJA; 1 wkręt na stopkę (otwór Ø8,5 w kątowniku); Ø6,35 zamiast 7,5 (model) – głębokość i moment wg karty producenta, nośność w posadzce klienta NIEZWERYFIKOWANE (próba z docs/15 rozdz. 6); młotowiertarka nie w BOM |
| R13 | Prowadnik kablowy (łańcuch) LMioEtool 15×30 R38, 1 m, z końcówkami, nieotwieralny | 2 | 2× op. 1 | 15.99 | 31.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07QZR6B2H) |  | Y: łańcuch ~450 mm między złączami, X: ~360 mm (model 1:1, R38); z 1 m skrócić rozpinając ogniwa. Wnętrze 15 × 30 zamiast 10 × 15: 7 × E6 Ø5,2 (21,2 mm² każdy) + przewód frezarki Ø7 (38,5 mm²) = 187 mm² w łańcuchu Y > 150 mm² wnętrza 10 × 15 (zapełnienie 42 % w 15 × 30). Wymiary zewnętrzne 19 × 40, wymiary i otwory końcówek, podziałka ogniwa i to, czy R38 to promień osi czy wewnętrzny – NIEZWERYFIKOWANE (model wg opisu oferty; sprawdzić po dostawie przed wierceniem wsporników) |
| N1 | Kółka V z łożyskami + tulejki (10 szt.) | 12 | 2× op. 10 | 18.99 | 37.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0B9K35ZQ6) |  | 8 wózki Y + 4 wózek X; tulejki mimośrodowe sprawdzić w zestawie |
| N2 | Śruba Tr8x8 1000 mm + nakrętka (oś Y) | 2 | 2× op. 1 | 28.89 | 57.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DMW5JGV6) | 31,99 (B09RQWQ1X3) |  Zyltech cięcie na wymiar;Y wymaga 985 mm (docs/08); cena cennikowa 30,39 – w dniu sprawdzenia 28,89 (przegląd W3) |
| N3 | Śruba Tr8x8 800 mm + nakrętka (oś X) | 1 | 1× op. 1 | 24.99 | 24.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08DJ7YD1P) |  | skrócić do 720 mm |
| N4 | Blok nakrętki antyluzowej Tr8x8 POM (HW1021GC, mocowanie 2× M5) | 4 | 4× op. 1 | 9.99 | 39.96 | niejednoznaczna | [MakerTechStore](https://www.makertechstore.com/products/anti-backlash-nut-block-for-8mm-metric-acme-lead-screw) | Rat Rig HW1021GC 4,77 EUR (ratrig.com); Ooznest TR8x8-2P 5,58 GBP | W7: zamiast nakrętki Ø13 z M3 na PCD 16 – 2 Y + 1 X + 1 zapas; strona pokazuje kilka cen wariantów – 9,99 to cena regularna wariantu Tr8x8, potwierdzić w koszyku |
| N5 | Łożysko KP08 (6 szt.) | 4 | 1× op. 6 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D2L8M4QR) | 11,99 (B0BYZHMSTK) |  |
| N6 | Łożysko kołnierzowe KFL08 (6 szt.) | 1 | 1× op. 6 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BL2CZR3C) |  | koniec śruby X |
| N7 | Sprzęgło 5–8 mm (4 szt.) | 3 | 1× op. 4 | 11.99 | 11.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09C4GNHXW) |  |  |
| N8 | Uchwyt silnika NEMA17 (6 szt.) | 2 | 1× op. 6 | 16.99 | 16.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B073QW9RPZ) |  | silniki Y |
| N9 | Silnik NEMA17 17HS19-2004S1 0,59 N·m (5 szt.) – osie X, Y1, Y2 | 4 | 1× op. 5 | 41.90 | 41.90 | sprawdzona | [StepperOnline](https://www.omc-stepperonline.com/5pcs-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-connector-5-17hs19-2004s1) | Amazon 14,99/szt. (B00PNEQKC0) | X, Y1, Y2 + 1 zapas; oś Z ma silnik z hamulcem (N9b); moment sprawdzony w docs/02 |
| N9b | Silnik NEMA17 z hamulcem 24 V 3,7 W, 0,52 N·m (17HS19-2004D-B070) – oś Z | 1 | 1× op. 1 | 29.26 | 29.26 | sprawdzona | [StepperOnline](https://www.omc-stepperonline.com/nema-17-stepper-motor-0-52nm-73-64oz-in-with-24v-3-7w-electromagnetic-brake-17hs19-2004d-b070) | 17HS24-2004D-B070 0,72 N·m od 30,96 | W6: hamulec trzyma bez zasilania; cewka przez stycznik bezpieczeństwa – docs/13 |
| N11 | Przeciwwaga Z: sprężyna o stałej sile 7,92 lb (35,2 N), wysuw 39", szer. 1" – McMaster 9293K119 | 1 | 1× op. 1 | 20.00 | 20.00 | szacunek | [McMaster-Carr](https://www.mcmaster.com/9293K119/) | Associated Spring CFS-45 7,00 lb 11,09 (B002P4XOAM) – za słaba przy −10 % | NIE sprawdzone – cena w koszyku McMaster; docs/02 układ D; bęben Ø26 na łożysku 608 przy płycie Z |
| N10 | Stół Z ze śrubą kulową SFU1605, skok 100 mm | 1 | 1× op. 1 | 65.78 | 65.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0FD2V6B1H) | 3018 Z 85 mm z silnikiem 43,99 (B0G1MD1T1Z) – uchwyt 52 mm nie pasuje do Makity | otwory płyty X trasować z części |
| W1 | Frezarka Makita RT0701C 1,25 KM (korpus Ø65) | 1 | 1× op. 1 | 170.51 | 170.51 | sprawdzona | [Walmart](https://www.walmart.com/ip/Makita-RT0701C-1-1-4-HP-Compact-Router-Fixed-Base/20090901831) | Spokane Power Tool 159,00 |  AVID POWER 69,99 (B07CQK4ZL4) / SKIL RT1324 49,00 (B0HHMXD98H) – średnica korpusu do sprawdzenia;wariant tańszy w BOM.md |
| W2 | Obejma frezarki Ø65 mm, aluminium | 1 | 1× op. 1 | 27.05 | 27.05 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BRZSY475) | FoxAlien Ø65 29,99 (B09QKSW1FN); 28,99 (B0FYPQ1PXL) | poprzednia oferta B0HN6V9N5Y niedostępna 2026-12-05 (przegląd W3); otwory do wózka stołu Z trasować z części |
| W3 | Frezy diamentowe lutowane, trzpień 6 mm/1/4" (6 szt.) | 1 | 1× op. 6 | 17.69 | 17.69 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07PRSYH9B) | ILOVETOOL 20,80 (B09ZNYN3FG) |  SI FANG 2 szt. 10,89 (B0827G178H);trzpień sprawdzić z tulejką Makity (1/4" w zestawie) |
| W4 | Osłona odciągu 65 mm ze szczotką | 1 | 1× op. 1 | 39.99 | 39.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DLW3PNDJ) | Genmitsu 44,99 (B0CKZ7NTQK) | króciec skierować w górę (kolizje: cad/out/kolizje.md) |
| E1 | BTT SKR Pico (RP2040, 4× TMC2209) | 1 | 1× op. 1 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09MVJ5XKH) | kb-3d 33,14 | grblHAL |
| E2 | Zasilacz Mean Well LRS-150-24 | 1 | 1× op. 1 | 22.95 | 22.95 | sprawdzona | [Amazon](https://www.amazon.com/dp/B018RE4CWW) | TRC Electronics 20,39 |  |
| E3 | Przekaźnik IoT Power Relay (zasilanie frezarki) | 1 | 1× op. 1 | 36.25 | 36.25 | sprawdzona | [Amazon](https://www.amazon.com/dp/B00WV7GMA2) |  | gniazdo za K1; sterowanie: +24 V → S_stow → NC przełącznika PRACA/POMIAR → „+”; „−” → FAN1 (docs/13) |
| E4 | Wyłącznik awaryjny grzybkowy w puszce, 2 styki NC (dwa kanały) | 1 | 1× op. 1 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07RGFG3KP) | poprzednio B07R8PTTDX 11,99 – liczba styków NC niepotwierdzona | kanał 1 – cewka K1, kanał 2 – wejście E-stop grblHAL (docs/13); 2 NC potwierdzić na zdjęciu bloku przed zakupem |
| E5 | Krańcówki mechaniczne (6 szt.) | 4 | 1× op. 6 | 10.99 | 10.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07PCN6T6F) |  | X, Y1, Y2 (auto-squaring), Z |
| E6 | Przewód 22 AWG 4-żyłowy ekranowany 50 ft | 2 | 2× op. 1 | 27.99 | 55.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D9JTVS2P) |  | silniki, krańcówki, sonda – model 1:1: 22,9 m do cięcia (trasy w 8 położeniach skrajnych +15 % +0,3 m) > 15,24 m jednej szpuli → 2 szpule |
| E7 | K1 stycznik Schneider LC1D09BD (cewka 24 V DC, 3P 9 A + 1NO/1NC) | 1 | 1× op. 1 | 51.00 | 51.00 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07JW2W1Y2) | LC1D09G7 cewka 120 V AC 37,85 (B0751KC569) – wymaga sterowania napięciem sieci | docs/13: 13-14 podtrzymanie, 21-22 (styk lustrzany) w torze START – zgrzane styki blokują ponowny START; bieguny 1-2 gniazdo frezarki, 3 cewka hamulca Z; cewka 24 V DC |
| E9 | K2 przekaźnik zaniku sieci TE KUP-11A55-120 (cewka 120 V AC, DPDT 10 A) | 1 | 1× op. 1 | 30.00 | 30.00 | sprawdzona | [Amazon](https://www.amazon.com/dp/B00HPLV09C) | Finder 48.31.8.120.0060 52,68 (B00NMQM1A6); 230 V: KUP-11A55-240 – do sprawdzenia | docs/02 układ C/D, docs/13: styk NO w szereg z cewką hamulca – hamulec zaczyna działać przed zanikiem 24 V; w UE wersja z cewką 230 V AC |
| E10 | Przyciski 22 mm START (zielony NO) i STOP (czerwony NC) | 1 | 1× op. 1 | 8.49 | 8.49 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07PWD1819) | TWTADE LA38 9,99 (B07DYKX5TD) | brak samoczynnego restartu: K1 załącza tylko START |
| E11 | Przełącznik 22 mm PRACA/POMIAR, 2 położenia stałe, 1NO+1NC (Alpinetech CS22) | 1 | 1× op. 1 | 10.95 | 10.95 | sprawdzona | [Amazon](https://www.amazon.com/dp/B00FLZ7E4E) | CZKE LA38A-11X21 18,01 (B0B2MV3ZKK) | docs/13: styk przełączny (NO+NC) przełącza wejście sondy: PRACA – sonda boczna, POMIAR – NC czujnika długości; drugi blok (E16): NC rozłącza sterowanie przekaźnika frezarki, NO – wejście „pomiar” |
| E12 | Czujnik prądu odciągu Functional Devices RIBXGTA (dzielony rdzeń, próg 0,75–150 A, styk NO) | 1 | 1× op. 1 | 40.56 | 40.56 | sprawdzona | [Kele](https://www.kele.com/product/power-monitoring-and-protection/current-switches/functional-devices/ribxgta) | NK Technologies ASM-NOU-OU-SP (B005S71QHG) – cena do sprawdzenia | w łańcuchu cewki K1: odciąg stoi -> K1 odpada (frezarka stop, hamulec Z); test przed zmianą (docs/13); próg i parametry wyjścia z karty katalogowej – potwierdzić przed zakupem |
| E13 | Gniazdo IEC C14 z wyłącznikiem i oprawką bezpiecznika 5×20 (Aexit) | 1 | 1× op. 1 | 6.72 | 6.72 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07L6B5C4W) | uxcell 8,09 (B00511QVVK) | wyłącznik główny skrzynki; bezpieczniki sterowania T 1 A i hamulca T 0,5 A – w E15 |
| E14 | Obudowa ABS IP67 300×200×130 z płytą montażową i szyną DIN (LuSumtly) | 1 | 1× op. 1 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DZ6K5DMV) | Zulkit 300×200×160 44,99 (B081M1MVJ6) | model 1:1: skrzynka 300×200×130 z 10 dławnicami PG7 (jedna na przewód) i K1/K2 na szynie DIN – rozmieszczenie sprawdzone kontrolą montażową (docs/12), przed zakupem potwierdzić otwory płyty montażowej |
| E15 | Drobne: przewód sieciowy 3×1,5 mm² 3 m z wtyczką, zaciski DIN, tulejki, oprawki i bezpieczniki T 1 A / T 0,5 A, warystor 33 V na cewkę hamulca | 1 | 1× op. 1 | 25.00 | 25.00 | szacunek | - |  | NIE sprawdzone – szacunek; bez diody gaszącej na hamulcu (wydłuża zadziałanie) |
| E16 | Blok stykowy 22 mm 1NO+1NC dokładany do przełącznika E11 | 1 | 1× op. 1 | 6.00 | 6.00 | szacunek | - | przełącznik 2-położeniowy 2NO+2NC w jednym | NIE sprawdzone – szacunek; zgodność mocowania z CS22 potwierdzić przed zakupem |
| E17 | Blok styków pomocniczych Schneider LADN11 (1NO+1NC, czołowy) do K1 | 1 | 1× op. 1 | 15.00 | 15.00 | szacunek | - | LADN20 (2NO) | NIE sprawdzone – szacunek; NO 53-54 szeregowo z E-stop kanał 2 do wejścia E-stop grblHAL (GPIO29); sygnał niskoprądowy – ocena elektryka (docs/13) |
| E18 | Przenośny wyłącznik różnicowoprądowy 30 mA (PRCD / adapter GFCI) na przewodzie zasilającym | 1 | 1× op. 1 | 30.00 | 30.00 | szacunek | - | gniazdo z RCD 30 mA w instalacji (sprawdzone testerem) | NIE sprawdzone – szacunek; wymagany, gdy gniazdo na budowie nie ma RCD 30 mA (docs/13, docs/15) |
| E8 | Dławnice kablowe PG7 3–6,5 mm, nylon (50 szt.) | 10 | 1× op. 50 | 8.99 | 8.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07JH2LPZF) | MECCANIXITY 20 szt. 8,99 (B0GTYHB67K) | model 1:1 (beton): 10 dławnic w ściance skrzynki E14 – jedna dławnica na jeden przewód (9 × E6/24 V + sonda) |
| S1 | Pręt stalowy Ø6 (2 szt.) | 2 | 1× op. 2 | 6.39 | 6.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D4VJQKK2) |  | oś i trzpień sondy + tłoczek czujnika długości (docs/16) |
| S2 | Tulejki brąz 6×10×10 (10 szt.) | 5 | 1× op. 10 | 9.55 | 9.55 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0HG8QJYC4) |  | sonda 3 + czujnik długości 2 |
| S3 | Zatrzask kulkowy M8 (20 szt.) | 1 | 1× op. 20 | 10.09 | 10.09 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08SK5PJDJ) | 4 szt. 17,99 (B0DCSJXG9H) | powtarzalne rozłożenie sondy |
| S4 | Sprężyny (zestaw) | 1 | 1× op. 1 | 7.39 | 7.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BVTDP29W) |  | docisk trzpienia ~3 N |
| S5 | Mikrołącznik Omron SS-5GL2 z rolką (paczka 5 szt.) | 4 | 1× op. 5 | 8.99 | 8.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07FZBZGZD) |  | paczka 5 szt. – kupić 1 (przegląd W3); sonda 3 (z zapasem) + czujnik długości 1 (styk przełączny NC/NO) |
| S6 | Trzpień wzorcowy Ø6×40 hartowany 60 HRC DIN 6325 (10 szt.) | 2 | 1× op. 10 | 14.38 | 14.38 | sprawdzona | [Amazon](https://www.amazon.com/dp/B078Z7CK77) | uxcell 30 szt. 14,99 (B0DHH4N6KJ) – bez tolerancji h6 | 1 – podkładka odniesienia (czołem do góry, G54 X 462 Y 300, wierzch 8 mm nad posadzką), 1 – kalibracja czujnika długości (docs/16) |
| S7 | Wzorzec poślizgu na posadzce: kostka stalowa 14×14×10 (wierzch 4×4, skosy 45° 10 mm od +X i +Y) + taśma VHB | 2 | 2× op. 1 | 20.00 | 40.00 | szacunek | warsztat |  | NIE sprawdzone – szacunek za sztukę; 2 szt.: S7 G54 X 461 Y 100 i S7b X 461 Y 560 ±1 mm (przesunięcie i obrót ramy, docs/15 rozdz. 5); wymiary geometria.WZORZEC_*; przyklejane, bez wiercenia |
| P1 | Bloki 1-2-3 (para) | 1 | 1× op. 1 | 19.00 | 19.00 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0000AY61E) |  | kalibracja, prostopadłość |
| P2 | Balast: 2 worki piasku 25 lb | 2 | 2× op. 1 | 5.00 | 10.00 | szacunek | sklep budowlany |  | NIE sprawdzone – szacunek, przewieszane przez poprzeczki na zewnątrz ramy (docs/15 – na środku poprzeczki kolizja w modelu) |
| X1 | DeWalt DWV012 – odkurzacz klasy M/HEPA z otrząsaniem filtra | 1 | 1× op. 1 | 799.00 | 799.00 | sprawdzona | [walltools](https://walltools.com/dewalt-10-gallon-wet-dry-hepa-dust-extractor-DEWA-dwv012/) |  | poza kosztem maszyny – założenie: pożyczony |
| X2 | Karcher – odkurzacz do szlifierki do betonu, wynajem 1 dzień | 1 | 1× op. 1 | 144.00 | 144.00 | sprawdzona | [Home Depot Rental](https://www.homedepot.com/p/rental/Karcher-17-Gal-Concrete-Grinder-Dust-Vaccum-Rental-1-667-310-0/316821881) | tydzień 432,00 |  DeWalt drywall dust vac 140/dzień (316821731);dostępność zależy od oddziału |
| B1 | Półmaska 3M 6291 z filtrami P100 (2091) | 1 | 1× op. 1 | 27.99 | 27.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B000FTEDMM) | 3M 6200 24,71 + filtry 2091 23,48 | obowiązkowa mimo odciągu (docs/05) |
| T1 | Gwintownik M3×0,5 + wiertło 2,5 mm (HSS) | 1 | 1× op. 1 | 7.40 | 7.40 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DYD2Q9LT) | Drill America POUM3X.5 9,57 (B0719DGKCG) | otwory gwintowane M3 w płytach (wspornik krańcówki X) |
| T2 | Czujnik zegarowy 0–10 mm / 0,01 mm z podstawą magnetyczną | 1 | 1× op. 1 | 49.99 | 49.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0FY63L86D) | Neoteck cyfrowy 0,01 mm 25,99 (B01JYCVHLK) + podstawa WEN 22,03 (B07KL7GVPF) | odbiór: luz osi, opadanie Z (T-Z1), bicie frezu – docs/14 |
| T3 | Klucze imbusowe z kulką 1,5–10 mm (Bondhus 10999) | 1 | 1× op. 1 | 14.19 | 14.19 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0006O4AEM) | GEARWRENCH 83521 7,16 (B098TYMJ3X) | 2,5 / 3 / 4 mm do M3–M5 |
| T4 | Dynamometr cyfrowy 500 N z hakiem i trybem PEAK (Soonkoda) | 1 | 1× op. 1 | 39.99 | 39.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BVPYG87T) | Beslands AMF-500 35,99 (B08YYDJDJG) | pomiar przyczepności ramy X/Y (docs/15) i wyważenie przeciwwagi Z |
| N4a | Pierścień stalowy Ø7,6/5,3 × 2,5 mm do bloku N4 | 6 | 1× op. 6 | 12.00 | 12.00 | szacunek | warsztat | wykonać na wymiar | Rezerwa budżetowa za komplet bez oferty. Potwierdzić nacisk na POM i głębokość gniazda. |
| Z01 | nakrętka M3 samokontrująca ISO 7040 – Metric hex nylon insert lock nut, Stainless 18-8 (A-2), M3-0.5 | 2 | 4× op. 1 | 0.07 | 0.28 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4792) | dowolna nierdzewna A2 tej normy | nr 4792; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z02 | nakrętka M4 samokontrująca ISO 7040 – Metric hex nylon insert lock nut, Stainless 18-8 (A-2), M4-0.7 | 16 | 18× op. 1 | 0.08 | 1.44 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4793) | dowolna nierdzewna A2 tej normy | nr 4793; model 1:1: 16 szt., kupić 18 (+10 %, min. +2) |
| Z03 | nakrętka M5 samokontrująca ISO 7040 – Metric hex nylon insert lock nut, Stainless 18-8 (A-2), M5-0.8 | 47 | 52× op. 1 | 0.09 | 4.68 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4794) | dowolna nierdzewna A2 tej normy | nr 4794; model 1:1: 47 szt., kupić 52 (+10 %, min. +2) |
| Z04 | nakrętka M8 ISO 4032 – Metric hex nut, Stainless 18-8 (A-2), M8-1.25 | 4 | 6× op. 1 | 0.17 | 1.02 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4778) | dowolna nierdzewna A2 tej normy | nr 4778; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z05 | nakrętka M10 ISO 4032 – Metric hex nut, Stainless 18-8 (A-2), M10-1.5 | 10 | 12× op. 1 | 0.32 | 3.84 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4779) | dowolna nierdzewna A2 tej normy | nr 4779; model 1:1: 10 szt., kupić 12 (+10 %, min. +2) |
| Z06 | podkładka M3 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 3 mm | 2 | 4× op. 1 | 0.05 | 0.20 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4513) | dowolna nierdzewna A2 tej normy | nr 4513; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z07 | podkładka M4 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 4 mm | 16 | 18× op. 1 | 0.05 | 0.90 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4514) | dowolna nierdzewna A2 tej normy | nr 4514; model 1:1: 16 szt., kupić 18 (+10 %, min. +2) |
| Z08 | podkładka M5 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 5 mm | 86 | 1× op. 100 | 2.34 | 2.34 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4515) | dowolna nierdzewna A2 tej normy | nr 4515; model 1:1: 86 szt., kupić 95 (+10 %, min. +2); paczka 100 tańsza niż sztuki |
| Z09 | podkładka M8 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 8 mm | 4 | 6× op. 1 | 0.08 | 0.48 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4518) | dowolna nierdzewna A2 tej normy | nr 4518; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z10 | podkładka M10 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 10 mm | 4 | 6× op. 1 | 0.14 | 0.84 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=4519) | dowolna nierdzewna A2 tej normy | nr 4519; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z11 | śruba M3×6 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 6 mm (DIN 912 / ISO 4762) | 8 | 10× op. 1 | 0.05 | 0.50 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6378) | dowolna nierdzewna A2 tej normy | nr 6378; model 1:1: 8 szt., kupić 10 (+10 %, min. +2) |
| Z12 | śruba M3×8 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 8 mm | 2 | 4× op. 1 | 0.06 | 0.24 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6379) | dowolna nierdzewna A2 tej normy | nr 6379; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z13 | śruba M3×10 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M3-0.5 × 10 mm | 4 | 6× op. 1 | 0.07 | 0.42 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=7214) | dowolna nierdzewna A2 tej normy | nr 7214; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z14 | śruba M3×12 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 12 mm | 2 | 4× op. 1 | 0.06 | 0.24 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6381) | dowolna nierdzewna A2 tej normy | nr 6381; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z15 | śruba M3×12 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M3-0.5 × 12 mm | 10 | 12× op. 1 | 0.07 | 0.84 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=7221) | dowolna nierdzewna A2 tej normy | nr 7221; model 1:1: 10 szt., kupić 12 (+10 %, min. +2) |
| Z16 | śruba M3×16 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 16 mm | 6 | 8× op. 1 | 0.06 | 0.48 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6382) | dowolna nierdzewna A2 tej normy | nr 6382; model 1:1: 6 szt., kupić 8 (+10 %, min. +2) |
| Z17 | śruba M4×12 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M4-0.7 × 12 mm | 6 | 8× op. 1 | 0.09 | 0.72 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6624) | dowolna nierdzewna A2 tej normy | nr 6624; model 1:1: 6 szt., kupić 8 (+10 %, min. +2) |
| Z18 | śruba M4×16 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M4-0.7 × 16 mm | 6 | 8× op. 1 | 0.11 | 0.88 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6625) | dowolna nierdzewna A2 tej normy | nr 6625; model 1:1: 6 szt., kupić 8 (+10 %, min. +2) |
| Z19 | śruba M4×16 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M4-0.7 × 16 mm | 2 | 4× op. 1 | 0.15 | 0.60 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6666) | dowolna nierdzewna A2 tej normy | nr 6666; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z20 | śruba M4×25 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M4-0.7 × 25 mm | 2 | 4× op. 1 | 0.15 | 0.60 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6627) | dowolna nierdzewna A2 tej normy | nr 6627; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z21 | śruba M5×8 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 8 mm (ISO 7380) | 16 | 18× op. 1 | 0.12 | 2.16 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6631) | dowolna nierdzewna A2 tej normy | nr 6631; model 1:1: 16 szt., kupić 18 (+10 %, min. +2) |
| Z22 | śruba M5×10 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 10 mm | 8 | 10× op. 1 | 0.12 | 1.20 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6632) | dowolna nierdzewna A2 tej normy | nr 6632; model 1:1: 8 szt., kupić 10 (+10 %, min. +2) |
| Z23 | śruba M5×10 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M5-0.8 × 10 mm (ISO 10642) | 4 | 6× op. 1 | 0.18 | 1.08 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6673) | dowolna nierdzewna A2 tej normy | nr 6673; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z24 | śruba M5×12 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 12 mm | 8 | 10× op. 1 | 0.13 | 1.30 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6633) | dowolna nierdzewna A2 tej normy | nr 6633; model 1:1: 8 szt., kupić 10 (+10 %, min. +2) |
| Z25 | śruba M5×14 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 14 mm | 2 | 4× op. 1 | 0.14 | 0.56 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=18826) | dowolna nierdzewna A2 tej normy | nr 18826; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z26 | śruba M5×16 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M5-0.8 × 16 mm | 4 | 6× op. 1 | 0.22 | 1.32 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6675) | dowolna nierdzewna A2 tej normy | nr 6675; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z27 | śruba M5×20 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 20 mm | 12 | 14× op. 1 | 0.17 | 2.38 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6410) | dowolna nierdzewna A2 tej normy | nr 6410; model 1:1: 12 szt., kupić 14 (+10 %, min. +2) |
| Z28 | śruba M5×20 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 20 mm | 8 | 10× op. 1 | 0.18 | 1.80 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6635) | dowolna nierdzewna A2 tej normy | nr 6635; model 1:1: 8 szt., kupić 10 (+10 %, min. +2) |
| Z29 | śruba M5×20 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M5-0.8 × 20 mm | 4 | 6× op. 1 | 0.24 | 1.44 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6676) | dowolna nierdzewna A2 tej normy | nr 6676; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z30 | śruba M5×25 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 25 mm | 2 | 4× op. 1 | 0.18 | 0.72 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6411) | dowolna nierdzewna A2 tej normy | nr 6411; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z31 | śruba M5×25 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 25 mm | 2 | 4× op. 1 | 0.21 | 0.84 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6636) | dowolna nierdzewna A2 tej normy | nr 6636; model 1:1: 2 szt., kupić 4 (+10 %, min. +2) |
| Z32 | śruba M5×30 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 30 mm | 12 | 14× op. 1 | 0.23 | 3.22 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6412) | dowolna nierdzewna A2 tej normy | nr 6412; model 1:1: 12 szt., kupić 14 (+10 %, min. +2) |
| Z33 | śruba M5×30 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 30 mm | 4 | 6× op. 1 | 0.26 | 1.56 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6637) | dowolna nierdzewna A2 tej normy | nr 6637; model 1:1: 4 szt., kupić 6 (+10 %, min. +2) |
| Z34 | śruba M5×35 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 35 mm | 1 | 3× op. 1 | 0.29 | 0.87 | sprawdzona | [Bolt Depot](https://boltdepot.com/Product-Details?product=6413) | dowolna nierdzewna A2 tej normy | nr 6413; model 1:1: 1 szt., kupić 3 (+10 %, min. +2) |

## Sumy

| kategoria | USD |
|---|---:|
| rama | 399.07 |
| kotwienie (opcja) | 82.58 |
| napęd | 378.61 |
| wrzeciono | 255.24 |
| elektronika | 440.85 |
| sonda | 96.79 |
| pomocnicze | 29.00 |
| odciąg (kupno) | 799.00 |
| odciąg (wynajem) | 144.00 |
| bezpieczeństwo | 27.99 |
| narzędzia | 111.57 |
| złączne | 41.99 |

**Maszyna (rama+napęd+wrzeciono+elektronika+sonda): 1612.55 USD** (w tym 235.50 USD pozycji szacowanych).

- z frezarką Makita RT0701C (170,51): **1613 USD** – cel 600–750 USD przekroczony o 863 USD;
- z frezarką AVID POWER 69,99 (korpus Ø65 do sprawdzenia przed zakupem): **1512 USD** – nadal ponad celem;
- + bezpieczeństwo (półmaska P100): 27.99 USD; pomocnicze (bloki 1-2-3, balast): 29.00 USD;
- wysyłka: Amazon – 0 USD przy Prime / zamówieniu ≥ 35 USD; StepperOnline, metals4uonline, Walmart – do sprawdzenia w koszyku, przyjęty szacunek **15–40 USD** (niesprawdzony);
- odciąg: pożyczony = 0 USD; kupno DeWalt DWV012 = 799.00 USD; wynajem Home Depot = 144.00 USD/dzień (432 USD/tydzień);
- **opcja kotwienia** (R11 kątownik na 4 stopki kotwiące, R12 wkręty do betonu; tylko gdy zlecenie wymaga – poza ceną maszyny i stanowiska): 82.58 USD; 8 × M5×10 + 8 nakrętek T z modelu 1:1 są w złącznych; młotowiertarka SDS-plus – nie w BOM (docs/15, rozdz. 6).


## Cena całego stanowiska

Ceny **sprawdzone** (odczytane ze sklepu, data w tabeli) oddzielone od **szacunków** (do potwierdzenia w koszyku). Bez podatku. Odciąg w wariancie kupna – wynajem (X2) tylko na próbę.

| składnik | sprawdzone [USD] | szacunki i niejednoznaczne [USD] |
|---|---:|---:|
| maszyna (rama, napęd, frezarka z osłoną odciągu, elektronika z blokadami, sonda i czujnik długości, złączne) | 1377.05 | 235.50 |
| odciąg klasy M/HEPA – kupno DeWalt DWV012 | 799.00 | 0.00 |
| narzędzia montażowe i pomiarowe (T1–T4) | 111.57 | 0.00 |
| ochrona osobista (półmaska P100) | 27.99 | 0.00 |
| pomocnicze (bloki 1-2-3, balast) | 19.00 | 10.00 |
| dostawa (Amazon Prime 0; StepperOnline, metals4uonline, Walmart, McMaster, Kele) | – | 15–40 |
| pomiar pyłu respirabilnego (pompka osobista + cyklon, analiza krzemionki w laboratorium, docs/14) | – | **NIE WYCENIONE** |
| **razem** | **2334.61** | **260.50–285.50** |

**Stanowisko: 2595–2620 USD** bez pomiaru pyłu (usługa higienisty pracy – cena nieznana, wymagana przed pracą u klienta). Ceny są z USA; w UE trzeba przeliczyć z lokalnych sklepów (napięcie 230 V: K2 i frezarka w wersji 230 V).

## Dlaczego ponad cel

Największe pozycje (razem 544 USD = 34 % maszyny):

- Frezarka Makita RT0701C 1,25 KM (korpus Ø65): 170.51 USD
- Stół Z ze śrubą kulową SFU1605, skok 100 mm: 65.78 USD
- Profil 2040 V-slot 1000 mm (5 szt.): 59.99 USD
- Śruba Tr8x8 1000 mm + nakrętka (oś Y): 57.78 USD
- Przewód 22 AWG 4-żyłowy ekranowany 50 ft: 55.98 USD
- K1 stycznik Schneider LC1D09BD (cewka 24 V DC, 3P 9 A + 1NO/1NC): 51.00 USD
- Silnik NEMA17 17HS19-2004S1 0,59 N·m (5 szt.) – osie X, Y1, Y2: 41.90 USD
- Profil 2080 V-slot 1000 mm (tor X 620 mm): 41.23 USD

Koszty, które wynikają z obliczeń, a nie z wygody:
- **śruby Tr8x8 zamiast paska GT2** (+~70 USD z nakrętkami, łożyskami, sprzęgłami): pasek ugina się 0,3–0,6 mm przy sile nominalnej – więcej niż tolerancja (docs/02, rozdz. 5);
- **stół Z ze śrubą kulową** (66 USD): sztywność osi Z wchodzi wprost w głębokość;
- **rura stalowa + własne płyty wózków** zamiast gotowego zestawu: skręcanie bramy 2040 dawało 0,69 mm;
- **przekaźnik IoT + E-stop** (48 USD): blokada sprzętowa wrzeciona przy rozłożonej sondzie – nie do usunięcia (docs/05);
- **elektryka bezpieczeństwa** (K1, K2, START/STOP, PRACA/POMIAR, czujnik prądu odciągu, obudowa: 260 USD): brak samoczynnego restartu, frezarka stoi bez odciągu, hamulec Z przy zaniku sieci (docs/13);
- **frezarka Makita** (171 USD): jedyna sprawdzona z korpusem Ø65 pod obejmę i osłonę odciągu.

Gdzie można zejść poniżej 750 USD: tańsza frezarka o korpusie Ø65 (−100 USD, ryzyko bicia i trwałości łożysk – sprawdzić bicie czujnikiem ≤ 0,03 mm), pręty M8 i rura z lokalnego sklepu (−20…30 USD), 4 silniki zamiast 5 (opakowanie 3 szt. + 1 pojedynczy), cięcie płyt ręczne zamiast SendCutSend. Nie zalecamy oszczędzać na: śrubach, osi Z, blokadzie sondy, odciągu i półmasce.
