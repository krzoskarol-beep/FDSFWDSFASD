# BOM – grawerka do betonu (ceny sprawdzone 2026-12-03, USA)

Generowane z `bom/bom.csv` przez `python bom/bom.py`. Status ceny: **sprawdzona** = odczytana ze sklepu w dniu sprawdzenia; **szacunek** / **niejednoznaczna** = do potwierdzenia w koszyku. Ceny bez podatku; wysyłka osobno (niżej).

| id | pozycja | potrzeba | kupić | cena [USD] | koszt [USD] | status | sklep | zamienniki | uwagi |
|---|---|---:|---:|---:|---:|---|---|---|---|
| R1 | Profil 2040 V-slot 1000 mm (5 szt.) | 5 | 1× op. 5 | 59.99 | 59.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09Y1P2TL1) | Iverntech 2× 1000 mm 39,99 (B0DK9FPWZZ) – za mało sztuk | plan cięcia w docs/08 |
| R2 | Rura stal A500 1"×2"×14 ga (belka 682 mm) | 1 | 3× op. 1 | 9.13 | 27.39 | niejednoznaczna | [metals4uonline](https://www.metals4uonline.com/steel-square-tube-a500-1x2x14ga_083wall/) | sklep budowlany/stalowy lokalnie | 9,13 USD sprawdzone za odcinek 1 ft – przyjęto 3 × 1 ft jako górny szacunek dla 3 ft |
| R3 | Płyta Al 6061 12"×12"×1/4" (2 szt.) | 2 | 1× op. 2 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B098BNB68Z) | cięcie DXF w SendCutSend (wycena po wgraniu cad/dxf) | 6 płyt z cad/dxf |
| R4 | Kątownik Al 1,5"×1/8"×36" | 1 | 1× op. 1 | 20.15 | 20.15 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DF19BW1P) | 25,99 (B0FT2KBL1L) | kątowniki nakrętek Y/X, uchwyty krańcówek |
| R5 | Stopki poziomujące M10 (4 szt.) | 4 | 1× op. 4 | 9.39 | 9.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BMV2K8V3) | wzmocnione 21,88 (B0DYYJ7LRX) | gumowa podstawa – tarcie μ do testu T-B1 |
| R6 | Nakrętki T M5 + śruby (zestaw) | 1 | 1× op. 1 | 12.99 | 12.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DMCS8KW4) |  |  |
| R7 | Nitonakrętki M5 (100 szt.) | 6 | 1× op. 100 | 6.99 | 6.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B091L1ZVJ7) | osadzanie śrubą M5 + nakrętką (bez narzędzia) | tor X do rury |
| R9 | Kątowniki narożne 2020/2040 z nakrętkami T (10 szt.) | 8 | 1× op. 10 | 9.97 | 9.97 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0F6SWLKBW) |  | szyny Y ↔ poprzeczki (2 na złącze) |
| R8 | Pręt gwintowany M8 × 1 m | 2 | 2× op. 1 | 15.97 | 31.94 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D2DJM2SN) | 5/16"-18 × 36" w sklepie budowlanym (cena niesprawdzona, zwykle taniej) | 2 pręty ściągające belkę |
| N1 | Kółka V z łożyskami + tulejki (10 szt.) | 12 | 2× op. 10 | 18.99 | 37.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0B9K35ZQ6) |  | 8 wózki Y + 4 wózek X |
| N2 | Śruba Tr8x8 1000 mm + nakrętka (oś Y) | 2 | 2× op. 1 | 30.39 | 60.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DMW5JGV6) | 31,99 (B09RQWQ1X3) |  Zyltech cięcie na wymiar |
| N3 | Śruba Tr8x8 800 mm + nakrętka (oś X) | 1 | 1× op. 1 | 24.99 | 24.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08DJ7YD1P) |  | skrócić do 720 mm |
| N4 | Nakrętka antyluzowa POM Tr8x8 (4 szt.) | 3 | 1× op. 4 | 12.49 | 12.49 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DSZKT3Z1) | uxcell 2 szt. 7,89 (B0DPH7C2SL) | część eksploatacyjna – 1 zapasowa |
| N5 | Łożysko KP08 (6 szt.) | 4 | 1× op. 6 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D2L8M4QR) | 11,99 (B0BYZHMSTK) |  |
| N6 | Łożysko kołnierzowe KFL08 (6 szt.) | 1 | 1× op. 6 | 9.99 | 9.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BL2CZR3C) |  | koniec śruby X |
| N7 | Sprzęgło 5–8 mm (4 szt.) | 3 | 1× op. 4 | 11.99 | 11.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09C4GNHXW) |  |  |
| N8 | Uchwyt silnika NEMA17 (6 szt.) | 2 | 1× op. 6 | 16.99 | 16.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B073QW9RPZ) |  | silniki Y |
| N9 | Silnik NEMA17 17HS19-2004S1 0,59 N·m (5 szt.) | 4 | 1× op. 5 | 41.90 | 41.90 | sprawdzona | [StepperOnline](https://www.omc-stepperonline.com/5pcs-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-connector-5-17hs19-2004s1) | Amazon 14,99/szt. (B00PNEQKC0) | X, Y1, Y2, Z + 1 zapas |
| N10 | Stół Z ze śrubą kulową SFU1605, skok 100 mm | 1 | 1× op. 1 | 65.78 | 65.78 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0FD2V6B1H) | 3018 Z 85 mm z silnikiem 43,99 (B0G1MD1T1Z) – uchwyt 52 mm nie pasuje do Makity | otwory płyty X trasować z części |
| W1 | Frezarka Makita RT0701C 1,25 KM (korpus Ø65) | 1 | 1× op. 1 | 170.51 | 170.51 | sprawdzona | [Walmart](https://www.walmart.com/ip/Makita-RT0701C-1-1-4-HP-Compact-Router-Fixed-Base/20090901831) | Spokane Power Tool 159,00 |  AVID POWER 69,99 (B07CQK4ZL4) / SKIL RT1324 49,00 (B0HHMXD98H) – średnica korpusu do sprawdzenia |
| W2 | Obejma frezarki 65 mm | 1 | 1× op. 1 | 17.19 | 17.19 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0HN6V9N5Y) | 28,99 (B0FYPQ1PXL) |  |
| W3 | Frezy diamentowe lutowane, trzpień 6 mm/1/4" (6 szt.) | 1 | 1× op. 6 | 17.69 | 17.69 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07PRSYH9B) | ILOVETOOL 20,80 (B09ZNYN3FG) |  SI FANG 2 szt. 10,89 (B0827G178H) |
| W4 | Osłona odciągu 65 mm ze szczotką | 1 | 1× op. 1 | 39.99 | 39.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0DLW3PNDJ) | Genmitsu 44,99 (B0CKZ7NTQK) | króciec skierować w górę (kolizje: cad/out/kolizje.md) |
| E1 | BTT SKR Pico (RP2040, 4× TMC2209) | 1 | 1× op. 1 | 35.99 | 35.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B09MVJ5XKH) | kb-3d 33,14 | grblHAL |
| E2 | Zasilacz Mean Well LRS-150-24 | 1 | 1× op. 1 | 22.95 | 22.95 | sprawdzona | [Amazon](https://www.amazon.com/dp/B018RE4CWW) | TRC Electronics 20,39 |  |
| E3 | Przekaźnik IoT Power Relay (zasilanie frezarki) | 1 | 1× op. 1 | 36.25 | 36.25 | sprawdzona | [Amazon](https://www.amazon.com/dp/B00WV7GMA2) |  | sterowany łańcuchem E-stop → S_stow → wyjście wrzeciona |
| E4 | Wyłącznik awaryjny grzybkowy NC | 1 | 1× op. 1 | 11.99 | 11.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07R8PTTDX) | 9,99 (B00NTT91Y0) |  |
| E5 | Krańcówki mechaniczne (6 szt.) | 4 | 1× op. 6 | 10.99 | 10.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07PCN6T6F) |  | X, Y1, Y2 (auto-squaring), Z |
| E6 | Przewód 22 AWG 4-żyłowy ekranowany 50 ft | 2 | 2× op. 1 | 27.99 | 55.98 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D9JTVS2P) |  | silniki, krańcówki, sonda – model 1:1: 18,4 m do cięcia (trasy w 8 położeniach skrajnych +15 % +0,3 m) > 15,24 m jednej szpuli → 2 szpule |
| E7 | Drobne: przewód zasilający, bezpiecznik, puszka, złączki, opaski | 1 | 1× op. 1 | 25.00 | 25.00 | szacunek | - |  | NIE sprawdzone – szacunek |
| S1 | Pręt stalowy Ø6 (2 szt.) | 1 | 1× op. 2 | 6.39 | 6.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0D4VJQKK2) |  | oś i trzpień sondy |
| S2 | Tulejki brąz 6×10×10 (10 szt.) | 3 | 1× op. 10 | 9.55 | 9.55 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0HG8QJYC4) |  |  |
| S3 | Zatrzask kulkowy M8 (20 szt.) | 1 | 1× op. 20 | 10.09 | 10.09 | sprawdzona | [Amazon](https://www.amazon.com/dp/B08SK5PJDJ) | 4 szt. 17,99 (B0DCSJXG9H) | powtarzalne rozłożenie sondy |
| S4 | Sprężyny (zestaw) | 1 | 1× op. 1 | 7.39 | 7.39 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0BVTDP29W) |  | docisk trzpienia ~3 N |
| S5 | Mikrołącznik SS-5GL | 3 | 3× op. 1 | 8.99 | 26.97 | sprawdzona | [Amazon](https://www.amazon.com/dp/B07FZBZGZD) |  | S_trzpień (NC), S_dep, S_stow – liczone 3 × cena oferty (górny szacunek, jeśli oferta jest wielopakiem) |
| P1 | Bloki 1-2-3 (para) | 1 | 1× op. 1 | 19.00 | 19.00 | sprawdzona | [Amazon](https://www.amazon.com/dp/B0000AY61E) |  | kalibracja, prostopadłość |
| P2 | Balast: 2 worki piasku 25 lb | 2 | 2× op. 1 | 5.00 | 10.00 | szacunek | sklep budowlany |  | NIE sprawdzone – szacunek |
| X1 | DeWalt DWV012 – odkurzacz klasy M/HEPA z otrząsaniem filtra | 1 | 1× op. 1 | 799.00 | 799.00 | sprawdzona | [walltools](https://walltools.com/dewalt-10-gallon-wet-dry-hepa-dust-extractor-DEWA-dwv012/) |  | poza kosztem maszyny – założenie: pożyczony |
| X2 | Karcher – odkurzacz do szlifierki do betonu, wynajem 1 dzień | 1 | 1× op. 1 | 144.00 | 144.00 | sprawdzona | [Home Depot Rental](https://www.homedepot.com/p/rental/Karcher-17-Gal-Concrete-Grinder-Dust-Vaccum-Rental-1-667-310-0/316821881) | tydzień 432,00 |  DeWalt drywall dust vac 140/dzień (316821731) |
| B1 | Półmaska 3M 6291 z filtrami P100 (2091) | 1 | 1× op. 1 | 27.99 | 27.99 | sprawdzona | [Amazon](https://www.amazon.com/dp/B000FTEDMM) | 3M 6200 24,71 + filtry 2091 23,48 | obowiązkowa mimo odciągu (docs/05) |

## Sumy

| kategoria | USD |
|---|---:|
| rama | 214.80 |
| napęd | 292.88 |
| wrzeciono | 245.38 |
| elektronika | 199.15 |
| sonda | 60.39 |
| pomocnicze | 29.00 |
| odciąg (kupno) | 799.00 |
| odciąg (wynajem) | 144.00 |
| bezpieczeństwo | 27.99 |

**Maszyna (rama+napęd+wrzeciono+elektronika+sonda): 1012.60 USD** (w tym 52.39 USD pozycji szacowanych).

- z frezarką Makita RT0701C (170,51): **1013 USD** – cel 600–750 USD przekroczony o 263 USD;
- z frezarką AVID POWER 69,99 (korpus Ø65 do sprawdzenia przed zakupem): **912 USD** – nadal ponad celem;
- + bezpieczeństwo (półmaska P100): 27.99 USD; pomocnicze (bloki 1-2-3, balast): 29.00 USD;
- wysyłka: Amazon – 0 USD przy Prime / zamówieniu ≥ 35 USD; StepperOnline, metals4uonline, Walmart – do sprawdzenia w koszyku, przyjęty szacunek **15–40 USD** (niesprawdzony);
- odciąg: pożyczony = 0 USD; kupno DeWalt DWV012 = 799.00 USD; wynajem Home Depot = 144.00 USD/dzień (432 USD/tydzień).

## Dlaczego ponad cel

Największe pozycje (razem 533 USD = 53 % maszyny):

- Frezarka Makita RT0701C 1,25 KM (korpus Ø65): 170.51 USD
- Stół Z ze śrubą kulową SFU1605, skok 100 mm: 65.78 USD
- Śruba Tr8x8 1000 mm + nakrętka (oś Y): 60.78 USD
- Profil 2040 V-slot 1000 mm (5 szt.): 59.99 USD
- Przewód 22 AWG 4-żyłowy ekranowany 50 ft: 55.98 USD
- Silnik NEMA17 17HS19-2004S1 0,59 N·m (5 szt.): 41.90 USD
- Osłona odciągu 65 mm ze szczotką: 39.99 USD
- Kółka V z łożyskami + tulejki (10 szt.): 37.98 USD

Koszty, które wynikają z obliczeń, a nie z wygody:
- **śruby Tr8x8 zamiast paska GT2** (+~70 USD z nakrętkami, łożyskami, sprzęgłami): pasek ugina się 0,3–0,6 mm przy sile nominalnej – więcej niż tolerancja (docs/02, rozdz. 5);
- **stół Z ze śrubą kulową** (66 USD): sztywność osi Z wchodzi wprost w głębokość;
- **rura stalowa + własne płyty wózków** zamiast gotowego zestawu: skręcanie bramy 2040 dawało 0,69 mm;
- **przekaźnik IoT + E-stop** (48 USD): blokada sprzętowa wrzeciona przy rozłożonej sondzie – nie do usunięcia (docs/05);
- **frezarka Makita** (171 USD): jedyna sprawdzona z korpusem Ø65 pod obejmę i osłonę odciągu.

Gdzie można zejść poniżej 750 USD: tańsza frezarka o korpusie Ø65 (−100 USD, ryzyko bicia i trwałości łożysk – sprawdzić bicie czujnikiem ≤ 0,03 mm), pręty M8 i rura z lokalnego sklepu (−20…30 USD), 4 silniki zamiast 5 (opakowanie 3 szt. + 1 pojedynczy), cięcie płyt ręczne zamiast SendCutSend. Nie zalecamy oszczędzać na: śrubach, osi Z, blokadzie sondy, odciągu i półmasce.
