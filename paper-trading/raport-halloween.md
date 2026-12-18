# Efekt Halloween — SPY listopad–kwiecień, SHY maj–październik, zmiana na otwarciu pierwszej sesji miesiąca

Wygenerowano: 2026-12-18 21:41 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v14-halloween.yaml` (hash d7b8643cf6c1…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 95 | 1.70 | +0.285 | 73% | 29.7% | 20.0% | 9.3% | 15.7% | 9.8% | odrzucona |
| koszt 30 pb | 95 | 1.69 | +0.277 | 72% | 29.7% | 20.3% | 8.4% | 15.7% | 9.8% | odrzucona |
| gotówka = bony 13-tyg. (^IRX) | 95 | 1.70 | +0.285 | 73% | 29.7% | 20.0% | 9.5% | 15.7% | 9.8% | odrzucona |
| gotówka bez odsetek | 95 | 1.72 | +0.285 | 73% | 29.7% | 20.0% | 8.6% | 15.7% | 9.8% | odrzucona |

Wielokrotne testowanie: to próba nr 464 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe 0.59 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.76; Deflated Sharpe 0.25 (prawdopodobieństwo prawdziwej przewagi > 0).

### Werdykt wariantu głównego: **odrzucona**

- za mało transakcji: 95 (wymagane ≥ 100)
- CAGR 9.3% nie bije SPY w PLN (15.7%)
- CAGR 9.3% nie bije równej wagi tego samego uniwersum w PLN (9.8%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.25 < 0.95 przy 464 próbach — Sharpe 0.59 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)
- [USD] za mało transakcji: 95 (wymagane ≥ 100)
- [USD] maks. obsunięcie 33.7% (limit 30%)
- [USD] CAGR 7.0% nie bije SPY w USD (13.3%)
- [USD] CAGR 7.0% nie bije równej wagi tego samego uniwersum w USD (7.4%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.24 < 0.95 przy 464 próbach — Sharpe 0.58 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | +29.7% |
| 2012 | +2.0% |
| 2013 | +15.3% |
| 2014 | +22.8% |
| 2015 | +11.3% |
| 2016 | +15.2% |
| 2017 | -6.7% |
| 2018 | -1.0% |
| 2019 | +29.1% |
| 2020 | -0.9% |
| 2021 | +25.8% |
| 2022 | -9.2% |
| 2023 | +10.6% |
| 2024 | +17.9% |
| 2025 | -15.3% |
| 2026 | +14.6% |

## Uwagi

- Uniwersum: stały koszyk ETF — bez skrzywienia przetrwania spółek; ETF z krótszą historią (XLC od 2018, XLRE od 2015) wchodzą do rankingu po roku notowań.
- ETF zostający w czołówce jest sprzedawany i kupowany ponownie przy rebalansie — koszty liczone podwójnie.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

- Zaangażowanie kapitału (informacyjnie): SPY przez ok. połowę miesięcy (listopad–kwiecień), reszta w SHY — to
  cecha reguły, nie skutek braku sygnałów; ułamkowe udziały, więc całość kapitału jest zawsze zainwestowana.
- Wynik przed kosztami: obrót ok. 4,1× kapitału rocznie (dwie zmiany SPY↔SHY), czyli ok. 0,4 pkt rocznie kosztów
  przy 10 pb; brutto ok. +7,4% rocznie w USD — tyle co stała mieszanka 50/50 SPY/SHY, przy dwukrotnie większym
  obsunięciu (33,7% vs 16,8%). Koszty nie są tu problemem.
- Sezonowość na naszych danych (policzone po badaniu, informacyjnie): SPY od otwarcia 1. sesji listopada do
  otwarcia 1. sesji maja dał średnio +1,30% miesięcznie (ok. +7,4% za półrocze), od maja do października +1,07%
  (ok. +6,1%). Efekt Halloween jest więc widoczny, ale słaby: „letnie” półrocze SPY i tak zarabia kilka razy więcej
  niż SHY, więc wyjście z rynku na lato kosztuje ok. 6 pkt rocznie względem SPY.
- Covid 2020 wypadł w sezonie (luty–marzec), dlatego obsunięcie strategii równa się obsunięciu SPY (33,7%).

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.

## Porównania w USD — okres bramki

| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe (bez stopy wolnej) |
|---|---:|---:|---:|---:|
| Strategia (wariant główny) | +7.0% | 33.7% | 13.1% | 0.58 |
| SPY | +13.3% | 33.7% | 17.1% | 0.82 |
| 50/50 SPY/SHY (równa waga uniwersum) | +7.4% | 16.8% | 8.4% | 0.90 |

## Rok po roku SPY i strategia (USD, %)

| Rok | Strategia | SPY |
|---|---:|---:|
| 2011 | +12.8 | +0.9 |
| 2012 | +12.9 | +16.0 |
| 2013 | +18.2 | +32.3 |
| 2014 | +4.8 | +13.5 |
| 2015 | +0.5 | +1.2 |
| 2016 | +7.6 | +12.0 |
| 2017 | +11.1 | +21.7 |
| 2018 | -7.8 | -4.6 |
| 2019 | +27.7 | +31.2 |
| 2020 | +1.1 | +18.3 |
| 2021 | +15.5 | +28.7 |
| 2022 | -16.0 | -18.2 |
| 2023 | +23.9 | +26.2 |
| 2024 | +12.4 | +24.9 |
| 2025 | -3.1 | +17.7 |
| 2026 | -1.1 | +4.2 |

## Okres pełny od 2003-01-02 (informacyjnie, USD)

| Portfel | CAGR | Maks. obsunięcie | Zmienność roczna | Sharpe |
|---|---:|---:|---:|---:|
| strategia | +6.5% | 34.1% | 13.7% | 0.53 |
| SPY | +10.9% | 55.2% | 18.6% | 0.65 |
| 50/50 SPY/SHY | +6.6% | 29.2% | 8.9% | 0.76 |

## Kryzysy (szczyt → dołek SPY, USD, ceny z dywidendami)

| Okno | Strategia: zwrot / obsunięcie | SPY | 50/50 SPY/SHY |
|---|---:|---:|---:|
| Kryzys finansowy 2008 (2007-10-09 – 2009-03-09) | -33.7% / 34.1% | -54.8% / 55.2% | -28.9% / 29.2% |
| Kryzys zadłużenia 2011 (2011-04-29 – 2011-10-03) | +1.4% / 0.3% | -18.4% / 18.6% | -9.1% / 9.3% |
| Chiny i ropa 2015–16 (2015-05-21 – 2016-02-11) | -11.7% / 12.8% | -12.7% / 13.0% | -6.0% / 6.3% |
| Stopy IV kw. 2018 (2018-09-20 – 2018-12-24) | -13.2% / 16.1% | -18.7% / 19.3% | -8.9% / 9.2% |
| Covid 2020 (2020-02-19 – 2020-03-23) | -33.4% / 33.7% | -33.4% / 33.7% | -16.6% / 16.8% |
| Inflacja i stopy 2022 (2022-01-03 – 2022-10-12) | -14.5% / 15.2% | -24.1% / 24.5% | -14.5% / 14.7% |

## Odporność w USD

| Wariant | CAGR USD | DD USD | Sharpe USD | DSR USD | Obrót roczny |
|---|---:|---:|---:|---:|---:|
| główny (zapisany z góry) | +7.0% | 33.7% | 0.58 | 0.24 | 4.14× |
| koszt 30 pb | +6.1% | 33.7% | 0.52 | 0.17 | 4.14× |
| gotówka = bony 13-tyg. (^IRX) | +7.2% | 33.7% | 0.60 | 0.26 | 4.14× |
| gotówka bez odsetek | +6.4% | 33.7% | 0.54 | 0.19 | 4.14× |
