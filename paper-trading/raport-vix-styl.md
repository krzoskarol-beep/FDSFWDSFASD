# VIX a styl — 100% IWD gdy VIX ≥ SMA75 +20%, 100% IWF gdy ≤ −20%, trzymanie 10 sesji, poza sygnałem 50/50

Wygenerowano: 2026-12-29 21:41 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v18-vix-styl.yaml` (hash 21218d48b095…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 130 | 0.82 | -0.032 | 45% | 44.8% | 30.2% | 10.5% | 11.1% | 11.0% | odrzucona |
| threshold=0.1 | 184 | 0.78 | -0.065 | 44% | 47.8% | 46.7% | 9.9% | 11.1% | 11.0% | odrzucona |
| threshold=0.3 | 70 | 0.57 | -0.045 | 43% | 45.6% | 23.0% | 10.2% | 11.1% | 11.0% | odrzucona |
| hold_sessions=3 | 204 | 0.50 | -0.075 | 38% | 44.9% | 50.5% | 9.4% | 11.1% | 11.0% | odrzucona |

Wielokrotne testowanie: to próba nr 468 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.58 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.63; Deflated Sharpe 0.40 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 100% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 0.82 (wymagane ≥ 1.3)
- expectancy -0.032 R (wymagane > 0)
- maks. obsunięcie 44.8% (limit 30%)
- CAGR 10.5% nie bije SPY w PLN (11.1%)
- CAGR 10.5% nie bije równej wagi tego samego uniwersum w PLN (11.0%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.40 < 0.95 przy 468 próbach — Sharpe 0.58 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.63)
- [USD] profit factor 0.82 (wymagane ≥ 1.3)
- [USD] expectancy -0.032 R (wymagane > 0)
- [USD] maks. obsunięcie 50.3% (limit 30%)
- [USD] CAGR 10.0% nie bije SPY w USD (10.6%)
- [USD] CAGR 10.0% nie bije równej wagi tego samego uniwersum w USD (10.4%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.44 < 0.95 przy 468 próbach — Sharpe 0.60 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.63)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2004 | -11.2% |
| 2005 | +12.4% |
| 2006 | +5.7% |
| 2007 | -12.7% |
| 2008 | -20.7% |
| 2009 | +30.2% |
| 2010 | +19.4% |
| 2011 | +12.8% |
| 2012 | +7.4% |
| 2013 | +27.5% |
| 2014 | +31.6% |
| 2015 | +8.3% |
| 2016 | +18.0% |
| 2017 | -1.4% |
| 2018 | +2.0% |
| 2019 | +33.9% |
| 2020 | +18.9% |
| 2021 | +39.4% |
| 2022 | -14.8% |
| 2023 | +9.3% |
| 2024 | +27.8% |
| 2025 | +3.3% |
| 2026 | +23.3% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +10.0% (SPY +10.6%), maks. obsunięcie 50.3% (SPY 55.2%), Sharpe 0.60 (SPY 0.63), Deflated Sharpe 0.44.
- W USD — threshold=0.1: CAGR +9.3% (SPY +10.6%), maks. obsunięcie 49.2% (SPY 55.2%), Sharpe 0.57 (SPY 0.63), Deflated Sharpe 0.37.
- W USD — threshold=0.3: CAGR +9.7% (SPY +10.6%), maks. obsunięcie 53.1% (SPY 55.2%), Sharpe 0.59 (SPY 0.63), Deflated Sharpe 0.42.
- W USD — hold_sessions=3: CAGR +8.9% (SPY +10.6%), maks. obsunięcie 51.4% (SPY 55.2%), Sharpe 0.55 (SPY 0.63), Deflated Sharpe 0.34.
- Dane: IWD, IWF i SPY skorygowane o dywidendy, ^VIX (Yahoo), okres 2004-01-02 – 2026-12-29. Na tych danych IWD (wartość) +636%, IWF (wzrost) +1143% (skumulowane).
- Wariant główny: 130 okresów sygnału; 100% IWD w 31% sesji, 100% IWF w 22%, poza tym 50/50; obrót 11.3× kapitału rocznie; łączna przewaga sygnałów nad 50/50 -1,566 $ (po kosztach).
- Równa waga uniwersum = 50/50 IWD/IWF z rebalansem miesięcznym (po kosztach): CAGR +10.4% w USD.
- Zaangażowanie: zawsze 100% w akcjach dużych spółek USA.
- „Transakcja” = okres sygnału; wynik = różnica wobec 50/50 w tym samym okresie; R = wartość × 15% × √(n/252). Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
