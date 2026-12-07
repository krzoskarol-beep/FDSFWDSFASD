# 04. Montaż, ustawienie i kalibracja

Wymiary i otwory: `docs/08_lista_ciecia.md`, rysunki `docs/img/plaska_*.png`, DXF `cad/dxf/`,
szablony 1:1 `cad/out/szablony_1do1.pdf` (druk 100 %, sprawdź linijką kontrolną 100 mm),
model `cad/out/grawerka.step`. Układ: początek w środku ramy na posadzce, X wzdłuż belki, Y wzdłuż szyn,
przód = −Y (strona silników Y i operatora).

## A. Montaż mechaniczny

1. **Cięcie**: profile wg planu cięcia (docs/08). Końce szyn i poprzeczek planować do 90° (kątownik
   stolarski, pilnik) – od tego zależy prostopadłość ramy. Rurę belki uciąć na 682,2 mm i splanować
   końce prostopadle (±0,1 mm na wysokości 50,8 mm).
2. **Płyty**: przykleić szablon 1:1, napunktować, wiercić Ø3, potem docelowo. Otwory „TRASUJ” wiercić
   dopiero po przyłożeniu dostarczonej części (stół Z, uchwyt silnika, obejma).
3. **Rama**: poprzeczki na płytach narożnych (M5 + nakrętki T), szyny na poprzeczkach (kątowniki narożne,
   2 na złącze). Przekątne ramy wyrównać do ±0,5 mm. Stopki M10 z nakrętką kontrującą.
4. **Wózki Y**: kółka dolne na stałych tulejkach, górne na mimośrodowych. Docisk: obracać mimośród,
   aż wózek nie ma luzu, a kółko da się jeszcze obrócić palcem z lekkim oporem. Za mocno = płaskie
   miejsca na kółkach POM.
5. **Belka**: rura między płytami wózków Y, dwa pręty M8 wewnątrz rury, nakrętki z podkładkami
   dokręcić po wyrównaniu bramy prostopadle do szyn (bloki 1-2-3 przy szynie). Tor X (2040) na nitonakrętkach M5.
6. **Śruby Y**: KP08 na płytach narożnych, śruba 930 mm (docs/08; 12 mm w sprzęgle, 3 mm za tylnym KP08), sprzęgło
   5–8 do silnika (przód) **8,5 mm od czoła silnika** – wałek i śruba po 12 mm w sprzęgle. Uchwyt silnika N8 podstawą
   **pod** płytą narożną, podstawa skrócona do 22 mm (inaczej trafia w dolną nakrętkę M10 stopki). Nakrętka antyluzowa na kątowniku nakrętki Y
   (rysunek `katownik_nakretki_Y`; półka A na zewn. ścianie płyty wózka Y, 2 × M5 łeb stożkowy od wewnątrz – pod nimi
   jedzie szyna). Otwór Ø13,5 i gwinty M3 w półce B trasować z nakrętki po zmierzeniu korpusu. Śruba nie może się
   uginać przy przesuwaniu bramy ręką – jeśli „bije”, wypoziomować KP08 podkładkami.
7. **Oś X**: KFL08 na lewej płycie, silnik na prawej (piasta w otworze Ø22,5, wkręty M3 z łbem stożkowym od wewnątrz
   płyty – łby walcowe wchodziły w rurę), śruba 685 mm za belką, sprzęgło X wewnątrz prawej płyty. Jarzmo: płytka
   pozioma 2 mm nad rurą + płytka pionowa za nakrętką, połączone kątownikiem k2; k1 łączy płytkę poziomą z płytą X.
   Nakrętka na kątowniku nakrętki X (półka F przycięta do 24 mm), **kołnierz na zewnętrznej (+X) stronie półki F**.
   Model 1:1 i jego rendery: docs/12_model_1do1.md.
8. **Oś Z i frezarka**: stół SFU1605 na płycie X (otwory trasowane), płytka dystansowa 15 mm, obejma 65 mm,
   osłona odciągu z króćcem w górę (wynik kontroli kolizji `cad/out/kolizje.md`).
9. **Sonda**: wspornik przy obejmie (+X), oś Ø6, ramię z tulejką, zatrzask kulkowy M8, blok trzpienia
   z 2 tulejkami, trzpień Ø6 z nakrętką kołpakową M6 (stopka), sprężyna ~3 N, łącznik NC nad trzpieniem.
   Łączniki S_dep (rozłożona) i S_stow (schowana) ustawić tak, by przełączały w ostatnim 1 mm ruchu ramienia,
   gdy zatrzask już „wskoczył”.
10. **Balast**: 2 worki 25 lb przewieszone przez poprzeczki na zewnątrz ramy (nie na szynach – ugięcie;
    nie na środku poprzeczki – kolizja z frezarką i torem X w modelu, docs/15 rozdz. 2 pkt 4). Montaż na posadzce i warunki startu:
    docs/15.
11. **Przeciwwaga Z** (N11, docs/02 rozdz. 6): bęben sprężyny o stałej sile na łożysku 608 przy płycie Z, taśma do
    wózka stołu Z. Montaż przy **wyłączonym zasilaniu** (hamulec zaciągnięty), wózek na ograniczniku dolnym.
    Wyważenie: D.7. **Bez frezarki sprężyna podnosi wózek siłą do 21,6 N** – frezarkę wyjmuje się tylko przy
    zaciągniętym hamulcu (docs/17).
12. **Akcesoria pomiarowe** (docs/16): czujnik długości na wsporniku od szyny Y po stronie −X (G54 X −66, Y 300,
    wierzch tłoczka 12 mm nad posadzką), podkładka odniesienia (trzpień S6 czołem do góry) na wsporniku od szyny
    +X (G54 X 462, Y 300, wierzch 8 mm). Wsporniki przy **wewnętrznym** licu szyny z dystansem 4 mm, bo po
    zewnętrznej jeżdżą płyty wózków Y. Położenie sprawdzić jogiem po bazowaniu i wpisać G53 do `Stanowisko`.
    Rysunku wykonawczego czujnika jeszcze nie ma (docs/16 rozdz. 2).
13. **Maszt i zawieszenie węża oraz przewodów** (przedni prawy narożnik, przy skrzynce sterownika; model 1:1 i
    tabela skoków: docs/12, rozdz. „Zawieszenie”). Bez masztu wąż odciągu i przewody wiszą w powietrzu albo leżą na
    materiale – maszyny nie uruchamiać bez zawieszenia.
    1. Słup = 5. sztaba 2040 × 1000 mm bez cięcia, ramię 300 mm z reszty sztaby poprzeczki (docs/08). Gwint M5 × 14
       w dwóch otworach centralnych czoła przedniego prawej szyny Y i czoła ramienia (gwintownik M5 w Ø4,2).
       W słupie 4 otwory Ø6 × 34 od przedniej ściany przez oba rdzenie do rowka tylnej ściany (docs/08) – tędy
       wchodzi klucz imbusowy 3 mm.
    2. Wkręcić po 2 śruby M5 ISO 7380 w czoło szyny i w czoło ramienia, łby ok. 2 mm od czoła. Słup opuścić z góry
       tak, by łby przy szynie weszły w rowek jego tylnej ściany, aż słup stanie na płycie narożnej. Łby ramienia
       wsunąć w ten sam rowek od góry. Dokręcić wszystkie 4 przez otwory Ø6.
    3. Kątownik narożny R9 (9. z zestawu): półka na zewnętrznej ścianie poprzeczki, druga na ścianie bocznej słupa
       od strony środka ramy, 2 × M5 ISO 7380 + nakrętki T. Słup w pionie ±1 mm na 1 m (poziomica).
    4. Balansery M1 na dolnym rowku ramienia: każdy na śrubie M5 × 16 ISO 4762 z podkładką, tulejce dystansowej
       10 mm i nakrętce T. Balanser głowicy 40 mm od końca ramienia, balanser bramy 180 mm.
    5. Siodła: pierścień z 2 opasek M2 spiętych luźno (Ø ok. 50 mm), wpięty w karabińczyk linki. Wąż (i wiązka
       bramy w drugim siodle) **ślizga się** w pierścieniu – nie zaciskać, bo balanser nie wybierze wtedy luzu.
    6. Wąż: z króćca osłony 70 mm w górę, przez siodło 1, w dół do opaski M2 na ścianie +X słupa (380 mm nad
       posadzką), dalej po posadzce do odkurzacza. Wiązkę głowicy (silnik Z, krańcówka Z, sonda) przypiąć opaskami
       do węża co ok. 150 mm. Przewód frezarki 230 V – po drugiej stronie węża; odchodzi 80 mm przed opaską na
       słupie do gniazda przekaźnika.
    7. Wiązka bramy (silnik X, krańcówki X, Y L, Y R): z bramy przez siodło 2 do opaski na tylnej ścianie słupa
       (400 mm), w dół po wewnętrznej ścianie słupa, po posadzce do skrzynki. Każdy przewód do **własnej dławnicy
       PG7** (E8, 10 szt. w skrzynce E14 – jedna dławnica na jeden przewód).
    8. Długość gałęzi ustawić w położeniu, w którym siodło jest najwyżej (30 mm pod balanserem): brama na przodzie,
       głowica przy słupie. Potem przejechać ręcznie (silniki bez zasilania) wszystkie 4 narożniki pola: siodło nie
       może zejść niżej niż w tabeli docs/12, a linka nie może dojść do oporu. Wysuw linki zmierzyć po dostawie –
       musi być ≥ wymaganego skoku z docs/12 (Satra S-SP501: linka 1,6 m wg karty sklepu; oferta Amazon:
       NIEZWERYFIKOWANE).
    9. Naciąg balansera ustawić tak, żeby siodło wisiało, a nie stało na odbojniku. Ciężar gałęzi (wąż + wiązka)
       NIEZWERYFIKOWANE – jeśli jest mniejszy niż dolna granica balansera 0,5 kg, siodło dojdzie do korpusu i
       gałąź będzie za krótka; wtedy dowiesić do siodła obciążnik (np. 2–3 nakrętki M10) i sprawdzić ponownie.

## B. Elektryka

| sygnał | SKR Pico (grblHAL) | uwagi |
|---|---|---|
| X, Y, Z | sterowniki X, Y, Z | |
| Y2 (drugi silnik Y) | sterownik E (M3) jako oś Y ganged | kierunek odwrócony, jeśli śruby są lustrzane |
| krańcówki X, Y1, Z | X-STOP, Y-STOP, Z-STOP | NC do GND (przerwa w przewodzie = alarm); położenie i mocowanie: docs/12 |
| krańcówka Y2 (auto-squaring) | E0-STOP (M3_LIMIT, GPIO16) | |
| sonda | wejście probe (GPIO22) | łańcuch: łącznik trzpienia NC + S_dep (zamknięty gdy rozłożona) szeregowo do GND |
| E-stop (styk 1) | RESET/E-stop (GPIO29) | wejście bez zabezpieczenia na płytce – tylko suchy styk do GND, przewód ekranowany, krótki |
| wrzeciono ON | wyjście FAN1 (GPIO17) jako spindle enable | steruje przekaźnikiem IoT przez łańcuch niżej |

**Łańcuch sprzętowy zasilania frezarki** (niezależny od programu) – pełny schemat, części i zachowanie przy
awariach: **docs/13**. W skrócie:
- gniazdo przekaźnika IoT (E3) jest zasilane przez stycznik K1;
- K1 trzyma się tylko po ręcznym START, przy zamkniętych STOP, E-stop (kanał 1) i czujniku prądu odciągu;
- sterowanie E3: `+24 V → S_stow (sonda schowana) → NC przełącznika PRACA/POMIAR → „+”; „−” → FAN1`;
- E-stop kanał 2 i styk pomocniczy K1 idą na wejście E-stop grblHAL.

Frezarka (wyłącznik w pozycji ON, pokrętło obrotów ustawione ręcznie) jest wpięta w gniazdo „normally OFF”
przekaźnika. E-stop ma **dwa styki NC** (E4).

Stany sondy (wejście probe, `$6=1` – odwrócone): rozłożona i wolna → obwód zamknięty → **nie wyzwolona**;
dotyk (trzpień wciśnięty) → otwarty → wyzwolona; **schowana** → S_dep otwarty → **wyzwolona**. Dzięki temu
G38.2 przy schowanej sondzie kończy się ALARM 4 (program sondy nie ruszy), a `G38.5` (test w pliku
korekty) przy rozłożonej – ALARM 4 (frezowanie nie ruszy). **[DO WERYFIKACJI T-E3 na sprzęcie]**

## C. Firmware i ustawienia grblHAL

Firmware: grblHAL Web Builder → płyta BTT SKR Pico, sterowniki Trinamic (UART), oś Y ganged
z auto-squaring (Y2 na M3), wejście E-stop, sonda. Wartości startowe (numery ustawień sprawdzić `$$`
– zależą od wersji i wtyczek):

| ustawienie | wartość | skąd |
|---|---|---|
| `$100`, `$101` kroki/mm X, Y | 400 | 200 kroków × 16 mikrokroków / 8 mm skoku |
| `$102` kroki/mm Z | 640 | 3200 / 5 mm (SFU1605) |
| `$110`, `$111` maks. posuw X, Y | 3000 mm/min | 375 obr/min – 29 % prędkości krytycznej śruby (docs/02) |
| `$112` maks. posuw Z | 600 mm/min | |
| `$120`, `$121`, `$122` przyspieszenie | 200, 200, 100 mm/s² | założenie obliczeń momentu |
| `$130`, `$131`, `$132` skok | 480, 620, 100 mm | parametry.SKOK_* |
| `$20` / `$21` / `$22` | 1 / 1 / 1 | miękkie i twarde krańcówki, bazowanie |
| `$6` | 1 | sonda: wyzwolona = obwód otwarty |
| prąd TMC X, Z (`$140`, `$142`) | 1200 mA | zapas momentu ≥ 2 |
| prąd TMC Y i Y2 (`$141`, Y2 wg `$$`) | **350 mA** | silnik utknie przed poślizgiem ramy także przy postoju (docs/02 rozdz. 9: 0,8 × poślizg / siła z momentu trzymającego = 357 mA, w dół; było 470 mA – poprawka z docs/09 rozdz. 4); podnieść dopiero po T-B1 |

G54 po bazowaniu: X0 Y0 = narożnik pola, tak by zakres narzędzia G54 X −70…410, Y −10…610
(sonda 60 mm w +X sięga X −10…470). Z0 ustawiany na betonie dowolnie – korekta i tak przywraca
G54 z chwili skanu.

## D. Kalibracja (kolejność)

1. **Kroki/mm**: ruch 400 mm w X i 600 mm w Y, pomiar taśmą stalową/suwmiarką od rysy; korekta `$10x`.
2. **Prostopadłość bramy**: bazowanie z auto-squaring, potem przekątne prostokąta narysowanego
   pisakiem w uchwycie (T-G1) – różnica przekątnych ≤ 0,5 mm; korekta: przesunięcie krańcówki Y2.
3. **Luz**: czujnik zegarowy na bloku 1-2-3, ruch ±1 mm w każdej osi (T-M3) – jeśli > 0,1 mm,
   dokręcić docisk nakrętki/KP08.
4. **Offset XY sondy** (dx, dy): blok 1-2-3 na posadzce. (a) frez (wyłączony) dosunąć do krawędzi bloku
   z bibułką z obu stron w X → środek bloku w X dla frezu; (b) sonda: seria G38.2 co 0,5 mm w poprzek
   krawędzi → położenie krawędzi dla sondy; różnica = dx (to samo w Y). Wpisać do `config.json`
   (`sonda_dx`, `sonda_dy`), tolerancja 0,2 mm (wpływ na Z przy nachyleniu 1 %: 0,002 mm).
5. **Powtarzalność sondy** (T-S1): 30 pomiarów tego samego punktu, σ ≤ 0,01 mm; 10 rozłożeń–schowań,
   rozrzut Z ≤ 0,03 mm.
6. **Czujnik długości frezu** (docs/16): kalibracja D przez punkt wspólny (`kalibruj_przez_punkt`, 2 komplety,
   zgodność ≤ 0,02 mm); kontrola trzpieniem wzorcowym przed każdą zmianą. Po wymianie frezu tylko `zmierz_frez`
   (przełącznik POMIAR). Metoda dotykowa poniżej (`kalibracja-narzedzia` – frez dotyka posadzki) zostaje
   tylko jako kontrola krzyżowa przy odbiorze (T-L1): obie metody mają dać oz w ±0,05 mm.
   Dawna procedura: `program-kalibracji` +
   `kalibracja-narzedzia` (3 punkty, rozrzut ≤ 0,10 mm, sprawdzenie zakresu dz = −15 ± 5 mm).
7. **Wyważenie przeciwwagi Z** (T-Z1, docs/02 rozdz. 6):
   - zasilanie ON, K1 załączony (hamulec zwolniony), silnik Z bez prądu (`$37` / odłączony sterownik Z);
   - dynamometr T4 na wózku Z: siła ruszenia w górę F↑ i w dół F↓, po 3 razy;
   - podkładki M5 (masa wyważająca 0–0,7 kg) pod śrubami uchwytu, aż |F↑ − F↓| ≤ 2 × 0,5 N;
   - jeśli bez podkładek wózek i tak opada (sprężyna słabsza od ciężaru), niewyważenie w dół musi wynosić
     ≤ 1,16 N, inaczej wymiana sprężyny;
   - na koniec test opadania: zegar na wózku Z, odcięcie sieci wyłącznikiem Q1, odczyt ≤ 0,1 mm (10 prób).

## E. Zadanie – lista kontrolna operatora

1. Warunki startu z docs/15 rozdz. 3 spełnione (posadzka, 6 stopek obciążonych, balast, próba ciągnięcia 106 N
   na tej posadzce, wzorzec S7 przyklejony). Odciąg włączony i otrząśnięty, przepływ zmierzony (T-P1).
2. START (K1), reset alarmu, bazowanie (`$H`).
3. Skan: podnieś Z → rozłóż sondę → program sondy → `wczytaj-log` → **dotyk podkładki odniesienia (zp_pod)**
   → punkty wejścia frezu (`wejscia`, docs/16 rozdz. 6) → schowaj sondę.
4. Przełącznik POMIAR → pomiar frezu (`zmierz_frez`) → przełącznik PRACA.
5. Półmaska P100; strefa 2 m. Plik z CAM **bez** mapy wysokości w ioSender. Weryfikacja mapy nie starsza niż
   60 min (`max_wiek_weryfikacji_min`) – po przerwie powtórzyć `weryfikacja-program` / `weryfikacja-sprawdz`.
6. Praca **sekcjami** z kontrolą wzorca na posadzce (`nadzor.sekcje`, docs/15 rozdz. 5): plik z CAM jest
   dzielony na sekcje, każda sekcja korygowana (`koryguj`) osobno. Wzorzec mierzy stopka sondy: rozłóż sondę
   na polecenie programu (program czeka `WYBIEG_FREZARKI_S` po M5; mimo to sprawdź wzrokiem, że frez stoi),
   po pomiarze schowaj – w raporcie musi wrócić `Pn:P`. STOP po poślizgu:
   balast i stopki, `$H`, nowe G54, skan, podkładka; frezu nie mierzy się ponownie.
7. Wymiana frezu: STOP → wymiana → START → POMIAR → `zmierz_frez` → PRACA. Mapa zostaje.
8. Po zadaniu: pomiar głębokości w 4 punktach, sprzątanie odkurzaczem M (docs/17).
