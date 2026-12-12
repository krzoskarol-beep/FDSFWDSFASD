# Momentum przekrojowe S&P 500 — top 10, rebalans miesięczny, profil agresywny

Wygenerowano: 2026-12-08 02:38 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v2-momentum.yaml` (hash dd4abdfbe9cd…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 1363 | 1.09 | +0.027 | 51% | 41.3% | 17.8% | 2.8% | 15.8% | 14.9% | odrzucona |
| top_n=5 | 792 | 1.11 | +0.038 | 52% | 46.6% | 14.7% | 5.1% | 15.8% | 14.9% | odrzucona |
| top_n=20 | 2189 | 1.13 | +0.025 | 51% | 21.5% | 17.2% | 2.6% | 15.8% | 14.9% | odrzucona |
| lookback_days=126 | 1478 | 1.23 | +0.050 | 54% | 28.4% | 12.6% | 7.1% | 15.8% | 14.9% | odrzucona |
| regime_sma=0 | 1737 | 1.19 | +0.050 | 53% | 32.4% | 13.8% | 7.8% | 15.8% | 14.9% | odrzucona |

### Werdykt wariantu głównego: **odrzucona**

- profit factor 1.09 (wymagane ≥ 1.3)
- maks. obsunięcie 41.3% (limit 30%)
- CAGR 2.8% nie bije SPY w PLN (15.8%)
- CAGR 2.8% nie bije równej wagi tego samego uniwersum w PLN (14.9%) — wybór nie dodaje wartości ponad samo trzymanie koszyka

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -10.2% |
| 2012 | -0.1% |
| 2013 | +34.5% |
| 2014 | +22.9% |
| 2015 | -3.6% |
| 2016 | +10.0% |
| 2017 | -4.3% |
| 2018 | -8.2% |
| 2019 | +8.1% |
| 2020 | +4.4% |
| 2021 | -3.7% |
| 2022 | -12.0% |
| 2023 | -10.9% |
| 2024 | +20.5% |
| 2025 | +2.2% |
| 2026 | +6.2% |

## Uwagi

- Uniwersum: historyczny skład S&P 500, 665/900 spółek z notowaniami w Yahoo — brakujące to głównie spółki przejęte lub wycofane, więc skrzywienie przetrwania zawyża wynik; dlatego wymóg pobicia równej wagi tego samego uniwersum.
- Spółka zostająca w czołówce jest sprzedawana i kupowana ponownie przy rebalansie — koszty liczone podwójnie.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
