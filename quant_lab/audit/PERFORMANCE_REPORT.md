# PERFORMANCE_REPORT — AI Quant Lab

Wyłącznie wyniki z rzeczywistych uruchomień na danych rynkowych zgromadzonych przez system. Kapitał symulacyjny
(PAPER). Wyniki historyczne nie są gwarancją przyszłych. Daty w UTC.

## 2026-12-21 — etap 3: wpływ rozbudowanej ochrony kapitału (12 portfeli głównych)

- Dane: 17 523 świece 1h × 10 kryptowalut z Binance, 2024-12-21 → 2026-12-21 (okres silnych spadków:
  benchmark M12 = BTC/ETH/SOL po 1/3, −56,0%, maks. obsunięcie 68,2%).
- Polecenie: `PYTHONPATH=. python quant_lab/audit/scripts/stage3_evidence.py <lab.sqlite>` (kopia bazy
  laboratorium); pełny wydruk: `paper-trading/quant-lab/dowody/etap3-ochrona-prawdziwe-dane.md`.
- Porównanie: te same strategie, te same dane, ten sam kod; „przed” = mechanizmy etapu 3 wyłączone.
  Wynik netto po prowizjach, spreadzie i wpływie na rynek.

| Portfel | Rodzina | Netto przed | Netto po | Maks. DD przed | Maks. DD po | Sortino przed | Sortino po | Wykonania przed → po |
|---|---|---|---|---|---|---|---|---|
| M01 | hybrid | −35,1% | −30,7% | 38,6% | 35,1% | −1,64 | −1,94 | 233 → 368 |
| M02 | dynport | −34,1% | −32,1% | 38,0% | 36,0% | −1,45 | −2,18 | 354 → 411 |
| M03 | dynport | −33,6% | −32,6% | 37,2% | 36,5% | −1,56 | −2,55 | 366 → 403 |
| M04 | dynport | −33,4% | −32,4% | 37,0% | 36,0% | −1,55 | −2,41 | 370 → 431 |
| M05 | dynport | −33,0% | −24,1% | 36,2% | 28,9% | −0,93 | −0,86 | 363 → 569 |
| M06 | dynport | −32,1% | −32,9% | 35,9% | 35,6% | −1,80 | −1,66 | 261 → 879 |
| M07 | dynport | −34,0% | −30,6% | 37,8% | 35,4% | −1,54 | −2,06 | 199 → 226 |
| M08 | dynport | −31,1% | −29,2% | 37,1% | 35,4% | −1,97 | −1,36 | 172 → 582 |
| M09 | trend | −27,9% | −23,5% | 35,8% | 35,2% | −1,42 | −1,38 | 340 → 447 |
| M10 | opportunity | −0,8% | 0,0% | 4,3% | 2,9% | −0,28 | +0,03 | 10 → 10 |
| M11 | macro_regime | −17,4% | −11,2% | 31,6% | 24,6% | −0,40 | −0,26 | 505 → 669 |
| M12 | buyhold (benchmark) | −56,0% | −56,0% | 68,2% | 68,2% | −0,76 | −0,76 | 3 → 3 |

Odczyt (bez upiększania):
- Maks. obsunięcie niższe w 11/11 aktywnych portfelach; wynik netto lepszy w 10/11 (w M10 tylko z −0,8% do 0,0%),
  gorszy w M06 (−0,8 p.p.). M05 przestał przekraczać limit obsunięcia 35% (wcześniej zatrzymany).
- Sortino gorsze w 5/11 (M01–M04, M07) (więcej krótkich pozycji zamykanych stopem). Wszystkie aktywne portfele nadal tracą —
  ochrona ogranicza stratę, nie tworzy przewagi.
- Liczba wykonań rośnie (do 3,4× w M06) — koszty są w wyniku netto.
- **Wersja 1 (trailing 3 × ATR z świec 1h) była gorsza**: np. M11 −32,4% zamiast −17,4%, 1549 wykonań — cykl
  „trailing stop → ponowne wejście”, potwierdzony ablacją (bez trailingu ATR M11 −18,2%, 491 wykonań).
  Obowiązuje wersja 2 (3 × dzienny ATR = ATR 1h × √24). **Zastrzeżenie:** horyzont dzienny wybrano po obejrzeniu
  wyniku wersji 1 na tej samej historii, więc ta poprawa jest w próbie (in-sample); potwierdzenie wymaga okresu
  forward (etap 5: zamrożony zbiór testowy, walk-forward).
- Benchmark M12 jest wyłączony z ochrony pozycji i limitu korelacji (w wersji 1 przez pomyłkę stał się
  strategią aktywną — wykryte w tym porównaniu i poprawione).

### Warianty ochrony zysku A–H na identycznych danych (M01, z etapem 3)

Każdy wariant: osobny, świeży stan portfela; skrót danych wejściowych `0562629605a4f7f5` identyczny dla
wszystkich (test `test_protection_variants_compared_on_identical_data_with_independent_states` sprawdza też, że
kolejność liczenia nie zmienia wyniku).

| Wariant | Netto | Maks. DD | Wyjścia ochronne | Wykonania |
|---|---|---|---|---|
| brak | −30,66% | 35,09% | 0 | 368 |
| A (50%) | −31,41% | 35,79% | 1 | 363 |
| B (60%) | −31,35% | 35,46% | 1 | 387 |
| C (70%) | −30,84% | 35,34% | 1 | 388 |
| D (80%) | −30,84% | 35,34% | 1 | 388 |
| E (90%) | −31,14% | 35,44% | 1 | 388 |
| F (ATR) | −31,57% | 35,94% | 1 | 365 |
| G (zmienność) | −31,35% | 35,46% | 1 | 387 |
| H (model ryzyka) | −30,73% | 35,44% | 1 | 388 |

W tym okresie żaden wariant ochrony zysku nie poprawił wyniku M01 (portfel prawie nie miał zysku do ochrony —
jedno wyjście na wariant). Wniosek o wyborze wariantu wymaga dłuższego okresu forward.
