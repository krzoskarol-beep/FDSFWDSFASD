# Raport: tarcza DD i nowe strategie

Wygenerowano: 2026-12-07 22:27 UTC. Bramka **bez zmian**: ≥ 100 transakcji, PF ≥ 1.3, EV > 0 po kosztach, DD ≤ 15%.

Cel: (1) ściąć DD trendu SEPA bez luzowania bramki; (2) sprawdzić inne rodziny z udokumentowaną literaturą, po kosztach, walk-forward, bez look-ahead.

## Tabela wyników

| Strategia / wariant | Tx | PF | EV R | DD | CAGR | vs SPY/WIG | Bramka |
|---|---:|---:|---:|---:|---:|---|---|
| ryzyko 0,5% | 565 | 1.22 | +0.136 | 19.9% | +2.1% | -13.7 pp | nie |
| heat 2,5% | 565 | 1.22 | +0.136 | 19.9% | +2.1% | -13.7 pp | nie |
| heat 2% + 3 pozycje | 338 | 1.59 | +0.284 | 14.5% | +2.7% | -13.0 pp | tak |
| sektor max 1 | 621 | 1.43 | +0.194 | 14.2% | +3.5% | -12.2 pp | nie |
| krzywa SMA60 | 300 | 0.98 | +0.024 | 26.5% | -0.1% | -15.8 pp | nie |
| krzywa SMA120 | 250 | 0.93 | -0.019 | 20.5% | -0.3% | -16.0 pp | nie |
| pauza + 0,5% | 565 | 1.38 | +0.182 | 11.4% | +2.7% | -13.1 pp | tak |
| pauza + heat 2,5% | 565 | 1.38 | +0.182 | 11.4% | +2.7% | -13.1 pp | tak |
| reżim + ATR + 0,5% | 516 | 1.22 | +0.171 | 19.4% | +2.4% | -13.3 pp | nie |
| reżim + pauza + heat | 467 | 1.40 | +0.212 | 19.6% | +2.9% | -12.8 pp | nie |
| tarcza DD | 231 | 1.07 | +0.069 | 10.8% | +0.3% | -15.5 pp | nie |
| stage2 + pauza + 0,5% | 469 | 1.19 | +0.110 | 15.7% | +1.3% | -14.4 pp | nie |
| tarcza: wybór w oknie uczącym | 531 | 1.20 | +0.109 | 16.3% | +1.7% | -14.1 pp | nie |
| trend baza (referencja) | 560 | 1.33 | +0.194 | 26.4% | +4.3% | -11.4 pp | nie |
| core+sat 70/30 ← trend baza (referencja) | 560 | 1.33 | +0.194 | 27.3% | +13.8% | -2.0 pp | nie |
| core+sat 70/30 ← pauza + 0,5% | 565 | 1.38 | +0.182 | 26.8% | +13.6% | -2.1 pp | nie |
| Dual momentum GEM (Antonacci) | 116 | 1.29 | +0.050 | 3.2% | +0.3% | -15.5 pp | nie |
| GTAA Faber (SMA 10 mies.) | 486 | 1.22 | +0.030 | 5.3% | +0.7% | -15.1 pp | nie |
| Mean reversion ETF (RSI2 + SMA200) | 105 | 0.99 | -0.006 | 4.5% | -0.0% | -15.8 pp | nie |
| Rotacja ETF GPW (miesięczna) | 0 | — | — | 0.0% | +0.0% | -29.4 pp | nie |
| Rotacja ETF GPW (miesięczna) (kapitał 25 000 zł, informacyjnie) | 0 | — | — | 0.0% | +0.0% | -29.4 pp | nie |

## Werdykt

Liczbowo bramkę spełnia: heat 2% + 3 pozycje, pauza + 0,5%, pauza + heat 2,5%. To **nie** włącza handlu — patrz rekomendacja poniżej.

### Czy DD ≤ 15% jest osiągalne przy PF ≥ 1,3 i ≥ 100 tx?

Tak, **liczbowo** na z góry ustalonych wariantach: heat 2% + 3 pozycje, pauza + 0,5%, pauza + heat 2,5%. Reguła wybierana tylko na IS („tarcza: wybór…”) nadal odpada — handlu nie włączam.

### Strategie niskiej częstotliwości a próg 100 transakcji

Rotacje miesięczne rzadko osiągają ≥ 100 transakcji na zszytym sprawdzianie (max ≈ liczba miesięcy OOS). **Progu bramki nie zmieniam.** Propozycja (nie stosowana): osobna bramka dla rebalansu miesięcznego, np. ≥ 36 transakcji (3 lata), PF ≥ 1,3, EV > 0, DD ≤ 15%, plus porównanie CAGR vs benchmark — bo przy jednym rebalansie/miesiąc 100 tx wymaga ~8+ lat ciągłego handlu i karze gotówkę w absolute momentum.
- Dual momentum GEM (Antonacci): 116 tx — osiąga próg 100.
- GTAA Faber (SMA 10 mies.): 486 tx — osiąga próg 100.
- Rotacja ETF GPW (miesięczna): 0 tx — poniżej próg 100.
- Rotacja ETF GPW (miesięczna) (kapitał 25 000 zł, informacyjnie): 0 tx — poniżej próg 100.

### Źródła koncepcji (bez kopiowania kodu GPL/LGPL)

- Antonacci, G. (2014). *Dual Momentum Investing*.
- Faber, M. (2007). A Quantitative Approach to Tactical Asset Allocation. *Journal of Wealth Management*.
- Connors, L. / Alvarez, C. — RSI(2) mean reversion (tu tylko ETF).
- Core–satellite: klasyczny model alokacji (rdzeń indeks + satelita).
- PEAD: pominięte — brak darmowej historii dat wyników w pamięci.

### Rekomendacja

Handlu **nie włączam**, nawet gdy pojedyncze wiersze mają status „dopuszczona”: sprawdzono wiele wariantów naraz, a jedyna reguła bez podglądu („tarcza: wybór w oknie uczącym”) bramki nie przeszła. Włączenie wymagałoby jednej polityki zapisanej z góry przed badaniem.

**Uwaga o „sektor max 1”:** koszyki to offline’owe pseudosektory (hash tickera), nie GICS. Wynik jest diagnostyczny — nie nadaje się do produkcji bez prawdziwej mapy sektorów.

Wszystkie warianty tarczy nadal **przegrywają SPY w PLN** na CAGR (zwykle −11 do −16 pp). GEM: blisko PF 1,3 przy bardzo niskim DD, ale słaby CAGR. GTAA: niski DD, PF poniżej progu. GPW ETF: krótka historia + min. 5 zł + próg 0,8 R — 0 tx przy 10k i 25k (okna IS rzadko mają ≥ 30 tx z dodatnim EV).

### Commity / testy

- Commit: `f5dbacb` na `ccr-dd61f7c2-i1g2kn` (PR #18, draft).
- Testy: `python -m pytest market_monitor/tests -q` → **211 passed**.
- CI: workflow `Monitor rynku – testy`.
