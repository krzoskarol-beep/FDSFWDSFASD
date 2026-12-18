# Odwrócenie krótkoterminowe S&P 500 — 10 najgorszych spółek z 5 sesji nad własną SMA200, co tydzień, trzymanie 5 sesji

Wygenerowano: 2026-12-17 21:46 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v13-odwrocenie-5.yaml` (hash b42ef1eb5bf2…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 6368 | 1.04 | +0.009 | 51% | 32.0% | 33.5% | 2.0% | 15.8% | 14.7% | odrzucona |
| top_n=20 | 10959 | 1.04 | +0.009 | 51% | 25.2% | 34.2% | 1.8% | 15.8% | 14.7% | odrzucona |
| top_n=50 | 12347 | 1.02 | +0.004 | 50% | 12.6% | 42.8% | 0.3% | 15.8% | 14.7% | odrzucona |
| stock_sma=0 | 6395 | 1.01 | +0.008 | 49% | 57.9% | 43.0% | 0.8% | 15.8% | 14.7% | odrzucona |
| lookback_days=21 | 6395 | 1.04 | +0.009 | 50% | 33.3% | 32.2% | 2.1% | 15.8% | 14.7% | odrzucona |

Wielokrotne testowanie: to próba nr 463 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.20 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.76; Deflated Sharpe 0.01 (prawdopodobieństwo prawdziwej przewagi > 0).

### Werdykt wariantu głównego: **odrzucona**

- profit factor 1.04 (wymagane ≥ 1.3)
- maks. obsunięcie 32.0% (limit 30%)
- CAGR 2.0% nie bije SPY w PLN (15.8%)
- CAGR 2.0% nie bije równej wagi tego samego uniwersum w PLN (14.7%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.01 < 0.95 przy 463 próbach — Sharpe 0.20 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)
- [USD] profit factor 1.04 (wymagane ≥ 1.3)
- [USD] maks. obsunięcie 40.5% (limit 30%)
- [USD] CAGR -0.1% nie bije SPY w USD (13.4%)
- [USD] CAGR -0.1% nie bije równej wagi tego samego uniwersum w USD (12.3%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.00 < 0.95 przy 463 próbach — Sharpe 0.08 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -3.3% |
| 2012 | -4.6% |
| 2013 | +15.5% |
| 2014 | +9.7% |
| 2015 | +0.7% |
| 2016 | -0.3% |
| 2017 | +0.8% |
| 2018 | -7.6% |
| 2019 | +1.0% |
| 2020 | +8.4% |
| 2021 | +13.4% |
| 2022 | -8.4% |
| 2023 | -1.9% |
| 2024 | +11.8% |
| 2025 | -11.2% |
| 2026 | +13.8% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR -0.1% (SPY +13.4%), maks. obsunięcie 40.5% (SPY 33.7%), Sharpe 0.08 (SPY 0.82), Deflated Sharpe 0.00.
- W USD — top_n=20: CAGR -0.4% (SPY +13.4%), maks. obsunięcie 38.8% (SPY 33.7%), Sharpe 0.03 (SPY 0.82), Deflated Sharpe 0.00.
- W USD — top_n=50: CAGR -1.8% (SPY +13.4%), maks. obsunięcie 40.9% (SPY 33.7%), Sharpe -0.13 (SPY 0.82), Deflated Sharpe 0.00.
- W USD — stock_sma=0: CAGR -1.3% (SPY +13.4%), maks. obsunięcie 61.9% (SPY 33.7%), Sharpe 0.04 (SPY 0.82), Deflated Sharpe 0.00.
- W USD — lookback_days=21: CAGR -0.0% (SPY +13.4%), maks. obsunięcie 42.8% (SPY 33.7%), Sharpe 0.08 (SPY 0.82), Deflated Sharpe 0.00.
- Uniwersum: historyczny skład S&P 500; tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania zawyża wynik (szczególnie dla kupowania spadających spółek), dlatego wymóg pobicia równej wagi.
- Ranking: minus zwrot z 5 sesji do zamknięcia ostatniej sesji tygodnia; tylko spółki z zamknięciem nad własną SMA200 tego dnia; bez filtra reżimu SPY. Wejście na otwarciu następnej sesji, wyjście na otwarciu 5 sesji po wejściu albo na stopie 10%.
- Duża rotacja: każda pozycja ma własne koszty wejścia i wyjścia (jak w badaniu głównym).
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.
- Zaangażowanie kapitału (policzone po badaniu, informacyjnie): wariant główny średnio 7,8 pozycji i 65,7% kapitału
  w akcjach; pozycje otwarte w 94,9% sesji (część tygodni ma mniej niż 10 kandydatów nad SMA200, a po świętach
  pozycje nachodzą na nowy koszyk i limit 10 miejsc blokuje część wejść). Nawet przeskalowany do 100% zaangażowania
  wynik netto (~3% rocznie w PLN) zostaje daleko za SPY — werdykt się nie zmienia.
- Wynik przed kosztami (szacunek: prowizja 0,1% w każdą stronę + 0,02 $ na akcję, po kursie z dnia wyjścia):
  koszty ok. 17 150 zł przy 6 368 transakcjach — ponad czterokrotnie więcej niż wynik netto zamkniętych transakcji
  (ok. 3 790 zł). CAGR brutto ok. 7,3% w PLN wobec 2,0% netto: koszty zabierają ok. 5,3 pkt rocznie. Efekt
  odwrócenia istnieje (brutto ok. +0,3% na transakcję przy pozycji ok. 10% kapitału), ale jest za mały na koszty i nawet brutto przegrywa
  z SPY (15,8%) i z równą wagą uniwersum (14,7%).

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
