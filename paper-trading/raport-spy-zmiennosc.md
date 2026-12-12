# SPY z zarządzaniem zmiennością — udział min(1; 15% / zmienność 21 sesji), rebalans miesięczny

Wygenerowano: 2026-12-12 02:01 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v8-spy-zmiennosc.yaml` (hash 894e428d2025…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 191 | 1.87 | +0.264 | 70% | 23.2% | 37.0% | 13.6% | 15.7% | —% | odrzucona |
| target_vol=0.1 | 191 | 1.85 | +0.391 | 70% | 18.4% | 32.3% | 11.3% | 15.7% | —% | odrzucona |
| target_vol=0.2 | 191 | 1.83 | +0.199 | 70% | 26.7% | 38.7% | 14.4% | 15.7% | —% | odrzucona |
| vol_window=63 | 191 | 1.80 | +0.266 | 70% | 28.5% | 37.0% | 12.9% | 15.7% | —% | odrzucona |

Wielokrotne testowanie: to próba nr 52 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.80 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.57; Deflated Sharpe 0.82 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 91% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- CAGR 13.6% nie bije SPY w PLN (15.7%)
- Deflated Sharpe 0.82 < 0.95 przy 52 próbach — Sharpe 0.80 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.57)
- [USD] CAGR 11.3% nie bije SPY w USD (13.3%)
- [USD] Deflated Sharpe 0.85 < 0.95 przy 52 próbach — Sharpe 0.84 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.57)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | +15.9% |
| 2012 | +2.6% |
| 2013 | +28.0% |
| 2014 | +32.4% |
| 2015 | +8.7% |
| 2016 | +17.7% |
| 2017 | +2.2% |
| 2018 | +4.3% |
| 2019 | +25.1% |
| 2020 | +0.7% |
| 2021 | +39.6% |
| 2022 | -7.4% |
| 2023 | +10.9% |
| 2024 | +30.3% |
| 2025 | -1.3% |
| 2026 | +20.4% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +11.3% (SPY +13.3%), maks. obsunięcie 25.4% (SPY 33.7%), Sharpe 0.84 (SPY 0.82), Deflated Sharpe 0.85.
- W USD — target_vol=0.1: CAGR +9.0% (SPY +13.3%), maks. obsunięcie 19.1% (SPY 33.7%), Sharpe 0.83 (SPY 0.82), Deflated Sharpe 0.84.
- W USD — target_vol=0.2: CAGR +12.0% (SPY +13.3%), maks. obsunięcie 29.9% (SPY 33.7%), Sharpe 0.82 (SPY 0.82), Deflated Sharpe 0.83.
- W USD — vol_window=63: CAGR +10.6% (SPY +13.3%), maks. obsunięcie 32.1% (SPY 33.7%), Sharpe 0.75 (SPY 0.82), Deflated Sharpe 0.76.
- Średni udział SPY 91%, najniższy 17%; miesięcy z udziałem < 50%: 7/192.
- Jeden instrument (SPY), więc bez skrzywienia przetrwania; równa waga uniwersum = SPY.
- Gotówka bez odsetek — wynik zaniżony o oprocentowanie gotówki (bony skarbowe USA). „Transakcja” = miesiąc trzymania; R = wartość pozycji × zmienność docelowa / √12.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
