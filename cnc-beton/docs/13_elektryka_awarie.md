# 13. Elektryka bezpieczeństwa – schemat, części, zachowanie przy awariach

**Status: projekt – NIEZWERYFIKOWANE.** Nic tu nie zostało zmontowane ani zmierzone. Przed pierwszym podaniem
napięcia obwód ogląda i mierzy elektryk z uprawnieniami (rozdz. 6). Funkcje bezpieczeństwa ocenia specjalista
ds. bezpieczeństwa maszyn (rozdz. 6). Numery w nawiasach to pozycje `bom/BOM.md`.

Zasada: **bezpieczeństwo działa bez programu i bez AI**. Frezarkę wyłączają sprzętowo trzy ścieżki: stycznik
K1 (łańcuch STOP, E-stop i odciąg), przekaźnik IoT E3 (wyjście wrzeciona grblHAL, łącznik S_stow sondy
i przełącznik PRACA/POMIAR) oraz zanik sieci. Ponowne uruchomienie wymaga zawsze ręcznego przycisku START
**i** ręcznego zwolnienia alarmu w grblHAL. Programy (`autolevel`, `nadzor`) mogą wyłącznie zatrzymać pracę.
AI (`nadzor/analiza.py`) czyta tylko plik dziennika; nie ma dostępu do portu sterownika (test
`tests/test_bez_ai.py`).

## 1. Części

| oznaczenie | część | BOM |
|---|---|---|
| Q1 | gniazdo IEC C14 z wyłącznikiem i bezpiecznikiem (wyłącznik główny skrzynki) | E13 |
| RCD | wyłącznik różnicowoprądowy 30 mA w instalacji albo przenośny PRCD na przewodzie | E18 |
| PS1 | zasilacz 24 V Mean Well LRS-150-24 (przed K1 – zasila sterownik i hamulec niezależnie od K1) | E2 |
| K1 | stycznik Schneider LC1D09BD, cewka 24 V DC; bieguny 1-2, 3-4, 5-6; pomocnicze 13-14 NO, 21-22 NC (lustrzany) | E7 |
| K1a | blok pomocniczy LADN11 na K1: 53-54 NO, 61-62 NC | E17 |
| K2 | przekaźnik z cewką AC (zanik sieci) TE KUP-11A55 (120 V – USA; w UE wersja 230 V AC) | E9 |
| SB1 / SB2 | START (zielony, NO) / STOP (czerwony, NC) | E10 |
| SA1 | przełącznik PRACA/POMIAR, 2 położenia stałe: blok A (NO+NC – styk przełączny toru sondy), blok B (E16: NC + NO) | E11, E16 |
| SE | grzybek E-stop, 2 × NC (kanał 1, kanał 2) | E4 |
| BI | czujnik prądu odciągu RIBXGTA (styk NO, zamknięty przy prądzie > progu) na przewodzie L odkurzacza | E12 |
| E3 | przekaźnik IoT (gniazdo „normally OFF” dla frezarki; sterowanie 12–120 V DC/AC) | E3 |
| S_stow | mikrołącznik zamknięty tylko przy schowanej sondzie bocznej | S5 |
| S_dep | mikrołącznik zamknięty tylko przy rozłożonej sondzie (łańcuch sondy) | S5 |
| BL | czujnik długości frezu: mikrołącznik SPDT (C, NC, NO) pod tłoczkiem (docs/16) | S5 |
| YB | hamulec rozwierny silnika Z 24 V 3,7 W (silnik 17HS19-2004D-B070); warystor 33 V równolegle | N9b, E15 |
| F1 / F2 | bezpieczniki T 1 A (sterowanie K1) / T 0,5 A (hamulec) | E15 |
| A1 | sterownik BTT SKR Pico z grblHAL | E1 |

## 2. Schemat

```
SIEĆ L/N/PE ── RCD 30 mA ── Q1 (wyłącznik + bezpiecznik) ──┬── PS1 LRS-150-24 ── +24 V / 0 V
                                                            ├── K2 cewka A1-A2 (AC)       (zanik sieci → K2 odpada)
                                                            └── K1 1-2 (L), 3-4 (N) ── gniazdo wewn. ── E3 IoT ── frezarka W1
ODCIĄG X1: osobne gniazdo (nie przez K1); BI obejmuje przewód L odciągu.   PE: obudowa, rama, silniki, E3, frezarka

Obwód cewki K1 (24 V DC, SELV):
+24 ─ F1 ─ SB2 STOP(NC) ─ SE kan.1(NC) ─ BI(NO) ─┬─ SB1 START(NO) ─ K1 21-22(NC, lustrzany) ─┬─ K1 A1   A2 ─ 0 V
                                                 └─ K1 13-14(NO, podtrzymanie) ───────────────┘

Hamulec Z (rozwierny: zasilony = zwolniony):
+24 ─ F2 ─ K1 5-6 ─ K2 NO ─ YB(+)   YB(−) ─ 0 V           warystor 33 V równolegle do YB (bez diody gaszącej)

Wejście E-stop grblHAL (GPIO29, suchy styk do GND; „otwarte” = E-stop):
GPIO29 ─ SE kan.2(NC) ─ K1a 53-54(NO) ─ GND             (K1 odpadł z dowolnej przyczyny → grblHAL w E-stop)

Przekaźnik frezarki E3 (wejście sterujące):
+24 ─ S_stow(NO, zamknięty przy schowanej sondzie) ─ SA1-B NC (PRACA) ─ E3 „+”    E3 „−” ─ FAN1 (GPIO17, M3/M5)

Wejście sondy grblHAL (GPIO22, $6=1, otwarte = wyzwolone):
GPIO22 ─ SA1-A wspólny ┬─ NC (PRACA) ─ łącznik trzpienia sondy (NC) ─ S_dep ─ GND
                       └─ NO (POMIAR) ─ BL NC ─ GND
Wejścia pomocnicze grblHAL (AUXINPUT – mapa płytki do zmiany, rozdz. 5):
GPIO26 (TH0) ─ BL NO ─ GND        (tłoczek wciśnięty → zwarte)
GPIO27 (THB) ─ SA1-B NO ─ GND     (POMIAR → zwarte)
```

Krańcówki X, Y1, Y2, Z: NC do GND, jak w docs/04 rozdz. B (bez zmian).

## 3. Sekwencje

- **Załączenie**: Q1 → PS1 i A1 zasilone, K2 przyciąga. K1 odpadnięty: grblHAL w E-stop (K1a 53-54 otwarty),
  hamulec Z zaciągnięty, gniazdo frezarki bez napięcia. Przeciwwaga trzyma oś Z (docs/02 rozdz. 6).
- **Start**: odciąg włączony (BI zamknięty) → START → K1 przyciąga i podtrzymuje się przez 13-14. Hamulec
  zwolniony. Wejście E-stop grblHAL zamknięte. Operator kasuje alarm w ioSender (reset, `$X` albo `$H`).
  Bez START nic nie ruszy; samo pojawienie się napięcia **nie** załącza K1.
- **Frezowanie**: M3 → FAN1 → E3 załącza gniazdo, o ile sonda jest schowana (S_stow) i SA1 = PRACA.
- **Pomiar frezu** (docs/16): SA1 = POMIAR. Sterowanie E3 jest rozłączone (SA1-B NC), więc frezarka nie
  ruszy nawet po M3. Wejście sondy przechodzi na NC czujnika BL. Program sprawdza GPIO27 (POMIAR) i stan
  wrzeciona przed każdym ruchem. K1 musi być załączony (ruch osi), a odciąg pracuje.
- **Stop**: STOP, E-stop albo zatrzymanie odciągu otwiera łańcuch cewki. K1 odpada, więc gniazdo frezarki
  traci napięcie, hamulec Z się zaciąga, a grblHAL wchodzi w E-stop i natychmiast zatrzymuje ruch.
  Ponowny start: START + reset alarmu.

## 4. Zachowanie przy awariach (FMEA – analiza, NIEZWERYFIKOWANA)

| awaria | skutek | wykrycie / reakcja | kiedy wykryte | test |
|---|---|---|---|---|
| przerwa w łańcuchu cewki K1 (przewód, STOP, E-stop kan. 1) | K1 odpada | frezarka stop, hamulec, E-stop grblHAL | od razu | T-E1 |
| zgrzane styki K1 | gniazdo frezarki pod napięciem po STOP | **nie wykryte przy tym zatrzymaniu**; frezarkę wyłącza jeszcze E3 (grblHAL i S_stow) i zatrzymanie ruchu; styk lustrzany 21-22 nie pozwala na kolejny START | przy następnym START | T-E4 |
| zgrzany / zwarty BI (czujnik prądu) | K1 załącza się bez odciągu | brak w trakcie pracy | codzienny test: START przy wyłączonym odciągu **nie może** zadziałać | T-E5 |
| odciąg staje (zanik, wyłącznik, przegrzanie) | BI otwiera | K1 odpada → frezarka stop, ruch stop | od razu | T-E5 |
| zatkany filtr odciągu (przepływ spada, prąd nie) | pył | BI tego **nie widzi** | pomiar przepływu przy starcie i co 20 min (T-P1); wymiana na presostat różnicowy – NIE WYCENIONE | T-P1 |
| E-stop kanał 2 lub K1a zwarty | grblHAL nie widzi E-stop | kanał 1 i tak odcina K1 (frezarka, hamulec); ruch osi zatrzymuje dopiero operator / krańcówki | test kanałów osobno | T-E1 |
| przerwa przewodu sondy / S_dep | wejście sondy otwarte = wyzwolone | G38.2 kończy się alarmem; skan nie ruszy | od razu | T-E2 |
| zgrzany S_stow (zamknięty przy rozłożonej sondzie) | sprzętowa blokada frezarki nie działa | druga bariera: `G91 G38.5 Z1` w pliku → ALARM 4 przed M3 | test codzienny T-E3 | T-E3 |
| przekaźnik E3 zgrzany | frezarka pod napięciem przy M5 | K1 dalej odcina (STOP, E-stop) | test przy uruchomieniu: M5 → lampka w gnieździe gaśnie | T-E3 |
| czujnik długości: przerwa NC, zwarty NC, przerwa NO, zablokowany tłoczek, brak sygnału, przekroczenie zakresu | błędny pomiar długości | `autolevel/dlugosc_frezu.py`: pomiar przerwany, frez wraca na z_bezp (kody PRZERWA, NIESPOJNY, ZABLOKOWANY, BRAK_SYGNALU, POZA_ZAKRESEM) | od razu | T-L2 |
| przełącznik SA1 nie przełączył toru sondy | wejście sondy ≠ czujnik | stan (1, 0) → PRZERWA | od razu | T-L2 |
| zanik sieci | wszystko stop | K2 odpada przed zanikiem 24 V → hamulec zaczyna działać, zanim sterownik puści silnik; przeciwwaga; obliczone opadanie ≤ 0,040 mm (docs/02) | – | T-Z1 |
| powrót sieci | – | K1 **nie** przyciąga sam (brak podtrzymania), grblHAL startuje w E-stop i w alarmie | – | T-E6 |
| awaria PS1 (brak 24 V) | K1 odpada, hamulec zaciągnięty, sterowniki bez zasilania | frezarka stop; oś Z na hamulcu i przeciwwadze | od razu | T-E6 |
| odłączenie komputera (USB) | grblHAL wykonuje bufor planera (kilka linii) i staje; **wrzeciono dalej pracuje** | operator: STOP. ioSender po ponownym połączeniu niczego nie wznawia samoczynnie. Zachowanie grblHAL przy utracie hosta – **NIEZWERYFIKOWANE**, ocena specjalisty | – | T-E7 |
| zawieszenie programu nadzoru (`nadzor`) | brak ograniczenia posuwu | grblHAL wykonuje plik dalej; E-stop i K1 działają bez programu | – | – |

## 5. Wejścia sterownika – ograniczenie płytki

W standardowej mapie grblHAL dla SKR Pico (`boards/btt_skr_pico_10_map.h`, sprawdzone 2026-12-05) wolne
wejścia cyfrowe nie zostają: sonda GPIO22, krańcówka Y2 GPIO16, E-stop GPIO29 (bez filtra i zabezpieczenia).
Dla BL NO i SA1-B NO plan używa pinów termistorów TH0 (GPIO26) i THB (GPIO27) jako wejść pomocniczych
(własna mapa płytki, kompilacja grblHAL). Odczyt idzie przez `M66 P<n> L0`. grblHAL nie odpowiada na M66
tekstem: wynik trafia do #5399 i jednorazowo do pola `|In:n` najbliższego raportu stanu `?` (-1 = wejście
niedostępne; źródło: grblHAL core, `gcode.c` i `report.c`, sprawdzone 2026-12-07). `MaszynaGrbl` bierze wynik
tylko z tego pola; brak pola, -1 albo `error:` przerywa pomiar. **NIEZWERYFIKOWANE**:
1. czy obwód termistora na płytce (rezystor podciągający, kondensator) daje czysty stan logiczny dla suchego
   styku;
2. czy kompilacja z tymi wejściami działa;
3. czy ioSender pokazuje te wejścia;
4. czy BL NO i SA1-B dostaną w tej kompilacji numery portów P0 i P1 (numeracja wejść pomocniczych zależy od mapy
   płytki; inne numery = zmiana w `MaszynaGrbl.wejscia`).

Jeśli test T-E8 zawiedzie, potrzebna jest płytka z większą liczbą wejść. Ta zmiana nie jest wyceniona.

## 6. Do przeglądu przez elektryka i specjalistę ds. bezpieczeństwa maszyn

**Elektryk z uprawnieniami (przed pierwszym podaniem napięcia – blokuje etap 1 odbioru, docs/14):**
1. Wykonanie części sieciowej. Sprawdza: przekroje, dławnice E8, zaciski, ciągłość PE ramy, silników
   i obudowy, rezystancję izolacji, działanie RCD (czas i prąd zadziałania). Kryteria wg EN 60204-1
   rozdz. 18 i przepisów krajowych.
2. Sygnały niskoprądowe przez styki stycznika: K1a 53-54 → GPIO29 3,3 V. Styki LADN11 mają minimalny prąd
   łączeniowy (wg producenta rzędu 5 mA / 17 V), a wejście płytki daje ułamek mA. Specjalista decyduje,
   czy potrzebny jest przekaźnik pośredni ze stykami złoconymi.
3. Gaszenie cewki hamulca warystorem: czas zadziałania (wchodzi w obliczenie opadania Z, T-Z1).
4. Części z USA (120 V) a zasilanie 230 V w UE. Do sprawdzenia: cewka K2, frezarka, gniazdo E3, przekaźnik
   IoT (wersja 230 V), znakowanie CE części.

**Specjalista ds. bezpieczeństwa maszyn (blokuje sprzedaż, docs/14 rozdz. 3):**
1. Ocena ryzyka EN ISO 12100 i wymagane poziomy PLr (EN ISO 13849-1) dla funkcji:
   - E-stop;
   - blokada frezarki przy rozłożonej sondzie;
   - blokada frezarki przy pomiarze frezu;
   - blokada braku odciągu;
   - zapobieganie samoczynnemu uruchomieniu;
   - zatrzymanie osi Z przed opadnięciem.
2. **Kategoria zatrzymania osi przy E-stop.** Dziś sterowniki silników zostają zasilone, a grblHAL zatrzymuje
   impulsy. EN 60204-1 i EN ISO 13850 wymagają dla E-stop kategorii 0 albo 1. Prawdopodobnie trzeba odcinać
   zasilanie sterowników przez K1 (z opóźnieniem – kategoria 1). Hamulec i przeciwwaga trzymają wtedy oś Z.
   Do decyzji i przeprojektowania.
3. Części niebędące elementami bezpieczeństwa w łańcuchach funkcji bezpieczeństwa: przekaźnik IoT E3,
   mikrołączniki S_stow/S_dep (zwykłe, nie z wymuszonym rozwarciem), SKR Pico. Potrzebna ocena, czy osiągają
   PLr. Prawdopodobnie trzeba je zastąpić łącznikami z wymuszonym rozwarciem (EN 60947-5-1 zał. K) albo
   przekaźnikiem bezpieczeństwa.
4. Zachowanie przy odłączeniu komputera (T-E7): czy wrzeciono ma stawać samo.
5. Osłona frezu i strefa pracy (EN ISO 14120, EN ISO 13857). Osłona ze szczotką ma szczelinę przy posadzce.
