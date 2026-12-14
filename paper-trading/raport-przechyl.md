# Przechył — SPY + do 10 spółek po 2% z sygnałów PEAD (v5) i podwyżek (v7), reszta w SPY

Wygenerowano: 2026-12-14 18:59 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v9-przechyl.yaml` (hash d25f5c7f0955…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 1847 | 0.86 | -0.036 | 44% | 29.7% | 25.4% | 15.4% | 16.3% | 15.4% | odrzucona |
| slot_weight=0.01 | 1847 | 0.86 | -0.036 | 44% | 29.7% | 13.6% | 15.8% | 16.3% | 15.4% | odrzucona |
| slot_weight=0.03 | 1847 | 0.86 | -0.036 | 44% | 29.6% | 35.7% | 14.9% | 16.3% | 15.4% | odrzucona |
| only=pead | 1639 | 0.95 | -0.040 | 41% | 29.8% | 14.8% | 15.9% | 16.3% | 15.4% | odrzucona |
| only=podwyzki | 1699 | 0.89 | -0.025 | 46% | 29.0% | 22.3% | 15.2% | 16.3% | 15.4% | odrzucona |

Wielokrotne testowanie: to próba nr 55 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.83 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.62; Deflated Sharpe 0.79 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 16% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 0.86 (wymagane ≥ 1.3)
- expectancy -0.036 R (wymagane > 0)
- CAGR 15.4% nie bije SPY w PLN (16.3%)
- Deflated Sharpe 0.79 < 0.95 przy 55 próbach — Sharpe 0.83 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.62)
- [USD] profit factor 0.87 (wymagane ≥ 1.3)
- [USD] expectancy -0.036 R (wymagane > 0)
- [USD] maks. obsunięcie 33.3% (limit 30%)
- [USD] CAGR 13.0% nie bije SPY w USD (13.8%)
- [USD] Deflated Sharpe 0.77 < 0.95 przy 55 próbach — Sharpe 0.82 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.62)

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2013 | +25.9% |
| 2014 | +30.4% |
| 2015 | +13.4% |
| 2016 | +22.1% |
| 2017 | +0.3% |
| 2018 | +1.2% |
| 2019 | +32.5% |
| 2020 | +16.1% |
| 2021 | +37.2% |
| 2022 | -11.0% |
| 2023 | +7.3% |
| 2024 | +27.4% |
| 2025 | +3.8% |
| 2026 | +19.8% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +13.0% (SPY +13.8%), maks. obsunięcie 33.3% (SPY 33.7%), Sharpe 0.82 (SPY 0.86), Deflated Sharpe 0.77.
- W USD — slot_weight=0.01: CAGR +13.4% (SPY +13.8%), maks. obsunięcie 33.5% (SPY 33.7%), Sharpe 0.84 (SPY 0.86), Deflated Sharpe 0.79.
- W USD — slot_weight=0.03: CAGR +12.5% (SPY +13.8%), maks. obsunięcie 33.1% (SPY 33.7%), Sharpe 0.79 (SPY 0.86), Deflated Sharpe 0.74.
- W USD — only=pead: CAGR +13.5% (SPY +13.8%), maks. obsunięcie 33.8% (SPY 33.7%), Sharpe 0.84 (SPY 0.86), Deflated Sharpe 0.79.
- W USD — only=podwyzki: CAGR +12.9% (SPY +13.8%), maks. obsunięcie 32.9% (SPY 33.7%), Sharpe 0.81 (SPY 0.86), Deflated Sharpe 0.76.
- Sygnały: PEAD 4150 i podwyżki 11584 kandydatów od startu; transakcji satelity 1847. Wynik transakcji liczony względem SPY w tym samym okresie, po kosztach wszystkich nóg (spółka i SPY).
- Średni udział satelity 16.4% portfela; błąd odwzorowania 2.0% rocznie, information ratio -0.42.
- Przed kosztami: średnio +0.17% na transakcję względem SPY; po kosztach -0.31%.
- Tylko spółki wciąż notowane w Yahoo (skrzywienie przetrwania na korzyść wyniku) — dlatego wymóg pobicia także równej wagi uniwersum.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
