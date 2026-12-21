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
