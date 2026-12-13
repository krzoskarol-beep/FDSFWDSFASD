# Badanie strategii — walk-forward z bramką

Wygenerowano: 2026-12-07 19:16 UTC. Wszystkie liczby to **sprawdzian (out-of-sample)**: parametry wybierane na poprzednim oknie, wynik liczony na następnym. Koszty: GPW 0,39% (min. 5 zł), USA 0,1% + 0,02 USD/akcję, w każdą stronę. Kapitał 10,000 zł na strategię i rynek, ryzyko na transakcję: USA 0.75%, GPW 1.00% (minimalna prowizja), maks. 5 pozycji. Każde wejście musi dać ≥ 0.8 R netto przy 1R.

Bramka: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0 po kosztach, maks. obsunięcie ≤ 15%.

| Strategia | Rynek | Status | Transakcje | Trafność | Śr. R | Expectancy | PF | Maks. DD | Sharpe | Seria strat | Wynik netto | CAGR | MC DD 5/50/95% |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Trend + wybicie z bazy (SEPA) | US | **odrzucona** | 590 | 37% | +0.224 | +0.224 R / +19.8 zł | 1.34 | 25.1% | 0.44 | 14 | +11,824 zł | +5.0% | 11.3/17.5/28.9 |
| Powrót do średniej (RSI(2) nad SMA200) | US | **odrzucona** | 1329 | 56% | -0.030 | -0.030 R / -1.9 zł | 0.81 | 32.4% | -0.39 | 9 | -2,471 zł | -1.8% | 16.6/29.0/41.3 |
| Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) | US | **odrzucona** | 1091 | 45% | -0.052 | -0.052 R / -3.1 zł | 0.85 | 37.0% | -0.30 | 17 | -3,377 zł | -2.6% | 23.2/42.3/58.8 |
| ORB — przełamanie pierwszej godziny (intraday) | US | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Trend + wybicie z bazy (SEPA) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Trend + wybicie z bazy (SEPA) (wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki) | GPW | **tylko informacyjnie (dopuszczona)** | 281 | 44% | +0.418 | +0.418 R / +205.9 zł | 2.16 | 12.5% | 0.90 | 11 | +61,982 zł | +7.3% | 5.6/8.7/14.4 |
| Powrót do średniej (RSI(2) nad SMA200) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Powrót do średniej (RSI(2) nad SMA200) (wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki) | GPW | **tylko informacyjnie (odrzucona)** | 833 | 63% | +0.041 | +0.041 R / +13.7 zł | 1.24 | 12.2% | 0.52 | 9 | +11,372 zł | +2.0% | 4.6/7.3/12.5 |
| Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |
| Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) (wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki) | GPW | **tylko informacyjnie (odrzucona)** | 614 | 48% | +0.031 | +0.031 R / +9.6 zł | 1.11 | 15.4% | 0.25 | 14 | +5,977 zł | +1.1% | 7.8/13.4/25.3 |
| ORB — przełamanie pierwszej godziny (intraday) | GPW | **odrzucona** | 0 | —% | — | — R / — zł | — | 0.0% | — | 0 | +0 zł | +0.0% | —/—/— |

## Trend + wybicie z bazy (SEPA) — US: odrzucona

- maks. obsunięcie 25.1% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 674 transakcji, expectancy +0.172 R, PF 1.30, maks. DD 23.6%, wynik +9,625 zł.
- Dla porównania kup i trzymaj SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.7%, maks. obsunięcie 29.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +12.6%, maks. obsunięcie 38.9% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +5.0%, wynik zamkniętych transakcji +11,666 zł.
- Pominięte sygnały: brak wolnego miejsca: 11262, spółka już w portfelu: 710, za mało kapitału na 1 akcję przy tym ryzyku: 56, zysk netto przy 1R < 0.8 R (koszty): 17
- Uniwersum: historyczny skład S&P 500 od 2008-01-01: 665/900 spółek z notowaniami w Yahoo (74%). Brakujące to głównie spółki przejęte lub wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 86 | -0.074 | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 102 | +0.200 | tak |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 100 | +0.113 | tak |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | 194 | +0.146 | tak |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 72 | +0.588 | tak |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | 203 | +0.359 | tak |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | 120 | +0.298 | tak |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | 185 | +0.040 | tak |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | 95 | +0.242 | tak |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 115 | +0.092 | tak |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 104 | -0.017 | nie |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 128 | +0.127 | tak |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 125 | +0.123 | tak |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 121 | +0.114 | tak |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 117 | +0.195 | tak |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | 109 | +0.276 | tak |

## Powrót do średniej (RSI(2) nad SMA200) — US: odrzucona

- profit factor 0.81 (wymagane ≥ 1.3)
- expectancy po kosztach -0.030 R (wymagane > 0)
- maks. obsunięcie 32.4% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 4387 transakcji, expectancy -0.016 R, PF 0.89, maks. DD 38.6%, wynik -3,766 zł.
- Dla porównania kup i trzymaj SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.7%, maks. obsunięcie 29.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +12.6%, maks. obsunięcie 38.9% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR -1.8%, wynik zamkniętych transakcji -2,471 zł.
- Pominięte sygnały: brak wolnego miejsca: 17252, spółka już w portfelu: 1280, za mało kapitału na 1 akcję przy tym ryzyku: 375, zysk netto przy 1R < 0.8 R (koszty): 10
- Uniwersum: historyczny skład S&P 500 od 2008-01-01: 665/900 spółek z notowaniami w Yahoo (74%). Brakujące to głównie spółki przejęte lub wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 709 | -0.008 | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 623 | -0.004 | nie |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 707 | -0.015 | nie |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 724 | -0.011 | nie |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 915 | +0.010 | tak |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 901 | +0.012 | tak |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 868 | +0.006 | tak |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 868 | -0.022 | nie |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 883 | -0.029 | nie |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 4.0} | 909 | -0.020 | nie |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 684 | -0.006 | nie |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 798 | +0.046 | tak |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 739 | +0.018 | tak |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 764 | -0.001 | nie |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"rsi_max": 10, "max_hold": 5, "stop_atr": 4.0} | 972 | -0.010 | nie |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | {"rsi_max": 10, "max_hold": 5, "stop_atr": 4.0} | 1043 | -0.009 | nie |

## Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) — US: odrzucona

- profit factor 0.85 (wymagane ≥ 1.3)
- expectancy po kosztach -0.052 R (wymagane > 0)
- maks. obsunięcie 37.0% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 2110 transakcji, expectancy -0.019 R, PF 0.92, maks. DD 41.9%, wynik -3,093 zł.
- Dla porównania kup i trzymaj SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.7%, maks. obsunięcie 29.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +12.6%, maks. obsunięcie 38.9% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR -2.6%, wynik zamkniętych transakcji -3,382 zł.
- Pominięte sygnały: brak wolnego miejsca: 15299, za mało kapitału na 1 akcję przy tym ryzyku: 690, spółka już w portfelu: 446, zysk netto przy 1R < 0.8 R (koszty): 122
- Uniwersum: historyczny skład S&P 500 od 2008-01-01: 665/900 spółek z notowaniami w Yahoo (74%). Brakujące to głównie spółki przejęte lub wycofane — pozostałe skrzywienie przetrwania działa na korzyść wyników.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 293 | -0.083 | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 336 | -0.018 | nie |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 372 | -0.053 | nie |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 370 | -0.018 | nie |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 1.5} | 474 | +0.067 | tak |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 1.5} | 489 | +0.068 | tak |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 376 | +0.096 | tak |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 385 | -0.007 | nie |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 399 | +0.003 | tak |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 380 | +0.037 | tak |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 369 | +0.010 | tak |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 371 | +0.036 | tak |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 367 | -0.048 | nie |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 381 | -0.009 | nie |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 395 | -0.016 | nie |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | {"lookback": 3, "target_r": 1.5, "stop_atr": 3.0} | 391 | +0.014 | tak |

## ORB — przełamanie pierwszej godziny (intraday) — US: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 816 transakcji, expectancy -0.076 R, PF 0.62, maks. DD 32.6%, wynik -3,246 zł.
- Okres sprawdzianu: 2024-07-10 → 2026-12-07, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- ORB na świecach 60 min (Yahoo: ok. 2 lata), 34 spółek z bieżącej listy US; kolejność w świecy nieznana — stop liczony przed celem.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2024-01-10→2024-07-10 | 2024-07-10→2024-10-10 | {"target_r": 1.5, "bullish_or": true, "trend": true} | 145 | -0.059 | nie |
| 2024-04-10→2024-10-10 | 2024-10-10→2025-01-10 | {"target_r": 1.5, "bullish_or": true, "trend": true} | 128 | -0.093 | nie |
| 2024-07-10→2025-01-10 | 2025-01-10→2025-04-10 | {"target_r": 3.0, "bullish_or": true, "trend": true} | 135 | -0.110 | nie |
| 2024-10-10→2025-04-10 | 2025-04-10→2025-07-10 | {"target_r": 3.0, "bullish_or": true, "trend": true} | 120 | -0.026 | nie |
| 2025-01-10→2025-07-10 | 2025-07-10→2025-10-10 | {"target_r": 1.5, "bullish_or": false, "trend": true} | 163 | -0.042 | nie |
| 2025-04-10→2025-10-10 | 2025-10-10→2026-01-10 | {"target_r": 3.0, "bullish_or": true, "trend": false} | 250 | -0.033 | nie |
| 2025-07-10→2026-01-10 | 2026-01-10→2026-04-10 | {"target_r": 3.0, "bullish_or": true, "trend": true} | 154 | -0.067 | nie |
| 2025-10-10→2026-04-10 | 2026-04-10→2026-07-10 | {"target_r": 3.0, "bullish_or": true, "trend": true} | 124 | -0.103 | nie |
| 2026-01-10→2026-07-10 | 2026-07-10→2026-10-10 | {"target_r": 1.5, "bullish_or": true, "trend": true} | 211 | -0.050 | nie |
| 2026-04-10→2026-10-10 | 2026-10-10→2026-12-08 | {"target_r": 1.5, "bullish_or": true, "trend": true} | 283 | -0.031 | nie |

## Trend + wybicie z bazy (SEPA) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-07): CAGR +10.8%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +21.4%, maks. obsunięcie 37.2% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- Uniwersum GPW: bieżąca lista 29 spółek (brak publicznego historycznego składu WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | — | 0 | — | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | — | 0 | — | nie |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | — | 0 | — | nie |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | — | 0 | — | nie |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | — | 0 | — | nie |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | — | 0 | — | nie |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | — | 0 | — | nie |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | — | 0 | — | nie |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | — | 0 | — | nie |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | — | 0 | — | nie |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | — | 0 | — | nie |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | — | 0 | — | nie |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | — | 0 | — | nie |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | — | 0 | — | nie |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | — | 0 | — | nie |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | — | 0 | — | nie |

## Trend + wybicie z bazy (SEPA) — GPW — wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki: tylko informacyjnie (dopuszczona)

- spełnia wszystkie warunki bramki
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 286 transakcji, expectancy +0.428 R, PF 2.16, maks. DD 12.7%, wynik +65,700 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-07): CAGR +10.8%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +21.4%, maks. obsunięcie 37.2% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +7.3%, wynik zamkniętych transakcji +57,848 zł.
- Pominięte sygnały: spółka już w portfelu: 630, brak wolnego miejsca: 352, zysk netto przy 1R < 0.8 R (koszty): 203
- Uniwersum GPW: bieżąca lista 29 spółek (brak publicznego historycznego składu WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | 37 | -0.113 | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 32 | +0.376 | tak |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | 33 | +0.070 | tak |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 35 | +1.010 | tak |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 39 | +0.566 | tak |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 46 | +0.542 | tak |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 56 | +0.239 | tak |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 60 | +0.603 | tak |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 56 | +0.782 | tak |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 42 | +0.435 | tak |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 39 | +0.588 | tak |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 31 | +2.030 | tak |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | 33 | +1.886 | tak |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 47 | +0.533 | tak |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | 46 | +0.574 | tak |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | 77 | +0.457 | tak |

## Powrót do średniej (RSI(2) nad SMA200) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-07): CAGR +10.8%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +21.4%, maks. obsunięcie 37.2% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- Uniwersum GPW: bieżąca lista 29 spółek (brak publicznego historycznego składu WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | — | 0 | — | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | — | 0 | — | nie |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | — | 0 | — | nie |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | — | 0 | — | nie |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | — | 0 | — | nie |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | — | 0 | — | nie |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | — | 0 | — | nie |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | — | 0 | — | nie |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | — | 0 | — | nie |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | — | 0 | — | nie |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | — | 0 | — | nie |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | — | 0 | — | nie |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | — | 0 | — | nie |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | — | 0 | — | nie |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | — | 0 | — | nie |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | — | 0 | — | nie |

## Powrót do średniej (RSI(2) nad SMA200) — GPW — wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki: tylko informacyjnie (odrzucona)

- profit factor 1.24 (wymagane ≥ 1.3)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 984 transakcji, expectancy +0.038 R, PF 1.22, maks. DD 14.4%, wynik +12,327 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-07): CAGR +10.8%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +21.4%, maks. obsunięcie 37.2% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +2.0%, wynik zamkniętych transakcji +11,372 zł.
- Pominięte sygnały: zysk netto przy 1R < 0.8 R (koszty): 1453, spółka już w portfelu: 718, brak wolnego miejsca: 119
- Uniwersum GPW: bieżąca lista 29 spółek (brak publicznego historycznego składu WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 128 | +0.048 | tak |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 151 | +0.057 | tak |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 115 | +0.058 | tak |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 164 | +0.085 | tak |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 106 | +0.070 | tak |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"rsi_max": 10, "max_hold": 5, "stop_atr": 2.5} | 211 | +0.072 | tak |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 98 | +0.116 | tak |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 126 | +0.146 | tak |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 128 | +0.120 | tak |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 116 | +0.090 | tak |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"rsi_max": 10, "max_hold": 10, "stop_atr": 2.5} | 246 | +0.036 | tak |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 166 | +0.065 | tak |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 180 | +0.055 | tak |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 4.0} | 248 | +0.014 | tak |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"rsi_max": 5, "max_hold": 10, "stop_atr": 2.5} | 169 | -0.014 | nie |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | {"rsi_max": 5, "max_hold": 5, "stop_atr": 2.5} | 209 | -0.001 | nie |

## Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-07): CAGR +10.8%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +21.4%, maks. obsunięcie 37.2% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- Uniwersum GPW: bieżąca lista 29 spółek (brak publicznego historycznego składu WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | — | 0 | — | nie |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | — | 0 | — | nie |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | — | 0 | — | nie |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | — | 0 | — | nie |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | — | 0 | — | nie |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | — | 0 | — | nie |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | — | 0 | — | nie |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | — | 0 | — | nie |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | — | 0 | — | nie |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | — | 0 | — | nie |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | — | 0 | — | nie |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | — | 0 | — | nie |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | — | 0 | — | nie |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | — | 0 | — | nie |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | — | 0 | — | nie |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | — | 0 | — | nie |

## Swing 2–10 dni (cofnięcie w trendzie, kupno stop nad szczytem) — GPW — wrażliwość: kapitał 30,000 zł — nie jest decyzją bramki: tylko informacyjnie (odrzucona)

- profit factor 1.11 (wymagane ≥ 1.3)
- maks. obsunięcie 15.4% (limit 15%)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 687 transakcji, expectancy +0.045 R, PF 1.17, maks. DD 15.5%, wynik +10,430 zł.
- Dla porównania kup i trzymaj ETFBW20TR.WA (2019-01-07 → 2026-12-07): CAGR +10.8%, maks. obsunięcie 43.7%.
- Kup i trzymaj po równo całe uniwersum badania (2011-01-03 → 2026-12-07, rebalans roczny, waluta rynku): CAGR +21.4%, maks. obsunięcie 37.2% — to samo skrzywienie przetrwania co w strategii.
- Okres sprawdzianu: 2011-01-03 → 2026-12-07, CAGR +1.1%, wynik zamkniętych transakcji +5,904 zł.
- Pominięte sygnały: zysk netto przy 1R < 0.8 R (koszty): 506, spółka już w portfelu: 231, brak wolnego miejsca: 191, za mało kapitału na 1 akcję przy tym ryzyku: 7
- Uniwersum GPW: bieżąca lista 29 spółek (brak publicznego historycznego składu WIG20/mWIG40) — wyniki zawyżone przez skrzywienie przetrwania.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 59 | +0.200 | tak |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 67 | +0.214 | tak |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 70 | +0.158 | tak |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 105 | +0.155 | tak |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 130 | +0.037 | tak |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 141 | +0.003 | tak |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 120 | -0.013 | nie |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 114 | +0.122 | tak |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 106 | +0.138 | tak |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 3.0} | 93 | +0.029 | tak |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 141 | +0.024 | tak |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 1.5} | 32 | +0.228 | tak |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | {"lookback": 5, "target_r": 3.0, "stop_atr": 1.5} | 32 | +0.228 | tak |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | {"lookback": 5, "target_r": 1.5, "stop_atr": 3.0} | 158 | +0.041 | tak |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 170 | +0.055 | tak |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | {"lookback": 3, "target_r": 3.0, "stop_atr": 3.0} | 219 | +0.071 | tak |

## ORB — przełamanie pierwszej godziny (intraday) — GPW: odrzucona

- za mało transakcji na sprawdzianie: 0 (wymagane ≥ 100)
- profit factor — (wymagane ≥ 1.3)
- expectancy po kosztach — (wymagane > 0)
- Informacyjnie, bez zasady „okno bez przewagi nie handluje” (zawsze najlepszy parametr): 0 transakcji, expectancy — R, PF —, maks. DD 0.0%, wynik +0 zł.
- Okres sprawdzianu: 2024-07-08 → 2026-12-07, CAGR +0.0%, wynik zamkniętych transakcji +0 zł.
- ORB na świecach 60 min (Yahoo: ok. 2 lata), 29 spółek z bieżącej listy GPW; kolejność w świecy nieznana — stop liczony przed celem.

| Optymalizacja | Sprawdzian | Parametry | Transakcje (opt.) | Expectancy (opt.) | Handel |
|---|---|---|---:|---:|---|
| 2024-01-08→2024-07-08 | 2024-07-08→2024-10-08 | — | 0 | — | nie |
| 2024-04-08→2024-10-08 | 2024-10-08→2025-01-08 | — | 0 | — | nie |
| 2024-07-08→2025-01-08 | 2025-01-08→2025-04-08 | — | 0 | — | nie |
| 2024-10-08→2025-04-08 | 2025-04-08→2025-07-08 | — | 0 | — | nie |
| 2025-01-08→2025-07-08 | 2025-07-08→2025-10-08 | — | 0 | — | nie |
| 2025-04-08→2025-10-08 | 2025-10-08→2026-01-08 | — | 0 | — | nie |
| 2025-07-08→2026-01-08 | 2026-01-08→2026-04-08 | — | 0 | — | nie |
| 2025-10-08→2026-04-08 | 2026-04-08→2026-07-08 | — | 0 | — | nie |
| 2026-01-08→2026-07-08 | 2026-07-08→2026-10-08 | — | 0 | — | nie |
| 2026-04-08→2026-10-08 | 2026-10-08→2026-12-08 | — | 0 | — | nie |
