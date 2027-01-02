# Macierz wymagań (prompt „Naprawa i rozbudowa Karol Quant AI”)

Stan na 2026-12-21. Status: **ZROBIONE** (kod + test + dowód), **CZĘŚCIOWO** (z opisem braków),
**NIEDOSTĘPNE** (przyczyna zewnętrzna, oznaczone w systemie), **NIE ROZPOCZĘTE**. Dowód = test automatyczny
(`quant_lab/tests/…`) i/lub zapis z prawdziwych danych (`paper-trading/quant-lab/dowody/…`, raporty w `audit/`).

## Etap 1 — krytyczne błędy (commit `760e39e`)

| Wymaganie | Status | Dowód |
|---|---|---|
| Zerowa / nieznana płynność blokuje wykonanie, także stop-loss; częściowe realizacje; TTL | ZROBIONE | `test_stage1_bugs.py::test_zero_liquidity_*`, `test_execution.py` |
| Brak look-ahead (HIGH/LOW/wolumen świecy wykonania); płynność i zmienność z zamkniętych świec | ZROBIONE | `test_open_execution_ignores_same_bar_high_low_volume`, `test_indicators_and_context_ignore_future_bars` |
| Wycena bez p.avg; COMPLETE/INCOMPLETE/STALE; ostatnia pełna wycena; brak rekordów z niepełnej wyceny | ZROBIONE | `test_missing_price_is_not_valued_at_cost`, `test_peak_equity_not_updated_from_incomplete_valuation` |
| Prowizja w zrealizowanym wyniku (100 USD → −0,20 USD), także przy częściowej sprzedaży | ZROBIONE | `test_round_trip_realized_includes_entry_and_exit_fee`, `test_partial_sells_allocate_entry_fee_proportionally` |
| Blokada ryzyka przed każdą realizacją, anulowanie zakupów, trwałość po restarcie, Risk Manager z wetem | ZROBIONE | `test_no_buy_executes_after_risk_halt`, `test_halt_survives_restart`, `execution.risk_veto` |

## Etap 2 — silnik realizacji (commit `a7a00d8`)

| Wymaganie | Status | Dowód |
|---|---|---|
| Księgi L2 Kraken / Coinbase / Binance, przejście po poziomach, VWAP | ZROBIONE | `test_l2.py`, `dowody/etap2-l2-na-zywo.md` (zakupy PAPER na 3 giełdach) |
| Dynamiczny spread, wpływ na rynek, opóźnienie (wybór migawki), min. wartość, precyzja, maker/taker | ZROBIONE | `test_l2.py` |
| ID zlecenia / wykonania / klucz idempotencji, atomowe księgowanie, ochrona przed podwójnym wykonaniem | ZROBIONE | `test_l2.py` (100 wątków z tym samym kluczem → 1 zlecenie; awaria w trakcie → wycofanie) |
| Niezależne uzgadnianie salda z dziennikiem | ZROBIONE | `PaperExchange.reconcile`, test manipulacji |
| Rozdzielenie L2_REAL od MODEL_HIST, etykieta jakości danych | ZROBIONE | migracja v2 `fills.quality`, `l2_crosscheck` (15 porównań na żywo) |

## Etap 3 — ochrona kapitału (commit `7d94a6b`, przeliczone po B11 w `19988b6`)

| Wymaganie | Status | Dowód |
|---|---|---|
| Trailing ATR, break-even z kosztami, stopniowa realizacja zysków | ZROBIONE | `test_stage3_protection.py` |
| Flash crash, dzienny i tygodniowy limit strat, cooldown, tryb defensywny, awaria źródła danych | ZROBIONE | j.w. (krach 30%, limity, awaria danych) |
| Maksymalna korelacja pozycji / ekspozycja „sektorowa” (klaster korelacji) | ZROBIONE | `test_corr_cluster_cap_causal` |
| Warianty A–H na identycznych danych, niezależne stany | ZROBIONE | `compare_protection` + odcisk danych; `PERFORMANCE_REPORT.md` |

## Etap 4 — ML (commit `fd66a22`)

| Wymaganie | Status | Dowód |
|---|---|---|
| LR, RF, XGBoost, LightGBM, CatBoost, zespół | ZROBIONE | `test_stage4_ml.py::test_all_model_kinds_*` |
| Zmiana reżimu, dryf modelu i danych, champion/challenger, wersjonowanie, automatyczny rollback | ZROBIONE | `test_stage4_ml.py`, `dowody/etap4-ml-prawdziwe-dane.md` (53 rundy) |
| Trening/ewaluacja co godzinę przy dostatecznej liczbie nowych danych | ZROBIONE | krok `ml` w cyklu (log cyklu 09:30: „skipped — za mało nowych świec”) |
| Każda zmiana modelu uzasadniona OOS po kosztach | ZROBIONE | 3 rozłączne okna, t ≥ 2 (B10) |

## Etap 5 — przeuczenie (commit `19988b6`)

| Wymaganie | Status | Dowód |
|---|---|---|
| Walk-forward, purged CV z embargiem, DSR, PBO, MC ≥ 10 000, block bootstrap, koszty ×2/×3/×5, odporność, zamrożony zbiór, benchmarki | ZROBIONE | `test_stage5_validation.py`, `dowody/etap5-walidacja-prawdziwe-dane.md` (0/15 zalicza) |
| Brak promocji po samym ROI | ZROBIONE | `evolution` wymaga zaliczonej walidacji; `test_gate_ignores_roi_huge_return_does_not_pass` |

## Etap 6 — źródła informacji (commit etapu 6)

| Wymaganie | Status | Dowód |
|---|---|---|
| Copy trading z publicznych danych Hyperliquid | ZROBIONE (zbieranie + składnik + strategia `hl_copy` poza populacją — brak historii do walidacji) | `test_stage6_sources.py`, `dowody/etap6-…` |
| Whale tracking | CZĘŚCIOWO — pozycje największych kont Hyperliquid i przepływ taker; on-chain NIEDOSTĘPNE (klucz/płatny plan) | j.w. |
| SEC 13F, SEC Form 4 | CZĘŚCIOWO — parsery i testy gotowe; NIEDOSTĘPNE do ustawienia `QUANT_LAB_SEC_UA` (SEC wymaga kontaktu); szczegóły transakcji (kierunek, wolumen) i pozycje 13F nieparsowane | `test_sec_requires_declared_user_agent_and_parses_filings` |
| Przepływy stablecoinów | ZROBIONE (historia od 2017 + bieżące); brak istotnej przewagi | `dowody/etap6-…` |
| Przepływy ETF | CZĘŚCIOWO — obrót jako przybliżenie; kreacje/umorzenia NIEDOSTĘPNE | j.w. |
| Funding i OI | ZROBIONE (Kraken Futures + Hyperliquid) | j.w. |
| Makro, VIX, DXY, obligacje, złoto, indeksy | ZROBIONE (wcześniej) | `config.MACRO`, świece w bazie |
| Wiadomości gospodarcze, wypowiedzi banków centralnych i polityków | ZROBIONE (RSS Fed + przemówienia + zeznania, EBC, Biały Dom, Treasury, SEC, CFTC) | `news`, log cyklu |
| Czas publikacji / dostępności / pobrania; niedostępne oznaczone; bez danych fikcyjnych | ZROBIONE | `source_obs`, `source_status`, testy B13/B14 |

## Etapy 7–10

| Wymaganie | Status | Uwagi |
|---|---|---|
| 12 × 6000 + 100 × 6000 = 672 000 USD, niezależne stany, bez resetu wyników | ZROBIONE (etap 7) | `portfolios.summary`, CLI `portfolios` (prawdziwe laboratorium: 12 + 100, 672 000, ok); B15, B16; `tests/test_stage7_portfolios.py` (scenariusz 17: izolacja 112 portfeli; brak resetu po migracji + inicjalizacji + forward) |
| Autostart, reconnect WS, REST fallback, watchdog, heartbeat, opóźnienia, odzyskiwanie, backup/restore, migracje, CI/CD, health checks | ZROBIONE (etap 8) | `service.py`, `deploy/` (Docker Compose zbudowany i uruchomiony; systemd), CLI `service`, `healthcheck`, `soak`; scenariusze 6, 7, 8, 16; `kill -9` w kontenerze → samoczynny restart; B17, B18 |
| Test ciągłego działania 72 h | **NIEZALICZONY** (próba 1) | start 2026-12-21 10:05:42 UTC; maszyna tej sesji została zrestartowana przez środowisko — przestój 11:19:31–12:07:10 UTC (2859 s > dopuszczalne 2592 s), więc próby nie da się zaliczyć. Usługa po restarcie Dockera wstała sama i działa dalej. Środowisko sesji jest tymczasowe i nie nadaje się do testu 72 h — wymagany trwały host (`PRODUCTION_READINESS.md`) |
| Dashboard etapu 9 (telefon Samsung + komputer, po polsku) | ZROBIONE (etap 9) | `dashboard.py`: wartości portfeli, wynik netto (zrealizowany/niezrealizowany), wykresy historyczne, ranking 112, pozycje otwarte/zamknięte, prowizje/spread/poślizg, maks. DD, Sharpe/Sortino/Calmar/PF, historia decyzji AI z uzasadnieniem, status modeli, historia ulepszeń, status źródeł, błędy, ostatni audyt; `tests/test_stage9_dashboard.py`; zrzuty Galaxy S24 i 1440 px bez błędów |
| ≥ 200 testów, ≥ 85% pokrycia, 17 scenariuszy | ZROBIONE (etap 10) | 250 testów zaliczonych; pokrycie kodu produkcyjnego 89,41% (próg 85% w CI); 17/17 scenariuszy z nazwanymi testami (`test_stage10_scenarios.py`: mapa + scenariusze 5 i 14) |
| Weryfikacja instalacji z czystego klonu | ZROBIONE | 2026-12-21: klon `8a69c5b`, nowe venv, README: install → init → pełny cykl na prawdziwych danych → audyt/portfele/healthcheck ok → 250 passed, 89,44% (`TEST_RESULTS.md`) |
