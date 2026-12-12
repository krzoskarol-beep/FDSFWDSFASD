# Kontrola obsunięcia i koszty GPW

Wygenerowano: 2026-12-07 21:56 UTC. Bramka bez zmian: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, maks. obsunięcie ≤ 15%. Progów nie ruszano.

Liczby w tabeli to **zszyty sprawdzian** (parametry, a przy ostatnim wierszu USA także wariant, wybrane tylko na oknie uczącym). Metryki pojedynczych okien są w bazie `research_results` (pola `oos_trades`, `oos_profit_factor`, `oos_expectancy_r`, `oos_max_dd_pct`, `oos_return_pct`) i w tabelach okien poniżej. Każde okno testowe startuje od własnego kapitału; bramka patrzy na krzywą zszytą.

## Trend SEPA, USA — przed i po

„Przed” to wariant `baza`: 5 pozycji, ryzyko 0,75% kapitału, bez filtra reżimu i bez skalowania ATR. Koszty bez zmian (0,1% + 0,02 USD na akcję w każdą stronę). Liczby mogą lekko różnić się od wcześniejszego `badanie-strategii.md`, gdy pamięć notowań ma inne pokrycie spółek wycofanych — reguły i bramka są te same.

| Wariant | Bramka | Transakcje | PF | EV R | Maks. DD | CAGR | Zwrot netto | SPY CAGR | Równa waga CAGR |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baza | odrzucona | 560 | 1.33 | +0.194 | 26.4% | +4.3% | +9,645 zł | +15.8% | +12.6% |
| reżim SMA200 | odrzucona | 520 | 1.28 | +0.186 | 18.1% | +3.5% | +7,323 zł | +15.8% | +12.6% |
| ryzyko ATR | odrzucona | 543 | 1.39 | +0.239 | 20.5% | +4.4% | +9,975 zł | +15.8% | +12.6% |
| ekspozycja reżimu | odrzucona | 535 | 1.44 | +0.288 | 22.3% | +6.0% | +15,129 zł | +15.8% | +12.6% |
| 8 pozycji, ryzyko 0,5% | odrzucona | 805 | 1.23 | +0.176 | 24.8% | +3.8% | +8,107 zł | +15.8% | +12.6% |
| 10 pozycji, ryzyko 0,5% | odrzucona | 1028 | 1.50 | +0.291 | 21.1% | +7.6% | +22,080 zł | +15.8% | +12.6% |
| reżim + ATR | odrzucona | 572 | 1.28 | +0.218 | 17.7% | +3.7% | +7,761 zł | +15.8% | +12.6% |
| reżim + 8 pozycji | odrzucona | 871 | 1.17 | +0.125 | 23.0% | +2.6% | +4,953 zł | +15.8% | +12.6% |
| ATR + 8 pozycji | odrzucona | 740 | 1.33 | +0.244 | 23.8% | +4.7% | +10,900 zł | +15.8% | +12.6% |
| ekspozycja + ATR | odrzucona | 600 | 1.42 | +0.276 | 26.3% | +5.6% | +13,663 zł | +15.8% | +12.6% |
| reżim + ATR + 8 pozycji | odrzucona | 888 | 1.16 | +0.120 | 24.8% | +2.7% | +5,184 zł | +15.8% | +12.6% |
| Weinstein stage 2 SPY | odrzucona | 518 | 1.36 | +0.202 | 19.1% | +3.5% | +7,428 zł | +15.8% | +12.6% |
| pauza po 3 stratach | odrzucona | 569 | 1.56 | +0.283 | 16.6% | +6.7% | +17,906 zł | +15.8% | +12.6% |
| reżim + pauza | odrzucona | 550 | 1.35 | +0.195 | 25.0% | +4.0% | +8,590 zł | +15.8% | +12.6% |
| stage2 + ATR | odrzucona | 585 | 1.24 | +0.110 | 22.9% | +2.6% | +5,099 zł | +15.8% | +12.6% |
| szablon 8 + RS | odrzucona | 541 | 1.49 | +0.270 | 18.9% | +6.2% | +16,160 zł | +15.8% | +12.6% |
| szablon 8 + RS + reżim | odrzucona | 558 | 1.54 | +0.295 | 16.8% | +6.1% | +15,646 zł | +15.8% | +12.6% |
| szablon 8 + RS + stage2 | odrzucona | 529 | 1.45 | +0.220 | 20.5% | +4.2% | +9,126 zł | +15.8% | +12.6% |
| wybór wariantu w oknie uczącym | odrzucona | 736 | 1.52 | +0.274 | 17.1% | +6.7% | +18,263 zł | +15.8% | +12.6% |

### Werdykt USA

Żaden wariant trendu SEPA w USA **nie przeszedł bramki**. Handlu nie włączam. Tabela pokazuje, czy da się ściąć obsunięcie bez gubienia przewagi; nie jest pozwoleniem, żeby wybrać najładniejszy wiersz po fakcie.
Wiersz „wybór wariantu w oknie uczącym” jest jedynym, który nie zagląda w to, który filtr wygrał na sprawdzianie. Pozostałe warianty były ustalone z góry (osobno i w kombinacjach).

### baza: odrzucona

- maks. obsunięcie 26.4% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 30 | 1.09 | +0.067 | 13.6% | +0.2% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 27 | 1.48 | +0.105 | 4.5% | +5.7% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | baza | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | tak | 60 | 2.25 | +0.250 | 4.8% | +11.7% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 30 | 0.43 | -0.323 | 12.2% | +1.3% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | baza | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 67 | 1.24 | +0.127 | 9.9% | +5.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | baza | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 28 | 0.28 | -0.419 | 7.9% | -7.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | baza | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 39 | 1.12 | +0.167 | 7.9% | +2.0% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | baza | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 33 | 1.28 | +0.137 | 6.5% | +8.7% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 44 | 0.32 | -0.430 | 21.3% | -9.7% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 1.10 | -0.018 | 15.7% | +2.5% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 0.62 | -0.293 | 10.0% | -3.6% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 1.54 | +0.399 | 11.5% | +16.8% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | baza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 26 | 0.81 | -0.111 | 9.9% | +12.1% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | baza | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 40 | 1.33 | +0.251 | 11.9% | +11.0% |

### reżim SMA200: odrzucona

- profit factor 1.28 (wymagane ≥ 1.3)
- maks. obsunięcie 18.1% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 49 | 0.68 | -0.167 | 8.7% | -6.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | reżim SMA200 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.75 | -0.129 | 17.0% | -5.8% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 27 | 1.48 | +0.105 | 4.5% | +5.7% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | reżim SMA200 | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | tak | 56 | 2.49 | +0.275 | 4.4% | +14.7% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 29 | 0.40 | -0.333 | 10.8% | -5.8% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | reżim SMA200 | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 56 | 1.57 | +0.275 | 11.5% | +10.3% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | reżim SMA200 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 28 | 0.48 | -0.436 | 10.7% | -2.4% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim SMA200 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 1.14 | +0.175 | 7.9% | +2.1% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 0.98 | +0.059 | 6.1% | +7.1% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | reżim SMA200 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 18 | 0.68 | -0.361 | 8.0% | -3.1% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 0.88 | -0.126 | 9.0% | +0.7% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 1.54 | +0.399 | 11.5% | +16.8% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | reżim SMA200 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 29 | 0.72 | -0.134 | 9.9% | +7.7% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | reżim SMA200 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 1.46 | +0.349 | 12.6% | +12.6% |

### ryzyko ATR: odrzucona

- maks. obsunięcie 20.5% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.66 | -0.129 | 17.4% | -7.7% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 27 | 1.64 | +0.105 | 5.4% | +7.1% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 66 | 1.58 | +0.210 | 6.9% | +17.1% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 31 | 0.41 | -0.304 | 10.7% | -2.4% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 67 | 1.25 | +0.127 | 11.5% | +5.7% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 24 | 0.62 | -0.146 | 9.5% | -3.8% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 37 | 0.71 | -0.071 | 6.6% | -3.3% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 31 | 1.32 | +0.352 | 8.4% | +7.9% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 40 | 0.41 | -0.449 | 19.1% | -4.6% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 34 | 0.57 | -0.210 | 5.7% | -1.0% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | ryzyko ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 34 | 0.47 | -0.346 | 9.8% | -6.7% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 2.37 | +0.561 | 7.0% | +27.4% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | ryzyko ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 1.54 | +0.002 | 9.5% | +7.3% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | ryzyko ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 1.91 | +0.536 | 8.3% | +13.6% |

### ekspozycja reżimu: odrzucona

- maks. obsunięcie 22.3% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 31 | 1.14 | +0.184 | 9.1% | +6.9% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.75 | -0.129 | 17.0% | -5.8% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 1.10 | +0.070 | 8.1% | +8.4% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 39 | 1.52 | +0.256 | 7.5% | +19.6% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 30 | 0.37 | -0.363 | 11.2% | -2.3% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 65 | 1.05 | +0.035 | 13.6% | +1.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 59 | 0.63 | -0.150 | 16.7% | -8.3% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 36 | 0.80 | -0.087 | 6.9% | -2.5% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 36 | 0.99 | +0.021 | 8.6% | +7.2% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | ekspozycja reżimu | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 26 | 1.05 | -0.082 | 10.6% | -0.6% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.80 | -0.202 | 9.5% | -0.3% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 1.77 | +0.554 | 8.5% | +21.2% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | ekspozycja reżimu | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 27 | 0.67 | -0.215 | 11.7% | +7.4% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | ekspozycja reżimu | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 1.46 | +0.349 | 12.6% | +12.6% |

### 8 pozycji, ryzyko 0,5%: odrzucona

- profit factor 1.23 (wymagane ≥ 1.3)
- maks. obsunięcie 24.8% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 42 | 1.33 | +0.264 | 9.7% | +4.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 52 | 1.44 | +0.252 | 8.4% | +12.3% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 54 | 1.31 | +0.165 | 8.1% | +18.7% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 53 | 0.64 | -0.254 | 14.7% | +2.8% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 96 | 1.50 | +0.217 | 10.0% | +9.2% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 50 | 0.55 | -0.402 | 12.2% | -3.3% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 70 | 0.83 | -0.046 | 10.0% | -3.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 1.44 | +0.209 | 5.2% | +10.6% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 39 | 0.26 | -0.381 | 10.6% | -3.7% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 53 | 0.77 | -0.164 | 11.8% | -0.9% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 0.39 | -0.443 | 14.2% | -9.7% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 42 | 3.21 | +0.763 | 3.6% | +14.7% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | 8 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 42 | 0.69 | -0.193 | 5.8% | +1.0% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | 8 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 51 | 0.94 | -0.030 | 6.0% | +2.6% |

### 10 pozycji, ryzyko 0,5%: odrzucona

- maks. obsunięcie 21.1% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 49 | 1.46 | +0.339 | 9.5% | +5.8% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 1.50 | +0.283 | 8.7% | +13.9% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 64 | 1.43 | +0.311 | 7.6% | +20.7% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 74 | 0.47 | -0.360 | 18.7% | +0.4% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 66 | 0.79 | -0.197 | 8.4% | +15.7% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 42 | 0.88 | -0.103 | 4.8% | +3.4% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 91 | 0.93 | -0.016 | 11.1% | -1.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 56 | 1.62 | +0.465 | 5.1% | +13.8% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 44 | 0.28 | -0.360 | 10.5% | -3.4% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 131 | 1.81 | +0.187 | 5.6% | +11.9% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 71 | 0.75 | -0.216 | 16.3% | -3.1% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 51 | 0.72 | -0.125 | 6.3% | -0.3% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 57 | 2.59 | +0.699 | 4.5% | +17.4% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 52 | 0.62 | -0.225 | 8.4% | -0.4% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 57 | 1.12 | +0.082 | 5.5% | +5.3% |

### reżim + ATR: odrzucona

- profit factor 1.28 (wymagane ≥ 1.3)
- maks. obsunięcie 17.7% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | reżim + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 48 | 0.62 | -0.147 | 10.7% | -7.4% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | reżim + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.66 | -0.129 | 17.4% | -7.7% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | reżim + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 1.15 | +0.070 | 7.8% | +8.9% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | reżim + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 1.58 | +0.311 | 7.9% | +15.2% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 29 | 0.39 | -0.333 | 9.8% | -5.8% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | reżim + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 56 | 1.48 | +0.287 | 13.0% | +10.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | reżim + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 31 | 0.38 | -0.516 | 12.8% | -6.4% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 44 | 0.56 | -0.170 | 10.3% | -7.0% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 0.55 | -0.117 | 6.9% | +1.7% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | reżim + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 67 | 2.00 | +0.236 | 6.6% | +14.6% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | reżim + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 11 | 0.92 | +0.057 | 3.3% | -0.6% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 31 | 0.37 | -0.400 | 11.1% | -7.4% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | reżim + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 2.37 | +0.561 | 7.0% | +27.4% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | reżim + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 33 | 0.93 | -0.201 | 8.0% | +0.4% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | reżim + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 2.11 | +0.623 | 7.9% | +15.0% |

### reżim + 8 pozycji: odrzucona

- profit factor 1.17 (wymagane ≥ 1.3)
- maks. obsunięcie 23.0% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 76 | 0.79 | -0.120 | 8.3% | -3.7% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 44 | 1.16 | +0.144 | 12.8% | +1.9% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 41 | 1.70 | +0.172 | 4.4% | +6.9% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 54 | 1.41 | +0.206 | 8.1% | +17.7% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.57 | -0.300 | 14.2% | -3.6% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 90 | 1.57 | +0.266 | 11.4% | +10.5% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 106 | 0.62 | -0.184 | 15.4% | -10.8% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 1.09 | +0.156 | 9.8% | +1.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 47 | 1.37 | +0.231 | 5.4% | +10.3% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 35 | 0.30 | -0.330 | 9.7% | -2.8% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 24 | 1.00 | -0.062 | 6.7% | -0.1% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 63 | 0.37 | -0.444 | 14.4% | -10.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 42 | 3.21 | +0.763 | 3.6% | +14.7% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 41 | 0.70 | -0.175 | 6.7% | -2.1% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 44 | 1.42 | +0.198 | 5.5% | +6.8% |

### ATR + 8 pozycji: odrzucona

- maks. obsunięcie 23.8% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 42 | 1.27 | +0.264 | 10.3% | +3.4% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 49 | 1.43 | +0.412 | 8.3% | +13.3% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 1.41 | +0.307 | 7.8% | +19.9% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 53 | 0.62 | -0.254 | 15.0% | +2.2% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 49 | 0.82 | -0.115 | 8.5% | +17.3% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.38 | -0.579 | 14.8% | -8.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 54 | 0.68 | -0.082 | 8.5% | -3.8% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 1.26 | +0.209 | 5.4% | +9.5% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 56 | 0.36 | -0.447 | 20.7% | -6.3% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 47 | 0.88 | -0.037 | 7.0% | +0.3% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 58 | 0.52 | -0.446 | 12.1% | -7.5% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 43 | 3.06 | +0.570 | 4.3% | +15.7% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 44 | 0.71 | -0.215 | 5.8% | -2.1% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 54 | 0.97 | +0.004 | 6.8% | +3.5% |

### ekspozycja + ATR: odrzucona

- maks. obsunięcie 26.3% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 29 | 1.20 | +0.289 | 9.8% | +5.6% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.66 | -0.129 | 17.4% | -7.7% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 1.15 | +0.070 | 7.8% | +8.9% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 1.58 | +0.311 | 7.9% | +15.2% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 30 | 0.36 | -0.373 | 10.2% | -4.0% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 65 | 1.07 | +0.035 | 14.8% | +1.6% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 60 | 0.61 | -0.153 | 17.8% | -10.0% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 35 | 0.70 | -0.076 | 6.7% | -3.4% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 36 | 0.64 | +0.021 | 8.1% | +3.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 67 | 2.00 | +0.236 | 6.6% | +14.6% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 20 | 0.99 | +0.049 | 6.0% | -1.1% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | ekspozycja + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 31 | 0.41 | -0.372 | 10.1% | -6.7% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 37 | 2.37 | +0.561 | 7.0% | +27.4% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.70 | -0.435 | 11.4% | +12.9% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 2.11 | +0.623 | 7.9% | +15.0% |

### reżim + ATR + 8 pozycji: odrzucona

- profit factor 1.16 (wymagane ≥ 1.3)
- maks. obsunięcie 24.8% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 76 | 0.70 | -0.174 | 10.2% | -6.3% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 44 | 1.07 | +0.144 | 13.6% | +0.9% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 41 | 1.80 | +0.172 | 5.7% | +8.4% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 1.51 | +0.350 | 7.8% | +18.9% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.56 | -0.300 | 14.6% | -4.0% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 90 | 1.51 | +0.220 | 12.4% | +10.7% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 102 | 0.63 | -0.193 | 16.2% | -9.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 60 | 1.09 | +0.194 | 10.2% | +1.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 55 | 0.94 | +0.024 | 6.9% | +5.4% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 49 | 0.35 | -0.463 | 20.0% | -5.5% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 25 | 0.91 | -0.118 | 7.3% | -0.8% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 0.51 | -0.480 | 13.5% | -8.1% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 43 | 3.06 | +0.570 | 4.3% | +15.7% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 39 | 0.83 | -0.145 | 6.3% | -0.8% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 50 | 1.22 | +0.108 | 6.4% | +6.6% |

### Weinstein stage 2 SPY: odrzucona

- maks. obsunięcie 19.1% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 23 | 0.61 | -0.281 | 9.4% | -4.5% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 22 | 0.86 | -0.050 | 10.4% | -2.2% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 36 | 0.85 | -0.074 | 13.6% | +1.5% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 25 | 2.43 | +0.549 | 5.3% | +23.3% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.72 | -0.209 | 15.8% | -4.8% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 33 | 2.76 | +0.598 | 7.1% | +13.5% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 62 | 0.53 | -0.239 | 18.1% | -11.5% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 47 | 1.22 | +0.122 | 5.2% | +2.1% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 19 | 0.37 | -0.334 | 5.8% | -1.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 64 | 2.25 | +0.269 | 4.8% | +12.8% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 5 | 0.00 | -1.224 | 4.5% | -3.5% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 18 | 0.82 | -0.148 | 4.9% | +3.0% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 22 | 4.06 | +0.928 | 2.8% | +15.2% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | Weinstein stage 2 SPY | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 19 | 0.57 | -0.298 | 4.4% | +5.4% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 20, "stop_atr": 3.5} | tak | 54 | 1.12 | +0.072 | 4.8% | +1.2% |

### pauza po 3 stratach: odrzucona

- maks. obsunięcie 16.6% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 37 | 0.94 | -0.030 | 6.4% | +2.4% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 24 | 1.05 | +0.020 | 7.1% | +0.5% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 30 | 1.44 | +0.178 | 7.4% | +8.5% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 68 | 1.26 | +0.100 | 7.6% | +17.2% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 40 | 0.63 | -0.228 | 16.5% | +3.1% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.51 | -0.331 | 8.4% | +11.7% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 28 | 1.16 | +0.156 | 10.5% | +4.9% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 42 | 1.21 | +0.099 | 8.9% | +2.8% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 0.95 | -0.049 | 8.1% | +2.2% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 38 | 0.36 | -0.389 | 17.6% | -4.7% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 31 | 3.35 | +0.520 | 4.3% | +10.9% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | pauza po 3 stratach | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 29 | 0.84 | -0.078 | 5.0% | +1.3% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 0.84 | -0.157 | 10.5% | -0.5% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 33 | 1.85 | +0.525 | 7.6% | +22.1% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 26 | 0.54 | -0.222 | 6.5% | -3.3% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | pauza po 3 stratach | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 27 | 1.00 | +0.099 | 4.9% | +2.2% |

### reżim + pauza: odrzucona

- maks. obsunięcie 25.0% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | reżim + pauza | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 46 | 0.62 | -0.204 | 9.8% | -6.2% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 27 | 1.41 | +0.240 | 9.8% | +4.7% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 30 | 1.44 | +0.178 | 7.4% | +8.5% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 24 | 3.30 | +0.407 | 4.3% | +13.8% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 40 | 0.55 | -0.294 | 16.2% | -7.7% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | reżim + pauza | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 58 | 1.59 | +0.324 | 13.3% | +11.6% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | reżim + pauza | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 55 | 0.68 | -0.158 | 10.6% | -4.8% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 34 | 1.27 | +0.176 | 5.1% | +2.8% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 0.99 | +0.038 | 11.0% | +5.5% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 29 | 0.32 | -0.331 | 12.7% | -5.2% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 31 | 3.35 | +0.520 | 4.3% | +10.9% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 11 | 0.92 | -0.071 | 2.9% | -0.4% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 36 | 0.49 | -0.405 | 10.3% | -5.6% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 25 | 2.87 | +0.715 | 4.8% | +12.8% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 25 | 0.36 | -0.307 | 6.1% | -3.8% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | reżim + pauza | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 27 | 0.99 | +0.083 | 6.0% | +2.6% |

### stage2 + ATR: odrzucona

- profit factor 1.24 (wymagane ≥ 1.3)
- maks. obsunięcie 22.9% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | stage2 + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 23 | 0.80 | -0.281 | 9.2% | -2.1% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | stage2 + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 22 | 0.79 | -0.165 | 10.9% | -3.0% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | stage2 + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 36 | 0.97 | -0.159 | 14.3% | +5.0% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 54 | 2.39 | +0.238 | 4.1% | +10.5% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 35 | 0.51 | -0.279 | 15.2% | -8.2% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | stage2 + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 33 | 2.64 | +0.598 | 7.8% | +13.9% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | stage2 + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 63 | 0.54 | -0.241 | 18.6% | -12.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 48 | 1.04 | +0.080 | 4.8% | +0.4% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 37 | 0.31 | -0.353 | 13.1% | -10.2% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 64 | 2.34 | +0.270 | 6.3% | +16.9% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 5 | 1.64 | +0.147 | 1.5% | +0.5% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 33 | 0.82 | -0.087 | 6.1% | +1.6% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | stage2 + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 22 | 3.27 | +0.788 | 5.4% | +16.1% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | stage2 + ATR | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 20 | 0.36 | -0.437 | 5.5% | +9.5% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | stage2 + ATR | {"base": 50, "exit_ma": 20, "stop_atr": 2.0} | tak | 58 | 1.53 | +0.336 | 7.7% | +10.0% |

### szablon 8 + RS: odrzucona

- maks. obsunięcie 18.9% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | nie | 0 | — | — | 0.0% | +0.0% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 24 | 1.22 | +0.105 | 6.3% | +1.5% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 26 | 1.58 | +0.128 | 4.5% | +6.7% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 20, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 65 | 1.46 | +0.190 | 7.3% | +18.5% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 30 | 0.43 | -0.334 | 12.3% | +1.2% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 25 | 1.23 | +0.050 | 3.8% | +12.7% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 27 | 0.51 | -0.296 | 7.4% | -5.0% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 40 | 1.26 | +0.137 | 7.9% | +4.3% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 32 | 1.37 | +0.172 | 6.5% | +8.8% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 66 | 2.00 | +0.225 | 4.8% | +11.5% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | szablon 8 + RS | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 27 | 0.99 | +0.027 | 4.7% | +2.4% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 34 | 0.74 | -0.191 | 9.3% | -1.1% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 43 | 1.05 | +0.056 | 14.1% | +9.2% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 28 | 0.58 | -0.268 | 12.0% | +5.9% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | szablon 8 + RS | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 41 | 1.28 | +0.223 | 12.5% | +10.2% |

### szablon 8 + RS + reżim: odrzucona

- maks. obsunięcie 16.8% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | szablon 8 + RS + reżim | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 26 | 0.34 | -0.390 | 10.2% | -3.5% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | szablon 8 + RS + reżim | {"base": 20, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 30 | 1.09 | +0.067 | 13.6% | +0.2% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | szablon 8 + RS + reżim | {"base": 20, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 36 | 0.95 | -0.020 | 8.4% | +6.3% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 54 | 2.45 | +0.278 | 4.1% | +14.3% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | szablon 8 + RS + reżim | {"base": 20, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 30 | 0.37 | -0.360 | 11.7% | -6.9% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 21 | 1.47 | +0.208 | 4.4% | +13.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 20, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 59 | 0.66 | -0.133 | 15.4% | -7.3% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 38 | 1.28 | +0.143 | 7.9% | +4.4% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 28 | 1.36 | +0.229 | 6.2% | +11.2% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | szablon 8 + RS + reżim | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | szablon 8 + RS + reżim | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 66 | 2.00 | +0.225 | 4.8% | +11.5% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 11 | 0.97 | -0.011 | 2.8% | -0.2% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 33 | 0.76 | -0.165 | 9.3% | -0.9% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 43 | 1.05 | +0.056 | 14.1% | +9.2% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 25 | 0.73 | -0.168 | 10.7% | +8.4% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | szablon 8 + RS + reżim | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 38 | 1.39 | +0.316 | 13.2% | +11.8% |

### szablon 8 + RS + stage2: odrzucona

- maks. obsunięcie 20.5% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | szablon 8 + RS + stage2 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 23 | 0.37 | -0.451 | 10.1% | -6.7% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 21 | 1.37 | +0.251 | 8.0% | +2.3% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 37 | 0.74 | -0.158 | 14.3% | -0.8% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 25 | 2.43 | +0.549 | 5.3% | +23.3% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 35 | 0.75 | -0.163 | 15.6% | -4.5% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 20, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 32 | 3.01 | +0.557 | 5.8% | +14.0% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 20, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 63 | 0.51 | -0.231 | 18.2% | -11.8% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 48 | 1.15 | +0.098 | 5.5% | +1.5% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | szablon 8 + RS + stage2 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 19 | 0.37 | -0.334 | 5.8% | -1.0% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | nie | 0 | — | — | 0.0% | +0.0% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 65 | 2.02 | +0.223 | 4.8% | +11.1% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | szablon 8 + RS + stage2 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 5 | 0.00 | -1.234 | 4.5% | -3.6% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | szablon 8 + RS + stage2 | {"base": 50, "exit_ma": 50, "stop_atr": 2.0, "require_rs": true, "tt_min": 8} | tak | 18 | 0.79 | -0.159 | 4.9% | +1.2% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | szablon 8 + RS + stage2 | {"base": 50, "exit_ma": 50, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 25 | 2.42 | +0.542 | 5.6% | +9.6% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | szablon 8 + RS + stage2 | {"base": 20, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 36 | 0.77 | -0.072 | 3.5% | -1.5% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | szablon 8 + RS + stage2 | {"base": 50, "exit_ma": 20, "stop_atr": 3.5, "require_rs": true, "tt_min": 8} | tak | 54 | 1.12 | +0.072 | 4.8% | +1.2% |

### wybór wariantu w oknie uczącym: odrzucona

- maks. obsunięcie 17.1% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 23 | 0.61 | -0.281 | 9.4% | -4.5% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 22 | 0.86 | -0.050 | 10.4% | -2.2% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 1.50 | +0.283 | 8.7% | +13.9% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 1.41 | +0.307 | 7.8% | +19.9% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.57 | -0.300 | 14.2% | -3.6% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 49 | 0.82 | -0.115 | 8.5% | +17.3% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.38 | -0.579 | 14.8% | -8.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 1.09 | +0.156 | 9.8% | +1.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 47 | 1.37 | +0.231 | 5.4% | +10.3% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 44 | 0.28 | -0.360 | 10.5% | -3.4% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim + pauza | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 31 | 3.35 | +0.520 | 4.3% | +10.9% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 47 | 0.88 | -0.037 | 7.0% | +0.3% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 0.51 | -0.480 | 13.5% | -8.1% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | Weinstein stage 2 SPY | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 22 | 4.06 | +0.928 | 2.8% | +15.2% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.70 | -0.435 | 11.4% | +12.9% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 2.11 | +0.623 | 7.9% | +15.0% |

## GPW — od jakiego kapitału i prowizji trend ma transakcje

**Wyniki GPW są obciążone skrzywieniem przetrwania.** Lista to dzisiejsze spółki (brak historycznego składu WIG20/mWIG40), więc liczby są zawyżone na korzyść strategii i nie są dowodem przewagi. Prowizja minimalna 5 zł zostaje. Próg 0,8 R netto zostaje.

| Komórka | Transakcje | PF | EV R | Maks. DD | CAGR | Progi (informacyjnie) |
|---|---:|---:|---:|---:|---:|---|
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 12,000 zł | 286 | 2.44 | +0.463 | 12.2% | +8.3% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 15,000 zł | 293 | 2.32 | +0.412 | 12.0% | +7.5% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 20,000 zł | 283 | 2.40 | +0.461 | 13.9% | +8.2% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 25,000 zł | 280 | 2.33 | +0.461 | 13.9% | +8.1% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 30,000 zł | 280 | 2.33 | +0.461 | 14.0% | +8.0% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 20,000 zł | 175 | 2.00 | +0.357 | 7.5% | +3.9% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 25,000 zł | 220 | 2.02 | +0.354 | 9.8% | +4.9% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 30,000 zł | 269 | 2.15 | +0.392 | 12.8% | +6.7% | informacyjnie (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 20,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 25,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 30,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 12,000 zł | 272 | 2.62 | +0.713 | 15.1% | +12.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 15,000 zł | 277 | 2.58 | +0.701 | 15.5% | +12.1% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 20,000 zł | 284 | 2.56 | +0.681 | 15.6% | +12.1% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 25,000 zł | 280 | 2.59 | +0.719 | 15.6% | +12.6% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 30,000 zł | 277 | 2.59 | +0.725 | 15.7% | +12.5% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 15,000 zł | 146 | 1.73 | +0.448 | 13.8% | +4.0% | informacyjnie (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 20,000 zł | 239 | 2.53 | +0.696 | 15.5% | +10.3% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 25,000 zł | 279 | 2.57 | +0.723 | 15.6% | +12.6% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 30,000 zł | 274 | 2.54 | +0.716 | 15.5% | +12.2% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 20,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 25,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 30,000 zł | 3 | 1.11 | +0.065 | 2.7% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 12,000 zł | 333 | 1.87 | +0.472 | 26.2% | +9.2% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 15,000 zł | 324 | 2.25 | +0.619 | 25.1% | +11.6% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 20,000 zł | 324 | 2.32 | +0.654 | 25.1% | +12.7% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 25,000 zł | 329 | 2.30 | +0.643 | 25.2% | +12.5% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 30,000 zł | 327 | 2.28 | +0.696 | 26.1% | +13.3% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 12,000 zł | 47 | 0.50 | -0.379 | 21.3% | -1.2% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 15,000 zł | 293 | 1.88 | +0.518 | 27.4% | +8.3% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 20,000 zł | 333 | 2.08 | +0.621 | 26.7% | +11.7% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 25,000 zł | 347 | 2.30 | +0.638 | 24.1% | +13.1% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 30,000 zł | 359 | 2.31 | +0.631 | 23.9% | +13.3% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 20,000 zł | 0 | — | — | 0.0% | +0.0% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 25,000 zł | 18 | 0.35 | -0.473 | 10.3% | -0.5% | informacyjnie (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 30,000 zł | 117 | 0.82 | -0.085 | 21.6% | -0.4% | informacyjnie (odrzucona) |

### Werdykt GPW

Przy kapitale **10 000 zł** trend ma 0 transakcji przy każdej sprawdzonej stawce (minimum 5 zł zostaje). Samo obniżenie procentu prowizji nie odblokowuje handlu: przy małej pozycji dominuje minimum 5 zł i próg 0,8 R netto.

Transakcje pojawiają się w 30 z 54 komórek siatki (24 komórek zostaje przy zerze).
- Stawka 0.39%, bez progu wartości: pierwsze transakcje od **12,000 zł** (286 transakcji, PF 2.44, DD 12.2%).
- Stawka 0.29%, bez progu wartości: pierwsze transakcje od **12,000 zł** (272 transakcji, PF 2.62, DD 15.1%).
- Stawka 0.19%, bez progu wartości: pierwsze transakcje od **12,000 zł** (333 transakcji, PF 1.87, DD 26.2%).

To próg, od którego mechanizm w ogóle składa zlecenia, nie werdykt bramki. „Dopuszczona” w nawiasie statusu oznacza tylko spełnienie progów liczbowych. Wynik jest obciążony skrzywieniem przetrwania i nie włącza handlu.
