# 06. Plan testów – co już sprawdzono, co musi sprawdzić sprzęt

## Stan

| zakres | wynik | status |
|---|---|---|
| obliczenia mechaniczne (docs/02) | ugięcia, momenty, przyczepność policzone dla wariantów A/B/C | **obliczenia – NIE pomiar** |
| moduł autolevel – testy jednostkowe i symulacja (`pytest tests/`) | 92 testy przechodzą | **symulacja – NIE pomiar** |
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
| **T-M1** | sztywność wózków/nakrętek | czujnik zegarowy na końcu frezu, siła 30 N wagą hakową w X, Y, Z | ugięcie ≤ 0,15 mm w X/Y, ≤ 0,10 mm w Z |
| **T-M2** | belka | jw., wózek X w środku belki, siła 30 N w Y | ≤ 0,10 mm |
| **T-M3** | luz | czujnik, ruch +1/−1 mm każdej osi | ≤ 0,10 mm |
| **T-M4** | moment / prąd | waga hakowa na bramie, powolny ruch Y – siła utknięcia przy ustawionym prądzie | 60–100 N (prąd Y), < siła poślizgu z T-B1 |
| **T-S1** | powtarzalność sondy | 30× ten sam punkt; 10× rozłóż–schowaj | σ ≤ 0,01 mm; rozrzut ≤ 0,03 mm |
| **T-S2** | offset XY sondy | metoda krawędzi bloku 1-2-3 (docs/04 D.4) | powtarzalność dx, dy ≤ 0,2 mm |
| **T-P1** | odciąg | przepływ na króćcu na starcie i po 20 min; obserwacja pyłu latarką | ≥ 90 CFM, spadek ≤ 30 %, brak widocznego pyłu spod szczotki |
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
