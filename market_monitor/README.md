# Monitor rynku i papierowy trading

Własny monitor rynku w Pythonie z bazą danych SQLite (`market_monitor/store/market.db`).
Pobiera notowania z Yahoo Finance (yfinance), skanuje GPW i USA, wylicza plan wejścia według strategii
wybicia z zakresu otwarcia (ORB + VWAP) i mechanicznie rozlicza papierowe zlecenia na świecach 5-minutowych.

To narzędzie do nauki i papierowego treningu, a nie porada inwestycyjna. Nie wysyła prawdziwych zleceń.

## Komendy

```bash
python -m market_monitor init                 # baza + domyślna lista obserwowanych (GPW i USA)
python -m market_monitor scan --market GPW    # ranking: trend, momentum, RSI, wolumen względny, SEPA, płynność
python -m market_monitor scan --market US
python -m market_monitor filter               # filtr indeksów: WIG20 i QQQ (spadek > 1,5% blokuje nowe pozycje)
python -m market_monitor plan DOCU S --or 15  # plan ORB: wejście, stop, cele, liczba akcji
python -m market_monitor place DOCU S --or 15 # plan + zlecenie dla najsilniejszego kandydata (z limitami ryzyka)
python -m market_monitor status               # otwarte pozycje i wynik niezrealizowany
python -m market_monitor settle               # rozliczenie zakończonych zleceń, zapis do księgi
python -m market_monitor report               # saldo i historia zleceń
python -m market_monitor watch XYZ.WA --note "powód"   # dodanie spółki do listy obserwowanych
python -m market_monitor ingest-json plik.json         # import surowego JSON z Yahoo chart API
```

## Zasady (stałe w kodzie)

| Parametr | Wartość |
|---|---|
| Kapitał startowy | 10 000 zł |
| Ryzyko na transakcję | 100 zł |
| Dzienny limit straty | 200 zł |
| Transakcje dziennie | maks. 2 |
| Filtr indeksu | WIG20 / QQQ spada o więcej niż 1,5% → brak nowych pozycji na kupno |
| Stop | bliższy z: dołek zakresu otwarcia, VWAP; nie bliżej niż 0,4% |
| Cele | połowa przy 1R (potem stop na cenę wejścia), reszta przy 2R |
| Wyjście czasowe | 15 minut przed końcem sesji |
| Koszty | GPW 0,39% (min. 5 zł); USA 0,1% w każdą stronę + 0,02 USD poślizgu na akcję |
| Konflikt w świecy | stop i cel w tej samej świecy → liczymy stop |

## Tabele bazy

`bars` (świece), `watchlist`, `scans` (wyniki skanera), `signals` (plany ORB), `orders`, `fills`,
`ledger` (księga salda w PLN), `news`.

## Instalacja

```bash
pip install -r market_monitor/requirements.txt
```

## Testy

```bash
python -m pytest market_monitor/tests -q
```
