# Fed a sektory — łagodzenie: XLY/XLF/XLK, zacieśnianie: XLP/XLU/XLV, zmiana na otwarciu po komunikacie

Wygenerowano: 2026-12-31 21:40 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v20-fed-sektory.yaml` (hash 8bd07a29755a…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 21 | 84.44 | +1.427 | 95% | 56.7% | 4.4% | 11.1% | 11.0% | 11.0% | odrzucona |
| delay_sessions=21 | 21 | 45.89 | +1.323 | 86% | 56.2% | 5.9% | 10.2% | 11.0% | 11.0% | odrzucona |
| groups=nine | 33 | 96.89 | +1.327 | 94% | 51.2% | 3.1% | 10.1% | 11.0% | 11.0% | odrzucona |

Wielokrotne testowanie: to próba nr 470 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.59 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.63; Deflated Sharpe 0.41 (prawdopodobieństwo prawdziwej przewagi > 0).

Zaangażowanie kapitału: pozycja otwarta w 100% sesji okresu testu.

### Werdykt wariantu głównego: **odrzucona**

- za mało transakcji: 21 (wymagane ≥ 100)
- maks. obsunięcie 56.7% (limit 30%)
- Deflated Sharpe 0.41 < 0.95 przy 470 próbach — Sharpe 0.59 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.63)
- [USD] za mało transakcji: 21 (wymagane ≥ 100)
- [USD] maks. obsunięcie 63.3% (limit 30%)
- [USD] CAGR 10.5% nie bije SPY w USD (10.5%)
- [USD] CAGR 10.5% nie bije równej wagi tego samego uniwersum w USD (10.5%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.44 < 0.95 przy 470 próbach — Sharpe 0.60 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.63)

Odporność: 0/2 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2004 | -13.7% |
| 2005 | +18.3% |
| 2006 | +2.6% |
| 2007 | -16.4% |
| 2008 | -31.3% |
| 2009 | +34.0% |
| 2010 | +22.6% |
| 2011 | +14.6% |
| 2012 | +9.4% |
| 2013 | +31.8% |
| 2014 | +32.9% |
| 2015 | +18.5% |
| 2016 | +13.6% |
| 2017 | -3.2% |
| 2018 | +8.2% |
| 2019 | +27.4% |
| 2020 | +21.5% |
| 2021 | +44.3% |
| 2022 | -0.4% |
| 2023 | -12.5% |
| 2024 | +35.5% |
| 2025 | +0.9% |
| 2026 | +36.7% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR +10.5% (SPY +10.5%), maks. obsunięcie 63.3% (SPY 55.2%), Sharpe 0.60 (SPY 0.63), Deflated Sharpe 0.44.
- W USD — delay_sessions=21: CAGR +9.6% (SPY +10.5%), maks. obsunięcie 63.0% (SPY 55.2%), Sharpe 0.56 (SPY 0.63), Deflated Sharpe 0.37.
- W USD — groups=nine: CAGR +9.5% (SPY +10.5%), maks. obsunięcie 59.5% (SPY 55.2%), Sharpe 0.57 (SPY 0.63), Deflated Sharpe 0.38.
- Dane: ETF sektorowe SPDR i SPY skorygowane o dywidendy (Yahoo); zmiany docelowej stopy Fed z federalreserve.gov (tabela 2003-06-25 – 2026-12-10, 60 zmian od startu; plik paper-trading/dane/fed-stopy.json z sha256).
- Wariant główny: 7 zmian reżimu w okresie testu; zacieśnianie (grupa defensywna) w 42% sesji. Równa waga 6 ETF (rebalans miesięczny, po kosztach): CAGR +10.5% w USD.
- Zmiana portfela na otwarciu pierwszej sesji PO dacie z tabeli Fed: do 2008 r. tabela podaje dzień komunikatu (po otwarciu), później dzień wejścia w życie — „po dacie” wyklucza zaglądanie w przyszłość (specyfikacja mówiła „≥ data wejścia w życie”; dla starszych wierszy to byłby dzień komunikatu, więc reguła z planu „sesja po komunikacie” ma pierwszeństwo — ustalone przed wynikiem).
- Zaangażowanie: zawsze 100% w akcjach (3 albo 6 ETF sektorowych).
- „Transakcja” = pozycja w jednym ETF w jednym okresie reżimu; R = kwota × 15% × √(n/252). Z góry wiadomo, że warunek ≥ 100 transakcji nie będzie spełniony (mało zmian polityki) — badanie informacyjne; bramka liczona w PLN i USD bez luzowania.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.
- PF i trafność transakcji są tu mało znaczące: „transakcja” to wieloletnia pozycja w ETF, której wynik bezwzględny w hossie jest zwykle dodatni; o ocenie decyduje porównanie z SPY i równą wagą (remis w USD) oraz obsunięcie (63% w USD — reżim łagodzenia 2007–2015 trzymał finanse XLF przez kryzys 2008).

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
