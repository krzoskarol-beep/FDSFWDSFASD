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

## Rejestr prób (od 17.12.2026)

Cała zamrożona przestrzeń 405 reguł jest wpisana do `paper-trading/rejestr-prob.json` jako jedna pozycja
(`laboratorium-strategii-405`, 405 konfiguracji). Każda reguła to osobna próba, więc Deflated Sharpe kolejnych
badań liczy się od pełnej liczby prób (462 zamiast 57). Test pilnuje, że wpis odpowiada rozmiarowi przestrzeni.
Status „kept” oznacza wyłącznie kandydata do pełnego badania z bramką (walk-forward, koszty, SPY,
Deflated Sharpe) — nie strategię dopuszczoną do handlu. Raport `strategy-report.json` zawiera to wprost.
