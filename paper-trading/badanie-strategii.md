# Badanie strategii — walk-forward z bramką

Wygenerowano: 2026-12-27 17:49 UTC. Wszystkie liczby to **sprawdzian (out-of-sample)**: parametry wybierane na poprzednim oknie, wynik liczony na następnym. Koszty: GPW 0,39% (min. 5 zł), USA 0,1% + 0,02 USD/akcję, w każdą stronę. Kapitał 10,000 zł na strategię i rynek, ryzyko na transakcję: USA 0.75%, GPW 1.00% (minimalna prowizja), maks. 5 pozycji. Każde wejście musi dać ≥ 0.8 R netto przy 1R.

Bramka: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0 po kosztach, maks. obsunięcie ≤ 15%.

| Strategia | Rynek | Status | Transakcje | Trafność | Śr. R | Expectancy | PF | Maks. DD | Sharpe | Seria strat | Wynik netto | CAGR | MC DD 5/50/95% |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Trend + wybicie z bazy (SEPA) | US | **odrzucona** | 606 | 37% | +0.228 | +0.228 R / +21.9 zł | 1.34 | 23.0% | 0.47 | 15 | +13,528 zł | +5.5% | 11.3/17.0/29.0 |
| Powrót do średniej (RSI(2) nad SMA200) | US | **odrzucona** | 1283 | 55% | -0.034 | -0.034 R / -2.1 zł | 0.79 | 33.9% | -0.42 | 13 | -2,631 zł | -1.9% | 18.0/31.1/43.5 |
| Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) | US | **odrzucona** | 1224 | 47% | -0.041 | -0.041 R / -2.5 zł | 0.88 | 33.4% | -0.24 | 17 | -2,942 zł | -2.2% | 21.3/40.5/57.5 |
| ORB — przełamanie pierwszej godziny (intraday) | US | **odrzucona** | 223 | 39% | -0.103 | -0.103 R / -6.3 zł | 0.54 | 14.7% | -1.91 | 7 | -1,405 zł | -6.0% | 10.0/17.0/23.5 |
| Trend + wybicie z bazy (SEPA) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Trend + wybicie z bazy (SEPA) (wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki) | GPW | **tylko informacyjnie (dopuszczona)** | 280 | 43% | +0.475 | +0.475 R / +255.9 zł | 2.33 | 14.0% | 1.02 | 9 | +80,473 zł | +8.5% | 5.3/8.1/13.4 |
| Powrót do średniej (RSI(2) nad SMA200) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Powrót do średniej (RSI(2) nad SMA200) (wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki) | GPW | **tylko informacyjnie (odrzucona)** | 773 | 62% | +0.032 | +0.032 R / +10.1 zł | 1.18 | 13.8% | 0.40 | 9 | +7,811 zł | +1.5% | 5.0/8.2/15.1 |
| Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) (wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki) | GPW | **tylko informacyjnie (odrzucona)** | 685 | 49% | +0.049 | +0.049 R / +16.2 zł | 1.18 | 13.8% | 0.40 | 10 | +11,454 zł | +2.0% | 7.1/11.5/20.3 |
| ORB — przełamanie pierwszej godziny (intraday) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |

## Trend + wybicie z bazy (SEPA) — US: odrzucona

- maks. obsunięcie 23.0% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 658 transakcji, expectancy +0.183 R, PF 1.30, maks. DD 22.6%, wynik +11,020 zł.
- Dla porównania kup i trzymaj SPY (2011-01-03 → 2026-12-24, w PLN): CAGR +16.1%, maks. obsunięcie 29.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-24, rebalans roczny, waluta rynku): CAGR +12.5%, maks. obsunięcie 38.9% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-24, CAGR +5.5%, wynik zamkniętych transakcji +13,301 zł.
- Deflated Sharpe 0.12 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny 0.47, próg przypadku 0.76) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: brak wolnego miejsca: 12704, spółka już w portfelu: 750, za mało kapitału na 1 akcję przy tym ryzyku: 52, zysk netto przy 1R < 0.8 R (koszty): 15
- Uniwersum: historyczny skład S&P 500 od 2008-01-01: 684/952 spółek z notowaniami w Yahoo (72%). Brakujące to głównie spółki przejęte lub wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 87 | -0.079 | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 98 | +0.264 | tak | 23 | 1.69 | +0.411 | 9.1% | +5.8% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 100 | +0.122 | tak | 27 | 1.14 | +0.024 | 5.1% | +3.5% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | 194 | +0.176 | tak | 65 | 1.46 | +0.196 | 7.3% | +18.0% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 94 | +0.589 | tak | 42 | 0.39 | -0.432 | 21.2% | -5.6% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | 202 | +0.362 | tak | 64 | 1.35 | +0.172 | 9.8% | +6.8% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 87 | +0.400 | tak | 29 | 0.18 | -0.538 | 9.3% | -8.3% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | 104 | +0.175 | tak | 38 | 1.14 | +0.172 | 7.9% | +2.2% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | 93 | +0.321 | tak | 33 | 1.28 | +0.137 | 6.5% | +8.7% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 115 | +0.092 | tak | 44 | 0.32 | -0.430 | 21.3% | -9.7% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 102 | +0.004 | tak | 29 | 3.73 | +0.578 | 4.3% | +15.2% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 128 | +0.127 | tak | 38 | 1.10 | -0.018 | 15.7% | +2.5% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 125 | +0.123 | tak | 37 | 0.68 | -0.282 | 9.5% | -2.4% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 121 | +0.114 | tak | 38 | 1.54 | +0.399 | 11.5% | +16.8% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 117 | +0.195 | tak | 26 | 0.81 | -0.111 | 9.9% | +12.1% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-25 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | 109 | +0.276 | tak | 40 | 1.34 | +0.250 | 11.8% | +13.7% |

## Powrót do średniej (RSI(2) nad SMA200) — US: odrzucona

- profit factor 0.79 (wymagane ≥ 1.3)
- expectancy po kosztach -0.034 R (wymagane > 0)
- maks. obsunięcie 33.9% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 4354 transakcji, expectancy -0.017 R, PF 0.87, maks. DD 41.5%, wynik -4,063 zł.
- Dla porównania kup i trzymaj SPY (2011-01-03 → 2026-12-24, w PLN): CAGR +16.1%, maks. obsunięcie 29.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-24, rebalans roczny, waluta rynku): CAGR +12.5%, maks. obsunięcie 38.9% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-24, CAGR -1.9%, wynik zamkniętych transakcji -2,631 zł.
- Deflated Sharpe 0.00 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny -0.42, próg przypadku 0.76) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: brak wolnego miejsca: 14700, spółka już w portfelu: 1198, za mało kapitału na 1 akcję przy tym ryzyku: 362, zysk netto przy 1R < 0.8 R (koszty): 10
- Uniwersum: historyczny skład S&P 500 od 2008-01-01: 684/952 spółek z notowaniami w Yahoo (72%). Brakujące to głównie spółki przejęte lub wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 705 | -0.010 | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 611 | -0.008 | nie | 0 | — | — | 0.0% | +0.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 701 | -0.014 | nie | 0 | — | — | 0.0% | +0.0% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 723 | -0.009 | nie | 0 | — | — | 0.0% | +0.0% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"rsi_max": 5, "max_hold": 5, "stop_atr": 4.0} | 872 | +0.008 | tak | 227 | 0.75 | -0.037 | 13.3% | -6.2% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 891 | +0.008 | tak | 273 | 0.97 | +0.002 | 6.0% | -2.1% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 857 | +0.000 | tak | 321 | 0.73 | -0.039 | 11.7% | -8.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 859 | -0.027 | nie | 0 | — | — | 0.0% | +0.0% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 879 | -0.031 | nie | 0 | — | — | 0.0% | +0.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 908 | -0.021 | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 682 | -0.006 | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 797 | +0.047 | tak | 209 | 0.66 | -0.084 | 10.8% | -10.9% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 740 | +0.018 | tak | 253 | 0.97 | -0.001 | 8.4% | -0.9% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 765 | -0.001 | nie | 0 | — | — | 0.0% | +0.0% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"rsi_max": 10, "max_hold": 5, "stop_atr": 4.0} | 972 | -0.010 | nie | 0 | — | — | 0.0% | +0.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-25 | {"rsi_max": 10, "max_hold": 5, "stop_atr": 4.0} | 1043 | -0.009 | nie | 0 | — | — | 0.0% | +0.0% |

## Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) — US: odrzucona

- profit factor 0.88 (wymagane ≥ 1.3)
- expectancy po kosztach -0.041 R (wymagane > 0)
- maks. obsunięcie 33.4% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 2114 transakcji, expectancy -0.022 R, PF 0.92, maks. DD 35.8%, wynik -3,203 zł.
- Dla porównania kup i trzymaj SPY (2011-01-03 → 2026-12-24, w PLN): CAGR +16.1%, maks. obsunięcie 29.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-24, rebalans roczny, waluta rynku): CAGR +12.5%, maks. obsunięcie 38.9% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-24, CAGR -2.2%, wynik zamkniętych transakcji -3,023 zł.
- Deflated Sharpe 0.00 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny -0.24, próg przypadku 0.76) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: brak wolnego miejsca: 16420, za mało kapitału na 1 akcję przy tym ryzyku: 685, spółka już w portfelu: 480, zysk netto przy 1R < 0.8 R (koszty): 120
- Uniwersum: historyczny skład S&P 500 od 2008-01-01: 684/952 spółek z notowaniami w Yahoo (72%). Brakujące to głównie spółki przejęte lub wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 291 | -0.070 | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 314 | -0.037 | nie | 0 | — | — | 0.0% | +0.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 368 | -0.039 | nie | 0 | — | — | 0.0% | +0.0% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 372 | -0.026 | nie | 0 | — | — | 0.0% | +0.0% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 1.5} | 471 | +0.078 | tak | 166 | 0.84 | -0.066 | 19.7% | -8.8% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 1.5} | 480 | +0.088 | tak | 156 | 0.94 | -0.013 | 18.0% | -5.1% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 376 | +0.083 | tak | 128 | 1.06 | +0.019 | 10.3% | +0.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 391 | +0.002 | tak | 130 | 1.11 | +0.034 | 7.1% | +2.7% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 400 | +0.019 | tak | 126 | 1.09 | +0.028 | 6.0% | +2.6% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 380 | +0.026 | tak | 115 | 0.65 | -0.101 | 12.6% | -7.6% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 369 | +0.008 | tak | 130 | 1.14 | +0.070 | 5.7% | +3.5% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 371 | +0.036 | tak | 118 | 0.56 | -0.169 | 12.9% | -12.2% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 367 | -0.048 | nie | 0 | — | — | 0.0% | +0.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 381 | -0.009 | nie | 0 | — | — | 0.0% | +0.0% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 395 | -0.016 | nie | 0 | — | — | 0.0% | +0.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-25 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 391 | +0.014 | tak | 134 | 0.87 | -0.031 | 10.9% | -2.3% |

## ORB — przełamanie pierwszej godziny (intraday) — US: odrzucona

- profit factor 0.54 (wymagane ≥ 1.3)
- expectancy po kosztach -0.103 R (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 427 transakcji, expectancy -0.069 R, PF 0.66, maks. DD 16.9%, wynik -1,638 zł.
- Okres sprawdzianu: 2024-07-10 → 2026-12-24, CAGR -6.0%, wynik zamkniętych transakcji -1,405 zł.
- Deflated Sharpe 0.00 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny -1.91, próg przypadku 1.94) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: zysk netto przy 1R < 0.8 R (koszty): 361, za mało kapitału na 1 akcję przy tym ryzyku: 42, brak wolnego miejsca: 2
- ORB na świecach 60 min (Yahoo: ok. 2 lata), 34 spółek z bieżącej listy US; kolejność w świecy nieznana — stop liczony przed celem.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2024-01-10→2024-07-10 | 2024-07-10→2024-10-10 | {"target_r": 3.0, "bullish_or": false, "trend": true, "min_rel_vol": 1.2} | 92 | -0.055 | nie | 0 | — | — | 0.0% | +0.0% |
| 2024-04-10→2024-10-10 | 2024-10-10→2025-01-10 | {"target_r": 1.5, "bullish_or": false, "trend": true, "min_rel_vol": 1.2} | 61 | -0.086 | nie | 0 | — | — | 0.0% | +0.0% |
| 2024-07-10→2025-01-10 | 2025-01-10→2025-04-10 | {"target_r": 1.5, "bullish_or": true, "trend": true, "min_rel_vol": 1.2} | 57 | -0.121 | nie | 0 | — | — | 0.0% | +0.0% |
| 2024-10-10→2025-04-10 | 2025-04-10→2025-07-10 | {"target_r": 3.0, "bullish_or": true, "trend": false, "min_rel_vol": 1.2} | 110 | +0.030 | tak | 38 | 0.46 | -0.143 | 3.4% | -3.4% |
| 2025-01-10→2025-07-10 | 2025-07-10→2025-10-10 | {"target_r": 3.0, "bullish_or": true, "trend": false, "min_rel_vol": 1.2} | 98 | +0.023 | tak | 51 | 1.22 | +0.062 | 2.2% | +1.1% |
| 2025-04-10→2025-10-10 | 2025-10-10→2026-01-10 | {"target_r": 3.0, "bullish_or": true, "trend": false, "min_rel_vol": 1.2} | 87 | -0.024 | nie | 0 | — | — | 0.0% | +0.0% |
| 2025-07-10→2026-01-10 | 2026-01-10→2026-04-10 | {"target_r": 3.0, "bullish_or": true, "trend": false, "min_rel_vol": 1.2} | 91 | +0.044 | tak | 80 | 0.38 | -0.149 | 8.2% | -7.3% |
| 2025-10-10→2026-04-10 | 2026-04-10→2026-07-10 | {"target_r": 3.0, "bullish_or": true, "trend": true, "min_rel_vol": 1.2} | 45 | -0.047 | nie | 0 | — | — | 0.0% | +0.0% |
| 2026-01-10→2026-07-10 | 2026-07-10→2026-10-10 | {"target_r": 1.5, "bullish_or": true, "trend": true, "min_rel_vol": 1.2} | 77 | -0.035 | nie | 0 | — | — | 0.0% | +0.0% |
| 2026-04-10→2026-10-10 | 2026-10-10→2026-12-25 | {"target_r": 3.0, "bullish_or": false, "trend": false, "min_rel_vol": 1.2} | 168 | +0.003 | tak | 59 | 0.40 | -0.139 | 5.9% | -5.3% |

## Trend + wybicie z bazy (SEPA) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-23): CAGR +10.4%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-23, rebalans roczny, waluta rynku): CAGR +21.3%, maks. obsunięcie 37.8% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-23, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- Uniwersum GPW: WIG20 point-in-time od 2020-03-20 (21/28 z notowaniami, 75%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy (9) — bez maski PIT, z jawnym skrzywieniem przetrwania.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-24 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |

## Trend + wybicie z bazy (SEPA) — GPW — wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki: tylko informacyjnie (dopuszczona)

- spełnia wszystkie warunki bramki
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 285 transakcji, expectancy +0.482 R, PF 2.33, maks. DD 14.0%, wynik +84,303 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-23): CAGR +10.4%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-23, rebalans roczny, waluta rynku): CAGR +21.3%, maks. obsunięcie 37.8% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-23, CAGR +8.5%, wynik zamkniętych transakcji +71,644 zł.
- Deflated Sharpe 0.86 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny 1.02, próg przypadku 0.75) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: spółka już w portfelu: 674, brak wolnego miejsca: 419, zysk netto przy 1R < 0.8 R (koszty): 75, za mało kapitału na 1 akcję przy tym ryzyku: 37
- Uniwersum GPW: WIG20 point-in-time od 2020-03-20 (21/28 z notowaniami, 75%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy (9) — bez maski PIT, z jawnym skrzywieniem przetrwania.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | 40 | -0.137 | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 33 | +0.334 | tak | 8 | 0.07 | -0.466 | 3.4% | -0.1% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 30 | +0.195 | tak | 18 | 5.65 | +1.349 | 4.5% | +26.7% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 35 | +1.000 | tak | 22 | 0.28 | -0.375 | 10.1% | -7.2% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 39 | +0.566 | tak | 14 | 1.64 | +0.278 | 6.9% | +3.4% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 47 | +0.514 | tak | 19 | 1.24 | +0.123 | 5.5% | +3.4% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 57 | +0.222 | tak | 27 | 1.58 | +0.193 | 3.5% | +7.2% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 60 | +0.603 | tak | 12 | 2.30 | +0.731 | 5.3% | +7.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 56 | +0.782 | tak | 13 | 0.38 | -0.268 | 5.2% | +0.7% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 42 | +0.435 | tak | 16 | 2.18 | +0.696 | 10.5% | +13.9% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 43 | +0.627 | tak | 23 | 3.02 | +0.711 | 6.1% | +16.1% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 53 | +0.734 | tak | 6 | 0.01 | -0.500 | 4.3% | +0.1% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 45 | +0.716 | tak | 21 | 2.50 | +0.424 | 6.4% | +20.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 44 | +0.537 | tak | 18 | 1.98 | +0.531 | 6.8% | +9.3% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 44 | +0.532 | tak | 20 | 0.62 | -0.161 | 5.4% | +6.7% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-24 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 75 | +0.344 | tak | 27 | 3.53 | +0.920 | 4.3% | +32.2% |

## Powrót do średniej (RSI(2) nad SMA200) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-23): CAGR +10.4%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-23, rebalans roczny, waluta rynku): CAGR +21.3%, maks. obsunięcie 37.8% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-23, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- Uniwersum GPW: WIG20 point-in-time od 2020-03-20 (21/28 z notowaniami, 75%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy (9) — bez maski PIT, z jawnym skrzywieniem przetrwania.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-24 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |

## Powrót do średniej (RSI(2) nad SMA200) — GPW — wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki: tylko informacyjnie (odrzucona)

- profit factor 1.18 (wymagane ≥ 1.3)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 908 transakcji, expectancy +0.031 R, PF 1.16, maks. DD 16.3%, wynik +8,479 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-23): CAGR +10.4%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-23, rebalans roczny, waluta rynku): CAGR +21.3%, maks. obsunięcie 37.8% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-23, CAGR +1.5%, wynik zamkniętych transakcji +7,811 zł.
- Deflated Sharpe 0.08 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny 0.40, próg przypadku 0.75) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: zysk netto przy 1R < 0.8 R (koszty): 1419, spółka już w portfelu: 664, za mało kapitału na 1 akcję przy tym ryzyku: 102, brak wolnego miejsca: 72
- Uniwersum GPW: WIG20 point-in-time od 2020-03-20 (21/28 z notowaniami, 75%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy (9) — bez maski PIT, z jawnym skrzywieniem przetrwania.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 132 | +0.033 | tak | 29 | 1.52 | +0.087 | 2.2% | +2.3% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 155 | +0.052 | tak | 46 | 1.36 | +0.060 | 2.9% | +2.6% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 122 | +0.064 | tak | 94 | 1.88 | +0.103 | 4.0% | +9.7% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 169 | +0.089 | tak | 47 | 0.69 | -0.075 | 7.7% | -3.5% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 110 | +0.076 | tak | 31 | 1.89 | +0.132 | 1.8% | +4.0% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"rsi_max": 10, "max_hold": 5, "stop_atr": 2.5} | 211 | +0.072 | tak | 73 | 1.80 | +0.082 | 1.6% | +5.9% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 98 | +0.113 | tak | 58 | 2.44 | +0.133 | 1.4% | +7.8% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 126 | +0.144 | tak | 33 | 1.14 | +0.032 | 3.3% | +0.9% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 128 | +0.118 | tak | 25 | 1.43 | +0.066 | 1.3% | +1.5% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 116 | +0.090 | tak | 57 | 1.13 | +0.035 | 4.7% | +1.7% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 115 | +0.040 | tak | 62 | 1.15 | +0.021 | 4.9% | +1.3% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 272 | +0.025 | tak | 68 | 0.78 | -0.043 | 5.1% | -2.9% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 152 | +0.026 | tak | 76 | 0.76 | -0.035 | 4.2% | -2.8% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 219 | +0.010 | tak | 70 | 0.58 | -0.058 | 3.8% | -3.7% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 161 | -0.004 | nie | 0 | — | — | 0.0% | +0.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-24 | {"rsi_max": 5, "max_hold": 5, "stop_atr": 2.5} | 195 | -0.002 | nie | 0 | — | — | 0.0% | +0.0% |

## Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-23): CAGR +10.4%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-23, rebalans roczny, waluta rynku): CAGR +21.3%, maks. obsunięcie 37.8% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-23, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- Uniwersum GPW: WIG20 point-in-time od 2020-03-20 (21/28 z notowaniami, 75%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy (9) — bez maski PIT, z jawnym skrzywieniem przetrwania.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-24 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |

## Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) — GPW — wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki: tylko informacyjnie (odrzucona)

- profit factor 1.18 (wymagane ≥ 1.3)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 759 transakcji, expectancy +0.058 R, PF 1.22, maks. DD 13.8%, wynik +15,779 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-23): CAGR +10.4%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-23, rebalans roczny, waluta rynku): CAGR +21.3%, maks. obsunięcie 37.8% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-23, CAGR +2.0%, wynik zamkniętych transakcji +11,081 zł.
- Deflated Sharpe 0.08 przy 466 prób z rejestru (`rejestr-prob.json`; Sharpe roczny 0.40, próg przypadku 0.75) — informacyjnie, nie zmienia bramki badania głównego; ≥ 0,95 znaczyłoby, że wynik raczej nie jest przypadkiem po tylu próbach.
- Pominięte sygnały: zysk netto przy 1R < 0.8 R (koszty): 391, spółka już w portfelu: 268, brak wolnego miejsca: 241, za mało kapitału na 1 akcję przy tym ryzyku: 53
- Uniwersum GPW: WIG20 point-in-time od 2020-03-20 (21/28 z notowaniami, 75%; źródło: antekipod-pixel/wig20-constituents, MIT/CC0, rewizje kwartalne). Przed horyzontem WIG20 oraz spółki spoza indeksu z bieżącej listy (9) — bez maski PIT, z jawnym skrzywieniem przetrwania.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 62 | +0.203 | tak | 10 | 2.03 | +0.191 | 1.2% | +1.9% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 71 | +0.211 | tak | 19 | 1.19 | +0.043 | 2.6% | +0.9% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 75 | +0.135 | tak | 69 | 1.83 | +0.204 | 5.2% | +14.5% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 109 | +0.206 | tak | 37 | 0.55 | -0.161 | 10.0% | -5.8% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 133 | +0.083 | tak | 34 | 0.86 | -0.043 | 5.0% | -1.3% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 141 | +0.050 | tak | 48 | 1.61 | +0.114 | 3.6% | +5.9% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 119 | -0.016 | nie | 0 | — | — | 0.0% | +0.0% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 113 | +0.120 | tak | 18 | 0.85 | -0.047 | 4.5% | -0.9% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 105 | +0.136 | tak | 26 | 0.31 | -0.256 | 7.4% | -6.2% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 93 | +0.029 | tak | 38 | 1.48 | +0.112 | 6.1% | +4.6% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 129 | +0.019 | tak | 74 | 0.86 | -0.042 | 11.0% | -3.1% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 1.5} | 34 | +0.166 | tak | 2 | 0.76 | -0.112 | 1.2% | -0.2% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 153 | +0.055 | tak | 81 | 1.87 | +0.157 | 5.7% | +11.5% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 180 | +0.044 | tak | 56 | 1.08 | +0.028 | 6.2% | +0.1% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 164 | +0.073 | tak | 68 | 1.10 | +0.033 | 6.4% | +2.3% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-24 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 213 | +0.069 | tak | 86 | 1.36 | +0.077 | 5.2% | +8.2% |

## ORB — przełamanie pierwszej godziny (intraday) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Okres sprawdzianu: 2024-07-08 → 2026-12-23, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- ORB na świecach 60 min (Yahoo: ok. 2 lata), 30 spółek z bieżącej listy GPW; kolejność w świecy nieznana — stop liczony przed celem.

Metryki sprawdzianu w wierszu poniżej liczą każde okno osobno, od kapitału startowego (nie jest to wycinek jednej krzywej). Bramka patrzy na krzywą zszytą ze wszystkich okien.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 2024-01-08→2024-07-08 | 2024-07-08→2024-10-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2024-04-08→2024-10-08 | 2024-10-08→2025-01-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2024-07-08→2025-01-08 | 2025-01-08→2025-04-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2024-10-08→2025-04-08 | 2025-04-08→2025-07-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2025-01-08→2025-07-08 | 2025-07-08→2025-10-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2025-04-08→2025-10-08 | 2025-10-08→2026-01-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2025-07-08→2026-01-08 | 2026-01-08→2026-04-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2025-10-08→2026-04-08 | 2026-04-08→2026-07-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2026-01-08→2026-07-08 | 2026-07-08→2026-10-08 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
| 2026-04-08→2026-10-08 | 2026-10-08→2026-12-24 | — | 0 | — | nie | 0 | — | — | 0.0% | +0.0% |
