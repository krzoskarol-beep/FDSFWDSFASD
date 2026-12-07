# Kontrola obsunięcia i koszty GPW

Wygenerowano: 2026-12-07 21:06 UTC. Bramka bez zmian: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, maks. obsunięcie ≤ 15%. Progów nie ruszano.

Liczby w tabeli to **zszyty sprawdzian** (parametry, a przy ostatnim wierszu USA także wariant, wybrane tylko na oknie uczącym). Metryki pojedynczych okien są w bazie `research_results` (pola `oos_trades`, `oos_profit_factor`, `oos_expectancy_r`, `oos_max_dd_pct`, `oos_return_pct`) i w tabelach okien poniżej. Każde okno testowe startuje od własnego kapitału; bramka patrzy na krzywą zszytą.

## Trend SEPA, USA — przed i po

„Przed” to wariant `baza` policzony jeszcze raz na świeżo pobranych notowaniach: 5 pozycji, ryzyko 0,75% kapitału, bez filtra reżimu i bez skalowania ATR. Koszty bez zmian (0,1% + 0,02 USD na akcję w każdą stronę).

Poprzedni zapis w `badanie-strategii.md` (590 transakcji, PF 1,34, +0,224 R, DD 25,1%, CAGR +5,0% wobec SPY +15,7%) powstał na wcześniejszej pamięci notowań. To powtórzenie daje 560 transakcji, PF 1,33, +0,194 R, DD 26,4%, CAGR +4,3% wobec SPY +15,8% i równej wagi +12,6%. Różnica jest w danych (ile spółek wycofanych z obrotu Yahoo jeszcze oddaje), nie w regułach. Wniosek się nie zmienia: baza nie przechodzi bramki i zostaje w tyle za SPY.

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
| wybór wariantu w oknie uczącym | odrzucona | 860 | 1.50 | +0.254 | 16.8% | +6.9% | +18,775 zł | +15.8% | +12.6% |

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

### wybór wariantu w oknie uczącym: odrzucona

- maks. obsunięcie 16.8% (limit 15%)
- SPY (2011-01-03 → 2026-12-07, w PLN): CAGR +15.8%, maks. obsunięcie 29.7%.
- Równa waga uniwersum (2011-01-03 → 2026-12-07): CAGR +12.6%, maks. obsunięcie 38.9%.

| Optymalizacja | Sprawdzian | Wariant | Parametry | Handel | Test: transakcje | Test: PF | Test: EV R | Test: DD | Test: zwrot |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 2008-01-01→2011-01-01 | 2011-01-01→2012-01-01 | reżim + ATR + 8 pozycji | {"base": 20, "exit_ma": 20, "stop_atr": 2.0} | tak | 76 | 0.70 | -0.174 | 10.2% | -6.3% |
| 2009-01-01→2012-01-01 | 2012-01-01→2013-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 42 | 1.27 | +0.264 | 10.3% | +3.4% |
| 2010-01-01→2013-01-01 | 2013-01-01→2014-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 1.50 | +0.283 | 8.7% | +13.9% |
| 2011-01-01→2014-01-01 | 2014-01-01→2015-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 1.41 | +0.307 | 7.8% | +19.9% |
| 2012-01-01→2015-01-01 | 2015-01-01→2016-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.57 | -0.300 | 14.2% | -3.6% |
| 2013-01-01→2016-01-01 | 2016-01-01→2017-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 49 | 0.82 | -0.115 | 8.5% | +17.3% |
| 2014-01-01→2017-01-01 | 2017-01-01→2018-01-01 | ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 51 | 0.38 | -0.579 | 14.8% | -8.6% |
| 2015-01-01→2018-01-01 | 2018-01-01→2019-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 1.09 | +0.156 | 9.8% | +1.6% |
| 2016-01-01→2019-01-01 | 2019-01-01→2020-01-01 | reżim + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 47 | 1.37 | +0.231 | 5.4% | +10.3% |
| 2017-01-01→2020-01-01 | 2020-01-01→2021-01-01 | 10 pozycji, ryzyko 0,5% | {"base": 50, "exit_ma": 50, "stop_atr": 3.5} | tak | 44 | 0.28 | -0.360 | 10.5% | -3.4% |
| 2018-01-01→2021-01-01 | 2021-01-01→2022-01-01 | reżim + ATR | {"base": 20, "exit_ma": 20, "stop_atr": 3.5} | tak | 67 | 2.00 | +0.236 | 6.6% | +14.6% |
| 2019-01-01→2022-01-01 | 2022-01-01→2023-01-01 | ATR + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 47 | 0.88 | -0.037 | 7.0% | +0.3% |
| 2020-01-01→2023-01-01 | 2023-01-01→2024-01-01 | reżim + ATR + 8 pozycji | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 62 | 0.51 | -0.480 | 13.5% | -8.1% |
| 2021-01-01→2024-01-01 | 2024-01-01→2025-01-01 | reżim + 8 pozycji | {"base": 20, "exit_ma": 50, "stop_atr": 3.5} | tak | 42 | 3.21 | +0.763 | 3.6% | +14.7% |
| 2022-01-01→2025-01-01 | 2025-01-01→2026-01-01 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 34 | 0.70 | -0.435 | 11.4% | +12.9% |
| 2023-01-01→2026-01-01 | 2026-01-01→2026-12-08 | ekspozycja + ATR | {"base": 50, "exit_ma": 50, "stop_atr": 2.0} | tak | 32 | 2.11 | +0.623 | 7.9% | +15.0% |

## GPW — od jakiego kapitału i prowizji trend ma transakcje

**Wyniki GPW są obciążone skrzywieniem przetrwania.** Lista to dzisiejsze spółki (brak historycznego składu WIG20/mWIG40), więc liczby są zawyżone na korzyść strategii i nie są dowodem przewagi. Prowizja minimalna 5 zł zostaje. Próg 0,8 R netto zostaje.

| Komórka | Transakcje | PF | EV R | Maks. DD | CAGR | Bramka |
|---|---:|---:|---:|---:|---:|---|
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 12,000 zł | 277 | 2.45 | +0.484 | 12.2% | +8.2% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 15,000 zł | 280 | 2.36 | +0.436 | 12.0% | +7.6% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 20,000 zł | 270 | 2.39 | +0.482 | 13.9% | +8.1% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 25,000 zł | 270 | 2.24 | +0.470 | 13.9% | +7.8% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 0 zł, kapitał 30,000 zł | 270 | 2.23 | +0.470 | 14.0% | +7.8% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 20,000 zł | 184 | 2.06 | +0.392 | 8.8% | +4.4% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 25,000 zł | 225 | 2.08 | +0.399 | 9.5% | +5.6% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 2,000 zł, kapitał 30,000 zł | 273 | 2.25 | +0.442 | 12.8% | +7.5% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 20,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 25,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.39%, min. wartość 5,000 zł, kapitał 30,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 12,000 zł | 272 | 2.46 | +0.726 | 12.6% | +12.4% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 15,000 zł | 277 | 2.51 | +0.780 | 12.6% | +13.7% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 20,000 zł | 283 | 2.50 | +0.766 | 12.1% | +13.8% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 25,000 zł | 280 | 2.48 | +0.777 | 12.8% | +14.3% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 0 zł, kapitał 30,000 zł | 280 | 2.48 | +0.777 | 12.8% | +14.1% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 15,000 zł | 147 | 2.01 | +0.641 | 11.2% | +5.8% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 20,000 zł | 251 | 2.29 | +0.621 | 12.0% | +9.9% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 25,000 zł | 285 | 2.46 | +0.782 | 12.1% | +14.5% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 2,000 zł, kapitał 30,000 zł | 281 | 2.45 | +0.772 | 12.1% | +14.1% | wrażliwość GPW (dopuszczona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 20,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 25,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.29%, min. wartość 5,000 zł, kapitał 30,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 12,000 zł | 301 | 2.63 | +0.685 | 23.0% | +12.3% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 15,000 zł | 312 | 2.61 | +0.796 | 22.9% | +15.4% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 20,000 zł | 313 | 2.64 | +0.825 | 23.0% | +16.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 25,000 zł | 319 | 2.45 | +0.778 | 23.0% | +15.1% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 0 zł, kapitał 30,000 zł | 319 | 2.47 | +0.801 | 23.0% | +15.8% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 12,000 zł | 120 | 1.57 | +0.364 | 20.3% | +2.6% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 15,000 zł | 285 | 2.57 | +0.851 | 23.0% | +14.5% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 20,000 zł | 308 | 2.52 | +0.782 | 24.5% | +14.7% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 25,000 zł | 336 | 2.41 | +0.730 | 21.9% | +15.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 2,000 zł, kapitał 30,000 zł | 352 | 2.37 | +0.688 | 20.9% | +14.8% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 10,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 12,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 15,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 20,000 zł | 0 | — | — | 0.0% | +0.0% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 25,000 zł | 60 | 2.31 | +0.953 | 13.9% | +3.4% | wrażliwość GPW (odrzucona) |
| GPW prowizja 0.19%, min. wartość 5,000 zł, kapitał 30,000 zł | 226 | 2.14 | +0.627 | 18.6% | +7.9% | wrażliwość GPW (odrzucona) |

### Werdykt GPW

Przy kapitale **10 000 zł** trend ma 0 transakcji przy każdej stawce 0,39%, 0,29% i 0,19% (minimum 5 zł zostaje). Samo obniżenie procentu prowizji nie odblokowuje handlu: przy małej pozycji dominuje minimum 5 zł i próg 0,8 R netto.

Transakcje pojawiają się w 29 z 54 komórek siatki (25 komórek zostaje przy zerze). Najniższy kapitał z niezerowym sprawdzianem, przy braku dodatkowego progu wartości pozycji, to **12 000 zł** — także przy stawce 0,39% (277 transakcji, PF 2,45, DD 12,2%). Próg wartości pozycji 2 000 zł podnosi ten próg do 15 000–20 000 zł zależnie od stawki. Próg 5 000 zł zostawia zero transakcji aż do 30 000 zł przy 0,39% i 0,29%; przy 0,19% pierwsze transakcje są dopiero od 25 000 zł.

Słowo „dopuszczona” w kolumnie bramki oznacza tylko, że liczby zszytego sprawdzianu spełniły progi. To nie jest zgoda na handel. Wynik jest obciążony skrzywieniem przetrwania (dzisiejsze 29–31 spółek, nie historyczny skład indeksu) i jest komórką siatki, nie regułą konta 10 000 zł. Handel GPW zostaje wyłączony.
