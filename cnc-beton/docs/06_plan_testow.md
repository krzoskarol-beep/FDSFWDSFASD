# 06. Plan testów – co już sprawdzono, co musi sprawdzić sprzęt

## Stan

| zakres | wynik | status |
|---|---|---|
| obliczenia mechaniczne (docs/02) | ugięcia, momenty, przyczepność policzone dla wariantów A/B/C | **obliczenia – NIE pomiar** |
| moduł autolevel, weryfikacja, nadzór – testy (`pytest tests/`) | 123 testy przechodzą | **symulacja – NIE pomiar** |
| niezależna weryfikacja (docs/09) | pełny łańcuch, bryły sztywne, MES, Monte Carlo; F_dop 28 N (B = 30 N: X poza 0,5 mm o 0,03) | **obliczenia – NIE pomiar** |
| nadzór pracy (docs/10, docs/11) | 11 scenariuszy na wirtualnym grblHAL | **symulacja** |
| symulacja przebiegu (docs/07) | błąd głębokości ≤ 0,005 mm (płaska/pochylona, model bez ugięć) | **symulacja** |
| kontrola kolizji modelu (cad/out/kolizje.md) | brak kolizji w 10 skrajnych położeniach | **model uproszczony** |
| wszystko poniżej (T-…) | – | **nie wykonano – brak maszyny** |

## Testy fizyczne – kolejność

Każdy test ma kryterium; niespełnione kryterium blokuje kolejne kroki.

| id | co | jak | kryterium |
|---|---|---|---|
| **T-F1** | siły i moc skrawania | frezarka w obejmie na sztywnym stojaku nad płytą betonową na wadze/z wagą hakową; przejazdy 0,3 / 0,5 mm, posuw 300/600 mm/min; watomierz (Kill-A-Watt) na zasilaniu | Fxy ≤ 30 N i moc ≤ 300 W przy 0,5 mm/600 – inaczej zmniejszyć przejazd (warianty z docs/02) |
| **T-B1** | tarcie ramy o posadzkę | rama + balast, ciągnięcie wagą hakową w X i Y na posadzce czystej i zapylonej | μ ≥ 0,35 (zapylona); siła poślizgu ≥ siła utknięcia silników Y |
| **T-E1** | E-stop | wciśnięcie w ruchu: stop osi + zanik napięcia na przekaźniku (lampka w gnieździe zamiast frezarki) | oba w < 0,5 s |
| **T-E2** | stany sondy | `?` w konsoli: schowana → `Pn:P`; rozłożona → brak P; wciśnięty trzpień → P | 3/3 |
| **T-E3** | blokada sondy | (a) plik z `koryguj` uruchomiony przy rozłożonej sondzie → ALARM 4 zaraz po podniesieniu Z; (b) `M3` ręcznie przy rozłożonej sondzie → lampka w gnieździe przekaźnika **nie** świeci | (a) i (b) |
| **T-M1** | sztywność na końcu frezu | czujnik zegarowy na końcu frezu (podstawa magnetyczna na posadzce), siła 30 N wagą hakową w X, Y, Z; osobno czujnik na wózku X i na szynie Y, żeby rozdzielić składniki łańcucha | przewidywane (docs/09): X 0,49, Y 0,38, Z 0,27 mm. Ugięcie + ½ luzu (T-M3) ≤ 0,50 mm w X/Y, ≤ 0,30 mm w Z. Zmierzone sztywności → `weryfikacja.py` (ZAL) → nowe F_dop. Jeśli X > 0,45 – U2 (stopki środkowe); Y lub Z za duże – U1 (tor 2080) |
| **T-M2** | belka i szyny Y | jw., wózek X w środku belki, siła 30 N w Y (czujnik na belce) i w X (czujnik na środku szyny Y) | belka ≤ 0,10 mm; szyna Y bocznie przewidywana 0,20 mm – jeśli > 0,25, U2 |
| **T-M3** | luz | czujnik, ruch +1/−1 mm każdej osi | ≤ 0,10 mm |
| **T-M4** | moment / prąd | waga hakowa na bramie: (a) powolny ruch Y, (b) **postój** (silniki trzymają) – siła utknięcia przy `$141` = 350 mA | (a) i (b) 60–95 N, obie < 0,8 × siła poślizgu z T-B1 (docs/09 rozdz. 4) |
| **T-K1** | prześwity par ruchomych (`cad/out/kolizje_blender.md`, lista UWAGA) | po złożeniu bramy, silniki odłączone, ruch ręczny do granic okna; szczelinomierz: poprzeczka tylna – płyty wózka Y przy Y max (model 1,2 mm), płyta narożna tylna – płyta wózka Y (1,4), KP08 tylne – płyta wózka Y (3,9), osłona – poprzeczka przednia przy Y min (2,0) | ≥ 1 mm wszędzie; mniej → zmniejszyć skok Y (`$131`) o brak + 1 mm – pole potrzebuje Y do 222, okno kończy się na 232, więc do 9 mm zapasu |
| **T-S1** | powtarzalność sondy | 30× ten sam punkt; 10× rozłóż–schowaj | σ ≤ 0,01 mm; rozrzut ≤ 0,03 mm |
| **T-S2** | offset XY sondy | metoda krawędzi bloku 1-2-3 (docs/04 D.4) | powtarzalność dx, dy ≤ 0,2 mm |
| **T-P1** | odciąg | przepływ na króćcu na starcie i po 20 min; obserwacja pyłu latarką | ≥ 90 CFM, spadek ≤ 30 %, brak widocznego pyłu spod szczotki |
| **T-N1** | kalibracja nadzoru | watomierz/przekładnik 10 Hz: bieg jałowy (P_jałowy), przejazd B w płycie chodnikowej → η i u z dziennika (`nadzor.analiza`) | u w zakresie 2–25 J/mm³; siła z mocy vs T-F1 w ±30 % |
| **T-N2** | reguły nadzoru na sprzęcie | lampka zamiast frezarki: `--bez-czujnika`, ręczne opuszczenie sondy → `!`; potem przejazdy B z czujnikiem (docs/10 rozdz. 7) | wstrzymanie < 0,5 s; nadpisanie jak S3 (docs/11) |
| **T-N3** | wzorzec poślizgu ramy | kostka ze skosami 45° przyklejona do posadzki; 10× pomiar bez ruchu ramy; rama przesunięta o 0,5 mm (czujnik zegarowy) | rozrzut ≤ 0,03 mm; przesunięcie odczytane ±0,05 mm |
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
