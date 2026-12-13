# Audyt końcowy PR #19 (`hardening/live-readiness-v1`) — 13.12.2026

Zakres: zmiany Karola z PR #19 i moje poprawki do 12 zadań z 13.12. To papierowy trening, nie porada inwestycyjna.
Nic nie zostało wysłane do brokera. Nie włączono trybu live ani wznowienia (`resume`).

## Werdykt

Wszystkie 12 zadań wykonane.

- **Testy lokalnie:** 403 zaliczone, 0 pominiętych, 0 oznaczonych jako oczekiwany błąd. To samo w środowisku jak w CI
  (`CI=true GITHUB_ACTIONS=true`) i bez zmiennych sesji Claude.
- **CI:** „Monitor rynku – testy” zielone na każdym moim commicie. Na wyjściowym commicie Karola (b3e9791) było
  czerwone.
- **Strategia trendu:** odrzucona przez bramkę. Handel zostaje wyłączony.
- **Scalenie:** po pozytywnej weryfikacji decyduje Karol.

## Zadania

| # | Zadanie | Stan | Dowód |
|---|---|---|---|
| 1 | Niezaliczony test bez osłabiania wymagań | zrobione | Test luki w `test_pro.py` dalej wymaga straty < −100. Teraz opisuje wprost pozycję już kupioną (`already_filled=True`) i dodatkowo sprawdza cenę wejścia oraz wyjście poniżej stopu. Nowy test: wejście po rynku czeka na otwarcie następnej świecy (e553ffc). |
| 2 | `already_filled` w CLI, bazie i symulatorze; zgodność ze starymi zapisami | zrobione | Trzy tryby w `broker.py`: 0 po rynku/kupno stop, 1 już kupione, 2 rekord sprzed migracji. Tryb 2 liczy dokładnie po staremu. Flaga `--wypelnione`. Błędne kombinacje są odrzucane, nie zgadywane. Na kopii prawdziwej bazy wyniki DOCU i S są identyczne przed i po zmianie (−25,84 i −27,91). Poprawka z audytu (bb19467): stary rekord z `entry` i `trigger` liczony jak dawniej. |
| 3 | Migracja bazy i testy regresyjne | zrobione | `db._migrate`: kolumna z `CHECK (0,1,2)`, rekordy z `entry` → 2. Migracja idempotentna. 15 testów w `test_already_filled.py`, w tym baza w starym schemacie. |
| 4 | `.gitignore` dla `observations.sqlite(-wal,-shm)`, niezależna archiwizacja | zrobione | Szczegóły pod tabelą (96ceb94). |
| 5 | Zamrożona specyfikacja i rejestracja próby przed backtestem | zrobione | `frozen/strategia-v10-trend-wieloaktywowy.yaml`: parametry z kodu Karola, hash, wpis w `rejestr-prob.json`. Commit i push 69cb77d przed kodem badania (9e780c7) i przed danymi. |
| 6 | Test na prawdziwych danych | zrobione | Szczegóły pod tabelą (f82081d). |
| 7 | Porównanie z SPY, 60/40 i benchmarkiem o podobnym ryzyku | zrobione | Szczegóły pod tabelą. |
| 8 | Kryzysy, zmiana parametrów, wyższe koszty | zrobione | Szczegóły pod tabelą. |
| 9 | Dokumentacja po polsku | zrobione | Przetłumaczone: `live-readiness.md`, sekcja README, panel kontrolny, opisy i komunikaty w `diversified_trend.py`. Moduł dziennika obserwacji i workflow już po polsku (440ed31). |
| 10 | Blokada handlu na żywo w kodzie | zrobione, z uzupełnieniem | Szczegóły w sekcji niżej. |
| 11 | Wszystkie testy, CI 100% bez pomijania | zrobione | 403 zaliczone lokalnie; CI zielone (szczegóły niżej). |
| 12 | Audyt własnych zmian w repozytorium | ten plik | — |

**Zadanie 4 — archiwum dziennika obserwacji (96ceb94).**
- Baza robocza jest poza repozytorium.
- Archiwum `forward/obserwacje.jsonl` jest w repozytorium, z łańcuchem SHA-256 i dopisywaniem przyrostowym.
- Gdy bazy brak, zostaje odtworzona z archiwum. Rozbieżność albo podmiana zatrzymuje przebieg (fail-closed).
- CI ma osobny strumień (`FORWARD_AUDIT_STREAM=ci`).
- Testy sprawdzają `git check-ignore`.

**Zadanie 6 — badanie na prawdziwych danych (f82081d).**
- Źródło: ETF z Yahoo, ceny skorygowane o dywidendy, od 2004-11-18.
- Koszt 10 pb na stronę, liczony też od nogi SHY.
- Gotówka oprocentowana: SHY, z wariantami ^IRX i bez odsetek.
- Wyniki w USD i PLN (PLN=X), bramka w obu walutach.
- Raport: `raport-trend-wieloaktywowy.md`.

**Zadanie 7 — porównania w USD, 2011–2026.**

| Portfel | CAGR | Maks. obsunięcie |
|---|---:|---:|
| Strategia | +4,7% | 14,8% |
| SPY | +13,3% | 33,7% |
| 60/40 | +9,0% | 21,2% |
| Równa waga 6 ETF | +6,9% | — |
| SPY/SHY 45/55 (podobne ryzyko, dobrane ex post) | +6,8% | 15,0% |

**Zadanie 8 — kryzysy i odporność.**
- Kryzysy (6 okien, okres pełny od 12.2005), na przykład 2008: −0,2% wobec −54,8% dla SPY.
- Warianty horyzontów 126/252, 21–252 i 252.
- Koszty 20, 30 i 50 pb.
- Wynik: 0/8 wariantów bije SPY; przy 50 pb zostaje +3,3%.

**Zadanie 11 — testy i CI.**
- Lokalnie 403 zaliczone, 0 pominiętych.
- CI zielone na commitach e553ffc, 96ceb94, 69cb77d, 9e780c7, f82081d i bb19467. Przebieg 440ed31 został
  anulowany przez nowszy push (ustawienie `concurrency`); jego zmiany zawiera bb19467.

## Wynik badania trendu (zadania 5–8)

Strategię odrzucają cztery warunki:
- nie bije SPY: w PLN +6,9% wobec +15,7%, w USD +4,7% wobec +13,3%;
- nie bije równej wagi tych samych 6 ETF;
- Deflated Sharpe 0,46 < 0,95 (próba nr 54);
- to samo w USD.

PF 1,45 i obsunięcie 19,0% w PLN mieszczą się w bramce.

Wniosek: ochrona w kryzysach jest prawdziwa, ale ta sama zmienność kupiona prostą mieszanką SPY + krótkie obligacje
dała więcej (Sharpe 0,92 wobec 0,65). Trend nie dodał wartości ponad zwykłe zmniejszenie udziału akcji.

## Blokada handlu na żywo (zadanie 10)

### Co było przed audytem

Egzekwowane w kodzie:
- brak jakiegokolwiek połączenia z brokerem;
- potwierdzenie zlecenia tworzy tylko bilet tekstowy;
- tryb live wymaga dopuszczenia bramką, ≥ 30 dni papieru, zgodności ze sprawdzianem i nieaktywnego wyłącznika;
- wyłącznik automatycznie przełącza live → paper.

Tylko w dokumentacji (luka): nic w kodzie nie przeszkadzało automatowi (rutynie, CI, sesji Claude) wywołać
`tryb … live`, `potwierdz ID` albo `resume`.

### Co dodałem (440ed31)

`market_monitor/blokada_live.py`, wpięte w funkcje `modes.set_mode` (live), `modes.confirm` i `killswitch.resume`.
Obejście CLI nic więc nie daje. Blokada odmawia:
- przy zmiennych środowiska `CI`, `GITHUB_ACTIONS`, `CLAUDECODE`, `CLAUDE_CODE_REMOTE`;
- bez interaktywnego terminala;
- bez dokładnej frazy „TAK <akcja>”.

CLI kończy się wtedy kodem 2 i niczego nie zmienia. Powrót do paper jest zawsze dozwolony.

### Testy (`test_blokada_live.py`)

- odmowa dla każdej zmiennej automatu, nawet z poprawną frazą;
- odmowa bez terminala, przy złej frazie i przy końcu wejścia;
- `tryb … live` przez CLI kończy się kodem 2 i trybem paper;
- w kodzie nie ma bibliotek ani adresów API brokerów;
- dane wysyła (POST) tylko moduł alertów;
- panel nie ma metod zapisu i nasłuchuje na 127.0.0.1;
- workflowy nie wołają `tryb`, `potwierdz` ani `resume`;
- blokada jest wywołana w każdym punkcie wejścia.

Istniejące testy trybu live dalej wymagają spełnienia wszystkich warunków. Dodatkowo sprawdzają, że automat dostaje
odmowę, a bilet nie powstaje.

## Uwagi z przeglądu własnych zmian

1. **Błąd znaleziony testem przed uruchomieniem na danych.** W `trend_wieloaktywowy.targets` sygnał z okresu rozgrzewki
   wychodził jako „cała gotówka” zamiast braku sygnału. Poprawione: symulacja odmawia startu bez pełnej historii.
   Kod Karola (`diversified_trend.simulate`) tego błędu nie miał, bo startuje od sesji 253.
2. **Zgodność starych rekordów.** Wymagałem, żeby tryb 2 nie miał `trigger`, ale stary kod tolerował oba pola i brał
   `entry`. Poprawione i objęte testem. W prawdziwej bazie takich rekordów nie ma (2 zlecenia: 1 z `entry`, 1 z `trigger`).
3. **„MC DD 95%” w raporcie trendu (55,8%) jest zawyżone.** Losowanie kolejności sumuje wyniki 6 części portfela jak
   kolejne transakcje. Miarodajne jest rzeczywiste obsunięcie (19,0% w PLN, 14,8% w USD). Opisane w dzienniku.
   Bramka używa rzeczywistego obsunięcia.
4. **Wariant ^IRX.** Stopa jest obcinana do zera przy wartościach ujemnych (2015 i 2020, około −0,1%), a naliczana z
   poprzedniej sesji, żeby nie zaglądać w przyszłość. Specyfikacja mówiła tylko „naliczanie dzienne /252”. Wpływ jest
   pomijalny, ale zapisuję to jako uzupełnienie po rejestracji.
5. **Mieszanka o podobnym ryzyku jest dobrana po fakcie.** Specyfikacja zapisała to z góry i raport ją tak oznacza.
   Nie jest częścią bramki.
6. **Kod wyjścia CLI.** `main()` zwraca teraz kod polecenia. Polecenia, które nie zwracają liczby, kończą się kodem 0,
   tak jak wcześniej.
7. **Rejestr prób.** Wpis v10 dodany przed badaniem, potem nadpisany wynikiem (to samo id, liczba prób = 54). Druga
   hipoteza tego dnia: wyjątek na wyraźne polecenie Karola, zapisany w dzienniku i planie.
8. **Uwagi w `wyniki-usd.md`.** Uwaga o Berkshire, dopisana kiedyś ręcznie, ginęła przy odświeżeniu tabeli. Teraz
   generuje ją kod.

## Czego ten PR nie rozstrzyga (ryzyka otwarte)

- **Workflow „Forward (papier)”.** Działa z harmonogramu na gałęzi domyślnej, więc nowe kroki (cache, strumień CI,
  weryfikacja archiwum) zostaną sprawdzone dopiero w pierwszym przebiegu po scaleniu. Testy lokalne pokrywają ich
  logikę: nazwy plików strumienia, odtwarzanie i rozbieżności.
- **Cache GitHub Actions może zniknąć.** Strumień CI jest wtedy liczony od nowa, a jego kopią są tylko artefakty
  przebiegów. Niezależne archiwum w repozytorium ma strumień lokalny.
- **Brak adaptera brokera, uzgadniania i dziennika wykonań.** Lista bramek produkcyjnych jest w `live-readiness.md`.
  Żadna strategia nie przeszła bramki badania.
- **Rutyna Karola** (14:37/17:37/22:37 czasu warszawskiego) zakłada lokalną kopię na gałęzi
  `ccr-dd61f7c2-i1g2kn`. Przed poniedziałkiem trzeba ją tam przełączyć.
