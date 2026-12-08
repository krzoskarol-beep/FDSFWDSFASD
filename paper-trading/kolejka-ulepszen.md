# Kolejka ulepszeń systemu (praca codzienna, 22:37)

Spisana 8.12.2026 na prośbę Karola: „trenuj codziennie, wprowadzaj zmiany i ulepszenia sam”.

## Co znaczy „trening” w tym systemie

- **Nie** jest to codzienne strojenie parametrów pod ostatnie dane. Strategia dopasowana do historii każdego dnia
  wygląda świetnie w backteście i traci na żywo (przeuczenie). Takiej „nauki” system nie robi.
- Jest to: (1) codzienny pomiar na nowych danych — test forward zamrożonej strategii, (2) badanie nowych hipotez
  z literatury według reguł zapisanych z góry, z poprawką na liczbę prób (Deflated Sharpe, `rejestr-prob.json`),
  (3) poprawki kodu, danych i testów.

## Kolejność pracy każdego wieczoru

1. Błąd znaleziony w cyklu dnia (dane, kod, raport) — najpierw test, potem poprawka.
2. Następna hipoteza z `plan-zawodowy.md` (sekcja 4), najwyżej jedna dziennie, kroki a–d jak w poleceniu niedzielnym.
3. Pierwsza otwarta pozycja z listy poniżej.

## Lista (otwarte)

- [ ] U1. Deflated Sharpe informacyjnie w raporcie badania głównego (`badanie-strategii.md`) — liczba prób z rejestru.
- [ ] U2. Zapisywać w rejestrze dzienny Sharpe każdej nowej próby, żeby wariancję między próbami liczyć z danych,
      a nie z założenia 1/(T−1).
- [ ] U3. Test forward: czy bieżący wynik mieści się w rozkładzie z badania (np. bootstrap PF i EV dla tej samej liczby
      transakcji) — sygnał wcześniejszy niż sztywny STOP.
- [ ] U5. Hipoteza nr 8 (13F Berkshire): Karol dopisze `data.sec.gov` i `www.sec.gov` w ustawieniach środowiska na PC
      (8.12). Przed badaniem sprawdzić dostęp (`curl -sI https://www.sec.gov`) i zapytać Karola, jaki kontakt podawać
      w nagłówku User-Agent — bez jego odpowiedzi nie wysyłać żadnych danych osobowych, hipoteza czeka.
- [ ] U4. Kontrola jakości: osobny alert, gdy spółka z listy GPW nie ma notowań dłużej niż 3 sesje.

## Zrobione

- [x] 8.12 Rejestr prób + Deflated Sharpe w bramce nowych hipotez (`market_monitor/proby.py`).
- [x] 8.12 Intraday Yahoo przez datę startu (ZAB.WA bez świec 60m).

## Granice (nie do przekroczenia bez Karola)

- Progi bramki i siatki parametrów tylko zaostrzane, nigdy luzowane; nigdy zmieniane po zobaczeniu wyniku.
- Zamrożonych YAML nie edytować, `rehash` tylko dla nowej specyfikacji przed kodem.
- Nic nie włącza handlu: przejście bramki = informacja dla Karola. Tryb live, `resume`, zlecenia — tylko Karol.
- Wszystkie testy muszą przechodzić przed commitem; każda zmiana w dzienniku.
