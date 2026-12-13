# Realny koszt budowy w Polsce (ceny brutto z VAT 23 %, sprawdzone 2026-12-05 – 2026-12-07)

Generowane z `bom/ceny_pl.csv` przez `python bom/koszt_pl.py`; lista części i ilości – z `bom/bom.csv` i modelu 1:1 (złączne). Niczego nie zamówiono: ceny odczytane ze stron sklepów, **koszyka nie sprawdzano** – rabaty, minimalne zamówienia i koszty płatności NIEZWERYFIKOWANE.

Statusy: **sprawdzona** – cena w zł ze sklepu PL; **niejednoznaczna** – cena w zł, ale netto/brutto, stan magazynu albo wariant niepewny; **przeliczenie** – brak oferty PL, cena zagraniczna × kurs (bez cła i wysyłki); **szacunek** – pozycja szacowana już w BOM USA × kurs; **brak_ceny** – NIEZWERYFIKOWANE, poza sumą.

Kurs: USD 3,7224 zł, EUR 4,3211 zł (NBP, tabela 171/A/NBP/2026 z 2026-09-03). To jedyna tabela odczytana w tej sesji (api.nbp.pl zablokowane przez proxy) – **kurs z 2026-12-05 NIEZWERYFIKOWANE**; przeliczenia traktować jako przybliżenie.

## Podsumowanie [zł brutto]

| zakres | sprawdzone | niejednoznaczne | przeliczenia z USD/EUR | szacunki | dostawa (szacunek) | razem |
|---|---:|---:|---:|---:|---:|---:|
| **maszyna** (rama, napęd, wrzeciono, elektronika z blokadami, sonda, złączne) | 4 334,07 | 187,89 | 628,22 | 286,62 | 409,59 – 1 066,00 | **5 846,39 – 6 502,80** |
| **stanowisko** (maszyna + odciąg klasy M – kupno, narzędzia, półmaska, bloki 1-2-3, balast) | 8 092,38 | 306,27 | 628,22 | 323,85 | 489,51 – 1 274,00 | **9 840,23 – 10 624,72** |

- **Maszyna: 5 846,39 – 6 502,80 zł**, z czego ceny sprawdzone w PL: 4 334,07 zł (80 %). Reszta to ceny niepewne, przeliczone albo szacowane.
- **Stanowisko: 9 840,23 – 10 624,72 zł**; sam odkurzacz klasy M to 2 970,00 zł. Wynajem zamiast kupna: 100,00 zł/doba + kaucja 500 zł (stanowisko bez odkurzacza: 6 870,23 – 7 654,72 zł + wynajem).
- Dostawa: 41 sklepów z ceną w zł dla maszyny (49 dla stanowiska) × 9,99–26,00 zł (najniższa i najwyższa stawka odczytana w tych sklepach) – **szacunek**; darmowe progi i odbiór osobisty mogą ją obniżyć. Wysyłka z zagranicy (Bolt Depot, Amazon USA, Amatec NL) i cło – NIEZWERYFIKOWANE, nie wliczone. Zebranie zamówienia w mniejszej liczbie sklepów (np. TME, TIM) może obniżyć dostawę – dostępności wszystkich pozycji tam ani ceny takiego koszyka nie sprawdzono.
- Bez ceny (NIEZWERYFIKOWANE, poza sumą): N10b Adapter kołnierza NEMA23→NEMA17 + sprzęgło 5×10 mm do stołu Z.
- Pomiar pyłu respirabilnego (docs/14) – NIE WYCENIONY, jak w BOM USA.
- **Opcja kotwienia** (R11, R12, R12b – stopki kotwiące, tylko gdy zlecenie wymaga; poza sumą maszyny i stanowiska): 78,40 zł + dostawa; młotowiertarka SDS-plus nie w BOM (pożyczyć – cena NIEZWERYFIKOWANE).
- Dla porównania BOM USA (bez podatku) × kurs: maszyna 6 002,56 zł, stanowisko 9 604,20 zł – bez VAT, cła i wysyłki do PL.

## Gdzie zaoszczędzić (także z Chin)

Import spoza UE: VAT 23 % + **3,00 € cła** (od 2026-07-01) i **2,00 € opłaty manipulacyjnej** (od 2026-11-01) na każdą pozycję taryfową przesyłki = 21,61 zł na pozycję ([KE](https://taxation-customs.ec.europa.eu/news/guidance-and-legal-text-temporary-flat-fee-low-value-imports-which-will-apply-until-1-july-2028-2026-06-08_en)). Formalnie płaci je sprzedawca – przyjęto, że przerzuca je na kupującego. Ceny z AliExpress odczytane pośrednio (alitools.io, przewodnik zakupów) jako zakres wariantów – wzięto górną cenę; wszystkie są **niejednoznaczne**, dostawa 2–4 tygodnie i zwrot – NIEZWERYFIKOWANE.

| id | zamiast | zamiana | obecnie [zł] | towar z VAT [zł] | cło + opłata [zł] | **różnica [zł]** | status | sklep | ryzyko i wpływ na model |
|---|---|---|---:|---:|---:|---:|---|---|---|
| O1 | X1 | Odkurzacz Makita VC3012M klasy M, 30 l, Push&Clean, gniazdo zanikowe 2400 W | 2 970,00 | 2 013,55 | 0,00 | **−956,45** | sprawdzona | [narzedziownia.shop](https://narzedziownia.shop/26167-odkurzacz-przemyslowy-makita-vc3012m-1200w-30l-klasa-m-suchomokro.html) | klasa M jak X1; otrząsanie filtra ręczne (Push&Clean); wąż i króciec 35 mm do osłony W4 – NIEZWERYFIKOWANE; gniazdo zanikowe włącza odkurzacz razem z frezarką, ale czujnik prądu E12 i tak pilnuje odciągu. Inne klasy M w PL: Kärcher NT 30/1 Ap Te M 2 253,24 zł (abexil.pl), Starmix APDM-1430 2 458,00 zł (megamajster.pl) |
| O2 | N1 | Kółka V POM z łożyskami do V-slot, 10 szt. (BIGTREETECH, AliExpress) – 2 paczki | 200,00 | 63,73 | 21,61 | **−114,66** | niejednoznaczna | [AliExpress (cena z alitools.io)](https://alitools.io/en/showcase/5-10pcs-cnc-openbuilds-wheels-plastic-pom-small-big-passive-round-wheel-perlin-wheel-v-type-for-v-slot-c-beam-3d-printer-parts-32620017831) | zakres 3,07–6,96 $ zależnie od wariantu – przyjęto górną; czy cena zawiera VAT – NIEZWERYFIKOWANE (doliczono 23 %); tulejki N1b/N1c nadal z PL; dostawa 2–4 tygodnie i zwrot trudny – NIEZWERYFIKOWANE |
| O3 | W4 | Osłona odciągu ze szczotką Ø65 mm (LHOHWP, AliExpress) | 176,00 | 49,86 | 21,61 | **−104,53** | niejednoznaczna | [AliExpress (cena z alitools.io)](https://alitools.io/en/showcase/65-70-75-80-85-100-125mm-diameter-dust-collector-dust-cover-brush-for-cnc-spindle-motor-milling-machine-router-woodworking-tools-4001153255109) | zakres 8,47–10,89 $ zależnie od średnicy – przyjęto górną; czy to cała osłona, czy sama szczotka, średnica króćca i kolizje z sondą (cad/out/kolizje.md) – NIEZWERYFIKOWANE; 6 zamówień, brak certyfikacji |
| O4 | E1 | BTT SKR Pico (sklep BIG TREE TECH, AliExpress) z dostawą | 165,00 | 84,70 | 21,61 | **−58,69** | niejednoznaczna | [AliExpress (cena z bomsourcingguide.com)](https://www.bomsourcingguide.com/en-us/Voron0.2) | cena z przewodnika zakupów dla USA, data odczytu sklepu nieznana – cena dla PL NIEZWERYFIKOWANE; sklep BIQU 39,85 $; elektronika niskonapięciowa 24 V – bez sieci 230 V |
| O5 | N11 | Sprężyna stałej siły na wymiar (co-work, AliExpress): 0,6–1,5 × 6–25 mm × 680–1800 mm | 323,65 | 52,38 | 21,61 | **−249,67** | niejednoznaczna | [AliExpress (cena z alitools.io)](https://alitools.io/en/showcase/1pcs-0-6-1-5-thickness-6-25mm-width-680-1800-mm-length-spiral-flat-wire-coil-torsion-spring-constant-force-extension-springs-4001185261796) | sprzedawca nie podaje siły – grubość, szerokość i promień trzeba zamówić na 35,2 N i bęben Ø26, siłę zmierzyć dynamometrem T4; zakres 5,70–11,44 $ – przyjęto górną; NIEZWERYFIKOWANE |
| O6 | N9 | Silniki 17HS19-2004S1 5 szt. z magazynu StepperOnline w Niemczech (41,90 $ + 8,97 $ za magazyn UE) | 228,32 | 232,91 | 0,00 | **+4,59** | niejednoznaczna | [omc-stepperonline.com](https://www.omc-stepperonline.com/5pcs-nema-17-bipolar-59ncm-84oz-in-2a-42x48mm-4-wires-w-1m-cable-connector-5-17hs19-2004s1) | ten sam silnik; z magazynu UE bez cła; czy cena zawiera VAT i koszt wysyłki – NIEZWERYFIKOWANE (doliczono 23 %) |
| O7 | N10 N10b | Stół Z Befenybay SFU1605 skok 100 mm z kołnierzem NEMA17 i silnikiem (Amazon.de) | 328,51 + N10b bez ceny | 340,50 | 0,00 | **+11,99** | niejednoznaczna | [Amazon.de](https://www.amazon.de/-/en/Befenybay-Travel-Linear-Actuator-Stepper/dp/B08PYMQ3Y8) | kołnierz NEMA17 – znika adapter N10b (bez ceny); silnik z zestawu bez hamulca – zostaje N9b; wymiary stołu inne – model 1:1 NIEZWERYFIKOWANE; sprzedawca zewnętrzny – VAT w cenie NIEZWERYFIKOWANE |

Różnica „−” = taniej niż obecnie, „+” = drożej (nie opłaca się).

- **Maszyna z opłacalnymi zamianami (O2, O3, O4, O5): 5 318,84 – 5 975,25 zł** (−527,55 zł). Wszystkie te zamiany są niejednoznaczne i część zmienia model.
- **Stanowisko (O1, O2, O3, O4, O5): 8 356,22 – 9 140,71 zł** (−1 484,00 zł); największa pewna oszczędność to odkurzacz klasy M kupiony taniej w PL (O1, cena sprawdzona).
- **Nie kupować z Chin:** K1 (E7), K2 (E9), E-stop (E4), PRCD (E18), przekaźnik prądowy (E12), zasilacz (E2), gniazda i przewód 230 V (E3b, E13, E15), frezarka (W1), odkurzacz klasy M (X1), półmaska (B1) – to łańcuch bezpieczeństwa i sieć 230 V; potrzebne oznakowanie CE i dystrybutor w UE (podróbki styczników, brak odpowiedzialnego podmiotu w UE).
- Długie i ciężkie części (profile V-slot, rura, śruby Tr8 1000 mm, płyty) – dostawy z Chin dla nich nie wyceniono; ceny Tr8 na AliExpress podane tylko jako zakres 1,60–30,99 $ dla długości 100–1200 mm, więc ceny 1000 mm nie da się odczytać – NIEZWERYFIKOWANE.

## Sumy wg kategorii [zł brutto]

| kategoria | sprawdzone | niejednoznaczne | przeliczenia | szacunki | razem |
|---|---:|---:|---:|---:|---:|
| rama | 956,28 | 13,39 | 61,42 | 0,00 | **1 031,09** |
| kotwienie (opcja) | 78,40 | 0,00 | 0,00 | 0,00 | **78,40** |
| napęd | 1 255,09 | 135,55 | 323,65 | 44,67 | **1 758,96** |
| wrzeciono | 874,00 | 0,00 | 0,00 | 0,00 | **874,00** |
| elektronika | 1 209,98 | 0,00 | 0,00 | 93,06 | **1 303,04** |
| sonda | 38,72 | 38,95 | 86,84 | 148,90 | **313,41** |
| pomocnicze | 0,00 | 118,38 | 0,00 | 37,22 | **155,60** |
| odciąg (kupno) | 2 970,00 | 0,00 | 0,00 | 0,00 | **2 970,00** |
| odciąg (wynajem) | 100,00 | 0,00 | 0,00 | 0,00 | **100,00** |
| bezpieczeństwo | 122,00 | 0,00 | 0,00 | 0,00 | **122,00** |
| narzędzia | 666,31 | 0,00 | 0,00 | 0,00 | **666,31** |
| złączne | 0,00 | 0,00 | 156,30 | 0,00 | **156,30** |

## Zamiany względem BOM USA, wpływ na model i uwagi

Części inne niż w `bom/bom.csv` (wymiar, napięcie, sposób montażu). Model 1:1, testy kolizji i obliczenia (`calc/`) są dla części z BOM USA – dla zamian **NIEZWERYFIKOWANE**, dopóki model nie zostanie zmieniony.

- **R2** Rura stalowa prostokątna 50×25×2 ocynk (cena za 1 mb, belka 682 mm): zamiast 1"×2"×14 ga (25,4×50,8×1,9 mm): przekrój 25×50×2 – otwory i nitonakrętki bez zmian, sztywność nieco większa; NIEZWERYFIKOWANE w modelu. Hurtownia: minimalny odcinek, cięcie i odbiór potwierdzić (alternatywa e-materials.pl, zimnogięty S235JR)
- **R3** Blacha aluminiowa 6,0×300×300 PA11 (EN AW-5754): 6,0 mm zamiast 6,35 mm i 5754 zamiast 6061-T6: sztywność zginania płyt ×(6,0/6,35)³ = 0,84 (−16 %), granica plastyczności niższa; ugięcie końca frezu NIE przeliczone (calc/weryfikacja.py dla 6,0 mm – NIEZWERYFIKOWANE); śruby przez płyty o 0,35 mm za długie – bez zmian. Bez straty sztywności: PA6 8×300×300 (173,24 zł/szt.) – grubość 8 mm wymaga zmiany modelu
- **R4** Kątownik aluminiowy 40×40×3 mm, 1 m: 40×40×3 zamiast 38,1×38,1×3,175: ramię dłuższe o 1,9 mm – wsporniki krańcówek i stopek: otwory trasować z części, prześwity w modelu 1:1 NIEZWERYFIKOWANE
- **R4b** Kątownik aluminiowy 50×50×3 mm, 1 mb: 50×50×3 zamiast 50,8×50,8×3,175 – różnica < 1 mm, bez wpływu na rozstaw M5 bloków Y
- **R4c** Kątownik aluminiowy 50×50×3 mm, 1 mb – korytko łańcucha X 678 mm: 50×50×3 zamiast 50,8×50,8×3,175: otwory korytka trasować z części, prześwit do łańcucha w modelu 1:1 NIEZWERYFIKOWANE; liczone jako osobny odcinek – przy zakupie razem z R4b wystarczy jeden 1 mb (2 × 38 + 678 = 754 mm), −32,88 zł
- **R14** Płaskownik aluminiowy 40×3 mm, 2000 mm (MIK S.C.): 40×3 zamiast 38,1×3,175 (1,5"×1/8"): wsporniki łańcucha Y szersze o 1,9 mm i cieńsze o 0,175 mm – prześwity i sztywność w modelu 1:1 NIEZWERYFIKOWANE; potrzeba 180 + 213 mm z naddatkiem na gięcie (docs/08), reszta zapas; cena bez kodu Promo10 (34,29 zł)
- **R5** Stopka regulacyjna 35 mm, śruba M10×38, guma: tarcie gumy o beton (μ) inne niż w ofercie USA – test T-B1 bez zmian, wynik NIEZWERYFIKOWANE
- **R6** Nakrętka młoteczkowa T ciężka M5 do V-slot (100 szt.): potrzeba 32 (model 1:1, w tym 8 do stopek kotwiących) + 20 do kątowników R9 (zestaw PL bez nakrętek, 10 × 2; 2 kątowniki korytka X mocowane śrubą z nakrętką – ich 4 nakrętki T to zapas) = 52; przyjęto cenę regularną 45,00 zł (promocja 4,50 zł pominięta)
- **R9** Narożnik / kątownik do V-slot 2020 (10 szt., bez nakrętek T): nakrętki T M5 z R6 (16 szt. do 8 kątowników szyn Y); 2 kątowniki – korytko łańcucha X ↔ płyty wózków Y (śruby M5 z nakrętkami); otwory M5 kątownika 3druk względem modelu – NIEZWERYFIKOWANE
- **R11** Kątownik stalowy gorącowalcowany 60×60×5 S235, 1 m: wymiar jak w modelu (60×60×5); 4 × 60 mm, reszta ~750 mm; mizopol.pl 28,17 zł – długość w ofercie nieodczytana, NIEZWERYFIKOWANE
- **R12** Wkręt do betonu Eurotec Rock 7,5×60 łeb sześciokątny z kołnierzem, ocynk: jak w modelu (7,5×60, SW13); 4 + 4 zapasu (nowy otwór, gdy wkręt nie trzyma); otwór Ø6, głęb. ≥ 65 mm
- **R12b** Wiertło do betonu SDS-plus 5X Bosch 6×110 mm: do wkrętów R12 (Ø6); wymaga młotowiertarki SDS-plus – nie w BOM (pożyczyć/wypożyczyć, cena NIEZWERYFIKOWANE)
- **R13** Prowadnik przewodów 15×30 R38, 1 m, otwierany, z zakończeniami (NSCNC): wg sklepu: wnętrze 15×30, zewn. 19×40, R38, zakończenia z obu stron, typ otwarty (przewody wkłada się bez przewlekania); przyjęto cenę regularną 44,00 zł (promocja −10 % 39,60 zł pominięta); otwory zakończeń i to, czy R38 to promień osi czy wewnętrzny – NIEZWERYFIKOWANE
- **N1** Rolka Solid V Wheel Kit (10 zestawów): zestaw bez tulejek – osobno N1b i N1c
- **N1b** Dystans mimośrodowy OpenBuilds 6 mm: liczba z modelu 1:1 (6); v-slot.pl 5,99 zł – niedostępne 2026-12-05
- **N1c** Dystans aluminiowy 6 mm M5 (Ø10): liczba z modelu 1:1 (6)
- **N2** Śruba trapezowa nierdzewna Tr8x8 L 1000 mm + nakrętka (oś Y): Y wymaga 985 mm (docs/08)
- **N3** Śruba trapezowa nierdzewna Tr8x8 L 1000 mm + nakrętka (oś X, skrócić do 720 mm): 800 mm w PL (avmarket 28,67 zł) niedostępne – kupiona 1000 mm, odpad 280 mm
- **N4** Nakrętka antyluzowa (blok) do śruby trapezowej 8 mm: blok OpenBuilds zamiast HW1021GC (W7): rozstaw otworów M5 porównać z modelem – NIEZWERYFIKOWANE
- **N5** Łożysko samonastawne w obudowie KP08 8 mm: ze strony nie wynika, czy cena jest netto czy brutto – potwierdzić w koszyku
- **N6** Łożysko kołnierzowe KFL08 8 mm: cena sklepu 5,84 zł netto × 1,23 = 7,18 zł brutto
- **N8** Uchwyt silnika NEMA17 do V-slot, stal, ze śrubami: inny uchwyt niż B073QW9RPZ – otwory do płyty trasować z części, NIEZWERYFIKOWANE w modelu 1:1
- **N9** Silnik krokowy NEMA17 17HS19-2004S1 0,59 N·m, przewód 1 m: ten sam silnik co w BOM (X, Y1, Y2 + zapas)
- **N9b** Silnik NEMA17 z hamulcem 24 V 0,52 N·m 17HS19-2004D-B070: ten sam silnik; 2026-12-05 brak na stanie – termin i cena do potwierdzenia
- **N10** Stół liniowy YR-GZS90K, śruba kulowa SFU1605, skok 100 mm: kołnierz pod NEMA23 i czop 10 mm: silnik NEMA17 z hamulcem (N9b) wymaga adaptera NEMA23→17 i sprzęgła 5×10 (N10b); wymiary stołu inne niż B0FD2V6B1H – otwory płyty X trasować z części, model 1:1 NIEZWERYFIKOWANE
- **N10b** Adapter kołnierza NEMA23→NEMA17 + sprzęgło 5×10 mm do stołu Z: NIEZWERYFIKOWANE – oferty nie sprawdzono
- **W1** Frezarka Makita RT0702C 710 W 230 V (korpus Ø65): europejska wersja 230 V zamiast RT0701C (120 V); korpus Ø65 wg producenta – pomiar przed montażem NIEZWERYFIKOWANE; Ceneo od 580 zł
- **W2** Uchwyt wrzeciona Ø65 mm aluminium: otwory do wózka stołu Z trasować z części
- **W3** Frez grawerski diamentowy, trzpień 6 mm, walcowy (1 szt.): 1 szt. zamiast zestawu 6 szt. – bez zapasu; tulejka 6 mm w RT0702C – NIEZWERYFIKOWANE
- **W4** Szczotka odciągu pyłu 65 mm do Makita RT0700, adapter 35 mm, magnetyczna: inny kształt niż B0DLW3PNDJ – kolizje osłony z sondą i króćca (cad/out/kolizje.md) NIEZWERYFIKOWANE dla tej osłony
- **E3** Przekaźnik instalacyjny F&F PK-1P-24V (cewka 24 V AC/DC, styk przełączny 16 A, DIN): zamiast IoT Power Relay (tylko 120 V): przekaźnik na szynie DIN w obudowie E14, styk NO przełącza fazę gniazda frezarki, gniazdo odkurzacza zasilane wprost za K1; sterowanie bez zmian (+24 V → S_stow → NC PRACA/POMIAR → cewka → FAN1); prąd cewki a obciążalność wyjścia FAN1 – NIEZWERYFIKOWANE; schemat docs/13 do przerysowania
- **E3b** Gniazdo natynkowe podwójne z uziemieniem IP44 16 A (frezarka i odkurzacz): osobne gniazdo dla obwodu frezarki i odkurzacza (zaciski gniazda podwójnego są wspólne)
- **E4** Wyłącznik awaryjny grzybkowy w kasecie Adelid (1 NC): drugi kanał – dokładany styk E4b; miejsce w kasecie NIEZWERYFIKOWANE
- **E5** Wyłącznik krańcowy z rolką V-156-1C25 (6 szt.): wysyłka 25 zł (sprzedawca z Rumunii); wymiary krańcówki porównać z modelem 1:1 – NIEZWERYFIKOWANE
- **E6** Przewód LiYCY 4×0,34 ekranowany (metry): model 1:1: 18,4 m → 19 m z bębna zamiast 2 szpul 50 ft; 0,34 mm² ≈ 22 AWG
- **E7** Stycznik Schneider LC1D09BD 9 A, cewka 24 V DC: ten sam stycznik
- **E9** Przekaźnik Finder 55.32.8.230.0040 (cewka 230 V AC, 2 styki przełączne 10 A): cewka 230 V zamiast 120 V – wymagana zmiana w UE (docs/13)
- **E10** Przycisk dwuklawiszowy START/STOP 1NO+1NC z LED IP65 (Tracon NYG3-D): jeden otwór w panelu zamiast dwóch Ø22; styki jak w docs/13 (START NO, STOP NC); napięcie lampki LED sprawdzić przed zakupem – NIEZWERYFIKOWANE
- **E11** Przełącznik 2-położeniowy samoblokujący NO+NC 22 mm (IND115-A5-11X): link do kategorii sklepu – cena odczytana z listy
- **E12** Przekaźnik prądowy F&F EPP-619 (próg regulowany, opóźnienie 0,5–10 s): zamiast RIBXGTA (dzielony rdzeń, zasilany z pętli): wymaga zasilania 230 V, przez otwór Ø4 przechodzi tylko przewód fazowy odkurzacza (rozcięcie płaszcza w obudowie E14), styk przekaźnika w łańcuchu cewki K1; logika startu i opóźnienie w docs/13 do przerysowania – NIEZWERYFIKOWANE. Dzielony rdzeń: Schneider H308-S6 442,86 zł
- **E14** Obudowa natynkowa ABS 300×200×130 IP65 z płytą montażową (IDE ABS302013): IP65 zamiast IP67 (wystarcza przy pyle, bez zanurzenia); szyna DIN – osobno w E15; miejsce na E3 i E12 na szynie – rozmieszczenie NIEZWERYFIKOWANE
- **E15** Drobne elektryczne (przewód 3×1,5 z wtyczką, zaciski DIN, szyna, tulejki, bezpieczniki, warystor): cena USA (-, szacunek) × kurs; bez cła i wysyłki
- **E16** Styk pomocniczy zwierny NO AS22-BE101 (Adelid): zgodność bloków Adelid AS22 z przełącznikiem IND115 – NIEZWERYFIKOWANE
- **E8** Dławnica PG7 mosiężna z nakrętką: mosiądz zamiast nylonu – bez wpływu na otwory PG7; 10 szt. – jedna dławnica na przewód (skrzynka E14)
- **S3** Zatrzask kulkowy nierdzewny GN 615.5-M8-KN (kulka ceramiczna): stan magazynowy 0 – termin i cena do potwierdzenia; siła kulki inna niż w zestawie 20 szt. – powtarzalność rozłożenia sondy NIEZWERYFIKOWANE
- **S7** Wzorzec poślizgu – kostka stalowa 14×14×10 + taśma VHB (warsztat), 2 szt. (S7, S7b): cena USA (warsztat, szacunek) × kurs; bez cła i wysyłki
- **P1** Bloki 1-2-3 WEN 10457 (para): cena odczytana z listy produktów powiązanych – potwierdzić na stronie produktu
- **P2** Balast: 2 worki piasku: cena USA (sklep budowlany, szacunek) × kurs; bez cła i wysyłki
- **X1** Odkurzacz przemysłowy DeWalt 38 l klasy M: inny model niż DWV012 (klasa M, 38 l); otrząsanie filtra i średnica węża do króćca 35 mm (W4) – NIEZWERYFIKOWANE
- **X2** Wynajem odkurzacza Makita VC4210M klasy M (doba, 1–3 dni): kaucja 500 zł (zwrotna) – poza sumą
- **B1** Półmaska 3M 6200 + 2 filtry 6035 P3: filtr P3 (EN 143) odpowiada P100 z oferty USA
- **T4** Waga wisząca / dynamometr Kern HCB 50K100 (Peak-Hold, odczyt w N): zakres 50 kg (≈490 N) zamiast 500 N; tańszy dynamometr 500 N z PEAK w PL nie sprawdzony
- **N4a** Pierścień stalowy Ø7,6/5,3 × 2,5 do bloku N4: Rezerwa bez wyceny. Wymagany pomiar gniazda.

## Pozycje

| id | BOM | pozycja | potrzeba | kupić | cena opak. | koszt [zł] | status | sklep | sprawdzono |
|---|---|---|---:|---:|---:|---:|---|---|---|
| R1 | R1 | Profil V-slot 2040 srebrny anodowany 1000 mm | 4 | 4× op. 1 | 56,00 zł | 224,00 | sprawdzona | [v-slot.pl](https://www.v-slot.pl/pl/p/Profil-aluminiowy-V-SLOT-2040-Srebrny-Anodowany-100-cm/52) | 2026-12-05 |
| R1b | R1b | Profil V-slot 2080 srebrny 1000 mm | 1 | 1× op. 1 | 100,00 zł | 100,00 | sprawdzona | [v-slot.pl](https://www.v-slot.pl/Profile-aluminiowe-openbuilds-v-slot-2080) | 2026-12-05 |
| R2 | R2 | Rura stalowa prostokątna 50×25×2 ocynk (cena za 1 mb, belka 682 mm) | 1 | 1× op. 1 | 13,39 zł | 13,39 | niejednoznaczna | [utmk.pl (hurtownia)](https://utmk.pl/profilnye-otsinkovannye-truby/truba-50kh25kh20-ots) | 2026-12-05 |
| R3 | R3 | Blacha aluminiowa 6,0×300×300 PA11 (EN AW-5754) | 2 | 2× op. 1 | 130,36 zł | 260,72 | sprawdzona | [hart-metale](https://sklep.hart-metale.pl/produkt/blacha-aluminiowa-60x300x300-mm-pa11) | 2026-12-05 |
| R4 | R4 | Kątownik aluminiowy 40×40×3 mm, 1 m | 1 | 1× op. 1 | 32,00 zł | 32,00 | sprawdzona | [metal-e.pl](https://metal-e.pl/pl/p/KATOWNIK-ALUMINIOWY-40x40x3-mm/444) | 2026-12-05 |
| R4b | R4b | Kątownik aluminiowy 50×50×3 mm, 1 mb | 1 | 1× op. 1 | 32,88 zł | 32,88 | sprawdzona | [hart-metale](https://sklep.hart-metale.pl/produkt/katownik-aluminiowy-50x50x3-dlg-1-mb) | 2026-12-05 |
| R4c | R4c | Kątownik aluminiowy 50×50×3 mm, 1 mb – korytko łańcucha X 678 mm | 1 | 1× op. 1 | 32,88 zł | 32,88 | sprawdzona | [hart-metale](https://sklep.hart-metale.pl/produkt/katownik-aluminiowy-50x50x3-dlg-1-mb) | 2026-12-07 |
| R14 | R14 | Płaskownik aluminiowy 40×3 mm, 2000 mm (MIK S.C.) | 1 | 1× op. 1 | 38,10 zł | 38,10 | sprawdzona | [mikstal.com](https://www.mikstal.com/Plaskownik-aluminiowy-40x3-200-cm-p5600) | 2026-12-07 |
| R5 | R5 | Stopka regulacyjna 35 mm, śruba M10×38, guma | 6 | 6× op. 1 | 9,99 zł | 59,94 | sprawdzona | [jsagroup.eu](https://jsagroup.eu/produkt/stopka-regulacyjna-35mm-sruba-m10x38) | 2026-12-05 |
| R6 | R6 | Nakrętka młoteczkowa T ciężka M5 do V-slot (100 szt.) | 52 | 1× op. 100 | 45,00 zł | 45,00 | sprawdzona | [abc-rc.pl](https://abc-rc.pl/pl/products/100x-nakretka-mloteczkowa-t-ciezka-m5-do-profili-aluminiowych-2020-v-slot-21863.html) | 2026-12-05 |
| R6b | R6b | Nakrętki T M3 do V-slot 2020 (100 szt.) – oferty PL nie znaleziono | 10 | 1× op. 100 | 4,99 USD | 18,57 | przeliczenie | [Amazon (USA)](https://www.amazon.com/dp/B0B1LTNX7F) | 2026-12-05 |
| R7 | R7 | Nitonakrętki M5 walcowe radełkowane stal ocynk (50 szt.) | 6 | 1× op. 50 | 7,90 zł | 7,90 | sprawdzona | [e-technik.pl](https://e-technik.pl/pl/products/nitonakretki-m5-walcowe-radelkowane-stalowe-ocynkowane-50-szt-nity-1244.html) | 2026-12-05 |
| R9 | R9 | Narożnik / kątownik do V-slot 2020 (10 szt., bez nakrętek T) | 10 | 1× op. 10 | 24,90 zł | 24,90 | sprawdzona | [3druk.store](https://3druk.store/produkt/naroznik-katownik-profili-v-slot-2020-10-sztuk) | 2026-12-05 |
| R8 | R8 | Pręt gwintowany M8 × 1000 mm ocynk | 2 | 2× op. 1 | 4,98 zł | 9,96 | sprawdzona | [Castorama](https://www.castorama.pl/pret-gwintowany-azmet-m8-x-1000-mm-ocynkowany/5907628797389_CAPL.prd) | 2026-12-05 |
| R10 | R10 | Tulejka Al M5 5,2×10×4 mm (20 szt.) – oferty PL 4 mm nie znaleziono | 10 | 1× op. 20 | 11,51 USD | 42,84 | przeliczenie | [Amazon (USA)](https://www.amazon.com/dp/B0BYT2XZBG) | 2026-12-05 |
| R11 | R11 | Kątownik stalowy gorącowalcowany 60×60×5 S235, 1 m | 1 | 1× op. 1 | 56,40 zł | 56,40 | sprawdzona | [hydrostal-jawor.pl](https://hydrostal-jawor.pl/products/katownik-stalowy-60x60x5-1-metr) | 2026-12-05 |
| R12 | R12 | Wkręt do betonu Eurotec Rock 7,5×60 łeb sześciokątny z kołnierzem, ocynk | 4 | 8× op. 1 | 1,55 zł | 12,40 | sprawdzona | [sklep.profi-wkrety.eu](https://sklep.profi-wkrety.eu/produkt/eurotec-wkret-do-betonu-szesciokatny-7-5x60-ocynk) | 2026-12-05 |
| R12b | R12 | Wiertło do betonu SDS-plus 5X Bosch 6×110 mm | 1 | 1× op. 1 | 9,60 zł | 9,60 | sprawdzona | [bimex.pl](https://www.bimex.pl/pl/products/akcesoria-i-osprzet/wiercenie-wkrecanie-i-frezowanie/wiertla/wiertlo-do-betonu-sds-plus-5x-bosch-6x110-mm-49152.html) | 2026-12-05 |
| R13 | R13 | Prowadnik przewodów 15×30 R38, 1 m, otwierany, z zakończeniami (NSCNC) | 2 | 2× op. 1 | 44,00 zł | 88,00 | sprawdzona | [nscnc.pl](https://nscnc.pl/370-prowadnik-15x30-r38.html) | 2026-12-07 |
| N1 | N1 | Rolka Solid V Wheel Kit (10 zestawów) | 12 | 2× op. 10 | 100,00 zł | 200,00 | sprawdzona | [v-slot.pl](https://www.v-slot.pl/pl/c/Rolki-do-systemu-V-Slot-V-Wheels/607) | 2026-12-05 |
| N1b | N1 | Dystans mimośrodowy OpenBuilds 6 mm | 6 | 6× op. 1 | 8,00 zł | 48,00 | sprawdzona | [blackfrog.pl](https://blackfrog.pl/dystans-mimosrodowy-ob-6-mm-p-1154.html) | 2026-12-05 |
| N1c | N1 | Dystans aluminiowy 6 mm M5 (Ø10) | 6 | 6× op. 1 | 1,20 zł | 7,20 | sprawdzona | [aluveno.com](https://aluveno.com/products/dystans-aluminiowy-6-mm-m5) | 2026-12-05 |
| N2 | N2 | Śruba trapezowa nierdzewna Tr8x8 L 1000 mm + nakrętka (oś Y) | 2 | 2× op. 1 | 100,00 zł | 200,00 | sprawdzona | [poltech24.pl](https://poltech24.pl/sruba-trapezowa-nierdzewna-tr8x8-l1000mm-nakretka-p-1858.html) | 2026-12-05 |
| N3 | N3 | Śruba trapezowa nierdzewna Tr8x8 L 1000 mm + nakrętka (oś X, skrócić do 720 mm) | 1 | 1× op. 1 | 100,00 zł | 100,00 | sprawdzona | [poltech24.pl](https://poltech24.pl/sruba-trapezowa-nierdzewna-tr8x8-l1000mm-nakretka-p-1858.html) | 2026-12-05 |
| N4 | N4 | Nakrętka antyluzowa (blok) do śruby trapezowej 8 mm | 4 | 4× op. 1 | 20,90 zł | 83,60 | sprawdzona | [v-slot.pl](https://www.v-slot.pl/pl/p/Nakretka-anty-luzowa-do-sruby-trapezowej-8mm/335) | 2026-12-05 |
| N5 | N5 | Łożysko samonastawne w obudowie KP08 8 mm | 4 | 4× op. 1 | 5,36 zł | 21,44 | niejednoznaczna | [wagney.pl](https://wagney.pl/produkt/Lozysko-samonastawne-w-obudowie-z-odlewu-cynkowego-KP08-8mm) | 2026-12-05 |
| N6 | N6 | Łożysko kołnierzowe KFL08 8 mm | 1 | 1× op. 1 | 7,18 zł | 7,18 | sprawdzona | [motedis.pl](https://www.motedis.pl/en/Flange-Bearing-8mm-die-cast-KFL08) | 2026-12-05 |
| N7 | N7 | Sprzęgło osiowe elastyczne aluminiowe 5 × 8 mm | 3 | 3× op. 1 | 11,46 zł | 34,38 | sprawdzona | [ajmaker.pl](https://ajmaker.pl/produkt/aluminiowe-sprzeglo-osiowe-elastyczne-5mm-x-8mm) | 2026-12-05 |
| N8 | N8 | Uchwyt silnika NEMA17 do V-slot, stal, ze śrubami | 2 | 2× op. 1 | 8,95 zł | 17,90 | sprawdzona | [3druk.store](https://3druk.store/produkt/nema17-mocowanie-uchwyt-silnika-krokowego-v-slot) | 2026-12-05 |
| N9 | N9 | Silnik krokowy NEMA17 17HS19-2004S1 0,59 N·m, przewód 1 m | 4 | 4× op. 1 | 57,08 zł | 228,32 | sprawdzona | [silnikkrokowy.pl](https://www.silnikkrokowy.pl/goods-644-Silnik-krokowy-Nema-17-o-wysokim-momencie-obrotowym-17HS19-2004S1-59Ncm-4-przewody-z-kablem-1m-i-z%C5%82%C4%85czem.html) | 2026-12-05 |
| N9b | N9b | Silnik NEMA17 z hamulcem 24 V 0,52 N·m 17HS19-2004D-B070 | 1 | 1× op. 1 | 114,11 zł | 114,11 | niejednoznaczna | [stepperonline.pl](https://www.stepperonline.pl/silnik-krokowy-nema-17-0-52nm-73-64oz-in-z-hamulcem-elektromagnetycznym-24v-3-7w-17hs19-2004d-b070) | 2026-12-05 |
| N11 | N11 | Sprężyna stałej siły Amatec CF060-0843: 37,5 N, wysuw 1081 mm, szer. 38 mm | 1 | 1× op. 1 | 74,90 EUR | 323,65 | przeliczenie | [amatec.nl (NL)](https://www.amatec.nl/en/constant-force-springs.html) | 2026-12-05 |
| N10 | N10 | Stół liniowy YR-GZS90K, śruba kulowa SFU1605, skok 100 mm | 1 | 1× op. 1 | 328,51 zł | 328,51 | sprawdzona | [ebmia.pl](https://www.ebmia.pl/kompletne-moduly-liniowe/258478-stol-liniowy-yr-gzs90k-sfu1605-skok-100-mm.html) | 2026-12-05 |
| N10b | N10 | Adapter kołnierza NEMA23→NEMA17 + sprzęgło 5×10 mm do stołu Z | 1 | 1× op. 1 | – | NIEZWERYFIKOWANE | brak_ceny | - | 2026-12-05 |
| W1 | W1 | Frezarka Makita RT0702C 710 W 230 V (korpus Ø65) | 1 | 1× op. 1 | 519,00 zł | 519,00 | sprawdzona | [lozar.pl](https://lozar.pl/pozostale/makita-rt0702c-frezarko-wycinarka-710w-1940.html) | 2026-12-05 |
| W2 | W2 | Uchwyt wrzeciona Ø65 mm aluminium | 1 | 1× op. 1 | 109,00 zł | 109,00 | sprawdzona | [poltech24.pl](https://poltech24.pl/uchwyt-mocowanie-wrzecionawrzeciono-cnc-65mm-p-839.html) | 2026-12-05 |
| W3 | W3 | Frez grawerski diamentowy, trzpień 6 mm, walcowy (1 szt.) | 1 | 1× op. 1 | 70,00 zł | 70,00 | sprawdzona | [topdiamond.com.pl](https://topdiamond.com.pl/produkt/grawer-frez-trzpien-6mm-walec-marmur) | 2026-12-05 |
| W4 | W4 | Szczotka odciągu pyłu 65 mm do Makita RT0700, adapter 35 mm, magnetyczna | 1 | 1× op. 1 | 176,00 zł | 176,00 | sprawdzona | [awp.com.pl](https://awp.com.pl/produkt/szczotka-odciag-pylu-65mm-makita-rt0700-adapter-35mm-magnetyczna-frezarka) | 2026-12-05 |
| E1 | E1 | BigTreeTech SKR Pico v1.0 | 1 | 1× op. 1 | 165,00 zł | 165,00 | sprawdzona | [Botland](https://botland.com.pl/plyty-glowne-i-elektronika-do-drukarek-3d/20838-plyta-glowna-bigtreetech-skr-pico-v10-kompatybilna-z-raspberry-pi-do-drukarki-3d-voron-v0.html) | 2026-12-05 |
| E2 | E2 | Zasilacz Mean Well LRS-150-24 24 V 6,5 A | 1 | 1× op. 1 | 79,00 zł | 79,00 | sprawdzona | [ted.net.pl](https://www.ted.net.pl/pl/zasilanie/zasilacz-meanwell-lrs-150-24-24v-6-5a-150w.html) | 2026-12-05 |
| E3 | E3 | Przekaźnik instalacyjny F&F PK-1P-24V (cewka 24 V AC/DC, styk przełączny 16 A, DIN) | 1 | 1× op. 1 | 55,90 zł | 55,90 | sprawdzona | [TIM](https://www.tim.pl/przekaznik-elektromagnetyczny-1p-16a-24v-acdc-pk-1p-24v/p/0918-417AA-FF027) | 2026-12-05 |
| E3b | E3 | Gniazdo natynkowe podwójne z uziemieniem IP44 16 A (frezarka i odkurzacz) | 2 | 2× op. 1 | 18,38 zł | 36,76 | sprawdzona | [Castorama](https://www.castorama.pl/gniazdo-podwojne-elektro-plast-hermes-3222-natynkowe-z-uziemieniem-biale/5901130483907_CAPL.prd) | 2026-12-05 |
| E4 | E4 | Wyłącznik awaryjny grzybkowy w kasecie Adelid (1 NC) | 1 | 1× op. 1 | 25,81 zł | 25,81 | sprawdzona | [elektro-kal.pl](https://elektro-kal.pl/produkt/przycisk-awaryjny-stop-kaseta-sterownicza-grzybek) | 2026-12-05 |
| E4b | E4 | Styk pomocniczy rozwierny NC AS22-BE102 (drugi kanał E-stop) | 1 | 1× op. 1 | 3,59 zł | 3,59 | sprawdzona | [ledowo.com.pl](https://ledowo.com.pl/produkt/styk-pomocniczy-rozwierny-nc-czerwony) | 2026-12-05 |
| E5 | E5 | Wyłącznik krańcowy z rolką V-156-1C25 (6 szt.) | 4 | 1× op. 6 | 15,00 zł | 15,00 | sprawdzona | [zella.pl](https://zella.pl/produkt/zestaw-6-sztuk-wylacznik-krancowy-z-rolka-i-dzwignia-endstop-mikroprzelacznik-przemyslowy-15a-do-ac-dc) | 2026-12-05 |
| E6 | E6 | Przewód LiYCY 4×0,34 ekranowany (metry) | 19 | 19× op. 1 | 3,83 zł | 72,77 | sprawdzona | [TIM](https://www.tim.pl/przewod-sterowniczy-liycy-4x0-34-300300v-pvc-ekranowany-szary-18191025-bebnowy/p/0001-00019-03410) | 2026-12-05 |
| E7 | E7 | Stycznik Schneider LC1D09BD 9 A, cewka 24 V DC | 1 | 1× op. 1 | 197,86 zł | 197,86 | sprawdzona | [elzap.pl](https://sklep.elzap.pl/stycznik-mocy-9a-ac-3-cewka-24v-dc-lc1d09bd/4-88041-3385) | 2026-12-05 |
| E9 | E9 | Przekaźnik Finder 55.32.8.230.0040 (cewka 230 V AC, 2 styki przełączne 10 A) | 1 | 1× op. 1 | 34,81 zł | 34,81 | sprawdzona | [Kamami](https://kamami.pl/en/relays/1203880-finder-553282300040-electromagnetic-relay-230v-10a-2xco-plug-in-5902186336018.html) | 2026-12-05 |
| E9b | E9 | Gniazdo Finder 94.04 SMA na szynę DIN do 55.32 | 1 | 1× op. 1 | 22,66 zł | 22,66 | sprawdzona | [Onninen](https://onninen.pl/produkt/FINDER-Gniazdo-do-serii-55-32-55-34-85-02-85-04-modulow-86-30-modulow-99-02-zaciski-srubowe-montaz-na-szyne-94-04SMA,20363) | 2026-12-05 |
| E10 | E10 | Przycisk dwuklawiszowy START/STOP 1NO+1NC z LED IP65 (Tracon NYG3-D) | 1 | 1× op. 1 | 29,95 zł | 29,95 | sprawdzona | [turnon.pl](https://turnon.pl/products/przycisk-sterowniczy-dwuklawiszowy-niestabilny-no-nc-czerwony-zielony-led) | 2026-12-05 |
| E11 | E11 | Przełącznik 2-położeniowy samoblokujący NO+NC 22 mm (IND115-A5-11X) | 1 | 1× op. 1 | 30,75 zł | 30,75 | sprawdzona | [indual.pl](https://indual.pl/kategoria-produktu/automatyka-przemyslowa/sterowanie-i-pulpit/przelaczniki/) | 2026-12-05 |
| E12 | E12 | Przekaźnik prądowy F&F EPP-619 (próg regulowany, opóźnienie 0,5–10 s) | 1 | 1× op. 1 | 163,96 zł | 163,96 | sprawdzona | [kontaktuj.pl](https://www.kontaktuj.pl/epp-619-przekaznik-pradowy-jednofunkcyjny-z-kanale,29,18949,768) | 2026-12-05 |
| E13 | E13 | Gniazdo IEC C14 na panel z wyłącznikiem i bezpiecznikiem | 1 | 1× op. 1 | 27,39 zł | 27,39 | sprawdzona | [b2bmeditronik](https://b2bmeditronik.com.pl/produkt/gniazdo-meskie-c14-na-panel-wciskane-wylacznik-i-bezpiecznik-2) | 2026-12-05 |
| E14 | E14 | Obudowa natynkowa ABS 300×200×130 IP65 z płytą montażową (IDE ABS302013) | 1 | 1× op. 1 | 69,83 zł | 69,83 | sprawdzona | [TIM](https://www.tim.pl/obudowa-natynkowa-abs-basic-300x200x130-ip65-z-plyta-montazowa-abs302013/p/0001-00020-83642) | 2026-12-05 |
| E15 | E15 | Drobne elektryczne (przewód 3×1,5 z wtyczką, zaciski DIN, szyna, tulejki, bezpieczniki, warystor) | 1 | 1× op. 1 | 25,00 USD | 93,06 | szacunek | - | 2026-12-05 |
| E16 | E16 | Styk pomocniczy zwierny NO AS22-BE101 (Adelid) | 1 | 1× op. 1 | 3,58 zł | 3,58 | sprawdzona | [elektro-kal.pl](https://elektro-kal.pl/produkt/styk-pomocniczy-zwierny-no-xb2-be101-zielony) | 2026-12-05 |
| E16b | E16 | Styk pomocniczy rozwierny NC AS22-BE102 (Adelid) | 1 | 1× op. 1 | 3,59 zł | 3,59 | sprawdzona | [ledowo.com.pl](https://ledowo.com.pl/produkt/styk-pomocniczy-rozwierny-nc-czerwony) | 2026-12-05 |
| E17 | E17 | Styk pomocniczy Schneider LADN11 (1NO+1NC) | 1 | 1× op. 1 | 28,00 zł | 28,00 | sprawdzona | [JMT Control](https://www.jmtcontrol.pl/styk-pomocniczy-ladn11) | 2026-12-05 |
| E18 | E18 | Adapter z wyłącznikiem różnicowoprądowym 30 mA, Schuko (Tracon TFGA-1) | 1 | 1× op. 1 | 78,87 zł | 78,87 | sprawdzona | [etracon.pl](https://etracon.pl/produkt/adapter-sieciowy-z-wylacznikiem-roznicowo-pradowym-schuko-tfga-1) | 2026-12-05 |
| E8 | E8 | Dławnica PG7 mosiężna z nakrętką | 10 | 10× op. 1 | 6,49 zł | 64,90 | sprawdzona | [elstat.com.pl](https://www.elstat.com.pl/k78,mechanika-mocowanie-i-obudowy-akcesoria-montazowe.html) | 2026-12-05 |
| S1 | S1 | Pręt stalowy Ø6 (2 szt.) – oferty PL nie sprawdzono | 2 | 1× op. 2 | 6,39 USD | 23,79 | przeliczenie | [Amazon (USA)](https://www.amazon.com/dp/B0D4VJQKK2) | 2026-12-05 |
| S2 | S2 | Tulejki brąz 6×10×10 (10 szt.) – oferty PL nie sprawdzono | 5 | 1× op. 10 | 9,55 USD | 35,55 | przeliczenie | [Amazon (USA)](https://www.amazon.com/dp/B0HG8QJYC4) | 2026-12-05 |
| S3 | S3 | Zatrzask kulkowy nierdzewny GN 615.5-M8-KN (kulka ceramiczna) | 1 | 1× op. 1 | 38,95 zł | 38,95 | niejednoznaczna | [ebmia.pl](https://www.ebmia.pl/zatrzaski-kulkowe-ze-stali-nierdzewnej-gn-6155-z-ceramiczna-kulka-stal-nierdzewna-a4/243055-zatrzask-kulkowy-ze-stali-nierdzewnej-gn-6155-m8-kn-z-ceramiczna-kulka-stal-nierdzewna-a4.html) | 2026-12-05 |
| S4 | S4 | Sprężyny (zestaw) – oferty PL nie sprawdzono | 1 | 1× op. 1 | 7,39 USD | 27,51 | przeliczenie | [Amazon (USA)](https://www.amazon.com/dp/B0BVTDP29W) | 2026-12-05 |
| S5 | S5 | Mikrołącznik Omron SS-5GL2 z rolką | 4 | 4× op. 1 | 8,68 zł | 34,72 | sprawdzona | [TME](https://www.tme.eu/pl/details/ss-5gl2/mikroprzelaczniki-snap-action/aratas-formerly-omron-components/) | 2026-12-05 |
| S6 | S6 | Kołek walcowy 6m6×40 DIN 6325 hartowany | 2 | 2× op. 1 | 2,00 zł | 4,00 | sprawdzona | [normal.net.pl](https://normal.net.pl/produkt/kolek-walcowy-6m6x40-din-6325) | 2026-12-05 |
| S7 | S7 | Wzorzec poślizgu – kostka stalowa 14×14×10 + taśma VHB (warsztat), 2 szt. (S7, S7b) | 2 | 2× op. 1 | 20,00 USD | 148,90 | szacunek | warsztat | 2026-12-05 |
| P1 | P1 | Bloki 1-2-3 WEN 10457 (para) | 1 | 1× op. 1 | 118,38 zł | 118,38 | niejednoznaczna | [Amazon.pl](https://www.amazon.pl/1-2-3-Parallel-Blocks-metric-25x50x75/dp/B0764JZGX8) | 2026-12-05 |
| P2 | P2 | Balast: 2 worki piasku | 2 | 2× op. 1 | 5,00 USD | 37,22 | szacunek | sklep budowlany | 2026-12-05 |
| X1 | X1 | Odkurzacz przemysłowy DeWalt 38 l klasy M | 1 | 1× op. 1 | 2 970,00 zł | 2 970,00 | sprawdzona | [dewalt.com.pl](https://www.dewalt.com.pl/sklep/odkurzacz-przemyslowy-dewalt-38l-klasa-m.html) | 2026-12-05 |
| X2 | X2 | Wynajem odkurzacza Makita VC4210M klasy M (doba, 1–3 dni) | 1 | 1× op. 1 | 100,00 zł | 100,00 | sprawdzona | [wypozyczalniadebewielkie.pl](https://www.wypozyczalniadebewielkie.pl/vc4210m.html) | 2026-12-05 |
| B1 | B1 | Półmaska 3M 6200 + 2 filtry 6035 P3 | 1 | 1× op. 1 | 122,00 zł | 122,00 | sprawdzona | [eaglemed.pl](https://eaglemed.pl/maska-polmaska-przeciwpylowa-3m-6200-filtry-6035-p-437.html) | 2026-12-05 |
| T1 | T1 | Gwintownik maszynowy M3 NGMf HSS | 1 | 1× op. 1 | 18,45 zł | 18,45 | sprawdzona | [artykulytechniczne.pl](https://artykulytechniczne.pl/gwintownik-ngmf-m3-hss-6h-chwyt-walcowy.html) | 2026-12-05 |
| T1b | T1 | Wiertło HSS 2,5 mm | 1 | 1× op. 1 | 0,68 zł | 0,68 | sprawdzona | [harden-tools.pl](https://harden-tools.pl/produkt/wiertlo-hss-gold-25-wertec) | 2026-12-05 |
| T2 | T2 | Czujnik zegarowy 0–10 / 0,01 mm na statywie magnetycznym (Geko) | 1 | 1× op. 1 | 90,85 zł | 90,85 | sprawdzona | [morele.net](https://www.morele.net/geko-czujnik-zegarowy-10-0-01-mm-na-statywie-magnetycznym-walizka-10-14820327/) | 2026-12-05 |
| T3 | T3 | Klucze imbusowe z kulką 1,5–10 mm Bondhus BO10999 | 1 | 1× op. 1 | 100,00 zł | 100,00 | sprawdzona | [profesjonalneserwisy.pl](https://sklep.profesjonalneserwisy.pl/bondhus-zestaw-imbusow-15-10-dlugie-z-kulka-9-szt-bo10999-p-6265.html) | 2026-12-05 |
| T4 | T4 | Waga wisząca / dynamometr Kern HCB 50K100 (Peak-Hold, odczyt w N) | 1 | 1× op. 1 | 456,33 zł | 456,33 | sprawdzona | [kern-waga.pl](https://www.kern-waga.pl/tanie-zakupy/waga-wiszaca-kern-hcb-50k100-67458/) | 2026-12-05 |
| N4a | N4a | Pierścień stalowy Ø7,6/5,3 × 2,5 do bloku N4 | 6 | 1× op. 6 | 12,00 USD | 44,67 | szacunek | warsztat | 2026-12-12 |
| Z01 | Z01 | nakrętka M3 samokontrująca ISO 7040 – Metric hex nylon insert lock nut, Stainless 18-8 (A-2), M3-0.5 | 2 | 4× op. 1 | 0,07 USD | 1,04 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4792) | 2026-12-05 |
| Z02 | Z02 | nakrętka M4 samokontrująca ISO 7040 – Metric hex nylon insert lock nut, Stainless 18-8 (A-2), M4-0.7 | 16 | 18× op. 1 | 0,08 USD | 5,36 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4793) | 2026-12-05 |
| Z03 | Z03 | nakrętka M5 samokontrująca ISO 7040 – Metric hex nylon insert lock nut, Stainless 18-8 (A-2), M5-0.8 | 47 | 52× op. 1 | 0,09 USD | 17,42 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4794) | 2026-12-05 |
| Z04 | Z04 | nakrętka M8 ISO 4032 – Metric hex nut, Stainless 18-8 (A-2), M8-1.25 | 4 | 6× op. 1 | 0,17 USD | 3,80 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4778) | 2026-12-05 |
| Z05 | Z05 | nakrętka M10 ISO 4032 – Metric hex nut, Stainless 18-8 (A-2), M10-1.5 | 10 | 12× op. 1 | 0,32 USD | 14,29 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4779) | 2026-12-05 |
| Z06 | Z06 | podkładka M3 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 3 mm | 2 | 4× op. 1 | 0,05 USD | 0,74 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4513) | 2026-12-05 |
| Z07 | Z07 | podkładka M4 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 4 mm | 16 | 18× op. 1 | 0,05 USD | 3,35 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4514) | 2026-12-05 |
| Z08 | Z08 | podkładka M5 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 5 mm | 86 | 1× op. 100 | 2,34 USD | 8,71 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4515) | 2026-12-05 |
| Z09 | Z09 | podkładka M8 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 8 mm | 4 | 6× op. 1 | 0,08 USD | 1,79 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4518) | 2026-12-05 |
| Z10 | Z10 | podkładka M10 ISO 7089 – Metric flat washer, Stainless 18-8 (A-2), 10 mm | 4 | 6× op. 1 | 0,14 USD | 3,13 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=4519) | 2026-12-05 |
| Z11 | Z11 | śruba M3×6 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 6 mm (DIN 912 / ISO 4762) | 8 | 10× op. 1 | 0,05 USD | 1,86 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6378) | 2026-12-05 |
| Z12 | Z12 | śruba M3×8 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 8 mm | 2 | 4× op. 1 | 0,06 USD | 0,89 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6379) | 2026-12-05 |
| Z13 | Z13 | śruba M3×10 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M3-0.5 × 10 mm | 4 | 6× op. 1 | 0,07 USD | 1,56 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=7214) | 2026-12-05 |
| Z14 | Z14 | śruba M3×12 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 12 mm | 2 | 4× op. 1 | 0,06 USD | 0,89 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6381) | 2026-12-05 |
| Z15 | Z15 | śruba M3×12 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M3-0.5 × 12 mm | 10 | 12× op. 1 | 0,07 USD | 3,13 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=7221) | 2026-12-05 |
| Z16 | Z16 | śruba M3×16 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M3-0.5 × 16 mm | 6 | 8× op. 1 | 0,06 USD | 1,79 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6382) | 2026-12-05 |
| Z17 | Z17 | śruba M4×12 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M4-0.7 × 12 mm | 6 | 8× op. 1 | 0,09 USD | 2,68 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6624) | 2026-12-05 |
| Z18 | Z18 | śruba M4×16 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M4-0.7 × 16 mm | 6 | 8× op. 1 | 0,11 USD | 3,28 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6625) | 2026-12-05 |
| Z19 | Z19 | śruba M4×16 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M4-0.7 × 16 mm | 2 | 4× op. 1 | 0,15 USD | 2,23 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6666) | 2026-12-05 |
| Z20 | Z20 | śruba M4×25 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M4-0.7 × 25 mm | 2 | 4× op. 1 | 0,15 USD | 2,23 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6627) | 2026-12-07 |
| Z21 | Z21 | śruba M5×8 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 8 mm (ISO 7380) | 16 | 18× op. 1 | 0,12 USD | 8,04 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6631) | 2026-12-05 |
| Z22 | Z22 | śruba M5×10 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 10 mm | 8 | 10× op. 1 | 0,12 USD | 4,47 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6632) | 2026-12-05 |
| Z23 | Z23 | śruba M5×10 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M5-0.8 × 10 mm (ISO 10642) | 4 | 6× op. 1 | 0,18 USD | 4,02 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6673) | 2026-12-05 |
| Z24 | Z24 | śruba M5×12 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 12 mm | 8 | 10× op. 1 | 0,13 USD | 4,84 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6633) | 2026-12-05 |
| Z25 | Z25 | śruba M5×14 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 14 mm | 2 | 4× op. 1 | 0,14 USD | 2,08 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=18826) | 2026-12-05 |
| Z26 | Z26 | śruba M5×16 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M5-0.8 × 16 mm | 4 | 6× op. 1 | 0,22 USD | 4,91 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6675) | 2026-12-05 |
| Z27 | Z27 | śruba M5×20 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 20 mm | 12 | 14× op. 1 | 0,17 USD | 8,86 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6410) | 2026-12-05 |
| Z28 | Z28 | śruba M5×20 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 20 mm | 8 | 10× op. 1 | 0,18 USD | 6,70 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6635) | 2026-12-05 |
| Z29 | Z29 | śruba M5×20 ISO 10642 – Metric socket flat head, Stainless 18-8 (A-2), M5-0.8 × 20 mm | 4 | 6× op. 1 | 0,24 USD | 5,36 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6676) | 2026-12-05 |
| Z30 | Z30 | śruba M5×25 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 25 mm | 2 | 4× op. 1 | 0,18 USD | 2,68 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6411) | 2026-12-05 |
| Z31 | Z31 | śruba M5×25 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 25 mm | 2 | 4× op. 1 | 0,21 USD | 3,13 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6636) | 2026-12-05 |
| Z32 | Z32 | śruba M5×30 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 30 mm | 12 | 14× op. 1 | 0,23 USD | 11,99 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6412) | 2026-12-05 |
| Z33 | Z33 | śruba M5×30 ISO 7380 – Metric socket button head, Stainless 18-8 (A-2), M5-0.8 × 30 mm | 4 | 6× op. 1 | 0,26 USD | 5,81 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6637) | 2026-12-05 |
| Z34 | Z34 | śruba M5×35 ISO 4762 – Metric socket cap, Stainless 18-8 (A-2), M5-0.8 × 35 mm | 1 | 3× op. 1 | 0,29 USD | 3,24 | przeliczenie | [Bolt Depot (USA)](https://boltdepot.com/Product-Details?product=6413) | 2026-12-05 |

Złączne Z01… – liczby z modelu 1:1 (+10 %, min. +2 szt.), ceny Bolt Depot × kurs: **górna granica**. Próbki PL dla A2 DIN 912 są niższe (Bejmet M5×12 0,09 zł/szt., https://bejmet-nierdzewne.pl/pl/c/M5/302; wagnertrade M5×12 10,13 zł/100), ale pełnego koszyka PL dla 29 normalii nie sprawdzono.
