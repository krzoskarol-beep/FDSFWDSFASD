# Premia za ogłoszenie wyników — S&P 500, kupno 5 sesji przed przewidywaną datą raportu, wyjście sesję po niej

Wygenerowano: 2026-12-23 21:55 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v15-premia-wynikow.yaml` (hash b156afa6b737…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 4347 | 1.00 | +0.003 | 51% | 40.0% | 47.7% | -0.0% | 16.0% | 14.9% | odrzucona |
| pre_sessions=10 | 2999 | 1.09 | +0.033 | 52% | 25.0% | 27.6% | 4.0% | 16.0% | 14.9% | odrzucona |
| stop_active=False | 4287 | 1.02 | +0.011 | 51% | 37.8% | 38.7% | 1.5% | 16.0% | 14.9% | odrzucona |
| max_positions=20, risk_pct=0.005 | 6715 | 1.05 | +0.012 | 51% | 23.9% | 41.4% | 1.9% | 16.0% | 14.9% | odrzucona |

Wielokrotne testowanie: to próba nr 465 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.08 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.76; Deflated Sharpe 0.00 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 99% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 1.00 (wymagane ≥ 1.3)
- maks. obsunięcie 40.0% (limit 30%)
- CAGR -0.0% nie bije SPY w PLN (16.0%)
- CAGR -0.0% nie bije równej wagi tego samego uniwersum w PLN (14.9%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.00 < 0.95 przy 465 próbach — Sharpe 0.08 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)
- [USD] profit factor 1.00 (wymagane ≥ 1.3)
- [USD] maks. obsunięcie 48.0% (limit 30%)
- [USD] CAGR -2.1% nie bije SPY w USD (13.6%)
- [USD] CAGR -2.1% nie bije równej wagi tego samego uniwersum w USD (12.5%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.00 < 0.95 przy 465 próbach — Sharpe -0.07 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -2.8% |
| 2012 | -5.5% |
| 2013 | +16.6% |
| 2014 | +23.9% |
| 2015 | +0.5% |
| 2016 | +14.3% |
| 2017 | -19.1% |
| 2018 | -25.1% |
| 2019 | +17.3% |
| 2020 | -2.8% |
| 2021 | +4.2% |
| 2022 | -3.9% |
| 2023 | -2.0% |
| 2024 | -3.1% |
| 2025 | +2.6% |
| 2026 | -2.9% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR -2.1% (SPY +13.6%), maks. obsunięcie 48.0% (SPY 33.7%), Sharpe -0.07 (SPY 0.83), Deflated Sharpe 0.00.
- W USD — pre_sessions=10: CAGR +1.8% (SPY +13.6%), maks. obsunięcie 31.6% (SPY 33.7%), Sharpe 0.19 (SPY 0.83), Deflated Sharpe 0.01.
- W USD — stop_active=False: CAGR -0.6% (SPY +13.6%), maks. obsunięcie 41.2% (SPY 33.7%), Sharpe 0.04 (SPY 0.83), Deflated Sharpe 0.00.
- W USD — max_positions=20, risk_pct=0.005: CAGR -0.2% (SPY +13.6%), maks. obsunięcie 31.9% (SPY 33.7%), Sharpe 0.05 (SPY 0.83), Deflated Sharpe 0.00.
- Daty raportów z Yahoo (pamięć z badania PEAD, bez nowych zapytań): 630/656 spółek uniwersum, najstarszy raport 1999-03-30. Tylko spółki wciąż notowane w Yahoo — skrzywienie przetrwania działa na korzyść wyniku; dlatego wymóg pobicia równej wagi uniwersum.
- Przewidywana data = raport sprzed roku + 364 dni; prawdziwa data i wynik nowego raportu nie wchodzą do decyzji. Kolejność przy braku miejsca: średni obrót w dolarach z 20 sesji (przybliżenie kapitalizacji, zapisane z góry).
- Przed kosztami i bez limitu pozycji: 25836 sygnałów, średnio +0.47% na transakcję, trafność 55%.
- Zaangażowanie: średnio 7.4 otwartych pozycji (limit 10), pozycja w 99% sesji.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
