# Papierowe laboratorium strategii

Osobne zadanie uruchamia się codziennie po sesji USA. Proponuje jedną nową
regułę na świeżą sesję XNYS z ustalonego skończonego zbioru 405 kombinacji:
momentum, powrót do średniej lub względna siła wobec SPY, z różnymi oknami,
progami i filtrem trendu. Nie generuje wariantów w weekend bez nowych danych,
nie duplikuje ich przy ponowieniu i nie tworzy prognoz wstecz. Po wyczerpaniu
zbioru dalej ocenia wyniki, ale nie wymyśla nowych nazw dla tych samych prób.

Decyzję zamraża przed otwarciem następnej sesji. Jeden wybrany ETF sektorowy
jest symulowany od otwarcia do zamknięcia; jeśli nie ma sygnału, zostaje gotówka.
Na tych samych sesjach symuluje SPY i prostą regułę 20-sesyjnego momentum.
Opłaty i poślizg przyjmuje jako 0,30% na pełny obrót po obu stronach, a reguły
muszą przejść także przy 0,60%. To test porównawczy w USD, nie obietnica cen
wykonania ani rekomendacja zlecenia. Dane cenowe: dzienne OHLC z Yahoo.

Aby pozostać na liście, reguła przechodzi **dwa kolejne bloki po 40 nowych sesji**.
Każdy wymaga co najmniej 20 transakcji papierowych, dodatniego wyniku przy
podwójnych kosztach i przewagi nad obydwoma punktami odniesienia. Sprawdzamy też
medianę dziennej przewagi i maksymalne obsunięcie 10% na zamknięciach.
Po odrzuceniu reguła przestaje typować; jej historia pozostaje do kontroli.
Po przyjęciu nadal musi przechodzić ten sam sprawdzian na ostatnich 40 sesjach.
Te progi ograniczają przypadkową selekcję, ale nie dają statystycznej gwarancji
przewagi w dużej rodzinie podobnych prób ani w innym okresie rynku.

Brak ceny to błąd, nie zerowy wynik. Po przerwie rozliczana jest tylko wcześniej
zapisana prognoza. Brak poprzedniego archiwum przy istniejącym przebiegu blokuje
wznowienie zamiast wymazywać historię. Raport i stan są w artefaktach GitHub
Actions. Laboratorium nie zmienia SEPA, brokera, strategii aktywnej ani zleceń.

## Zapasowe notowania Massive

Laboratorium prób strategii najpierw pyta Yahoo. Brak którejkolwiek wymaganej
sesji lub świecy ETF-u, niepoprawne OHLC oraz błąd dostawcy (np. 429)
przełączają **cały** zestaw na Massive. Nie łączy świec dwóch dostawców
w jednej ocenie. Źródło jest zapisane przy typie i rozliczeniu; brak obu źródeł
pozostawia poprzedni stan zamiast dopisywać fikcyjne wyniki.

Jednorazowo dodaj swój klucz Stocks Basic jako sekret Actions `MASSIVE_API_KEY`
(Settings → Secrets and variables → Actions → New repository secret). Kod
nie zakłada konta, nie wymaga brokera, nie wypisuje klucza i nie wysyła go przez
przekierowania. Nie wklejaj klucza do rozmowy, issue, pliku ani commita.

Plan Basic ma dzienny zapis po 20:15 ET i limit pięciu zapytań na minutę.
Laboratorium pobiera hurtowe świece dla jednej daty naraz, najpierw najnowszą,
z odstępem co najmniej 13 sekund. Dodatkowa próba 01:37 UTC uwzględnia godzinę
dostępności opóźnionych danych. Przed pierwszym użyciem trzeba zweryfikować
pełny zestaw rzeczywistych świec z aktywnym kluczem. To zapas danych dla
laboratorium strategii ETF; osobny monitor szerokiego rynku i VIX nadal działają
na dotychczasowych źródłach. Źródło dostawcy: https://massive.com/docs/rest/stocks/aggregates/daily-market-summary
