# Monitor rynku i papierowy trading

Własny monitor rynku w Pythonie z bazą danych SQLite (`market_monitor/store/market.db`).
Pobiera notowania z Yahoo Finance (yfinance), skanuje GPW i USA, wylicza plan wejścia według strategii
wybicia z zakresu otwarcia (ORB + VWAP) i mechanicznie rozlicza papierowe zlecenia na świecach 5-minutowych.

To narzędzie do nauki i papierowego treningu (seria transakcji, nie pojedynczy wynik), a nie porada inwestycyjna.
Nie wysyła prawdziwych zleceń i nie trzyma kluczy do brokera.

## Komendy

```bash
python -m market_monitor init                 # baza + domyślna lista obserwowanych (GPW i USA)
python -m market_monitor scan --market GPW    # ranking: trend, momentum, RSI, wolumen względny, SEPA, płynność
python -m market_monitor scan --market US
python -m market_monitor filter               # filtr indeksów: WIG20 i QQQ (spadek ≥ 1,5% blokuje nowe pozycje)
python -m market_monitor plan DOCU S --or 15  # plan ORB: wejście, stop, cele, liczba akcji
python -m market_monitor place DOCU S --or 15 # plan + zlecenie dla najsilniejszego kandydata (z limitami ryzyka)
python -m market_monitor status               # otwarte pozycje i wynik niezrealizowany (USD po bieżącym kursie)
python -m market_monitor settle               # rozliczenie zakończonych zleceń; USD po kursie z dnia wyjścia
python -m market_monitor report               # saldo, historia zleceń, R i ocena zasad
python -m market_monitor stats                # seria: trafność, R, oczekiwana wartość, obsunięcie, bloki po 20
python -m market_monitor journal 12 --rules tak --emotion spokoj --note "trzymam plan"
python -m market_monitor journal 12 --rules nie --mistake "przesunąłem stop"
python -m market_monitor journal --list
python -m market_monitor journal --export     # dopisuje sekcję do paper-trading/dziennik.md
python -m market_monitor backtest DOCU S --days 59 --or 15   # ORB na świecach 5m, te same zasady, bez zapisu zleceń
python -m market_monitor compare DOCU S PKO.WA --days 59    # warianty filtrów ORB: próba i sprawdzian
python -m market_monitor resume               # ręczne wznowienie po zadziałaniu wyłącznika bezpieczeństwa
python -m market_monitor swing-backtest --zapisz paper-trading/swing-backtest.json   # swing na świecach dziennych od 2016
python -m market_monitor swing-run            # papierowy swing: rozlicza zakończone sesje, kupno na następnym otwarciu
python -m market_monitor swing-status         # portfel swing: pozycje, stopy, kolejka, wyłącznik
python -m market_monitor learn                # uczenie raz w tygodniu: warianty (z progiem zmiany) i ryzyko z wyników
python -m market_monitor predict              # ranking spółek na 20 sesji, zapis i rozliczanie prognoz
python -m market_monitor predict --portfel    # to samo + papierowy portfel prognoz (piątka, wymiana co 20 sesji)
python -m market_monitor panel                # paper-trading/panel.html: trzy pule, prognozy, uczenie, backtest swing
python -m market_monitor weekly               # raport markdown bieżącego tygodnia (czas warszawski)
python -m market_monitor weekly --week 2026-W50 --output paper-trading/raport-2026-W50.md
python -m market_monitor watch XYZ.WA --note "powód"   # dodanie spółki do listy obserwowanych
python -m market_monitor ingest-json plik.json         # import surowego JSON z Yahoo chart API
```

`plan` i `place` przyjmują `--bez-wynikow`, gdy świadomie pomijasz filtr dat wyników (ETF albo pusta odpowiedź Yahoo).
Filtr indeksu zostaje włączony.

## Zasady (stałe w kodzie)

| Parametr | Wartość |
|---|---|
| Kapitał startowy | 10 000 zł |
| Ryzyko na transakcję | 100 zł pełnej straty na stopie: poślizg i prowizja obu stron, po kursie z wejścia |
| Dzienny limit straty | 200 zł (zrealizowane) |
| Transakcje dziennie | maks. 2 zlecenia pierwotne (data UTC, jak w księdze) |
| Filtr indeksu | WIG20 / QQQ: zmiana ≤ −1,5% blokuje nowe pozycje. Brak danych też blokuje. Weekend bez świecy jest neutralny; dzień roboczy bez dzisiejszej świecy blokuje |
| Filtr wyników | dzień publikacji i poprzedni dzień roboczy (wyniki w poniedziałek blokują też piątek). Brak kalendarza z Yahoo → blokada |
| Stop | bliższy z: dołek zakresu otwarcia, VWAP; nie bliżej niż minimum rynku: USA 0,4%, GPW 1,5% ceny (na GPW sama prowizja wejścia i wyjścia to ok. 0,78%) |
| Filtr kosztów | plan odrzucony, gdy sprzedaż całej pozycji na pierwszym celu daje po kosztach mniej niż 0,25 R |
| Cele | połowa przy 1R ceny, potem stop na próg rentowności (koszty obiegu na sztukę); reszta przy 2R. Poślizg także na celach. Gdy próg rentowności wypadłby nad ceną sprzedaży połowy, stop zostaje na cenie wejścia. Stop nigdy nie idzie w dół |
| Wyjście czasowe | 15 minut przed końcem sesji, z poślizgiem |
| Kurs USD/PLN | wielkość pozycji: kurs z wejścia. Wynik zrealizowany: kurs z dnia wyjścia. Gdy brak kursu wyjścia — kurs z wejścia i komunikat. Zapas przy braku kursu wejścia: 4,12 |
| R w statystyce | wynik w zł po kursie wyjścia / zaplanowane 1R w zł po kursie wejścia. Zapis przy zamknięciu |
| Koszty | GPW 0,39% (min. 5 zł); USA 0,1% w każdą stronę + 0,02 USD poślizgu na akcję, na wejściu, stopie, celach i wyjściu czasowym |
| Konflikt w świecy | stop i cel w tej samej świecy → liczymy stop |

Cele 1R i 2R są liczone od odległości ceny (wejście minus stop), bez doliczania prowizji do samego zasięgu.
Wielkość pozycji jest liczona osobno, tak aby pełna strata na stopie bez luki zmieściła się w 100 zł.
Luka (otwarcie świecy za stopem) może przekroczyć 1R — symulator bierze wtedy gorszą cenę.

## Statystyki serii

`stats` i backtest drukują:

- trafność (wygrane / wszystkie zamknięcia; zera są w mianowniku),
- średni zysk i średnią stratę w R,
- oczekiwaną wartość w R (średnia zapisanych R) i w złotych,
- profit factor (zysk brutto / strata brutto),
- maksymalne obsunięcie kapitału od 10 000 zł,
- najdłuższą serię strat,
- kolejne bloki po 20 transakcji oraz okno ostatnich 20, gdy nie pokrywa się z pełnym blokiem,
- oczekiwaną wartość osobno dla transakcji z przestrzeganymi i złamanymi zasadami.

Seria krótsza niż 20 transakcji nie dostaje osobnego bloku.

Dziennik (`journal`) trzyma przy zleceniu: zasady tak/nie, emocję, etykietę błędu i notatkę.
`journal --export` wstawia tabelę między znacznikami `MARKET_MONITOR_JOURNAL` w `paper-trading/dziennik.md`
i przy kolejnym uruchomieniu podmienia tylko ten blok.

Raport tygodniowy (`weekly`) zapisuje saldo na początek i koniec tygodnia, tabelę transakcji,
statystyki tego tygodnia i listę złamanych zasad. Tydzień liczy się od poniedziałku do niedzieli,
a data zamknięcia jest w czasie warszawskim.

## Backtest

`backtest` bierze świece 5-minutowe (Yahoo: około 60 dni; komenda prosi o najwyżej 59, żeby nie stanąć na granicy okna).
Na każdą sesję rynku składa jedno najlepsze zlecenie ORB, tym samym symulatorem i tymi samymi limitami
(100 zł, 200 zł dziennie, 2 zlecenia na dobę UTC, filtr indeksu, filtr wyników).
GPW jest rozliczane rano, USA po południu. Wynik w złotych używa kursu z dnia wyjścia.
Zlecenia backtestu nie wchodzą do księgi. Pobrane świece zostają w bazie, tak jak po `fetch`.
Brak świec indeksu albo dat wyników pomija wejście i pisze dlaczego.

## Aktywne rynki

`rules.ACTIVE_MARKETS = ("US",)`: od 7.12.2026 nowe pozycje we wszystkich strategiach tylko w USA (decyzja użytkownika).
`place` odrzuca spółki z innych rynków, `swing-run` anuluje ich zlecenia kupna przed otwarciem, a otwarte pozycje
z innych rynków rozlicza do wyjścia. `scan` i `filter` bez argumentów biorą tylko aktywne rynki.

## Filtry sygnału i wyłącznik bezpieczeństwa

`plan` i `place` używają wariantu `rules.ACTIVE_VARIANT` (obecnie „ORB30 rynek+siła”: zakres otwarcia 30 minut,
indeks nad VWAP — dla WIG20 bez wolumenu nad średnią ceną sesji — i spółka silniejsza od indeksu o ≥ 0,5 pkt proc.).
`--wariant brak` wyłącza filtry. `compare` liczy stałą listę wariantów na pierwszej połowie sesji (próba) i sprawdza
na drugiej (sprawdzian); wariant wybiera się tylko na próbie.

Wyłącznik bezpieczeństwa blokuje nowe zlecenia, gdy obsunięcie kapitału sięga 8% albo jest 6 strat z rzędu.
Wznowienie tylko ręcznie (`resume`); potem liczy się historia od chwili wznowienia.

## Swing na świecach dziennych

`swing-backtest` testuje drugą strategię na latach historii (dane skorygowane o dywidendy i splity, pamięć podręczna
w `store/cache/`, poza repozytorium): szablon trendu SEPA ≥ 6/7, zamknięcie nad szczytem 20 sesji, wejście na
następnym otwarciu, stop 2 × ATR, stop kroczący 3 × ATR, wyjście pod SMA50, 1% kapitału ryzyka, maks. 5 pozycji,
maks. 25% kapitału w spółce, te same koszty i kurs USD/PLN co w handlu dziennym. Próba do 2022-12-30, sprawdzian po.

Punkty odniesienia: SPY w PLN oraz **te same spółki kupione po równo**. Ten drugi jest uczciwszy, bo lista spółek
to dzisiejsza lista obserwowanych (zawyżenie z doboru dzisiejszych wygranych dotyczy obu).

### Swing w papierowym handlu

Osobna pula 10 000 zł (`swing_trades`, `swing_equity`, `swing_events`, stan w `settings.swing_state`).
`swing-run` używa tego samego silnika (`SwingEngine.step`) co backtest — test sprawdza, że przebiegi dzień po dniu
dają identyczne transakcje. Różnica jest jedna: każda decyzja ma znacznik czasu i działa tylko na sesji, która
zaczęła się później. Sygnał powstaje wyłącznie ze świecy, po której następna sesja jeszcze się nie zaczęła; jeśli
uruchomienie się spóźni, sygnał przepada zamiast być wpisany wstecz. Przy zaległych sesjach stop podniesiony w tym
samym przebiegu obowiązuje dopiero od następnej sesji. Ceny są surowe (bez korekty o dywidendy).
Wyłącznik swing: obsunięcie ≥ 15% albo 8 strat z rzędu.

## Uczenie (`learn`)

Raz w tygodniu (komenda pilnuje odstępu 6 dni; `--force` wymusza):

| Co | Jak | Próg |
|---|---|---|
| Wariant swing | ostatnie 3 lata do wczoraj, wszystkie warianty z `SWING_VARIANTS`, miara CAGR / obsunięcie | zmiana tylko, gdy nowy ≥ 1,15 × obecny i ≥ 30 transakcji |
| Wariant ORB | ostatnie ~59 dni świec 5m, warianty z `filters.VARIANTS`, oczekiwana wartość w R | zmiana tylko, gdy nowy lepszy o ≥ 0,05 R i ≥ 15 transakcji |
| Ryzyko (obie pule) | ostatnie 20 zamkniętych transakcji do przodu | średnio < −0,25 R → połowa ryzyka; < 10 transakcji → pełne ryzyko |

Gra jednodniowa jest wstrzymywana (`settings.orb_enabled = 0`), gdy każdy wariant z min. 15 transakcjami ma
EV < −0,10 R; wraca, gdy któryś osiągnie EV ≥ 0. `place` przy wstrzymaniu nic nie otwiera.

Każda decyzja (także „bez zmian”) trafia do `learning_log` z liczbami. Reguł wejścia, stopów i limitów system
nie zmienia sam. Wybór ORB pomija filtr dat wyników (ETF-y nie mają kalendarza), handel go stosuje.

## Prognozy (`predict`)

Pytanie prognozy: która spółka z listy w ciągu 20 sesji wypadnie lepiej niż średnia listy (nie: czy rynek wzrośnie).
Dwie metody: momentum 12-1 (zwrot z 12 miesięcy bez ostatniego) oraz model `HistGradientBoostingRegressor`
na 23 cechach (zwroty, odległość od szczytu, szablon trendu, zmienność, RSI, wolumen, rangi w przekroju dnia,
trend SPY). Cechy z dnia t używają tylko danych do t (test sprawdza to na przyciętych danych).

Ocena walk-forward (`predict.walk_forward`): model uczony od nowa co miesiąc wyłącznie na przeszłości, z przerwą
35 dni między końcem treningu a prognozą. IC liczony na nienakładających się datach (co 4 tygodnie).
Wynik z 7.12.2026 (62 spółki):

| | IC 2019–2022 | IC 2023–2026 |
|---|---|---|
| model | +0,043 (t 1,36) | −0,006 (t −0,17) |
| momentum 12-1 | +0,064 (t 1,67) | +0,036 (t 1,24) |

Model nie przewiduje na danych spoza próby, więc aktywną metodą jest momentum. `learn` co tydzień liczy
walk-forward z ostatnich 3 lat; model zastępuje momentum tylko przy IC wyższym o ≥ 0,01 i t ≥ 2.
Każda prognoza trafia do `predictions`, a po 20 sesjach jest rozliczana w `prediction_scores` (IC na żywo
i przewaga piątki nad średnią listy). Lista spółek jest dzisiejsza, więc historyczne wyniki momentum są zawyżone.

Portfel prognoz (`--portfel`, osobna pula 10 000 zł, tabele `forecast_*`): co 20 sesji kupno po równo pięciu
najwyżej ocenionych na następnym otwarciu, sprzedaż tych, które wypadły z piątki. Decyzja zapada tylko wtedy,
gdy następna sesja jeszcze się nie zaczęła.

## Tabele bazy

`bars` (świece), `watchlist`, `scans` (wyniki skanera), `signals` (plany ORB), `orders`
(z `risk_pln`, `r_multiple`, `exit_fx`), `fills`, `ledger` (księga salda w PLN), `journal`, `news`.

Starsza baza dostaje brakujące kolumny przy pierwszym uruchomieniu.

## Instalacja

```bash
pip install -r market_monitor/requirements.txt
```

## Testy

```bash
python -m pytest market_monitor/tests -q
```

Testy nie wychodzą do sieci: notowania, kurs i daty wyników są podstawiane albo liczone z fixture.
