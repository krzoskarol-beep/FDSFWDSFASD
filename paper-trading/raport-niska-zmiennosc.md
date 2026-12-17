# Niska zmienność S&P 500 — 20 spółek o najniższej zmienności z 252 sesji, rebalans miesięczny

Wygenerowano: 2026-12-15 10:09 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v11-niska-zmiennosc.yaml` (hash 9edb06ada930…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 3712 | 1.37 | +0.043 | 55% | 26.0% | 5.2% | 8.0% | 15.6% | 14.7% | odrzucona |
| top_n=10 | 1908 | 1.33 | +0.039 | 56% | 29.9% | 4.6% | 7.9% | 15.6% | 14.7% | odrzucona |
| top_n=50 | 5244 | 1.49 | +0.049 | 56% | 12.1% | 5.0% | 4.9% | 15.6% | 14.7% | odrzucona |
| lookback_days=63 | 3746 | 1.45 | +0.048 | 56% | 19.5% | 4.8% | 9.4% | 15.6% | 14.7% | odrzucona |
| regime_sma=200 | 2973 | 1.40 | +0.039 | 55% | 15.9% | 4.9% | 5.2% | 15.6% | 14.7% | odrzucona |

Wielokrotne testowanie: to próba nr 56 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.61 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.58; Deflated Sharpe 0.54 (prawdopodobieństwo prawdziwej przewagi > 0).

### Werdykt wariantu głównego: **odrzucona**

- CAGR 8.0% nie bije SPY w PLN (15.6%)
- CAGR 8.0% nie bije równej wagi tego samego uniwersum w PLN (14.7%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.54 < 0.95 przy 56 próbach — Sharpe 0.61 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.58)
- [USD] CAGR 5.8% nie bije SPY w USD (13.2%)
- [USD] CAGR 5.8% nie bije równej wagi tego samego uniwersum w USD (12.3%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.48 < 0.95 przy 56 próbach — Sharpe 0.57 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.58)

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | +27.0% |
| 2012 | -2.8% |
| 2013 | +12.5% |
| 2014 | +28.2% |
| 2015 | +7.2% |
| 2016 | +17.1% |
| 2017 | -3.4% |
| 2018 | +7.2% |
| 2019 | +21.0% |
| 2020 | -6.7% |
| 2021 | +21.1% |
| 2022 | +2.0% |
| 2023 | -15.3% |
| 2024 | +11.9% |
| 2025 | -5.7% |
| 2026 | +18.9% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +5.8% (SPY +13.2%), maks. obsunięcie 27.5% (SPY 33.7%), Sharpe 0.57 (SPY 0.81), Deflated Sharpe 0.48.
- W USD — top_n=10: CAGR +5.6% (SPY +13.2%), maks. obsunięcie 27.5% (SPY 33.7%), Sharpe 0.51 (SPY 0.81), Deflated Sharpe 0.39.
- W USD — top_n=50: CAGR +2.7% (SPY +13.2%), maks. obsunięcie 21.1% (SPY 33.7%), Sharpe 0.35 (SPY 0.81), Deflated Sharpe 0.18.
- W USD — lookback_days=63: CAGR +7.1% (SPY +13.2%), maks. obsunięcie 25.0% (SPY 33.7%), Sharpe 0.68 (SPY 0.81), Deflated Sharpe 0.65.
- W USD — regime_sma=200: CAGR +3.0% (SPY +13.2%), maks. obsunięcie 20.4% (SPY 33.7%), Sharpe 0.35 (SPY 0.81), Deflated Sharpe 0.17.
- Uniwersum: historyczny skład S&P 500; tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania zawyża wynik, dlatego wymóg pobicia równej wagi tego samego uniwersum.
- Ranking: odchylenie standardowe zwrotów dziennych z okna do dnia sygnału włącznie (najniższe = najlepsze).
- Spółka zostająca w koszyku jest sprzedawana i kupowana ponownie przy rebalansie — koszty liczone podwójnie.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu. Krzywa w USD = krzywa w PLN przez dzienny kurs (gotówka symulatora w PLN — przy pełnym zaangażowaniu różnica mała).
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
- Zaangażowanie kapitału (policzone po badaniu, informacyjnie): wariant główny średnio 19,3 pozycji i 81% kapitału
  w akcjach; 108 razy zabrakło kapitału na 1 akcję (10 000 zł ≈ 2 400 $, 5% na spółkę). Nawet przeskalowany do
  100% zaangażowania wynik (~10% rocznie w PLN) zostaje wyraźnie poniżej SPY — werdykt się nie zmienia.
  Wariant top_n=50 jest niemiarodajny: przy 2% na spółkę tylko 42% kapitału w akcjach (4306 pominiętych zakupów).

