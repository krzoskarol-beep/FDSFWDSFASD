# Trend wieloaktywowy — 6 ETF po 1/6, głosowanie trendu 63/126/252 sesji, reszta w SHY, rebalans miesięczny

Wygenerowano: 2026-12-13 16:46 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v10-trend-wieloaktywowy.yaml` (hash 9fa8180c0eff…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 985 | 1.45 | +0.115 | 57% | 19.0% | 55.8% | 6.9% | 15.7% | 9.2% | odrzucona |
| horyzonty 126/252 | 916 | 1.39 | +0.124 | 58% | 18.7% | 53.6% | 6.6% | 15.7% | 9.2% | odrzucona |
| horyzonty 21/63/126/252 | 1032 | 1.42 | +0.112 | 57% | 19.9% | 55.4% | 6.6% | 15.7% | 9.2% | odrzucona |
| horyzonty 252 | 805 | 1.37 | +0.121 | 58% | 18.4% | 52.8% | 6.5% | 15.7% | 9.2% | odrzucona |
| koszt 20 pb | 985 | 1.42 | +0.108 | 57% | 19.4% | 57.1% | 6.6% | 15.7% | 9.2% | odrzucona |
| koszt 30 pb | 985 | 1.40 | +0.102 | 57% | 19.8% | 58.9% | 6.2% | 15.7% | 9.2% | odrzucona |
| koszt 50 pb | 985 | 1.36 | +0.088 | 56% | 20.6% | 62.2% | 5.6% | 15.7% | 9.2% | odrzucona |
| gotówka = bony 13-tyg. (^IRX) | 985 | 1.45 | +0.115 | 57% | 19.1% | 55.8% | 7.1% | 15.7% | 9.2% | odrzucona |
| gotówka bez odsetek | 985 | 1.44 | +0.115 | 57% | 21.3% | 55.8% | 6.6% | 15.7% | 9.2% | odrzucona |

Wielokrotne testowanie: to próba nr 54 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.56 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.58; Deflated Sharpe 0.46 (prawdopodobieństwo prawdziwej przewagi > 0).

### Werdykt wariantu głównego: **odrzucona**

- CAGR 6.9% nie bije SPY w PLN (15.7%)
- CAGR 6.9% nie bije równej wagi tego samego uniwersum w PLN (9.2%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.46 < 0.95 przy 54 próbach — Sharpe 0.56 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.58)
- [USD] CAGR 4.7% nie bije SPY w USD (13.3%)
- [USD] CAGR 4.7% nie bije równej wagi tego samego uniwersum w USD (6.9%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.61 < 0.95 przy 54 próbach — Sharpe 0.65 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.58)

Odporność: 0/8 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | +17.4% |
| 2012 | -3.8% |
| 2013 | +3.4% |
| 2014 | +20.8% |
| 2015 | +7.0% |
| 2016 | +9.0% |
| 2017 | -4.9% |
| 2018 | +2.9% |
| 2019 | +10.9% |
| 2020 | -0.0% |
| 2021 | +18.8% |
| 2022 | -2.4% |
| 2023 | -4.1% |
| 2024 | +14.6% |
| 2025 | +6.9% |
| 2026 | +19.6% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +4.7% (SPY +13.3%), maks. obsunięcie 14.8% (SPY 33.7%), Sharpe 0.65 (SPY 0.82), Deflated Sharpe 0.61.
- W USD — horyzonty 126/252: CAGR +4.4% (SPY +13.3%), maks. obsunięcie 18.7% (SPY 33.7%), Sharpe 0.56 (SPY 0.82), Deflated Sharpe 0.47.
- W USD — horyzonty 21/63/126/252: CAGR +4.4% (SPY +13.3%), maks. obsunięcie 13.7% (SPY 33.7%), Sharpe 0.64 (SPY 0.82), Deflated Sharpe 0.59.
- W USD — horyzonty 252: CAGR +4.2% (SPY +13.3%), maks. obsunięcie 19.5% (SPY 33.7%), Sharpe 0.51 (SPY 0.82), Deflated Sharpe 0.39.
- W USD — koszt 20 pb: CAGR +4.3% (SPY +13.3%), maks. obsunięcie 14.9% (SPY 33.7%), Sharpe 0.60 (SPY 0.82), Deflated Sharpe 0.54.
- W USD — koszt 30 pb: CAGR +4.0% (SPY +13.3%), maks. obsunięcie 14.9% (SPY 33.7%), Sharpe 0.56 (SPY 0.82), Deflated Sharpe 0.47.
- W USD — koszt 50 pb: CAGR +3.3% (SPY +13.3%), maks. obsunięcie 15.0% (SPY 33.7%), Sharpe 0.47 (SPY 0.82), Deflated Sharpe 0.34.
- W USD — gotówka = bony 13-tyg. (^IRX): CAGR +4.9% (SPY +13.3%), maks. obsunięcie 15.0% (SPY 33.7%), Sharpe 0.67 (SPY 0.82), Deflated Sharpe 0.65.
- W USD — gotówka bez odsetek: CAGR +4.3% (SPY +13.3%), maks. obsunięcie 15.0% (SPY 33.7%), Sharpe 0.61 (SPY 0.82), Deflated Sharpe 0.55.
- Dane: ceny skorygowane o dywidendy (Yahoo), wspólna historia od 2004-11-18 do 2026-12-11; okres bramki od 2011-01-01.
- Średni udział aktywów ryzykownych 67%, obrót 3.35× kapitału rocznie (suma obu stron).
- Gotówka w wariancie głównym = SHY (obligacje skarbowe USA 1–3 lata, z odsetkami); warianty: bony 13-tyg. (^IRX) i gotówka bez odsetek.
- „Transakcja” = miesiąc trzymania jednego aktywa z udziałem > 0 (bez SHY); R = wartość części × 15% / √12.
- Stały koszyk ETF — bez skrzywienia przetrwania spółek.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności, porównań i kryzysów są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.

## Porównania w USD — okres bramki

| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe (bez stopy wolnej) |
|---|---:|---:|---:|---:|
| Strategia (wariant główny) | +4.7% | 14.8% | 7.5% | 0.65 |
| SPY | +13.3% | 33.7% | 17.1% | 0.82 |
| 60/40 SPY/IEF | +9.0% | 21.2% | 9.8% | 0.93 |
| równa waga 6 aktywów | +6.9% | 23.5% | 12.0% | 0.62 |
| SPY/SHY 45%/55% (podobne ryzyko, ex post) | +6.8% | 15.0% | 7.5% | 0.92 |

Mieszanka o podobnym ryzyku jest dobrana po fakcie (ta sama zmienność dzienna co strategia w tym samym okresie) — to porównanie informacyjne, nie część bramki.

## Okres pełny od 2005-12-01 (informacyjnie, USD)

| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe |
|---|---:|---:|---:|---:|
| strategia | +6.5% | 14.8% | 8.4% | 0.79 |
| SPY | +10.5% | 55.2% | 19.2% | 0.62 |
| 60/40 SPY/IEF | +7.9% | 32.5% | 10.8% | 0.76 |
| równa waga 6 aktywów | +7.6% | 42.7% | 14.9% | 0.56 |

## Kryzysy (szczyt → dołek SPY, USD, ceny z dywidendami)

| Okno | Strategia: zwrot / obsunięcie | SPY | 60/40 |
|---|---:|---:|---:|
| Kryzys finansowy 2008 (2007-10-09 – 2009-03-09) | -0.2% / 7.4% | -54.8% / 55.2% | -32.2% / 32.5% |
| Kryzys zadłużenia 2011 (2011-04-29 – 2011-10-03) | -5.9% / 6.8% | -18.4% / 18.6% | -6.5% / 8.3% |
| Chiny i ropa 2015–16 (2015-05-21 – 2016-02-11) | -5.1% / 7.2% | -12.7% / 13.0% | -5.1% / 6.7% |
| Stopy IV kw. 2018 (2018-09-20 – 2018-12-24) | -4.2% / 4.6% | -18.7% / 19.3% | -10.0% / 10.5% |
| Covid 2020 (2020-02-19 – 2020-03-23) | -14.3% / 14.8% | -33.4% / 33.7% | -18.6% / 18.9% |
| Inflacja i stopy 2022 (2022-01-03 – 2022-10-12) | -9.4% / 9.7% | -24.1% / 24.5% | -20.7% / 20.7% |

## Odporność w USD

| Wariant | CAGR USD | DD USD | Sharpe USD | DSR USD | Obrót roczny |
|---|---:|---:|---:|---:|---:|
| główny (zapisany z góry) | +4.7% | 14.8% | 0.65 | 0.61 | 3.35× |
| horyzonty 126/252 | +4.4% | 18.7% | 0.56 | 0.47 | 3.02× |
| horyzonty 21/63/126/252 | +4.4% | 13.7% | 0.64 | 0.59 | 4.44× |
| horyzonty 252 | +4.2% | 19.5% | 0.51 | 0.39 | 2.61× |
| koszt 20 pb | +4.3% | 14.9% | 0.60 | 0.54 | 3.35× |
| koszt 30 pb | +4.0% | 14.9% | 0.56 | 0.47 | 3.35× |
| koszt 50 pb | +3.3% | 15.0% | 0.47 | 0.34 | 3.35× |
| gotówka = bony 13-tyg. (^IRX) | +4.9% | 15.0% | 0.67 | 0.65 | 3.35× |
| gotówka bez odsetek | +4.3% | 15.0% | 0.61 | 0.55 | 3.35× |
