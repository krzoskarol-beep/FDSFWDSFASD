# Podwyżki rekomendacji — S&P 500, wejście po dniu publikacji, 21 sesji, stop 15%

Wygenerowano: 2026-12-11 02:44 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v7-podwyzki.yaml` (hash 9a42632df6b8…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 1703 | 1.28 | +0.066 | 56% | 25.1% | 11.0% | 10.9% | 16.3% | 15.4% | odrzucona |
| hold_sessions=5 | 6047 | 1.04 | +0.005 | 51% | 42.5% | 21.5% | 2.4% | 16.3% | 15.4% | odrzucona |
| hold_sessions=63 | 621 | 1.67 | +0.258 | 60% | 27.5% | 8.3% | 15.9% | 16.3% | 15.4% | odrzucona |
| only_to_buy=True | 1683 | 1.42 | +0.084 | 57% | 24.8% | 9.6% | 13.9% | 16.3% | 15.4% | odrzucona |

Wielokrotne testowanie: to próba nr 51 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.66 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.61; Deflated Sharpe 0.58 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 100% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 1.28 (wymagane ≥ 1.3)
- CAGR 10.9% nie bije SPY w PLN (16.3%)
- CAGR 10.9% nie bije równej wagi tego samego uniwersum w PLN (15.4%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.58 < 0.95 przy 51 próbach — Sharpe 0.66 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.61)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2013 | +22.4% |
| 2014 | +18.7% |
| 2015 | +13.6% |
| 2016 | +3.2% |
| 2017 | +2.1% |
| 2018 | +8.8% |
| 2019 | +30.7% |
| 2020 | +6.4% |
| 2021 | +29.3% |
| 2022 | -0.7% |
| 2023 | -6.4% |
| 2024 | +15.6% |
| 2025 | +3.3% |
| 2026 | +12.1% |

## Uwagi

- Rekomendacje z Yahoo: 14176 podwyżek, wpisy 2011-12-08 – 2026-11-12. Członków S&P 500 od startu: 596, z jakimikolwiek danymi rekomendacji: 495 — brakujące to głównie spółki przejęte lub wycofane (Yahoo ich nie zwraca), więc skrzywienie przetrwania działa na korzyść wyniku; dlatego wymóg pobicia równej wagi uniwersum.
- Przed kosztami i bez limitu pozycji: 11581 sygnałów, średnio +1.51% na transakcję, trafność 58%.
- Zaangażowanie: średnio 9.9 otwartych pozycji (limit 10).
- W USD (inwestor w USA): strategia +8.5% rocznie, SPY +13.8% rocznie (kurs USD/PLN +2.17% rocznie).
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
