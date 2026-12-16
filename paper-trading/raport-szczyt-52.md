# Bliskość szczytu 52 tyg. S&P 500 — 10 spółek najbliżej maksimum z 252 sesji, SPY > SMA200, rebalans miesięczny

Wygenerowano: 2026-12-16 21:42 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v12-szczyt-52.yaml` (hash 415e91e206ba…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 1501 | 1.25 | +0.030 | 53% | 22.0% | 7.9% | 4.6% | 15.7% | 14.7% | odrzucona |
| top_n=20 | 2454 | 1.28 | +0.031 | 54% | 18.9% | 7.9% | 3.7% | 15.7% | 14.7% | odrzucona |
| top_n=50 | 2537 | 1.46 | +0.047 | 56% | 7.9% | 6.0% | 2.3% | 15.7% | 14.7% | odrzucona |
| regime_sma=0 | 1832 | 1.24 | +0.036 | 54% | 22.9% | 7.6% | 6.9% | 15.7% | 14.7% | odrzucona |
| lookback_days=126 | 1513 | 1.25 | +0.031 | 53% | 22.9% | 7.9% | 4.8% | 15.7% | 14.7% | odrzucona |

Wielokrotne testowanie: to próba nr 57 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.40 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.58; Deflated Sharpe 0.24 (prawdopodobieństwo prawdziwej przewagi > 0).

### Werdykt wariantu głównego: **odrzucona**

- profit factor 1.25 (wymagane ≥ 1.3)
- CAGR 4.6% nie bije SPY w PLN (15.7%)
- CAGR 4.6% nie bije równej wagi tego samego uniwersum w PLN (14.7%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.24 < 0.95 przy 57 próbach — Sharpe 0.40 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.58)
- [USD] profit factor 1.25 (wymagane ≥ 1.3)
- [USD] CAGR 2.4% nie bije SPY w USD (13.2%)
- [USD] CAGR 2.4% nie bije równej wagi tego samego uniwersum w USD (12.2%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.09 < 0.95 przy 57 próbach — Sharpe 0.25 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.58)

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -2.7% |
| 2012 | -4.0% |
| 2013 | +30.0% |
| 2014 | +16.2% |
| 2015 | -3.9% |
| 2016 | +5.1% |
| 2017 | -5.4% |
| 2018 | +3.0% |
| 2019 | +0.8% |
| 2020 | -2.9% |
| 2021 | +34.5% |
| 2022 | -3.6% |
| 2023 | -3.3% |
| 2024 | +10.6% |
| 2025 | -1.5% |
| 2026 | +11.1% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +2.4% (SPY +13.2%), maks. obsunięcie 27.8% (SPY 33.7%), Sharpe 0.25 (SPY 0.81), Deflated Sharpe 0.09.
- W USD — top_n=20: CAGR +1.5% (SPY +13.2%), maks. obsunięcie 25.5% (SPY 33.7%), Sharpe 0.19 (SPY 0.81), Deflated Sharpe 0.06.
- W USD — top_n=50: CAGR +0.1% (SPY +13.2%), maks. obsunięcie 28.2% (SPY 33.7%), Sharpe 0.06 (SPY 0.81), Deflated Sharpe 0.02.
- W USD — regime_sma=0: CAGR +4.6% (SPY +13.2%), maks. obsunięcie 25.4% (SPY 33.7%), Sharpe 0.41 (SPY 0.81), Deflated Sharpe 0.24.
- W USD — lookback_days=126: CAGR +2.6% (SPY +13.2%), maks. obsunięcie 28.5% (SPY 33.7%), Sharpe 0.26 (SPY 0.81), Deflated Sharpe 0.10.
- Uniwersum: historyczny skład S&P 500; tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania zawyża wynik, dlatego wymóg pobicia równej wagi tego samego uniwersum.
- Ranking: zamknięcie w dniu sygnału / maksimum zamknięć z okna do dnia sygnału włącznie (1 = nowy szczyt); nowe koszyki tylko gdy SPY > SMA200 na zamknięciu dnia sygnału.
- Spółka zostająca w koszyku jest sprzedawana i kupowana ponownie przy rebalansie — koszty liczone podwójnie.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.
- Zaangażowanie kapitału (policzone po badaniu, informacyjnie): wariant główny średnio 7,8 pozycji i 66,5% kapitału
  w akcjach; pozycje otwarte w 84,6% sesji (filtr SPY > SMA200 wstrzymuje nowe koszyki). Nawet po przeskalowaniu do
  100% zaangażowania wynik (~7% rocznie w PLN) zostaje wyraźnie poniżej SPY — werdykt się nie zmienia.
- Wynik przed kosztami (szacunek: prowizja 0,1% w każdą stronę + 0,02 $ na akcję, po kursie z dnia wyjścia):
  koszty ok. 4 790 zł przy 1 501 transakcjach; CAGR brutto ok. 6,0% w PLN wobec 4,6% netto — koszty zabierają ok.
  1,4 pkt rocznie, ale nawet bez nich strategia przegrywa z SPY (15,7%) i z równą wagą uniwersum (14,7%).

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
