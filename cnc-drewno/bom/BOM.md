# BOM – grawerka do drewna (ceny 2026-12-03/04, USA)

> Generuje `python bom/bom.py` z `bom/bom.csv`. Ceny bez podatku i wysyłki. **sprawdzona** = odczytana ze sklepu w dniu sprawdzenia; **szacunek** / **niejednoznaczna** = do potwierdzenia w koszyku. Kolumna „skąd”: PR #17 = ta sama pozycja co w wersji do betonu; NOWA = dodana dla drewna.

Konstrukcja rekomendowana: **napęd sruba** (docs/02 rozdz. 4), tor X 2080, 6 stopek, krążek NC.

| id | kategoria | pozycja | potrzeba | kupić | cena [USD] | koszt [USD] | status | sklep | skąd | uwagi |
|---|---|---|---:|---:|---:|---:|---|---|---|---|
| R1 | rama | Profil 2040 V-slot 1000 mm (5 szt.) | 4 | 1× op. 5 | 59.99 | 59.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09Y1P2TL1) | PR#17 R1 | szyny Y 2×950, poprzeczki 2×680 |
| R1b | rama | Profil 2080 V-slot 1000 mm (tor X 620 mm) | 1 | 1× op. 1 | 41.23 | 41.23 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0C6FH2F18) | NOWA (drewno) | zamiast toru 2040: rozstaw rzędów kółek X 101 mm (docs/02 rozdz. 4) |
| R2 | rama | Rura stal A500 1"×2"×14 ga (belka 682 mm) | 1 | 3× op. 1 | 9.13 | 27.39 | niejednoznaczna | [metals4uonline](https://www.metals4uonline.com/steel-square-tube-a500-1x2x14ga_083wall/) | PR#17 R2 | 3 × 1 ft jako górny szacunek – potwierdzić w koszyku albo kupić lokalnie |
| R3 | rama | Płyta Al 6061 12"×12"×1/4" (2 szt.) | 2 | 1× op. 2 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B098BNB68Z) | PR#17 R3 | płyty z cad/dxf (wózki Y z otworami silnika i rolek paska) |
| R4 | rama | Kątownik Al 1,5"×1/8"×36" | 1 | 1× op. 1 | 20.15 | 20.15 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DF19BW1P) | PR#17 R4 | uchwyty krańcówek, kątowniki jarzma |
| R4b | rama | Kątownik Al 2"×2"×1/8"×12" (4 szt.) | 1 | 1× op. 4 | 26.99 | 26.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DKJXM9PX) | NOWA (drewno) | wsporniki stopek środkowych pod szynami Y (2 × 38 mm) – poprawka po teście kolizji w Blenderze |
| R5 | rama | Stopki poziomujące M10 (4 szt.) | 6 | 2× op. 4 | 9.39 | 18.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BMV2K8V3) | PR#17 R5 | 6 stopek: 4 narożne + 2 w połowie szyn Y |
| R6 | rama | Nakrętki T M5 + śruby (zestaw) | 1 | 1× op. 1 | 12.99 | 12.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DMCS8KW4) | PR#17 R6 |  |
| R7 | rama | Nitonakrętki M5 (100 szt.) | 6 | 1× op. 100 | 6.99 | 6.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B091L1ZVJ7) | PR#17 R7 | tor X do rury |
| R9 | rama | Kątowniki narożne 2020/2040 z nakrętkami T (10 szt.) | 8 | 1× op. 10 | 9.97 | 9.97 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0F6SWLKBW) | PR#17 R9 |  |
| R8 | rama | Pręt gwintowany M8 × 1 m | 2 | 2× op. 1 | 15.97 | 31.94 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D2DJM2SN) | PR#17 R8 | lokalnie zwykle taniej (cięcie budżetu C3) |
| M1 | rama | Podkładki antypoślizgowe 1" (nie rysują blatu), zestaw | 1 | 1× op. 1 | 9.59 | 9.59 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0CW2SK8QK) | NOWA (drewno) | potrzeba 6 szt. pod stopki – liczbę sztuk w zestawie potwierdzić w ofercie |
| M2 | rama | Filament PETG 1 kg | 1 | 1× op. 1 | 12.99 | 12.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D41Y3WWZ) | NOWA (drewno) | zaciski paska, uchwyty przewodów (jak cableClip w Compass), obudowa wtyku pracy |
| N1 | napęd | Kółka V z łożyskami + tulejki (10 szt.) | 12 | 2× op. 10 | 18.99 | 37.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0B9K35ZQ6) | PR#17 N1 | 8 wózki Y + 4 wózek X |
| N9 | napęd | Silnik NEMA17 17HS19-2004S1 0,59 N·m (5 szt.) | 4 | 1× op. 5 | 41.90 | 41.90 | sprawdzona | [StepperOnline](https://www.omc-stepperonline.com/5pcs-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-connector-5-17hs19-2004s1) | PR#17 N9 | X, Y1, Y2, Z + zapas |
| N10 | napęd | Stół Z ze śrubą kulową SFU1605, skok 100 mm | 1 | 1× op. 1 | 65.78 | 65.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0FD2V6B1H) | PR#17 N10 | sztywność Z = głębokość V-carve |
| NS1 | napęd | Śruba Tr8x8 1000 mm + nakrętka (oś Y) | 2 | 2× op. 1 | 30.39 | 60.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DMW5JGV6) | PR#17 N2 | tylko wariant śrubowy |
| NS2 | napęd | Śruba Tr8x8 800 mm + nakrętka (oś X) | 1 | 1× op. 1 | 24.99 | 24.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08DJ7YD1P) | PR#17 N3 | tylko wariant śrubowy |
| NS3 | napęd | Blok POM Tr8x8 34×33×12 HW1021GC | 3 | 3× op. 1 | 9.99 | 29.97 | niejednoznaczna | [MakerTechStore](https://www.makertechstore.com/products/anti-backlash-nut-block-for-8mm-metric-acme-lead-screw) | PR#17 N4 | tylko wariant śrubowy |
| NS4 | napęd | Łożysko KP08 (6 szt.) | 4 | 1× op. 6 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D2L8M4QR) | PR#17 N5 | tylko wariant śrubowy |
| NS5 | napęd | Łożysko kołnierzowe KFL08 (6 szt.) | 1 | 1× op. 6 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BL2CZR3C) | PR#17 N6 | tylko wariant śrubowy |
| NS6 | napęd | Sprzęgło 5–8 mm (4 szt.) | 3 | 1× op. 4 | 11.99 | 11.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09C4GNHXW) | PR#17 N7 | tylko wariant śrubowy |
| NS7 | napęd | Uchwyt silnika NEMA17 (6 szt.) | 2 | 1× op. 6 | 16.99 | 16.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B073QW9RPZ) | PR#17 N8 | tylko wariant śrubowy |
| W1 | wrzeciono | Frezarka Makita RT0701C 1,25 KM (korpus Ø65) | 1 | 1× op. 1 | 170.51 | 170.51 | sprawdzona | [Walmart](https://www.walmart.com/ip/Makita-RT0701C-1-1-4-HP-Compact-Router-Fixed-Base/20090901831) | PR#17 W1 | tańsza: AVID POWER 69,99 (B07CQK4ZL4) – cięcie budżetu C1 |
| W2 | wrzeciono | Obejma frezarki 65 mm | 1 | 1× op. 1 | 17.19 | 17.19 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0HN6V9N5Y) | PR#17 W2 |  |
| W3 | wrzeciono | Frezy V 60°/90° trzpień 1/4" (zestaw Genmitsu) | 1 | 1× op. 1 | 17.99 | 17.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B096B1TFSF) | NOWA (drewno) | zamiast frezów diamentowych |
| W4 | wrzeciono | Osłona odciągu 65 mm ze szczotką | 1 | 1× op. 1 | 39.99 | 39.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DLW3PNDJ) | PR#17 W4 | w drewnie ta sama osłona |
| E1 | elektronika | BTT SKR Pico (RP2040, 4× TMC2209) | 1 | 1× op. 1 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09MVJ5XKH) | PR#17 E1 | grblHAL, oś Y ganged z auto-squaring |
| E2 | elektronika | Zasilacz Mean Well LRS-150-24 | 1 | 1× op. 1 | 22.95 | 22.95 | sprawdzona | [Amazon](https://www.amazon.com/dp/B018RE4CWW) | PR#17 E2 |  |
| E3 | elektronika | Przekaźnik IoT Power Relay (zasilanie frezarki) | 1 | 1× op. 1 | 36.25 | 36.25 | sprawdzona | [Amazon](https://www.amazon.com/dp/B00WV7GMA2) | PR#17 E3 | sprzętowa blokada wrzeciona – nie oszczędzamy |
| E4 | elektronika | Wyłącznik awaryjny grzybkowy NC | 1 | 1× op. 1 | 11.99 | 11.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07R8PTTDX) | PR#17 E4 | 2 styki NC (dokupić blok, jeśli 1) |
| E5 | elektronika | Krańcówki mechaniczne (6 szt.) | 4 | 1× op. 6 | 10.99 | 10.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07PCN6T6F) | PR#17 E5 | X, Y1, Y2 (osobne bazowanie stron – jak LowRider), Z |
| E6 | elektronika | Przewód 22 AWG 4-żyłowy ekranowany 50 ft | 2 | 2× op. 1 | 27.99 | 55.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D9JTVS2P) | PR#17 E6 | model 1:1: 18,4 m do cięcia (trasy w 8 położeniach skrajnych +15 % +0,3 m) > 15,24 m jednej szpuli → 2 szpule |
| E7 | elektronika | Drobne: przewód zasilający, bezpiecznik, puszka, złączki, opaski | 1 | 1× op. 1 | 25.00 | 25.00 | szacunek | - | PR#17 E7 | NIE sprawdzone – szacunek |
| E8 | elektronika | Łańcuch przewodów 10×20 R18, 1 m | 1 | 1× op. 1 | 13.99 | 13.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07SFFT1K5) | NOWA (CNC4060: łańcuchy, Compass: prowadzenie przewodów) | oś Y |
| E9 | elektronika | Złącza GX16 4-pin (10 kpl.) | 4 | 1× op. 10 | 22.59 | 22.59 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D4VDH96H) | NOWA (CNC4060: złącza lotnicze) | gniazdo czujnika Z + wtyki: krążek, sonda, wtyk pracy |
| K1 | ustawienie Z | Krążek NC do ustawiania Z (tool setter 24 V) | 1 | 1× op. 1 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09V5RNGS2) | NOWA (Handibot: płytka Z-zero) | wysokość zmierzyć suwmiarką i kalibracją K-1 |
| S1 | opcja: mapa | Pręt stalowy Ø6 (2 szt.) | 1 | 1× op. 2 | 6.39 | 6.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D4VJQKK2) | PR#17 S1 | sonda wychylna – tylko do płyt nierównych |
| S2 | opcja: mapa | Tulejki brąz 6×10×10 (10 szt.) | 3 | 1× op. 10 | 9.55 | 9.55 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0HG8QJYC4) | PR#17 S2 |  |
| S3 | opcja: mapa | Zatrzask kulkowy M8 (20 szt.) | 1 | 1× op. 20 | 10.09 | 10.09 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08SK5PJDJ) | PR#17 S3 |  |
| S4 | opcja: mapa | Sprężyny (zestaw) | 1 | 1× op. 1 | 7.39 | 7.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BVTDP29W) | PR#17 S4 |  |
| S5 | opcja: mapa | Mikrołącznik SS-5GL | 3 | 3× op. 1 | 8.99 | 26.97 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07FZBZGZD) | PR#17 S5 | górny szacunek (3 × cena oferty) |
| P1 | pomocnicze | Bloki 1-2-3 (para) | 1 | 1× op. 1 | 19.00 | 19.00 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0000AY61E) | PR#17 P1 | prostopadłość, offset sondy |
| P2 | pomocnicze | Płyta ofiarna MDF 1/2" 4'×4' (rama 836 × 976 mm po stopkach stoi na niej) | 1 | 1× op. 1 | 30.00 | 30.00 | szacunek | sklep budowlany | NOWA (drewno) | NIE sprawdzone |
| P4 | pomocnicze | Mata antypoślizgowa pod płytę ofiarną (chroni blat) | 1 | 1× op. 1 | 10.00 | 10.00 | szacunek | sklep budowlany | NOWA (drewno) | NIE sprawdzone |
| P5 | pomocnicze | Ściski stolarskie F 12" (2 szt.) + nakładki z filcu | 2 | 2× op. 1 | 10.00 | 20.00 | szacunek | sklep budowlany | NOWA (drewno) | NIE sprawdzone |
| P3 | pomocnicze | Taśma malarska 2" + klej CA z aktywatorem | 1 | 1× op. 1 | 14.00 | 14.00 | szacunek | sklep budowlany | NOWA (drewno) | NIE sprawdzone |
| B1 | bezpieczeństwo | Półmaska 3M 6291 z filtrami P100 (2091) | 1 | 1× op. 1 | 27.99 | 27.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B000FTEDMM) | PR#17 B1 | pył drewna twardego (IARC gr. 1) – mimo odciągu |
| X1 | odciąg | Filtr kartridżowy HEPA do odkurzacza Shop-Vac 5 gal (90304) | 1 | 1× op. 1 | 22.99 | 22.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BRXRSZWN) | NOWA (drewno) | do posiadanego odkurzacza warsztatowego |
| X2 | odciąg | Odkurzacz warsztatowy 5 gal (zakup, jeśli brak) | 1 | 1× op. 1 | 70.00 | 70.00 | szacunek | - | NOWA (drewno) | NIE sprawdzone – szacunek 60–100 USD |
| X3 | odciąg | DeWalt DWV012 – odkurzacz HEPA z otrząsaniem (opcja z wersji do betonu) | 1 | 1× op. 1 | 799.00 | 799.00 | sprawdzona | [walltools](https://walltools.com/dewalt-10-gallon-wet-dry-hepa-dust-extractor-DEWA-dwv012/) | PR#17 X1 | dla drewna nie jest wymagany |
| R10 | rama | Tulejka Al 5,2×10×4 mm | 4 | 1× op. 20 | 11.51 | 11.51 | szacunek | [Amazon](https://www.amazon.com/dp/B0BYT2XZBG) | beton R10 | 1 szt. na śrubę i jedna podkładka M5 1 mm |
| NS8 | napęd | Pierścień stalowy Ø7,6/5,3 × 2,5 mm | 6 | 1× op. 6 | 12.00 | 12.00 | szacunek | warsztat | beton N4a | Rezerwa bez wyceny. Sprawdzić gniazda i docisk. |
| R6b | rama | Nakrętki T M3 do V-slot (100 szt.) | 4 | 1× op. 100 | 4.99 | 4.99 | szacunek | [Amazon](https://www.amazon.com/dp/B0B1LTNX7F) | beton R6b | Wsporniki stopek |
| R6c | rama | M3×12 ISO 7380 | 4 | 6× op. 1 | 0,07 | 0,42 | szacunek | [Bolt Depot](https://boltdepot.com/Product-Details?product=7221) | katalog betonu 7221 | Do R6b z zapasem |
| R6d | rama | Podkładka M5 ISO 7089 1 mm | 4 | 6× op. 1 | 0,05 | 0,30 | szacunek | [Bolt Depot](https://boltdepot.com/Product-Details?product=4515) | katalog betonu 4515 | Na dystanse wsporników |

Pozycje tylko dla napędu paskowego (alternatywa, nie kupować przy rekomendacji):

| id | pozycja | koszt [USD] | status | sklep | skąd |
|---|---|---:|---|---|---|
| NP1 | Pasek GT2 10 mm z włóknem szklanym, 5 m | 19.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0CLFSNKV9) | NOWA (LowRider V4: GT2 10 mm) |
| NP2 | Koło GT2 16T, szer. 10 mm, otwór 5 mm | 15.98 | niejednoznaczna | [Amazon](https://www.amazon.com/dp/B07BT6DPX7) | NOWA (LowRider V4: 16T) |
| NP3 | Rolka GT2 20T bez zębów, szer. 10 mm, otwór 5 mm | 19.98 | niejednoznaczna | [Amazon](https://www.amazon.com/dp/B07BPHRSN5) | NOWA (LowRider V4: rolki 20T) |
| NP4 | Śruby M5×35, podkładki, tulejki dystansowe rolek | 8.00 | szacunek | sklep budowlany | NOWA (drewno) |

## Sumy

| część | USD |
|---|---:|
| rama | 332.21 |
| napęd | 322.36 |
| wrzeciono | 245.68 |
| elektronika | 235.73 |
| ustawienie Z | 35.99 |
| **części maszyny (rekomendacja)** | **1171.97** |
| w tym pozycje szacowane / niejednoznaczne | 111.58 |
| opcja: sonda wychylna do mapy (płyty nierówne) | +60.39 |
| pomocnicze (bloki 1-2-3, MDF 4×4 ft, mata, ściski, taśma + CA) | 93.00 |
| bezpieczeństwo (półmaska P100) | 27.99 |
| wysyłka (Amazon Prime / ≥ 35 USD: 0; StepperOnline, metals4uonline, Walmart – szacunek) | 15–40 |
| odciąg: filtr HEPA do posiadanego odkurzacza 5 gal | 22.99 |
| odciąg: odkurzacz 5 gal, jeśli brak (szacunek) | +70.00 |

Wariant z paskiem GT2 10 mm: części maszyny **1059.22 USD** – nie spełnia tolerancji w B (docs/02 rozdz. 4), pokazany tylko do porównania.

## Cel 600–750 USD – nie spina się

Części maszyny w konstrukcji rekomendowanej: **1172 USD**, czyli **422 USD ponad górną granicę**. Nie naciągam kosztorysu – poniżej konkretne pozycje, każda z konsekwencją:

| cięcie | oszczędność [USD] | zmiana | konsekwencja | zalecenie |
|---|---:|---|---|---|
| C1 | 100.52 | frezarka AVID POWER 1,25 KM (69,99, B07CQK4ZL4) zamiast Makity | korpus Ø65 i bicie nie są potwierdzone; łożyska tańszej frezarki – trwałość nieznana. Przed zakupem: zmierzyć korpus suwmiarką w sklepie / zdjęcie z wymiarem; po zakupie bicie ≤ 0,03 mm (T-3) | TAK, jeśli korpus = 65 mm |
| C2 | 112.75 | pasek GT2 10 mm zamiast śrub Tr8x8 | ugięcie X na końcu frezu w B 0,29 mm (śruba 0,15); dopuszczalna siła 6.5 N zamiast 14.5 N → posuw/głębokość ×0.46 B; luz X do 0,13 mm | tylko jeśli maszyna ma robić wyłącznie napisy V-bitem (A) przy ~½ wydajności B |
| C3 | 41.23 | tor X z 5. sztuki 2040 (jest w R1) zamiast kupnego 2080 | ugięcie Y na końcu frezu w B 0,169 mm + ½ luzu > 0,20 mm; dopuszczalna siła 12.7 N (B = 14.1 N); w A bez znaczenia | możliwe przy pracy głównie A; wymaga rysunków płyty X z PR #17 (rozstaw kółek 61,2) |
| C4 | 39.33 | pręty M8 i rura 1×2" z lokalnego składu zamiast wysyłkowych | brak wpływu na konstrukcję; ceny lokalne NIESPRAWDZONE – przyjęto 20 USD za oba (2 pręty ~4 USD, rura 3 ft ~12 USD) | TAK |
| C5 | 13.99 | bez łańcucha przewodów osi Y (przewody na klipsach i pętli) | zużycie przewodów przy częstym ruchu Y; ryzyko zaczepienia o materiał | nie zalecane |
| C6 | 12.99 | bez filamentu PETG (klipsy z opasek, obudowa wtyku z puszki) | brak wpływu na dokładność | TAK, jeśli brak drukarki |
| C7 | 29.99 | krążek Z własnej roboty (płytka Al + krokodylek, obwód NO) | utrata blokady wrzeciona przez gniazdo GX16 (krążek NO zamiast NC) i kontroli zerwanego przewodu – jedyne zabezpieczenie przed ustawieniem Z0 bez krążka znika | NIE |

- Cięcia bez utraty tolerancji (C1 + C4 + C6; C1 po sprawdzeniu korpusu): **1019 USD**.
- + C3 i C5 (tolerancja tylko dla napisów A, krótsza trwałość przewodów): **964 USD**.
- + C2 (pasek; wydajność ~½ B, luz do 0,13 mm): **851 USD** – nadal ponad 750.
- C7 (krążek DIY) odrzucony: usuwa blokadę bezpieczeństwa.
- Największe pozycje: napęd śrubowy + silniki + stół Z 322, elektronika z E-stopem i przekaźnikiem 236, frezarka 171 USD. Przekaźnik, E-stop, osłona i odciąg nie podlegają cięciom (wymaganie).

**Wniosek:** z zachowaniem tolerancji B, E-stopu, osłony i odciągu realne minimum to ok. 1019 USD. Nawet po wszystkich dopuszczalnych cięciach (851 USD) cel 750 nie jest osiągalny z nowych części. Do 750 USD da się zejść tylko, gdy część pozycji już jest w warsztacie: frezarka (171 lub 70 USD), zasilacz 24 V (23), przewody (56), silniki NEMA17 (42).

## Najtańsza próba jednej osi (X) bez skrawania – zakup etapu 1

Plan: `docs/06_proba_jednej_osi.md`. Same pozycje z BOM maszyny (po próbie idą do budowy), bez frezarki, stołu Z, osi Y i odciągu.

| id | pozycja | koszt [USD] | status |
|---|---|---:|---|
| R1b | Profil 2080 V-slot 1000 mm (tor X 620 mm) | 41.23 | sprawdzona |
| R2 | Rura stal A500 1"×2"×14 ga (belka 682 mm) | 27.39 | niejednoznaczna |
| R3 | Płyta Al 6061 12"×12"×1/4" (2 szt.) | 35.99 | sprawdzona |
| R4 | Kątownik Al 1,5"×1/8"×36" | 20.15 | sprawdzona |
| R6 | Nakrętki T M5 + śruby (zestaw) | 12.99 | sprawdzona |
| R7 | Nitonakrętki M5 (100 szt.) | 6.99 | sprawdzona |
| N1 | Kółka V z łożyskami + tulejki (10 szt.) – 1 op. | 18.99 | sprawdzona |
| N9 | Silnik NEMA17 17HS19-2004S1 0,59 N·m (5 szt.) | 41.90 | sprawdzona |
| NS2 | Śruba Tr8x8 800 mm + nakrętka (oś X) | 24.99 | sprawdzona |
| NS3 | Blok POM Tr8x8 34×33×12 HW1021GC | 29.97 | niejednoznaczna |
| NS5 | Łożysko kołnierzowe KFL08 (6 szt.) | 9.99 | sprawdzona |
| NS6 | Sprzęgło 5–8 mm (4 szt.) | 11.99 | sprawdzona |
| NS7 | Uchwyt silnika NEMA17 (6 szt.) | 16.99 | sprawdzona |
| E1 | BTT SKR Pico (RP2040, 4× TMC2209) | 35.99 | sprawdzona |
| E2 | Zasilacz Mean Well LRS-150-24 | 22.95 | sprawdzona |
| E4 | Wyłącznik awaryjny grzybkowy NC | 11.99 | sprawdzona |
| E5 | Krańcówki mechaniczne (6 szt.) | 10.99 | sprawdzona |
| E7 | Drobne: przewód zasilający, bezpiecznik, puszka, złączki, opaski | 25.00 | szacunek |
| NS8 | Pierścień stalowy Ø7,6/5,3 × 2,5 mm | 12.00 | szacunek |
| | **razem części (zostają w maszynie)** | **418.48** | |
| | czujnik zegarowy 0,01 mm + statyw magnetyczny – narzędzie pomiarowe | 25.00 | szacunek, NIE sprawdzone |
| | waga hakowa (bagażowa) 0–50 kg, odczyt 10 g – narzędzie pomiarowe | 10.00 | szacunek, NIE sprawdzone |
| | **razem etap 1 z narzędziami** | **453.48** | |

Udział etapu 1 w częściach maszyny: 36 %. Jeśli próba wypadnie źle (luz, przechył wózka X), wycofujemy się przed zakupem frezarki, osi Y i stołu Z (753 USD).
