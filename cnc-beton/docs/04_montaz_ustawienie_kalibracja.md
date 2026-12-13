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
   dokręcić po wyrównaniu bramy prostopadle do szyn (bloki 1-2-3 przy szynie). Tor X (2080) na nitonakrętkach M5.
6. **Śruby Y**: KP08 na płytach narożnych, śruba 930 mm (docs/08; 12 mm w sprzęgle, 3 mm za tylnym KP08), sprzęgło
   5–8 do silnika (przód) **8,5 mm od czoła silnika** – wałek i śruba po 12 mm w sprzęgle. Uchwyt silnika N8 podstawą
   **pod** płytą narożną, podstawa skrócona do 22 mm (inaczej trafia w dolną nakrętkę M10 stopki). Nakrętka antyluzowa na kątowniku nakrętki Y
   (rysunek `katownik_nakretki_Y`; półka A na zewn. ścianie płyty wózka Y, 2 × M5 łeb stożkowy od wewnątrz – pod nimi
   jedzie szyna). Blok N4 z dwoma otworami M5 sprawdzić z częścią. Pod nakrętki w gniazdach wchodzą dwa pierścienie N4a. Łby M5 przy szynach mają być zagłębione o 1,3 mm (rysunki płyt). Śruba nie może się
   uginać przy przesuwaniu bramy ręką – jeśli „bije”, wypoziomować KP08 podkładkami.
7. **Oś X**: KFL08 na lewej płycie, silnik na prawej (piasta w otworze Ø22,5, wkręty M3 z łbem stożkowym od wewnątrz
   płyty – łby walcowe wchodziły w rurę), śruba 685 mm za belką, sprzęgło X wewnątrz prawej płyty. Jarzmo: płytka
   pozioma 2 mm nad rurą + płytka pionowa za nakrętką, połączone kątownikiem k2; k1 łączy płytkę poziomą z płytą X.
   Blok N4 na jarzmie X, po jednym pierścieniu N4a pod każdą z dwóch nakrętek M5. Sprawdzić osadzenie w gnieździe i pełne zazębienie nakrętki samokontrującej.
   Model 1:1 i jego rendery: docs/12_model_1do1.md.
8. **Oś Z i frezarka**: stół SFU1605 na płycie X (otwory trasowane, łby M5 zagłębione o 1,3 mm od strony toru), płytka dystansowa 15 mm, obejma 65 mm,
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
    +X (G54 X 462, Y 300, wierzch 8 mm). Wsporniki przy **wewnętrznym** licu szyny z dystansem 5 mm (R10 i podkładka M5 1 mm na śrubę), bo po
    zewnętrznej jeżdżą płyty wózków Y. Położenie sprawdzić jogiem po bazowaniu i wpisać G53 do `Stanowisko`.
    Rysunku wykonawczego czujnika jeszcze nie ma (docs/16 rozdz. 2).
13. **Prowadniki kablowe** (R13, 2 × łańcuch 15 × 30 R38; model 1:1, wymiary i zapełnienie: docs/12, rozdz.
    „Prowadniki kablowe”; wykroje: docs/08). Bez nich przewody bramy i głowicy leżą na posadzce albo na materiale –
    maszyny nie uruchamiać przed ich montażem. Maszt z balanserami i wąż odciągu na wysięgu usunięto
    (ostatnia wersja z masztem: commit 5c0cda8); osłona W4 z króćcem i odciąg z blokadą prądową zostają.
    1. Po dostawie zmierzyć końcówki łańcucha (rozstaw i średnicę otworów, długość języka) i promień łuku
       (odstęp odcinka górnego od dolnego przy luźno położonym łańcuchu). W modelu: 2 × M4 ± 16 mm od osi, odstęp
       spodów odcinków 76 mm (2 × R38) – wymiary końcówek i konwencja R **NIEZWERYFIKOWANE**; otwory wsporników
       trasować z końcówki, nie z rysunku, gdy się różnią.
    2. Łańcuchy skrócić rozpinając ogniwa: Y ok. 450 mm, X ok. 360 mm między złączami (docs/12).
    3. Korytko X: kątownik 2" × 678 mm (R4c) półką poziomą do tyłu, za belką, między płytami wózków Y. Na każdym
       końcu kątownik narożny R9: jedna półka do płyty wózka Y (M5 przez otwór w płycie z nakrętką), druga do półki
       korytka (M5 z nakrętką). Korytko poziomo ±1 mm (poziomica), bo łańcuch X leży na nim odcinkiem dolnym.
    4. Wspornik łańcucha X: płytka 40 × 94 z ścinka płyty R3 na płytce poziomej jarzma wózka X, dociśnięta 2 śrubami
       kątownika k2 jarzma (dłuższymi o grubość płytki – liczba i długość z modelu, BOM Z). Złącze ruchome łańcucha X
       językiem na płytce (2 × M4 + nakrętki samokontrujące), złącze stałe w środku korytka (X −19, 2 × M4).
    5. Wsporniki łańcucha Y z płaskownika 1,5" × 1/8" (R14), gięte 90° wg docs/08: ruchomy – pion na zewnętrznej
       ścianie prawej płyty wózka Y (2 × M5, nakrętki od środka płyty nad szyną), ramię pod odcinkiem górnym; stały –
       pion przy wewnętrznej ścianie prawej szyny Y (2 × M3 w rowku, nakrętki T R6b, 2 tulejki dystansowe 4 mm R10 z podkładkami M5),
       ramię na wierzchu odcinka dolnego. Odcinek dolny łańcucha Y leży na posadzce na zewnątrz ramy
       (X 420–460), poza stopkami narożnymi.
    6. Przewody: najpierw łańcuch X – frezarka 230 V, silnik Z, krańcówka Z, sonda (jedna warstwa, frezarka od
       przodu). W łańcuchu Y dwie warstwy: zewnętrzna (dalej od środka łuku) – frezarka, silnik Z, krańcówka Z,
       sonda, silnik X; wewnętrzna – krańcówki X, Y R, Y L (tak przewody omijają łby śrub języków złączy).
       Przewodów nie skręcać i nie wiązać ze sobą w łańcuchu; na obu końcach łańcucha przypiąć wiązkę opaską do
       wspornika (odciążenie), dalej po posadzce do własnych dławnic PG7 skrzynki (E8, jedna na przewód) i gniazda
       przekaźnika (frezarka). Przewód frezarki 230 V leży w łańcuchach obok E6 – przegroda w łańcuchu według oceny
       elektryka (NIEZWERYFIKOWANE, docs/12).
    7. Przejechać ręcznie (silniki bez zasilania) wszystkie 4 narożniki pola i Z od dołu do góry: łańcuch nie może
       trzeć o rurę belki, pręty M8, kółka ani stopki, a przewody nie mogą się naciągać przy złączach. Odcinek górny
       łańcucha X wisi bez podparcia do ~240 mm – jeśli opada na odcinek dolny tak, że trze, podeprzeć go
       (NIEZWERYFIKOWANE).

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
   na tej posadzce, wzorce S7 i S7b przyklejone). Odciąg włączony i otrząśnięty, przepływ zmierzony (T-P1).
2. START (K1), reset alarmu, bazowanie (`$H`).
3. Skan: podnieś Z → rozłóż sondę → program sondy → `wczytaj-log` → **dotyk podkładki odniesienia (zp_pod)**
   → punkty wejścia frezu (`wejscia`, docs/16 rozdz. 6) → schowaj sondę.
4. Przełącznik POMIAR → pomiar frezu (`zmierz_frez`) → przełącznik PRACA.
5. Półmaska P100; strefa 2 m. Plik z CAM **bez** mapy wysokości w ioSender. Weryfikacja mapy nie starsza niż
   60 min (`max_wiek_weryfikacji_min`) – po przerwie powtórzyć `weryfikacja-program` / `weryfikacja-sprawdz`.
6. Praca **sekcjami** z kontrolą wzorców na posadzce (`nadzor.sekcje`, docs/15 rozdz. 5): plik z CAM jest
   dzielony na sekcje, każda sekcja korygowana (`koryguj`) osobno. Wzorzec mierzy stopka sondy: rozłóż sondę
   na polecenie programu (program czeka `WYBIEG_FREZARKI_S` po M5; mimo to sprawdź wzrokiem, że frez stoi),
   po pomiarze schowaj – w raporcie musi wrócić `Pn:P`. STOP po poślizgu:
   balast i stopki, `$H`, nowe G54, skan, podkładka; frezu nie mierzy się ponownie.
7. Wymiana frezu: STOP → wymiana → START → POMIAR → `zmierz_frez` → PRACA. Mapa zostaje.
8. Po zadaniu: pomiar głębokości w 4 punktach, sprzątanie odkurzaczem M (docs/17).
