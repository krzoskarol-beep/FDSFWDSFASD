# Rotacja sektorowa — 3 najsilniejsze z 11 ETF SPDR, rebalans miesięczny

Wygenerowano: 2026-12-08 02:38 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v3-sektory.yaml` (hash a90e9d803eac…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 486 | 1.54 | +0.047 | 57% | 22.9% | 4.6% | 6.5% | 15.8% | 14.4% | odrzucona |
| top_n=2 | 324 | 1.25 | +0.030 | 56% | 27.6% | 5.9% | 3.6% | 15.8% | 14.4% | odrzucona |
| top_n=4 | 645 | 1.45 | +0.044 | 57% | 20.0% | 5.1% | 5.9% | 15.8% | 14.4% | odrzucona |
| score=ret_12_1, skip_days=21 | 484 | 1.36 | +0.039 | 56% | 24.6% | 5.1% | 5.2% | 15.8% | 14.4% | odrzucona |
| regime_sma=0 | 561 | 1.50 | +0.053 | 57% | 27.2% | 4.8% | 8.5% | 15.8% | 14.4% | odrzucona |

### Werdykt wariantu głównego: **odrzucona**

- CAGR 6.5% nie bije SPY w PLN (15.8%)
- CAGR 6.5% nie bije równej wagi tego samego uniwersum w PLN (14.4%) — wybór nie dodaje wartości ponad samo trzymanie koszyka

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -9.9% |
| 2012 | -8.1% |
| 2013 | +22.4% |
| 2014 | +19.6% |
| 2015 | -4.8% |
| 2016 | +7.1% |
| 2017 | -4.7% |
| 2018 | -0.8% |
| 2019 | +6.2% |
| 2020 | +11.9% |
| 2021 | +19.0% |
| 2022 | -0.2% |
| 2023 | +0.4% |
| 2024 | +19.8% |
| 2025 | -0.8% |
| 2026 | +38.4% |

## Uwagi

- Uniwersum: stały koszyk ETF — bez skrzywienia przetrwania spółek; ETF z krótszą historią (XLC od 2018, XLRE od 2015) wchodzą do rankingu po roku notowań.
- ETF zostający w czołówce jest sprzedawany i kupowany ponownie przy rebalansie — koszty liczone podwójnie.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
