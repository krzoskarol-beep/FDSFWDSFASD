# Kopiowanie Berkshire Hathaway — 10 największych pozycji z 13F, po równo, do następnego raportu

Wygenerowano: 2026-12-13 02:04 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v6-berkshire-13f.yaml` (hash 71d7a097ff42…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 513 | 1.57 | +0.097 | 60% | 25.7% | 5.4% | 7.4% | 15.3% | —% | odrzucona |
| top_n=5 | 265 | 1.69 | +0.105 | 60% | 28.6% | 4.5% | 8.8% | 15.3% | —% | odrzucona |
| top_n=20 | 792 | 1.63 | +0.109 | 60% | 17.7% | 5.5% | 6.3% | 15.3% | —% | odrzucona |
| weighting=value | 434 | 1.73 | +0.080 | 58% | 25.1% | 5.7% | 8.8% | 15.3% | —% | odrzucona |

Wielokrotne testowanie: to próba nr 53 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.54 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.63; Deflated Sharpe 0.38 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 99% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- CAGR 7.4% nie bije SPY w PLN (15.3%)
- Deflated Sharpe 0.38 < 0.95 przy 53 próbach — Sharpe 0.54 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.63)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2013 | +3.1% |
| 2014 | +21.8% |
| 2015 | -0.6% |
| 2016 | +18.2% |
| 2017 | -0.5% |
| 2018 | -6.7% |
| 2019 | +25.7% |
| 2020 | -5.4% |
| 2021 | +28.4% |
| 2022 | -0.9% |
| 2023 | -1.2% |
| 2024 | +20.3% |
| 2025 | -13.0% |
| 2026 | +20.7% |

## Uwagi

- Raporty 13F Berkshire: 54 (kwartały 2013-06-30 – 2026-09-30); wejście na otwarciu pierwszej sesji po przyjęciu raportu przez EDGAR.
- Pominięte w top 10 (brak tickera; miejsce w gotówce): DIRECTV (8), ACTIVISION BLIZZARD INC (5).
- Bez notowań w Yahoo w dniu wejścia: brak.
- Przed kosztami: 517 pozycji, średnio +2.27% na pozycję, trafność 60%.
- Porównanie informacyjne (nie bramka): kupno i trzymanie BRK-B w PLN — CAGR 14.6%.
- W USD (inwestor w USA): strategia +5.3% rocznie, SPY +13.1% rocznie, BRK-B +12.4% rocznie (kurs USD/PLN +1.96% rocznie).
- Migawki 13F zawierają 22 największe pozycje (po CUSIP), więc wariant top 20 może mieć w części kwartałów mniej niż 20 emitentów (klasy akcji jednego emitenta są łączone).
- Spółka zostająca w top 10 jest sprzedawana i kupowana ponownie przy każdym raporcie — koszty liczone podwójnie. Warianty top 5 / top 20 mają ryzyko na pozycję przeskalowane tak, by inwestować cały kapitał (ustalone przed wynikiem).
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
