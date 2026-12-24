# Zwrot nocny — SPY kupiony na zamknięciu, sprzedany na otwarciu następnej sesji, codziennie

Wygenerowano: 2026-12-24 21:56 UTC. Specyfikacja zapisana przed badaniem: `paper-trading/frozen/strategia-v16-zwrot-nocny.yaml` (hash b196e9ac3a13…).

Bramka profilu agresywnego: ≥ 100 transakcji, PF ≥ 1.3, expectancy > 0, obsunięcie ≤ 30%, CAGR wyższy niż SPY w PLN i niż równa waga uniwersum, Deflated Sharpe ≥ 0.95. Główna bramka (obsunięcie ≤ 15%) bez zmian.

## Wynik

| Wariant | Tx | PF | EV R | Trafność | DD | MC DD 95% | CAGR | SPY PLN | Równa waga PLN | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| główny (zapisany z góry) | 4018 | 0.45 | -0.172 | 36% | 99.8% | 99.9% | -32.7% | 16.0% | 16.0% | odrzucona |
| cost_bps_per_side=1.0 | 4018 | 1.08 | +0.018 | 54% | 27.4% | 46.5% | 5.9% | 16.0% | 16.0% | odrzucona |
| cost_bps_per_side=0.0 | 4018 | 1.18 | +0.039 | 56% | 27.1% | 34.3% | 11.4% | 16.0% | 16.0% | odrzucona |
| skip_weekends=True | 3212 | 0.45 | -0.166 | 36% | 99.2% | 99.7% | -25.8% | 16.0% | 16.0% | odrzucona |

Wielokrotne testowanie: to próba nr 466 w rejestrze (`paper-trading/rejestr-prob.json`). Sharpe -2.42 rocznie; najlepszy Sharpe spodziewany z przypadku przy tylu próbach 0.76; Deflated Sharpe 0.00 (prawdopodobieństwo prawdziwej przewagi > 0).

### Werdykt wariantu głównego: **odrzucona**

- profit factor 0.45 (wymagane ≥ 1.3)
- expectancy -0.172 R (wymagane > 0)
- maks. obsunięcie 99.8% (limit 30%)
- CAGR -32.7% nie bije SPY w PLN (16.0%)
- CAGR -32.7% nie bije równej wagi tego samego uniwersum w PLN (16.0%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- Deflated Sharpe 0.00 < 0.95 przy 466 próbach — Sharpe -2.42 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)
- [USD] profit factor 0.44 (wymagane ≥ 1.3)
- [USD] expectancy -0.172 R (wymagane > 0)
- [USD] maks. obsunięcie 99.9% (limit 30%)
- [USD] CAGR -34.1% nie bije SPY w USD (13.6%)
- [USD] CAGR -34.1% nie bije równej wagi tego samego uniwersum w USD (13.6%) — wybór nie dodaje wartości ponad samo trzymanie koszyka
- [USD] Deflated Sharpe 0.00 < 0.95 przy 466 próbach — Sharpe -3.77 rocznie nie odróżnia się od najlepszego wyniku z przypadku (0.76)

Odporność: 0/3 wariantów bije SPY w PLN.

## Rok po roku (wariant główny, % w PLN)

| Rok | Wynik |
|---|---:|
| 2011 | -27.5% |
| 2012 | -42.0% |
| 2013 | -32.7% |
| 2014 | -21.5% |
| 2015 | -31.6% |
| 2016 | -37.4% |
| 2017 | -41.5% |
| 2018 | -25.5% |
| 2019 | -29.8% |
| 2020 | -32.3% |
| 2021 | -22.7% |
| 2022 | -43.3% |
| 2023 | -42.7% |
| 2024 | -21.5% |
| 2025 | -42.6% |
| 2026 | -19.1% |

## Uwagi

- W USD — główny (zapisany z góry): CAGR -34.1% (SPY +13.6%), maks. obsunięcie 99.9% (SPY 33.7%), Sharpe -3.77 (SPY 0.83), Deflated Sharpe 0.00.
- W USD — cost_bps_per_side=1.0: CAGR +3.7% (SPY +13.6%), maks. obsunięcie 29.8% (SPY 33.7%), Sharpe 0.39 (SPY 0.83), Deflated Sharpe 0.08.
- W USD — cost_bps_per_side=0.0: CAGR +9.1% (SPY +13.6%), maks. obsunięcie 29.4% (SPY 33.7%), Sharpe 0.85 (SPY 0.83), Deflated Sharpe 0.64.
- W USD — skip_weekends=True: CAGR -27.4% (SPY +13.6%), maks. obsunięcie 99.4% (SPY 33.7%), Sharpe -3.49 (SPY 0.83), Deflated Sharpe 0.00.
- Dane: SPY skorygowany o dywidendy i splity (Yahoo), okres 2011-01-03 – 2026-12-24. Na tych danych przed kosztami: same noce +302%, same sesje (otwarcie → zamknięcie) +92%, SPY trzymany stale +670% (skumulowane).
- Wariant główny: 4018 nocy, średnio +3.7 pb na noc przed kosztami (trafność 56%) wobec kosztu 20 pb za noc (obie strony).
- Zaangażowanie: SPY tylko w nocy (ok. 17,5 h z 24 h), w dzień gotówka bez odsetek.
- „Transakcja” = jedna noc; R = wartość pozycji × 15% / √252. Równa waga uniwersum = SPY trzymany stale.
- Bramka liczona w PLN i powtórzona w USD (powody z dopiskiem [USD]); przejście wymaga obu.
- Wyniki odporności są informacyjne: nie służą do wyboru wariantu.

Przejście bramki nie włącza handlu: daje prawo do testu forward na papierze. Decyzja należy do Karola.
