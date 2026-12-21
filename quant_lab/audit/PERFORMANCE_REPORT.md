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

## Etap 5 — walidacja przed awansem (prawdziwe dane, 2026-12-21)

Polecenie: `PYTHONPATH=. python quant_lab/audit/scripts/stage5_evidence.py <kopia bazy> 3` (kopia bazy
laboratorium z prawdziwymi świecami godzinowymi Binance, 10 instrumentów, 2025-01-02 16:00 →
2026-12-21 07:00 UTC). Czas: 370 s dla 15 strategii. Kod po poprawce B11
(wyniki niezależne od procesu).

- Okres deweloperski (wybór parametrów, DSR, PBO, walk-forward, purged CV, Monte Carlo, bootstrap, koszty,
  odporność): 2025-01-02 16:00 → 2026-06-21 18:00.
- Zamrożony zbiór testowy (ostatnie 25% danych, granica zapisana raz w `frozen_split`, każdy dostęp w
  `frozen_access`): 2026-06-21 19:00 → 2026-12-21 07:00.
- Monte Carlo: 10 000 ścieżek (bootstrap transakcji + permutacje kolejności). Bootstrap blokowy: 10 000 prób,
  stacjonarny, średni blok 168 h. PBO: CSCV, 16 bloków = 12 870 podziałów. DSR: liczba prób = wszystkie
  strategie laboratorium + sąsiedzi.

| ID | rodzina | netto (dev) | DSR | PBO | WF: dodatnie okna / wynik OOS | purged CV Sharpe | MC P(straty) / DD p95 | bootstrap Sharpe p05 | koszty ×2 / ×5 | sąsiedzi z zyskiem | zamrożony: netto / Sharpe | niespełnione warunki |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M01 | hybrid | -30.7% | 0.000 | 0.26 | 0.00 / +0.0% | -1.03 | 1.00 / +47.4% | -2.88 | -32.6% / -33.3% | 0.00 | +0.0%¹ / — | 10 |
| M02 | dynport | -32.1% | 0.000 | 0.50 | 0.20 / -14.3% | -1.09 | 1.00 / +37.9% | -3.26 | -29.9% / -34.6% | 0.00 | +0.0%¹ / — | 10 |
| M03 | dynport | -32.6% | 0.000 | 0.81 | 0.00 / -27.8% | -1.54 | 1.00 / +38.2% | -3.55 | -32.3% / -31.4% | 0.00 | +0.0%¹ / — | 11 |
| M04 | dynport | -32.4% | 0.000 | 0.43 | 0.20 / -14.2% | -0.67 | 1.00 / +38.5% | -3.37 | -31.5% / -33.7% | 0.00 | +0.0%¹ / — | 10 |
| M05 | dynport | -19.0% | 0.003 | 0.46 | 0.40 / -8.3% | -0.49 | 0.94 / +43.0% | -2.01 | -27.7% / -33.9% | 0.00 | -6.3% / -0.53 | 10 |
| M06 | dynport | -32.9% | 0.001 | 0.44 | 0.20 / -13.8% | -0.83 | 1.00 / +45.5% | -2.70 | -33.1% / -33.1% | 0.00 | +0.0%¹ / — | 10 |
| M07 | dynport | -30.6% | 0.001 | 0.80 | 0.40 / -15.7% | -1.64 | 1.00 / +41.4% | -2.97 | -32.0% / -32.0% | 0.00 | +0.0%¹ / — | 11 |
| M08 | dynport | -29.2% | 0.003 | 0.69 | 0.00 / -22.4% | -1.22 | 1.00 / +48.7% | -2.55 | -32.0% / -30.3% | 0.00 | +0.0%¹ / — | 11 |
| M09 | trend | -26.6% | 0.003 | 0.86 | 0.20 / -8.2% | -1.05 | 1.00 / +38.3% | -3.19 | -28.4% / -27.3% | 0.00 | +0.0%¹ / — | 11 |
| M10 | opportunity | +0.0% | 0.003 | — | 0.40 / +0.0% | 0.48 | — / — | -0.84 | -0.4% / -1.7% | 0.00 | +0.0% / — | 10 |
| M11 | macro_regime | -9.5% | 0.001 | — | 0.40 / +5.0% | -0.19 | 0.75 / +38.6% | -1.61 | -19.2% / -32.8% | 0.00 | -1.7% / -0.10 | 10 |
| M12 | buyhold | -45.7% | 0.000 | — | 0.40 / -23.1% | -0.35 | — / — | -1.77 | -45.8% / -46.1% | 0.00 | -18.9%¹ / -0.68 | 11 |
| S049-v1-f0e217 | whale | -1.3% | 0.061 | 0.64 | 0.40 / -5.0% | -1.00 | 0.56 / +17.1% | -1.51 | -16.5% / -33.2% | 0.17 | +3.9% / 0.87 | 8 |
| S022-v1-f67289 | meanrev | +0.2% | 0.021 | 0.43 | 0.00 / -1.6% | -0.27 | — / — | -0.16 | +0.0% / -0.3% | 0.29 | +0.0% / — | 9 |
| S042-v2-07ecdf | whale | -7.0% | 0.026 | 0.71 | 0.40 / -8.6% | -1.18 | 0.72 / +30.1% | -1.83 | -26.4% / -32.6% | 0.00 | +12.9% / 1.60 | 8 |

¹ limit obsunięcia (35%) przekroczony przed granicą zamrożonego zbioru — dalsze zakupy zablokowane; „+0,0%” to
płaska gotówka, a nie wynik strategii (M12: trzymane pozycje bez dokupowania). „—”: miara nieobliczalna (np.
M10 prawie nie handluje — mniej niż 10 transakcji do Monte Carlo; rodziny bez przestrzeni parametrów nie mają
PBO ani sąsiadów).

| benchmark (zamrożony okres) | netto | Sharpe |
|---|---|---|
| cash | +0.0% | 0.00 |
| BTC | -28.5% | -1.15 |
| ETH | -12.3% | -0.16 |
| equal_weight | -19.4% | -0.47 |

**Wynik: 0 z 15 strategii zalicza bramkę.** Każda nie spełnia 8–11 z 12 warunków niezależnie od siebie.
Najczęstsze: Monte Carlo (28 razy, P(straty) i obsunięcie p95), zamrożony test (25), DSR, walk-forward,
bootstrap i odporność (po 15), purged CV i koszty ×2 (po 14), PBO (9).

Przypadek pouczający: **S042-v2 (whale)** na zamrożonym zbiorze zarobiła +12,9% przy Sharpe 1,60, gdy BTC
stracił 28,5%, a koszyk 19,4%. Ranking po ROI awansowałby ją. Bramka ją odrzuca: DSR 0,026, PBO 0,71
(najlepsza konfiguracja w próbie zwykle przegrywa poza nią), 0 z sąsiadów w przestrzeni parametrów z zyskiem,
walk-forward −8,6%, wynik deweloperski −7,0%, a przy kosztach ×2 −26,4%. To dokładnie „pojedynczy szczęśliwy
wynik”, którego nie wolno promować.

Wnioski: (1) żadna z obecnych strategii nie ma przewagi potwierdzonej po kosztach; (2) zamrożony okres był
spadkowy (BTC −28,5%), więc wynik „+0,0%” strategii zatrzymanych limitem jest lepszy od rynku, ale wynika
z blokady, nie z umiejętności — bramka tego nie nagradza; (3) w ewolucji tygodniowej status „kandydat”
wymaga teraz zaliczonej walidacji tej samej konfiguracji (`evolution.evolve` + `validation.passed`).

Ograniczenia: dane deweloperskie obejmują 18 miesięcy jednego rynku kryptowalut (silnie skorelowane
instrumenty); granica zamrożonego zbioru została ustalona w tej kopii bazy — w bazie produkcyjnej ustali się
przy pierwszej walidacji i od tej chwili nie przesuwa; purged CV ocenia stabilność wyboru parametrów (bloki
testowe leżą także przed treningiem), a handel w czasie ocenia walk-forward.

### Etap 3 przeliczony po poprawce B11 (2026-12-21)

Polecenie: `PYTHONPATH=. python quant_lab/audit/scripts/stage3_evidence.py <baza>` (ten sam zakres danych).

| ID | bez etapu 3: przed → po B11 | z etapem 3: przed → po B11 | obsunięcie z etapem 3 / bez (po B11) |
|---|---|---|---|
| M01 | -35.1% → -35.1% | -30.7% → -30.7% | 35.1% / 38.6% |
| M02 | -34.1% → -34.1% | -32.0% → -32.0% | 36.0% / 38.0% |
| M03 | -33.6% → -33.5% | -32.6% → -32.6% | 36.5% / 37.1% |
| M04 | -33.4% → -33.4% | -32.4% → -32.4% | 36.0% / 36.9% |
| M05 | -33.0% → -33.0% | -24.1% → -24.1% | 28.9% / 36.2% |
| M06 | -32.1% → -32.1% | -32.9% → -32.9% | 35.6% / 35.9% |
| M07 | -34.0% → -34.0% | -30.6% → -30.6% | 35.4% / 37.8% |
| M08 | -31.1% → -31.1% | -29.2% → -29.2% | 35.4% / 37.1% |
| M09 | -27.9% → -28.2% | -23.5% → -26.6% | 35.2% / 36.1% |
| M10 | -0.8% → -0.8% | +0.0% → +0.0% | 2.9% / 4.3% |
| M11 | -17.4% → -17.3% | -11.2% → -11.1% | 24.6% / 31.6% |
| M12 | -56.0% → -55.9% | -56.0% → -55.9% | 68.2% / 68.2% |

Wnioski etapu 3 bez zmian: obsunięcie niższe w 11/11 aktywnych portfelach, wynik netto lepszy w 10/11 (M06
gorszy: −32,9% vs −32,1%). Jedyna istotna zmiana poziomu: M09 z ochroną −23,5% → −26,6% (nadal lepiej niż
−28,2% bez ochrony) — poprzednia wartość była jednym z możliwych wyników zależnych od ziarna procesu.

## Etap 6 — źródła informacji (prawdziwe dane, 2026-12-21)

Stan źródeł po cyklu 09:29 UTC (`python -m quant_lab sources`, dowód: `dowody/etap6-zrodla-prawdziwe-dane.md`):

| Wymaganie | Źródło | Stan | Obserwacje |
|---|---|---|---|
| Copy trading z publicznych danych Hyperliquid | ranking interfejsu (nieoficjalny) + `clearinghouseState` (oficjalne API) 20 kont ≥ 1 mln USD | działa | 561 (pozycje + agregaty) |
| Whale tracking | pozycje największych kont Hyperliquid (j.w.); przepływ zleceń taker (istniejący detektor) | działa (przybliżenie) | — |
| Whale tracking on-chain | Etherscan / Whale Alert | **niedostępne** — wymagają klucza / płatnego planu | 0 |
| Funding rate i open interest | Hyperliquid `metaAndAssetCtxs` (nowe) + Kraken Futures (istniejące) | działa | 705 |
| Przepływy stablecoinów | DefiLlama: podaż bieżąca + historia dzienna od 2017 | działa | 7 + 3310 |
| Przepływy ETF | obrót IBIT/FBTC/GBTC/ARKB/ETHA/FETH (Yahoo) — przybliżenie | działa (przybliżenie) | 323 |
| Przepływy ETF (kreacje/umorzenia) | emitenci / agregatory | **niedostępne** — brak darmowego API | 0 |
| SEC Form 4 | EDGAR Atom (spółki z listy kryptowalutowej) | **niedostępne** do ustawienia `QUANT_LAB_SEC_UA` (SEC wymaga kontaktu) | 0 |
| SEC 13F | EDGAR Atom | **niedostępne** j.w. | 0 |
| Makro: VIX, DXY, obligacje, złoto, ropa, indeksy | Yahoo (istniejące: SPX, NDX, VIX, DXY, GOLD, OIL, TLT, TNX, IRX) | działa | świece |
| Wiadomości gospodarcze, wypowiedzi | RSS Fed (komunikaty, **przemówienia**, **zeznania**), SEC, CFTC, Treasury, Biały Dom, EBC | działa | Fed speeches: 15 nowych |

Wpływ na decyzje: składnik Opportunity `hl_smart_money` (ustawienie liderów) i składnik Crash Risk
`stablecoin_outflow`; bez danych składnik wypada (NaN), nigdy nie jest zastępowany. Strategia `hl_copy`
(kopiowanie liderów) jest zarejestrowana, ale nie została dodana do populacji: źródło nie ma historii, więc nie
da się jej przepuścić przez bramkę walidacji etapu 5 — ocena wyłącznie w przód, po zebraniu danych.

Informacyjność przepływu stablecoinów dla BTC (2 lata, rozłączne tygodnie): Spearman 0,076, p = 0,44 — brak
istotnej zależności. Składnik jest dostępny, ale nie ma dowodu przewagi.
