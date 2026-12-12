# Dryf po wynikach — S&P 500, zaskoczenie EPS > 5% i luka > 2%, 20 sesji

Wygenerowano: 2026-12-09 21:54 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v5-pead.yaml` (hash 4d7c0b54a68f…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 1460 | 1.19 | +0.153 | 43% | 25.6% | 26.4% | 6.8% | 15.8% | 14.9% | odrzucona |
| min_surprise_pct=0.0 | 1657 | 1.12 | +0.105 | 43% | 29.9% | 32.0% | 5.0% | 15.8% | 14.9% | odrzucona |
| min_surprise_pct=10.0 | 1224 | 1.22 | +0.131 | 43% | 28.7% | 26.7% | 6.9% | 15.8% | 14.9% | odrzucona |
| min_gap_pct=0.0 | 1694 | 1.13 | +0.105 | 43% | 30.2% | 32.8% | 5.1% | 15.8% | 14.9% | odrzucona |
| hold_sessions=10 | 2022 | 1.14 | +0.093 | 48% | 28.2% | 27.7% | 7.0% | 15.8% | 14.9% | odrzucona |
| hold_sessions=40 | 1097 | 1.28 | +0.199 | 38% | 27.8% | 28.4% | 8.4% | 15.8% | 14.9% | odrzucona |

Wielokrotne testowanie: to próba nr 50 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.49 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.57; Deflated Sharpe 0.37 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 97% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 1.19 (wymagane ≥ 1.3)
- CAGR 6.8% nie bije SPY w PLN (15.8%)
- CAGR 6.8% nie bije równej wagi tego samego uniwersum w PLN (14.9%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.37 < 0.95 przy 50 próbach — Sharpe 0.49 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.57)

Odporność: 0/5 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -12.7% |
| 2012 | -3.1% |
| 2013 | +27.3% |
| 2014 | +26.9% |
| 2015 | +9.2% |
| 2016 | +21.6% |
| 2017 | -7.5% |
| 2018 | -6.4% |
| 2019 | +29.0% |
| 2020 | -1.5% |
| 2021 | +7.2% |
| 2022 | -4.3% |
| 2023 | -4.3% |
| 2024 | +13.9% |
| 2025 | +5.5% |
| 2026 | +20.2% |

## Uwagi

- Raporty kwartalne z Yahoo: 627/643 spółek uniwersum, najstarszy raport 1999-03-30. Tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania działa na korzyść wyniku; dlatego wymóg pobicia równej wagi uniwersum.
- Przed kosztami i bez limitu pozycji: 4559 sygnałów, średnio +1.06% na transakcję, trafność 45%.
- Zaangażowanie: średnio 4.7 otwartych pozycji (limit 10).
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
