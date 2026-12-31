# Cykl FOMC — SPY w parzystych tygodniach od posiedzenia (dni −1…3, 9…13, 19…23, 29…33), poza nimi BIL

Wygenerowano: 2026-12-28 21:42 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v17-cykl-fomc.yaml` (hash c9b008522970…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 393 | 0.89 | -0.028 | 53% | 54.7% | 70.0% | -1.9% | 16.0% | 16.0% | odrzucona |
| cost_bps_per_side=1.0 | 393 | 1.23 | +0.098 | 60% | 30.0% | 43.1% | 7.2% | 16.0% | 16.0% | odrzucona |
| off_asset=cash | 393 | 1.00 | +0.019 | 56% | 41.9% | 59.4% | 2.3% | 16.0% | 16.0% | odrzucona |
| even_weeks=[0] | 127 | 0.72 | -0.114 | 47% | 33.5% | 58.0% | 0.4% | 16.0% | 16.0% | odrzucona |

Wielokrotne testowanie: to próba nr 467 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe -0.03 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.76; Deflated Sharpe 0.00 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 53% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 0.89 (wymagane ≥ 1.3)
- expectancy -0.028 R (wymagane > 0)
- maks. obsunięcie 54.7% (limit 30%)
- CAGR -1.9% nie bije SPY w PLN (16.0%)
- CAGR -1.9% nie bije równej wagi tego samego uniwersum w PLN (16.0%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.00 < 0.95 przy 467 próbach — Sharpe -0.03 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)
- [USD] profit factor 0.89 (wymagane ≥ 1.3)
- [USD] expectancy -0.028 R (wymagane > 0)
- [USD] maks. obsunięcie 55.6% (limit 30%)
- [USD] CAGR -4.0% nie bije SPY w USD (13.6%)
- [USD] CAGR -4.0% nie bije równej wagi tego samego uniwersum w USD (13.6%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.00 < 0.95 przy 467 próbach — Sharpe -0.27 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | +6.6% |
| 2012 | -13.4% |
| 2013 | -2.3% |
| 2014 | +11.9% |
| 2015 | +15.2% |
| 2016 | +14.5% |
| 2017 | -14.8% |
| 2018 | -19.4% |
| 2019 | +5.1% |
| 2020 | -25.2% |
| 2021 | +3.7% |
| 2022 | -8.2% |
| 2023 | +4.9% |
| 2024 | +10.3% |
| 2025 | -18.9% |
| 2026 | +14.7% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR -4.0% (SPY +13.6%), maks. obsunięcie 55.6% (SPY 33.7%), Sharpe -0.27 (SPY 0.83), Deflated Sharpe 0.00.
- W USD — cost_bps_per_side=1.0: CAGR +4.9% (SPY +13.6%), maks. obsunięcie 31.9% (SPY 33.7%), Sharpe 0.46 (SPY 0.83), Deflated Sharpe 0.12.
- W USD — off_asset=cash: CAGR +0.2% (SPY +13.6%), maks. obsunięcie 42.5% (SPY 33.7%), Sharpe 0.08 (SPY 0.83), Deflated Sharpe 0.00.
- W USD — even_weeks=[0]: CAGR -1.7% (SPY +13.6%), maks. obsunięcie 35.1% (SPY 33.7%), Sharpe -0.20 (SPY 0.83), Deflated Sharpe 0.00.
- Dane: SPY i BIL skorygowane o dywidendy (Yahoo); 129 planowanych posiedzeń FOMC (2010-11-03 – 2026-12-09) z kalendarza federalreserve.gov (`paper-trading/dane/fomc-posiedzenia.json`, z sumami SHA-256 stron).
- W próbie autorów (2011-01-03 – 2016-12-30): CAGR -1.0% vs SPY +12.2% (USD). Poza próbą (2017-01-03 – 2026-12-28): CAGR -5.7% vs SPY +14.4% (USD).
- Wariant główny: 393 pobytów w SPY, średnio +0.23% na pobyt przed kosztami (trafność 61%); koszt 20 pb za każdą zmianę SPY↔BIL.
- Zaangażowanie: SPY w 53% sesji, w pozostałych BIL.
- „Transakcja” = nieprzerwany pobyt w SPY; R = wartość pozycji × 15% × √(n/252). Równa waga uniwersum = SPY trzymany stale.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
