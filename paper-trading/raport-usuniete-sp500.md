# Usunięte z S&P 500 — kupno 5% na zamknięciu pierwszej sesji poza indeksem, trzymanie 60 sesji, rdzeń SPY

Wygenerowano: 2026-12-30 21:42 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v19-usuniete-sp500.yaml` (hash d10e7209a1d3…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 117 | 0.82 | +0.030 | 43% | 32.5% | 47.0% | 15.8% | 16.0% | 15.0% | odrzucona |
| hold_sessions=20 | 117 | 0.72 | -0.174 | 44% | 29.7% | 54.5% | 15.6% | 16.0% | 15.0% | odrzucona |
| slot_weight=0.1 | 117 | 0.80 | +0.030 | 43% | 35.9% | 73.4% | 15.4% | 16.0% | 15.0% | odrzucona |
| core=BIL | 116 | 1.22 | +0.423 | 56% | 22.3% | 37.8% | 4.7% | 16.0% | 14.9% | odrzucona |

Wielokrotne testowanie: to próba nr 469 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.80 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.76; Deflated Sharpe 0.56 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 9% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 0.82 (wymagane ≥ 1.3)
- maks. obsunięcie 32.5% (limit 30%)
- CAGR 15.8% nie bije SPY w PLN (16.0%)
- Deflated Sharpe 0.56 < 0.95 przy 469 próbach — Sharpe 0.80 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)
- [USD] profit factor 0.85 (wymagane ≥ 1.3)
- [USD] maks. obsunięcie 36.6% (limit 30%)
- [USD] CAGR 13.3% nie bije SPY w USD (13.5%)
- [USD] Deflated Sharpe 0.55 < 0.95 przy 469 próbach — Sharpe 0.79 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | +16.2% |
| 2012 | +5.4% |
| 2013 | +28.3% |
| 2014 | +34.0% |
| 2015 | +9.6% |
| 2016 | +21.2% |
| 2017 | +6.4% |
| 2018 | +4.8% |
| 2019 | +37.9% |
| 2020 | +15.9% |
| 2021 | +37.5% |
| 2022 | -11.4% |
| 2023 | +5.8% |
| 2024 | +30.7% |
| 2025 | -3.9% |
| 2026 | +29.2% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +13.3% (SPY +13.5%), maks. obsunięcie 36.6% (SPY 33.7%), Sharpe 0.79 (SPY 0.83), Deflated Sharpe 0.55.
- W USD — hold_sessions=20: CAGR +13.1% (SPY +13.5%), maks. obsunięcie 33.7% (SPY 33.7%), Sharpe 0.80 (SPY 0.83), Deflated Sharpe 0.57.
- W USD — slot_weight=0.1: CAGR +12.9% (SPY +13.5%), maks. obsunięcie 40.7% (SPY 33.7%), Sharpe 0.73 (SPY 0.83), Deflated Sharpe 0.45.
- W USD — core=BIL: CAGR +2.5% (SPY +13.6%), maks. obsunięcie 12.8% (SPY 33.7%), Sharpe 0.57 (SPY 0.83), Deflated Sharpe 0.22.
- Dane: skład S&P 500 z datami (fja05680/sp500 — S&P 500 Ticker Intervals.csv (historyczny skład z datami)), notowania Yahoo skorygowane o dywidendy (pamięć cache.db). Usunięć od startu: 395, z notowaniami pod tickerem z pliku: 150 (38%) — reszta to głównie przejęcia i zmiany nazw (U15); pominięte z góry, bo nie da się ich kupić pod tym tickerem.
- Wariant główny: 118 wejść, 277 pominiętych bez ceny w dniu wejścia, 0 bez wolnego miejsca; średni udział satelity 8.7% portfela.
- Wynik pozycji względem tej samej kwoty w SPY: przed kosztami +0.87%, po kosztach +0.22% kwoty pozycji (średnio).
- Zaangażowanie: zawsze 100% w akcjach (rdzeń SPY + satelita); wariant core=BIL trzyma resztę w BIL.
- „Transakcja” = pozycja w usuniętej spółce; wynik = spółka minus SPY w tym samym okresie po kosztach; R = kwota × 15% × √(n/252). Bramka liczona w PLN i powtórzona w USD; przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.
- **Poprawka błędu po 1. przebiegu (30.12):** pierwszy przebieg kupował spółki, których ticker w Yahoo należy dziś do innej firmy (np. CPWR — Compuware 2012 — notowany po 0,003 $, EP po 0,03 $); poślizg na akcję przekraczał wtedy kwotę pozycji (PF 0,45, EV −1,7 R, DD 66%). Dodana reguła jakości danych znana w chwili decyzji: cena notowana w dniu wejścia < 1 $ = błędna seria, spółka pominięta. Przed i po poprawce hipoteza odrzucona; rejestr prób liczy ją raz (469).

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
