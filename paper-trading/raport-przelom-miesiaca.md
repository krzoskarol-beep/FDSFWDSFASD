# Przełom miesiąca — SPY od przedostatniej sesji miesiąca do 3. sesji następnego

Wygenerowano: 2026-12-08 21:43 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v4-przelom-miesiaca.yaml` (hash ea5a1f64ceb7…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 191 | 0.78 | -0.029 | 51% | 37.4% | 11.7% | -1.9% | 15.8% | —% | odrzucona |
| entry_offset=-1 | 191 | 0.98 | -0.000 | 55% | 16.8% | 8.2% | -0.2% | 15.8% | —% | odrzucona |
| entry_offset=-4 | 191 | 1.34 | +0.054 | 60% | 21.2% | 6.4% | 3.0% | 15.8% | —% | odrzucona |
| exit_offset=1 | 191 | 0.65 | -0.041 | 41% | 38.6% | 10.8% | -2.4% | 15.8% | —% | odrzucona |
| exit_offset=5 | 191 | 0.88 | -0.016 | 49% | 30.9% | 11.5% | -1.2% | 15.8% | —% | odrzucona |

Wielokrotne testowanie: to próba nr 49 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe -0.23 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.57; Deflated Sharpe 0.00 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 24% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- profit factor 0.78 (wymagane ≥ 1.3)
- expectancy -0.029 R (wymagane > 0)
- maks. obsunięcie 37.4% (limit 30%)
- CAGR -1.9% nie bije SPY w PLN (15.8%)
- Deflated Sharpe 0.00 < 0.95 przy 49 próbach — Sharpe -0.23 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.57)

Odporność: 0/4 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -11.9% |
| 2012 | +5.0% |
| 2013 | +2.7% |
| 2014 | -1.4% |
| 2015 | -6.1% |
| 2016 | -6.7% |
| 2017 | -2.1% |
| 2018 | +0.3% |
| 2019 | -2.0% |
| 2020 | +0.7% |
| 2021 | -7.0% |
| 2022 | -9.0% |
| 2023 | +4.8% |
| 2024 | -6.3% |
| 2025 | -0.8% |
| 2026 | +13.4% |

## Uwagi

- Jeden instrument (SPY), więc bez skrzywienia przetrwania; równa waga uniwersum = SPY, dlatego jedynym punktem odniesienia jest SPY w PLN kupiony i trzymany.
- Poza oknem kapitał leży w gotówce bez odsetek — wynik nie zawiera oprocentowania gotówki.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.

## Sprawdzenie ręczne (8.12, poza kodem raportu)

- 191 okien od 2011 r.: SPY w USD przed kosztami średnio +0,16% na okno, trafność 58%, łącznie +30% (ok. 1,6% rocznie) — przy +651% SPY kupionego i trzymanego. Efekt przełomu miesiąca w tym okresie jest słaby nawet przed kosztami.
- W PLN przed kosztami średnio +0,07% na okno (łącznie +9%): kurs USD/PLN w tygodniowych oknach dokłada szum (np. okno 27.05–3.06.2011: SPY −2,3%, dolar −3,3%, razem −541 zł). Sprawdzone na surowych notowaniach — rachunek symulatora zgadza się.
- Koszty (prowizja 0,1% w każdą stronę, 191 par transakcji) zabierają ok. 0,2% na okno — więcej niż średni zysk brutto. Stąd wynik netto ujemny i obsunięcie 37%.
- Zaangażowanie 24% sesji: strategia z założenia trzyma gotówkę przez ¾ czasu, więc przy rosnącym rynku musi przegrać z SPY, chyba że okna dają kilkukrotnie wyższy zwrot dzienny niż reszta miesiąca — w danych tak nie jest.
