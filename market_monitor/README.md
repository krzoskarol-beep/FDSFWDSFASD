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
