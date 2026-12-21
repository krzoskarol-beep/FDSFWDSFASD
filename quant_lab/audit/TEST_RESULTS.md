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
