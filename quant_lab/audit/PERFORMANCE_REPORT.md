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

## 2026-12-21 — etap 2: koszty modelu vs prawdziwa księga L2

Cykl 08:05 UTC: 15 wykonań modelu na świecach (świeca 07:00) porównane z księgami L2 pobranymi o 07:28
(`l2_crosscheck`; różnica czasu ok. 28 min, nie ta sama chwila). Poślizg modelu średnio 2,1 bps, z księgi
0,9 bps (model ostrożniejszy przy zleceniach 200–1500 USD). **Prowizja modelu 10 bps odpowiada Binance; taker
Kraken to 40 bps, Coinbase 60 bps** — przy realizacji tam koszt w obie strony byłby 4–6 razy wyższy niż zakłada
backtest. Wniosek: wyniki laboratorium są ważne tylko przy kosztach rzędu Binance; testy ×2/×3/×5 kosztów
(etap 5) pokażą, które strategie to przeżywają. Szczegóły: `dowody/etap2-l2-na-zywo.md`.

## 2026-12-21 — etap 4: modele ML (champion/challenger), rok cotygodniowych rund

- Dane: jak wyżej; etykieta „zwrot 24 h > 24 bps kosztu”; 7 konfiguracji (regresja logistyczna, las losowy,
  HistGB, XGBoost, LightGBM, CatBoost, zespół); trening 2160 h przed każdym oknem oceny, przerwa 24 h (purge).
- Polecenie: `PYTHONPATH=. python quant_lab/audit/scripts/stage4_evidence.py <lab.sqlite> <wyniki.sqlite> 52`
  (53 rundy, 2025-12-22 → 2026-12-21). Wydruki: `dowody/etap4-ml-prawdziwe-dane.md`.

Wersja 1 (jedno okno oceny 720 h — zastąpiona): 10 awansów, 18 utrzymań, 4 wycofania, 21 rund bez modelu.
Champion oceniony w kolejnych rundach: średnio **−66,7 bps na transakcję** (dodatni w 11 z 27 rund) — awans po
jednym dobrym oknie się nie utrzymywał (sprzeczne z zasadą „nie promuj na podstawie pojedynczego szczęśliwego
wyniku”).

| Model | Średnie AUC poza próbą | Mediana wyniku netto (bps/transakcję) | Rundy z wynikiem > 0 i n ≥ 30 |
|---|---|---|---|
| logistic | 0,523 | +5,9 | 10 / 53 |
| rf | 0,528 | −13,4 | 7 / 53 |
| gbm | 0,523 | −45,6 | 7 / 53 |
| xgboost | 0,522 | −58,4 | 6 / 53 |
| lightgbm | 0,522 | −57,1 | 7 / 53 |
| catboost | 0,523 | −59,6 | 7 / 53 |
| ensemble | 0,524 | −53,9 | 7 / 53 |

Wersja 2 (obowiązująca): 3 rozłączne okna po 720 h, każde z własnym treningiem sprzed okna; awans wymaga
dodatniego wyniku po kosztach w każdym oknie z transakcjami (≥ 2 takie okna), łącznie ≥ 30 transakcji i
t ≥ 2. Wynik: **1 awans w 53 tygodniach** (regresja logistyczna, 2026-10-19), utrzymany 4 tygodnie (kolejne
oceny +22,7 / +59,0 / +52,4 / +95,6 bps, t 0,65–2,45), wycofany 2026-11-23 po wyniku −17,0 bps; 47 rund bez
modelu. Zastrzeżenie: oceny w kolejnych tygodniach dzielą większość okien z oceną awansu (co tydzień dochodzi
tydzień nowych danych), więc te 4 tygodnie nie są w pełni niezależnym dowodem.

Odczyt: na godzinowych danych krypto żaden z modeli nie ma stabilnej przewagi po kosztach; złożone modele
(boosting) nie biją regresji logistycznej. System poprawnie odmawia wdrożenia modelu, który traci po kosztach —
to dziś jego główna wartość. Mechanizm wycofania na żywo i dryfu jest przetestowany (testy etapu 4), ale na
żywo nie zadziałał jeszcze ani razu (brak championa w cyklu 2026-12-21).
