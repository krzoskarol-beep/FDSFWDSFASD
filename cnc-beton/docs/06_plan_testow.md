# 06. Plan testów – co już sprawdzono, co musi sprawdzić sprzęt

## Stan

Kolejność etapów, progi, zatwierdzający i blokady: **docs/14** (odbiór fizyczny). Ten plik opisuje pojedyncze testy.

| zakres | wynik | status |
|---|---|---|
| obliczenia mechaniczne (docs/02) | ugięcia, momenty, przyczepność, opadanie Z (przeciwwaga: 0,040 mm najgorzej) | **obliczenia – NIE pomiar** |
| niezależna weryfikacja (docs/09) | baza = tor X 2080 + stopki środkowe: F_dop 42,4 N z dokładności, do pracy 39,0 N (½ siły ruszenia ramy obrotem; typowe 43,2 N → posuw ≤ 542 mm/min); Monte Carlo XY 72 %, 79 % z ograniczeniem posuwu | **obliczenia – NIE pomiar** |
| testy programowe (`pytest tests/`) | beton 213, drewno 78; pokrycie kodu beton 94 % (próg w CI 90 %) | **symulacja i logika – NIE pomiar** |
| nadzór pracy (docs/10, docs/11), sekcje z kontrolą poślizgu (docs/15) | wirtualny grblHAL | **symulacja** |
| czujnik długości frezu (docs/16) | logika pomiaru, przerwania, kalibracja, sesja | **symulacja – czujnik nie zbudowany** |
| kolizje: model uproszczony (`cad/out/kolizje.md`), akcesoria (`kolizje_akcesoria.md`), model 1:1 (`docs/12`), ruch w Blenderze (`kolizje_blender*.md`) | brak kolizji; prześwity 1–2 mm do sprawdzenia przy montażu (T-K1) | **model – NIE pomiar** |
| BOM i ceny (`bom/BOM.md`, `bom/sprawdz_ceny.py`) | ceny sprawdzone osobno od szacunków; historia cen | **ceny ze sklepów – nie kupiono** |
| wszystko poniżej (T-…) | – | **NIEZWERYFIKOWANE – brak maszyny** |

## Testy fizyczne – kolejność

Każdy test ma kryterium; niespełnione kryterium blokuje kolejne kroki.

| id | co | jak | kryterium |
|---|---|---|---|
| **T-F1** | siły i moc skrawania | frezarka w obejmie na sztywnym stojaku nad płytą betonową na wadze/z wagą hakową; przejazdy 0,3 / 0,5 mm, posuw 300/600 mm/min; watomierz (Kill-A-Watt) na zasilaniu | Fxy ≤ 30 N i moc ≤ 300 W przy 0,5 mm/600 – inaczej zmniejszyć przejazd (warianty z docs/02) |
| **T-B1** | tarcie ramy o posadzkę | plan w docs/15 rozdz. 4a: balast docelowy, czysta i zapylona (20 g/m²), ±X i ±Y, 5 prób, początek poślizgu z czujnika zegarowego na osobnym ciężarku | F_poślizgu (zapylona, min z kierunków, średnia − 2σ) ≥ **106 N**; **próba obrotowa** (siła przy frezie w narożniku pola, docs/15 rozdz. 4a) ≥ **78 N**; siła utknięcia Y (T-M4) < 0,8 × F_poślizgu |
| **T-E1** | E-stop i STOP | wciśnięcie w ruchu (lampka w gnieździe E3 zamiast frezarki); osobno kanał 1 (K1) i kanał 2 (wejście grblHAL) – odpięcie jednego kanału | lampka gaśnie i ruch staje < 0,5 s; po zwolnieniu nic nie rusza bez START i resetu; każdy kanał osobno wyłącza swoją część (docs/13 rozdz. 4) |
| **T-E2** | stany sondy | `?` w konsoli: schowana → `Pn:P`; rozłożona → brak P; wciśnięty trzpień → P | 3/3 |
| **T-E3** | blokada sondy | (a) plik z `koryguj` uruchomiony przy rozłożonej sondzie → ALARM 4 zaraz po podniesieniu Z; (b) `M3` ręcznie przy rozłożonej sondzie → lampka w gnieździe przekaźnika **nie** świeci | (a) i (b) |
| **T-M1** | sztywność na końcu frezu | czujnik zegarowy na końcu frezu (podstawa magnetyczna na posadzce), siła 30 N wagą hakową w X, Y, Z; osobno czujnik na wózku X i na szynie Y, żeby rozdzielić składniki łańcucha. Konstrukcja bazowa: tor X 2080 + 2 stopki środkowe | przewidywane (docs/09, baza). Ugięcie + ½ luzu (T-M3) ≤ 0,50 mm w X/Y, ≤ 0,30 mm w Z. Zmierzone sztywności → `weryfikacja.py` (ZAL) → nowe F_dop; posuw ograniczyć do wyniku |
| **T-M2** | belka i szyny Y | jw., wózek X w środku belki, siła 30 N w Y (czujnik na belce) i w X (czujnik na środku szyny Y) | belka ≤ 0,10 mm; szyna Y bocznie przewidywana 0,20 mm – jeśli > 0,25, U2 |
| **T-M3** | luz | czujnik, ruch +1/−1 mm każdej osi | ≤ 0,10 mm |
| **T-M4** | moment / prąd | waga hakowa na bramie: (a) powolny ruch Y, (b) **postój** (silniki trzymają) – siła utknięcia przy `$141` = 350 mA | (a) i (b) 60–95 N, obie < 0,8 × siła poślizgu z T-B1 (docs/09 rozdz. 4) |
| **T-K1** | prześwity par ruchomych (`cad/out/kolizje_blender_1do1.md`, `kolizje_akcesoria.md`, `kolizje.md`) | po złożeniu bramy, silniki odłączone, ruch ręczny do granic okna; szczelinomierz na parach z list prześwitów w raportach (styki zamierzone: `cad/model.py` STYKI): poprzeczka tylna – płyty wózka Y przy Y max, płyta narożna – płyta wózka Y, KP08 – płyta wózka Y, osłona – poprzeczka przednia przy Y min, czujnik długości – frez przy skanie −X; złączne mijające szyny i tor (model 1:1 w ruchu, 1,10–1,48 mm: łby R6 kątownika nakrętki Y – szyna Y, łby N10 płyty wózka X – tor X, łby N1 płyty wózka Y – wspornik stopki, nakrętki N4 – śruba X/Y) | pary z prześwitem ≥ 2 mm w modelu: zmierzone ≥ 2 mm (LUZ_MIN); mniej przy Y max/min → zmniejszyć skok Y (`$131`) o brak + 1 mm i powtórzyć. Pary UWAGA z modelu 1:1 (1,10–1,48 mm): zmierzone ≥ 1,0 mm na całym skoku; mniej → krótsza śruba / łeb niski ISO 7380 i ponowny model 1:1 |
| **T-S1** | powtarzalność sondy | 30× ten sam punkt; 10× rozłóż–schowaj | σ ≤ 0,01 mm; rozrzut ≤ 0,03 mm |
| **T-S2** | offset XY sondy | metoda krawędzi bloku 1-2-3 (docs/04 D.4) | powtarzalność dx, dy ≤ 0,2 mm |
| **T-P1** | odciąg | przepływ na króćcu na starcie i po 20 min; obserwacja pyłu latarką | ≥ 90 CFM, spadek ≤ 30 %, brak widocznego pyłu spod szczotki |
| **T-N1** | kalibracja nadzoru | watomierz/przekładnik 10 Hz: bieg jałowy (P_jałowy), przejazd B w płycie chodnikowej → η i u z dziennika (`nadzor.analiza`) | u w zakresie 2–25 J/mm³; siła z mocy vs T-F1 w ±30 % |
| **T-N2** | reguły nadzoru na sprzęcie | lampka zamiast frezarki: `--bez-czujnika`, ręczne opuszczenie sondy → `!`; potem przejazdy B z czujnikiem (docs/10 rozdz. 7) | wstrzymanie < 0,5 s; nadpisanie jak S3 (docs/11) |
| **T-N3** | wzorzec poślizgu ramy | kostka ze skosami 45° przyklejona do posadzki; 10× pomiar bez ruchu ramy; rama przesunięta o 0,5 mm (czujnik zegarowy) | rozrzut ≤ 0,03 mm; przesunięcie odczytane ±0,05 mm |
| **T-E4** | zgrzany K1 (symulacja: zworka na biegunach 1-2 w obwodzie lampki) | STOP, potem START | styk lustrzany 21-22 nie pozwala na START |
| **T-E5** | blokada odciągu | (a) START przy wyłączonym odciągu; (b) wyłączenie odciągu w pracy | (a) K1 nie załącza; (b) K1 odpada, lampka gaśnie, ruch staje |
| **T-E6** | zanik i powrót sieci, awaria 24 V | Q1 OFF/ON w ruchu; odłączenie wyjścia PS1 | nic nie rusza samo po powrocie; grblHAL w alarmie; oś Z stoi (T-Z1) |
| **T-E7** | odłączenie komputera | wyjęcie USB w ruchu (lampka zamiast frezarki) | ruch staje po opróżnieniu bufora; zapisać, czy wyjście wrzeciona zostaje załączone – ocena specjalisty (docs/13 rozdz. 6) |
| **T-E8** | wejścia pomocnicze GPIO26/27 | 100 przełączeń BL NO i SA1-B, odczyt `M66 P0 L0` / `M66 P1 L0` i pola `\|In:` w raporcie `?` | 100/100 poprawnych stanów, brak drgań styków w odczycie |
| **T-E9** | wybieg frezarki po M5 | stoper od `M5` (E3 odcina gniazdo) do zatrzymania frezu, 3 próby przy 25 000 obr/min, frez Ø6 | `parametry.WYBIEG_FREZARKI_S` ≥ 1,5 × najdłuższy wynik (dziś 10 s – założenie, NIEZWERYFIKOWANE); nadzór czeka tyle po każdej sekcji przed poleceniem „ROZŁÓŻ sondę” |
| **T-Z1** | opadanie Z | wyważenie przeciwwagi (docs/04 D.7), zegar na wózku Z, odcięcie sieci 10× i E-stop 10× | ≤ 0,1 mm (obliczone 0,040 mm najgorzej) |
| **T-L1** | czujnik długości – powtarzalność i kalibracja | 30 pomiarów tego samego frezu; kalibracja D 2× (docs/16 rozdz. 4); oz z czujnika vs metoda dotykowa | σ ≤ 0,005 mm; D zgodne ≤ 0,02 mm; oz zgodne ±0,05 mm |
| **T-L2** | czujnik długości – usterki | 8 usterek z docs/16 rozdz. 5 wywołanych fizycznie | 8/8 właściwy kod przerwania, frez na z_bezp, frezarka nie ruszyła |
| **T-P2** | pył respirabilny | pompka osobista + cyklon, analiza XRD/FTIR w laboratorium (docs/14 rozdz. 4) | wynik ≤ NDS (0,1 mg/m³ RCS, 8 h); brak widocznego pyłu **nie jest** kryterium |
| **T-G4** | powtarzalność po przestawieniu ramy | ta sama płyta, rama zdjęta i postawiona ponownie, pełne ustawienie (docs/04 E), ten sam plik | różnica średniej głębokości ≤ 0,15 mm; geometria ≤ 0,50 mm; czas ustawienia ≤ 30 min |
| **T-G5** | kilka płyt, wymiana frezu | 3 płyty tym samym frezem, potem wymiana frezu (tylko `zmierz_frez`) i czwarta płyta | kryteria T-G2 na każdej; różnica średniej głębokości po wymianie ≤ 0,10 mm |
| **T-G1** | ruch bez frezarki | pisak na sprężynie w obejmie zamiast frezarki, papier na posadzce; skan, korekta, „grawer” napisu testowego | brak alarmów poza zamierzonymi, przejazdy nad mapą, przekątne prostokąta różnią się ≤ 0,5 mm |
| **T-G2** | grawer – płyta płaska | płyta chodnikowa 40×40 cm na posadzce; napis z `autolevel.sim.zadanie_tekstowe` przeskalowany do płyty, 0,8 mm w 2 przejazdach + wykańczający 0,1 mm | pomiar niżej |
| **T-G3** | grawer – płyta pochylona | ta sama płyta podłożona z jednej strony 4 mm (1 %), nowy skan, ten sam plik CAM | pomiar niżej |

## Tolerancje i metoda pomiaru głębokości (T-G2/T-G3)

- **Punkty**: na każdej literze 4 punkty dna (początek, środek dwóch kresek, koniec) + 4 na okręgu = 24 punkty
  na płytę, rozmieszczone wg szablonu nałożonego na płytę (te same miejsca na obu płytach).
- **Przyrząd**: mostek – stalowa linijka lub blok 1-2-3 położony w poprzek rowka na nienaruszonej
  powierzchni; głębokościomierz suwmiarki cyfrowej (rozdzielczość 0,01) opuszczony do dna;
  3 odczyty na punkt, średnia. Niepewność pomiaru szacowana ±0,05 mm (chropowatość dna).
- **Kryteria** (parametry.py):
  - |średnia głębokość T-G3 − średnia T-G2| ≤ **0,30 mm** (TOL_GLEBOKOSC) – korekta działa na pochyleniu;
  - max − min głębokości wzdłuż jednej litery ≤ **0,50 mm** (TOL_GLEBOKOSC_PP);
  - położenie w XY: odległość między charakterystycznymi punktami liter (suwmiarka) vs projekt ≤ **0,50 mm** (TOL_BOK).
- **Bez korekty** (kontrola): ten sam plik na płycie pochylonej z Z0 ustawionym w środku – symulacja
  przewiduje rowek od 0 do 3,4 mm (docs/07). Jeśli test fizyczny tego nie pokaże, coś jest nie tak z metodą pomiaru.
- Systematyczna różnica „zadane − zmierzone” na płycie płaskiej (przewidywana 0,02–0,18 mm płycej
  przez ugięcie w Z) → korekta głębokości w CAM, nie w module autolevel.

## Co pokazały testy programowe (bez maszyny)

Pełna lista w `tests/`; uruchomienie: `make testy`. Scenariusze przebiegu: płaska, pochylona 1 %/−0,5 %,
nierówna z garbem (zagęszczenie), garb między węzłami (ograniczenie), kamyk pod sondą, zacięta sonda,
schowana sonda przy programie sondy, rozłożona sonda przy frezowaniu, przestawiona rama (±0,3 mm),
inna powtarzalność rozłożenia, błąd kalibracji, szum sondy, import ioSender, CLI od skanu do pliku,
podwójna korekta, kody zabronione, cięcie poza mapą.

## Historia kryteriów

Każda zmiana progu po rozpoczęciu prób wymaga wpisu tutaj (data, kto, było → jest, uzasadnienie). Zmiana
**po** zobaczeniu wyniku, który progu nie spełnia, jest niedozwolona bez zgody zatwierdzającego etap (docs/14).

| data | kryterium | było | jest | uzasadnienie |
|---|---|---|---|---|
| 2026-12-03 | TOL_GLEBOKOSC / TOL_GLEBOKOSC_PP / TOL_BOK | – | 0,30 / 0,50 / 0,50 mm | pierwsze ustalenie (parametry.py) |
| 2026-12-04 | prąd Y `$141` | 470 mA | 350 mA | docs/09 rozdz. 4: siła przy postoju z momentu trzymającego przekraczała 0,8 × poślizg |
| 2026-12-05 | T-K1 prześwit płyta wózka Y – poprzeczka tylna | 1,2 mm („≥ 1 mm”) | ≥ 2 mm (LUZ_MIN) | przegląd W1: zapas z montażu i ugięcia ~1 mm |
| 2026-12-05 | konstrukcja bazowa w T-M1/T-M2 | U1/U2 jako opcje po teście | tor X 2080 + stopki środkowe w bazie | przegląd K1: baza nie mieściła się w tolerancji (F_dop 28 N < 30 N) |
| 2026-12-05 | T-B1 | μ ≥ 0,35 | F_poślizgu ≥ 106 N (min. z ±X/±Y, średnia − 2σ) | kryterium w sile, wprost z ówczesnego progu nadzoru f_stop = 84,8 N ≤ 0,8 × poślizg (docs/15) |
| 2026-12-06 | T-B1 próba obrotowa (nowa) | – | siła ruszenia przy frezie w narożniku pola ≥ 78 N | docs/09 rozdz. 4: rama rusza obrotem przy ok. 67 % siły z przesunięcia; próg nadzoru f_stop obniżony do 62,4 N = 0,8 × 78 N. Kryterium 106 N zostaje jako dolna granica μ |
| 2026-12-05 | T-Z1 (nowe) | – | opadanie ≤ 0,1 mm | przegląd W6 |
| 2026-12-05 | T-L1, T-L2, T-E4…T-E8, T-P2, T-G4, T-G5 (nowe) | – | jak w tabeli | zlecenie pkt 2, 4, 6 |
| 2026-12-07 | T-E9 (nowe) | – | `WYBIEG_FREZARKI_S` ≥ 1,5 × zmierzony wybieg | analiza docs/19 pkt 12 (N2): ręka przy sondzie 60 mm od wybiegającego frezu |
