# TEST_RESULTS — AI Quant Lab

Wszystkie wyniki pochodzą z rzeczywistych uruchomień (kontener Linux, Python 3.13). Daty w UTC.

## 2026-12-21 — etap 1: testy odtwarzające błędy

### Przed poprawką (commit `1a26ecc`)

Polecenie: `python -m pytest quant_lab/tests/test_stage1_bugs.py -q -rf`

```
FAILED quant_lab/tests/test_stage1_bugs.py::test_zero_liquidity_blocks_entry
FAILED quant_lab/tests/test_stage1_bugs.py::test_zero_liquidity_blocks_stop_loss_and_keeps_it_pending
FAILED quant_lab/tests/test_stage1_bugs.py::test_open_execution_ignores_same_bar_high_low_volume
FAILED quant_lab/tests/test_stage1_bugs.py::test_missing_price_is_not_valued_at_cost
FAILED quant_lab/tests/test_stage1_bugs.py::test_round_trip_realized_includes_entry_and_exit_fee
FAILED quant_lab/tests/test_stage1_bugs.py::test_partial_sells_allocate_entry_fee_proportionally
FAILED quant_lab/tests/test_stage1_bugs.py::test_no_buy_executes_after_risk_halt
7 failed, 2 passed in 2.16s
```

Komunikaty asercji (fragmenty):

```
AssertionError: kupno przy zerowym wolumenie
AssertionError: wykonanie (w tym stop-loss) bez płynności
AssertionError: realizacja na otwarciu zależy od HIGH/LOW/wolumenu tej samej świecy
AssertionError: brak ceny wyceniony po średniej cenie zakupu
AssertionError: zrealizowany wynik -0.10 zamiast -0.20
AssertionError: 2 zakupów po aktywacji blokady (pierwszy 1701093600)
```

### Po poprawce

Polecenie: `python -m pytest quant_lab/tests/test_stage1_bugs.py quant_lab/tests/test_execution.py -q`

```
25 passed in 2.95s
```

Pełny zestaw: `python -m pytest quant_lab/tests -q` → **106 passed** (3 min 47 s), następnie dodany test
przyczynowości wskaźników i serii pochodnych → 107 testów.

Testy z `test_execution.py` zmieniono tylko w wywołaniach (nowa sygnatura `execute_market` i `check_stop`:
płynność i zakres z zamkniętych świec zamiast HIGH/LOW/wolumenu bieżącej świecy); oczekiwane wartości bez zmian.

## 2026-12-21 — etap 2: realizacja na księdze L2

Polecenie: `python -m pytest quant_lab/tests/test_l2.py -q` → **13 passed**. Testy obejmują: format ksiąg i
parametrów trzech giełd (kształt jak w odpowiedziach API sprawdzonych tego dnia), VWAP po poziomach i wykonanie
częściowe, wybór księgi po opóźnieniu, minimalną wartość zlecenia, ograniczenie gotówką i krok ilości, sprzedaż
ponad stan, **100 równoległych wątków z tym samym kluczem idempotencji → 1 zlecenie i jedno obciążenie**,
awarię w trakcie księgowania (brak częściowego zapisu, ponowienie działa), wykrycie zmiany salda poza dziennikiem,
blokadę UPDATE/DELETE dziennika, oznaczenie źródła niedostępnego, migrację i porównanie modelu z księgą.

Pierwsze uruchomienie: 1 test nie przeszedł z powodu błędnego założenia w samym teście (1000 USD wystarczało na
7 BTC w tej księdze) — poprawiono dane testu (konto 300 USD), nie oczekiwany wynik. Następnie test wykazał, że
pętla dopasowania do gotówki zostawiała 4,24 USD z 300 USD niewykorzystane (zaniżona ilość) — zastąpiona
dokładnym liczeniem po poziomach (`affordable_qty`).

Pełny zestaw: `python -m pytest quant_lab/tests -q` → **120 passed** w 221,7 s.

Na żywo (bez zleceń na giełdę): `python -m quant_lab.cli --home <katalog> l2 --paper-test 0.01 --crosscheck` →
13/13 ksiąg, 13/13 specyfikacji, 3/3 zakupy PAPER `filled` (`L2_REAL`), uzgodnienie salda `ok`.
Zapis: `paper-trading/quant-lab/dowody/etap2-l2-na-zywo.md`.

## 2026-12-21 — etap 3: ochrona kapitału

### Przed implementacją (commit `a7a00d8`)

Polecenie: `python -m pytest quant_lab/tests/test_stage3_protection.py -q`

```
E   ImportError: cannot import name 'breakeven_stop' from 'quant_lab.execution'
ERROR quant_lab/tests/test_stage3_protection.py
1 error in 0.19s
```

(funkcje etapu 3 nie istniały — wszystkie 12 testów niewykonalne).

### Pierwsze uruchomienie po implementacji: 9 passed, 3 failed

- `test_breakeven_stop_covers_round_trip_costs` — błąd w teście: przed aktywacją `stop` jest `None`, a test
  porównywał go z ceną (`TypeError`); poprawiono asercję na `is None` (zachowanie kodu bez zmian).
- `test_flash_crash_30pct_exits_and_blocks_buying_the_knife` — test zakładał powrót po 48 h; faktycznie
  powrót następuje po 24 spokojnych świecach (+25 h), zgodnie z parametrem `defensive_calm_bars=24`;
  asercję zmieniono na „pierwszy zakup później niż 24 h po krachu” (wymóg „bez kupowania noża” bez zmian).
- `test_portfolio_flash_crash_triggers_defensive_and_scales_down` — **prawdziwy błąd B7** (redukcja w trybie
  defensywnym tłumiona przez pasmo rebalansu); poprawiono kod, test bez zmian.

### Po poprawkach

`python -m pytest quant_lab/tests/test_stage3_protection.py -q` → **12 passed**.
Pełny zestaw: `python -m pytest quant_lab/tests -q` → **132 passed** (247 s).

Scenariusze obowiązkowe z etapu 10 pokryte w tym etapie: nr 9 (luka przez stop-loss — wykonanie po otwarciu
poniżej stopu), nr 10 (krach 30% — wyjście stopem, brak zakupów przez 24 świece, tryb defensywny, powrót).

## 2026-12-21 — etap 4: ML

`python -m pytest quant_lab/tests/test_stage4_ml.py -q` → **13 passed** (12 + test odrzucania pojedynczego
szczęśliwego okna). Pierwsze uruchomienia: 3 testy nie przeszły z powodu danych testowych (3 instrumenty × 30
okien = 26 transakcji < progu 30; usuwanie z pustej tabeli nie wyzwala wyzwalacza wiersza; zapis prognoz co 24 h
nie trafiał w siatkę nienakładających się transakcji) — poprawiono dane testów, nie kryteria. Kod wycofania
modelu działał poprawnie (AUC na żywo 0,03 wykryte).

Pełny zestaw: `python -m pytest quant_lab/tests -q` → 144 passed (270 s) przed dodaniem okien wielokrotnych;
po zmianie (okna wielokrotne + nowy test) → **145 passed** (302 s).

Biblioteki: xgboost 3.4.1, lightgbm 4.7.0, catboost 1.2.10 (dopisane do `requirements.txt`); brak biblioteki →
`ModelUnavailable` i status „unavailable” (test `test_missing_library_is_reported_not_substituted`).

## 2026-12-21 — CI `7d94a6b`: niestabilny test (B12)

CI (job 156622095531): `test_counterfactual_separate_db_read_only_main` → `sqlite3.OperationalError: database is
locked` (131 passed, 1 failed). Przyczyna w teście: odrzucony `UPDATE` zostawia otwartą transakcję. Odtworzenie
deterministyczne: `test_rejected_append_only_update_holds_lock_until_rollback` (drugie połączenie dostaje
„locked”, po `rollback()` zapis przechodzi). Po poprawce: `pytest quant_lab/tests/test_integration.py` → 11 passed.

## 2026-12-21 — etap 5: walidacja

Najpierw test odtwarzający błąd B11 (wynik zależny od procesu):
`python -m pytest quant_lab/tests/test_reproducibility.py` → **1 failed** —
R1: 8406,90 USD / 441 wykonań vs 8417,23 USD / 440 wykonań dla różnych `PYTHONHASHSEED`; R3: 7921,88 vs 7921,39.
Po poprawce (kolejność posortowana) → **1 passed**; na prawdziwych danych M02 = 4076,7394 USD i M09 = 4405,2343
USD identycznie dla ziaren 1, 2, 3 (wcześniej M09: 4592,78 / 4444,62 / 4449,67).

`python -m pytest quant_lab/tests/test_stage5_validation.py` → **23 passed**. Pierwsze uruchomienia: 2 testy
nie przeszły z powodu założeń testu, nie kodu: (a) PBO dla czystego szumu z jednej próbki = 0,16 — sprawdzono
40 ziaren: średnia 0,507, odchylenie 0,19, więc test sprawdza teraz średnią z 30 ziaren (0,4–0,6); (b) usuwanie
z pustej tabeli nie wyzwala wyzwalacza — test dopisuje wiersze przed próbą usunięcia.

Pełny zestaw: `python -m pytest quant_lab/tests -q` → **170 passed** (715 s, równolegle z przebiegiem dowodowym
na 4 rdzeniach). Po ostatniej zmianie (opis notatki o zatrzymaniu) testy etapu 5 i powtarzalności: 24 passed.

Scenariusze obowiązkowe z etapu 10 pokryte w tym etapie: nr 13 (manipulacja danymi przyszłymi — zmiana cen po
granicy zamrożonego zbioru nie zmienia żadnego wyniku deweloperskiego:
`test_frozen_data_never_influences_development_results`), nr 15 (identyczne wyniki po restarcie — 4 procesy).

## 2026-12-21 — etap 6: źródła informacji

`python -m pytest quant_lab/tests/test_stage6_sources.py` — przebieg budowy:
- 7 passed, 2 failed: (a) `test_minimum_interval_and_append_only` — **prawdziwy błąd B13** (dwa zegary w
  odstępie minimalnym), poprawiono kod; (b) `test_available_time_governs_decisions_not_publication_time` —
  błędne oczekiwanie testu wobec konwencji projektu (świeca t decydowana na zamknięciu t + 1h): informacja
  pobrana o T0 + 5h służy świecy T0 + 4h; poprawiono test z komentarzem, warunek „nie przed pobraniem” bez zmian.
- `test_components_include_copy_signal_only_when_data_exists` — ta sama konwencja (pobrane o T0 → świeca T0 − 1h).
- B14 (dostępność przed publikacją, znalezione w prawdziwych danych): test
  `test_available_never_before_publication_when_fetch_takes_time` → **1 failed** przed poprawką, passed po.
- Wynik: **12 passed**.

Testy etapu 1 ponownie po zgłoszeniu użytkownika (te same dwa błędy: zrealizowany wynik i zakupy przy blokadzie):
`python -m pytest quant_lab/tests/test_stage1_bugs.py` → **10 passed**.

Pełny zestaw przed poprawką B14: **181 passed** (314 s).

`python -m pytest -q -p no:cacheprovider quant_lab/tests` po poprawce B14 (przed commitem etapu 6): **182 passed**, 18 ostrzeżeń, 308 s.

## 2026-12-21 — etap 7: 112 niezależnych portfeli

`python -m pytest quant_lab/tests/test_stage7_portfolios.py`:
- przed poprawkami: **2 failed** — `test_dashboard_total_is_672000_active_portfolios_only` (B15: pulpit
  pokazał 717 000 $ / „od startu (702 000 $)” zamiast 672 000 $) i `test_accounts_history_cannot_be_deleted`
  (B16: `DELETE FROM equity` przeszło);
- `test_every_account_reconciles_with_its_own_journal` — najpierw failed z powodu progu w teście: dziennik zapisuje
  ilości z dokładnością 1e-12, a test wymagał identycznego zbioru symboli (reszty ±1e-12 po zamknięciu pozycji);
  test przyjął tolerancje audytora (`auditor.run`: 1e-9 jednostki, 1e-4 USD) — żaden kod nie został zmieniony;
- po poprawkach: **10 passed** (25 s).

`python -m pytest -q -p no:cacheprovider quant_lab/tests`: **192 passed**, 18 ostrzeżeń, 327 s.

Prawdziwe dane: `python -m quant_lab --home <kopia laboratorium> portfolios` → aktywne 12 + 100, 672 000 USD,
`ok: true`, wycofane 73 (poza sumą). Cykl `hourly --extras --no-evolve` 09:45 UTC na tej kopii: bez błędów,
audyt ok, pulpit „668 732 $ / od startu (672 000 $)”.

## 2026-12-21 — etap 8: praca ciągła

`python -m pytest quant_lab/tests/test_stage8_service.py`:
- B17 — przed poprawką, uruchomienie dotychczasowego `dashboard.serve`: `GET /lab.sqlite` → **200**, 274 432 B,
  nagłówek „SQLite format 3”; `GET /backups/lab-x.sqlite.gz` → **200**. Po poprawce test → passed (404).
- B18 — asercja pulsu kopii dopisana do `test_service_loop_heartbeat_backoff_and_backup` → **1 failed**
  (`['error'] == ['ok']`), po poprawce passed.
- Przy pisaniu: 2 failed z powodu testów/nowego kodu (U5: brak stanu w `health` przy pełnej awarii — oczekiwanie
  zmienione na „error” razem z kodem, który ten stan zapisuje; `EOFError` uciętej kopii nieobsłużony w nowym
  `startup_recovery`).
- Wynik: **19 passed** (scenariusze 6, 7, 8, 16; pętla usługi; test 72 h nie do zaliczenia przed końcem).

`python -m pytest -q -p no:cacheprovider quant_lab/tests`: **211 passed**, 18 ostrzeżeń, 502 s (równolegle
działały kontenery Dockera).

Docker (to środowisko, 2026-12-21 09:57–10:05 UTC): `docker build` obrazu `quant-lab:latest`; `docker compose up`
→ oba kontenery `healthy`; cykl w kontenerze na prawdziwych danych: 38,0 / 40,9 / 42,6 s, Binance 60–120 zapytań,
p50 625–848 ms, 0 błędów; `kill -9` usługi w spoczynku → RestartCount 1; `kill -9` w trakcie cyklu (run.lock pid 13)
→ RestartCount 2, incydent `restart_recovery`, kolejny cykl ok, kopia zweryfikowana; `healthcheck` w kontenerze →
kod 0; `audit` ok; `portfolios` 12 + 100 / 672 000 ok; `docker compose stop` → puls „stop”.
Kroki nowego zadania CI `docker` wykonane lokalnie: init → 112, `portfolios` ok, `healthcheck` na pustej bazie → kod 1.

Test 72 h: start 2026-12-21 10:05:41 UTC (projekt `quant-lab-soak`) — **W TOKU, niezaliczony**.

## 2026-12-21 — etap 9: pulpit

`python -m pytest -q -p no:cacheprovider quant_lab/tests/test_stage9_dashboard.py`: **11 passed** (7,7 s) —
14 wymaganych sekcji po polsku z odnośnikami w menu, ranking dokładnie 112 wierszy (pozycje 1–112), kwoty nagłówka
równe `portfolios.summary`, tożsamość zrealizowany + niezrealizowany = kapitał − 6000 dla każdego z 112 portfeli
(tolerancja 1e-4 USD), P&L zamkniętej pozycji z prowizją wejścia i wyjścia (przykład ręczny), Calmar, „—” dla
Sharpe/Sortino/Calmar przy historii < 168 / 720 świec, escapowanie treści decyzji (`<script>`, `<img onerror>`),
brak skryptów i zasobów zewnętrznych, reguły układu telefonu, pusta baza, budowa z połączenia tylko do odczytu.

Prawdziwe dane (kopia laboratorium, 2026-12-21 10:21 UTC): budowa pulpitu 0,15 s; Playwright, profil Galaxy S24
(360 px) i komputer 1440 px: 14 sekcji, 112 wierszy rankingu, `scrollWidth` = szerokość okna (brak przewijania
w poziomie), 0 błędów strony. Tożsamość P&L na 112 prawdziwych portfelach: maks. |różnica| 1,47·10⁻⁶ USD.

`python -m pytest -q -p no:cacheprovider quant_lab/tests`: **222 passed**, 19 ostrzeżeń, 398 s.

## 2026-12-21 — etap 10: testy końcowe

`python -m pytest -q -p no:cacheprovider quant_lab/tests/test_stage10_scenarios.py`:
- pierwsze uruchomienie: **1 failed, 20 passed** — `test_stale_price_blocks_buys_…`, ostatnia asercja (zakup po
  powrocie danych). Analiza: błąd projektu testu, nie kodu — sygnał kupna ETH trwał tylko w trakcie luki, więc po
  powrocie danych nie było czego kupować. Sprawdzone przebiegiem z sygnałem przedłużonym o 5 h: statusy
  3×COMPLETE → 6×STALE → 4×INCOMPLETE → COMPLETE, zakup ETH dokładnie na pierwszym otwarciu po pierwszej pełnej
  wycenie, żadnego zakupu wcześniej. Test poprawiony tak, by sprawdzał to wprost (dokładna chwila wznowienia);
  pozostałe oczekiwania bez zmian.
- po poprawce: **21 passed** (5,5 s); scenariusz 14 (100 000 wykonań) 5,1 s.

`python -m pytest -q -p no:cacheprovider quant_lab/tests/test_stage10_cli.py`: **7 passed** (8,1 s) — polecenia
init (idempotentne), forward, audit, portfolios (672 000), status, dashboard, evidence (liczby z zapytań na bazie,
„BRAK zapisów.” na pustej bazie), backup → restore (ten sam dziennik, łańcuch nienaruszony), soak, readiness,
healthcheck (kod 1 bez usługi).

Pokrycie (przed nowymi testami CLI): 243 passed, kod produkcyjny 88,13%; evidence.py 0%, cli.py 42%.
Po: `python -m pytest quant_lab/tests -q -p no:cacheprovider --cov --cov-config=quant_lab/.coveragerc
--cov-report=term --cov-fail-under=85` → **250 passed**, 120 ostrzeżeń, 536 s, **89,41%**, „Required test coverage
of 85% reached”, kod wyjścia 0.

Weryfikacja, że CI nie ukrywa błędów testów mimo `| tee`: zadanie 156622095531 (B12) — krok „Testy (bez sieci)”
zakończony `failure`, więc niezaliczony test przerywa CI.

## 2026-12-21 — czysty klon

Weryfikacja z czystego klonu (2026-12-21 10:48–11:14 UTC): `git clone` gałęzi z GitHuba (commit `8a69c5b`) do pustego
katalogu, nowe `python3 -m venv` (Python 3.13.18), kroki z `quant_lab/README.md`, pusty `QUANT_LAB_HOME`:
`pip install -r quant_lab/requirements.txt` 22 s → `init` 4 s → `hourly --ws 45 --extras --news` na prawdziwych
danych 928 s (pobranie danych 240 s, pierwsza ewolucja tygodniowa 578 s), kod 0 → `audit` ok, brak problemów →
`portfolios` 12 + 100, 672 000 USD, ok → `dashboard` → `healthcheck --no-service` kod 0 → pełne testy z progiem
pokrycia: **250 passed**, pokrycie **89,44%**, 625 s, kod 0. Kroki jak wyżej (skrypt pomocniczy poza repozytorium).

## 2026-12-21 12:10 UTC — B19 (raport testu 72 h)

`python -m pytest -q -p no:cacheprovider quant_lab/tests/test_stage8_service.py -k soak`: przed poprawką **1 failed,
2 passed** — `test_soak_test_reports_failure_as_soon_as_it_cannot_pass`: „W TOKU (4.0 z 72 h)” przy przestoju
ponad 2592 s. Po poprawce `test_stage8_service.py`: **20 passed** (37,7 s); pełny zestaw z progiem pokrycia: **251 passed**, 89,42%, 574 s.
Prawdziwy przebieg (próba 1): `soak` → przestój 2859 s (11:19:31–12:07:10 UTC), próba niezaliczona.
