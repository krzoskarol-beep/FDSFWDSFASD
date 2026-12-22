# BUG TRACKER V2 — błędy z niezależnego audytu (wersja audytowana: bf7661f)

Zasada: każdy błąd najpierw odtworzony testem na niezmienionym kodzie, potem poprawka, potem test zielony.
Dowód „przed”: `quant_lab/audit/v2/p0_before_fix.txt` (testy uruchomione na bf7661f w osobnym drzewie roboczym:
`git worktree add <katalog> bf7661f`, skopiowany plik testów). Dowód „po”: `quant_lab/audit/v2/p0_after_fix.txt`.

Polecenie (oba stany):
```
python -m pytest -q -p no:cacheprovider quant_lab/tests/test_audit_v2_p0.py -rA
```
Wynik na bf7661f: **15 failed, 1 passed** (jedyny zielony to test strażnik „stop zachowuje priorytet”, który ma
przechodzić także przed poprawką). Po poprawce (commit 4dfe610): **16 passed**. Pełny zestaw po poprawce:
**267 passed, pokrycie 89,45%** (`--cov --cov-config=quant_lab/.coveragerc --cov-fail-under=85`).

| ID | Priorytet | Status | Commit poprawki | Testy |
|---|---|---|---|---|
| P0-1 | krytyczny | naprawiony | 4dfe610 | `test_p0_1_*` (3) |
| P0-2 | krytyczny | naprawiony | 4dfe610 | `test_p0_2_*` (2) |
| P0-3 | krytyczny | naprawiony | 4dfe610 | `test_p0_3_*` (3) |
| P0-4 | krytyczny | naprawiony | 4dfe610 | `test_p0_4_*` (4) |
| P0-5 | krytyczny | naprawiony | 4dfe610 | `test_p0_5_*` (4) |
| V2-T1 | niski (testy) | otwarty | — | `test_integration.py::test_counterfactual_separate_db_read_only_main` |
| V2-S1 | wykryty w trakcie | naprawiony przed commitem | 4dfe610 | `test_stage10_scenarios.py::test_balance_consistent_after_100k_simulated_trades` |
| V2-L1 | wysoki (weryfikacja L2) | naprawiony | etap 2 | `test_audit_v2_stage2.py::test_books_collected_for_every_traded_instrument` |
| V2-F1 | wysoki (strategia M01) | zamknięty decyzją: ML nie jest włączany | etap 3 | ablacja „z ML” w `STRATEGY_ATTRIBUTION.md` |
| V2-A1 | wysoki (metoda atrybucji) | naprawiony przed raportem | etap 3 | `test_attribution_components_are_consistent` |
| V2-Q1 | średni (jakość danych) | naprawiony przed commitem | etap 2 | `test_freshness_anomalies_and_cross_venue_consistency` |
| V2-R1 | średni (ranking inwestorów) | naprawiony przed raportem | 8b687e9 | `test_copy_delay_groups_partial_fills_and_handles_shorts` |
| V2-R2 | średni (obciążenie API) | naprawiony | 491bb51 | `test_pipeline_runs_investor_ranking_at_most_daily_even_after_failure` |
| V2-D1 | niski (pulpit) | naprawiony przed commitem | etap 6 | `test_stage9_dashboard.py` (istniejące, bez zmian) |

---

## P0-1. Przekroczenie limitu ekspozycji przy wykonaniu

**Zgłoszenie:** kapitał 6000 USD, limit pozycji 35%, cena decyzji 100, cena wykonania 120 → kupione 21 j. = 42,02%.

**Przyczyna:** `orders_for_targets` liczy ilość przy cenie zamknięcia (decyzja); `execute_market` przy zakupie
przycinał ilość tylko do gotówki z prowizją. Limitów `max_position` i `max_gross` nikt nie sprawdzał przy cenie
wykonania.

**Odtworzenie (przed):**
- `test_p0_1_position_limit_enforced_at_execution_price`: `ekspozycja 42.0212% > 35%`.
- `test_p0_1_gross_limit_and_existing_positions_at_execution` (limit brutto 60%, istniejąca pozycja ETH, luka
  +30%): BTC 45,52% > 35%.
- `test_p0_1_simulator_never_exceeds_position_limit_after_gap_up` (symulator, luka +20% między zamknięciem a
  otwarciem): ekspozycja 0,4207.

**Poprawka:** `execution.exposure_cap()`. Dozwolona ilość zakupu jest liczona tuż przed wykonaniem, przy cenie
otwarcia `o`, cenie z poślizgiem `px` i prowizji `f`. Kapitał po zakupie q to E − q·(px − o) − q·px·f, więc
warunek (qty + q)·o ≤ L·kapitał daje q ≤ (L·E − qty·o) / (o + L·((px − o) + px·f)). To samo dla `max_gross`, z
pozostałymi pozycjami wycenionymi ostatnią znaną ceną. Gdy którejś z nich brak, nie ma zakupu (nie da się
policzyć kapitału). Poślizg liczony dla pierwotnej ilości (≥ poślizgu dla mniejszej ilości), więc ograniczenie
jest zachowawcze. Limity ryzyka bez zmian.

**Po:** ekspozycja w chwili wykonania ≤ 35% (test jednostkowy: limit wykorzystany w > 34%, czyli nie
zablokowany). W symulatorze ekspozycja przy zamknięciu tej samej świecy wynosi 0,3504, bo cena dalej rosła po
otwarciu. To dryf rynkowy, korygowany pasmem rebalansu, a nie zakup ponad limit; test sprawdza ekspozycję przy
cenie wykonania (≤ 35%) i przy zamknięciu (< 36%, przed poprawką 42,07%).

## P0-2. Nieaktualne zlecenia oczekujące

**Zgłoszenie:** BUY bez płynności → cel 0% → płynność wraca → system kupuje, a potem sprzedaje.

**Przyczyna:** w `simulator.py` pętla decyzji aktualizowała tylko symbole obecne w nowych `orders`. Zlecenie
oczekujące symbolu, dla którego nowa decyzja nie generuje zlecenia (cel 0% przy braku pozycji), zostawało w
`book.pending` i wykonywało się po powrocie płynności.

**Odtworzenie (przed):** `test_p0_2_stale_pending_buy_cancelled_when_target_drops_to_zero`. Wykonania BTC:
`[('buy', 'rebalance'), ('sell', 'target_exit')]`.

**Poprawka:** po wyznaczeniu nowych zleceń każde oczekujące zlecenie bez poparcia w najnowszej decyzji (brak
zlecenia albo przeciwny kierunek) jest anulowane. Liczone w `book.cancelled_buys` i zapisywane jako zdarzenie
`pending_cancelled` (księga główna). Stop, trailing stop i wyjście ochronne nie są anulowane decyzją strategii.
Decyzja korzysta wyłącznie z danych do zamknięcia bieżącej świecy (bez przyszłości).

**Po:** brak wykonań BTC w scenariuszu audytu. Test strażnik
`test_p0_2_protective_exit_keeps_priority_over_new_decision` (stop czekający na płynność przy aktywnym sygnale
kupna) przechodzi przed i po: pierwsze wykonanie po luce to `('sell', 'stop')`.

## P0-3. Wyciek danych ML przy wspólnej luce czasowej

**Zgłoszenie:** `synthetic_panel(4000)`, BTC/ETH/SOL, horyzont 24 h, okno walidacji 720 h, usunięte 12 h
wszystkich instrumentów tuż przed walidacją, zamknięcia pierwszych 12 h walidacji × 5 → 32 z 6480 etykiet
treningowych zmienione.

**Przyczyna:** `close.shift(-horizon)` na wierszach (ml.walk_forward, ml_ops.build_xy, agents.oos_weights,
detectors.calibrate). Przy luce „24 wiersze dalej” = 36 h, więc etykieta próbki treningowej z ostatnich 12 h
przed purge kończyła się w oknie walidacji, choć purge (`te = ws − 24 h`) zakłada koniec etykiety w t + 24 h.
Cechy (r24, okna kroczące) też łączyły świece rozdzielone luką. Sprawdzone także: `market_data.py` (zapis świec,
bez przesunięć), `validation.py` (purged K-fold na szeregu zwrotów symulacji o stałym kroku), `context.py`
(indeks panelu przyjmowany bez regularyzacji — źródło luk w indeksie).

**Odtworzenie (przed):** `test_p0_3_common_gap_before_validation_does_not_leak_into_training_labels`:
`zmienione etykiety treningowe: 32 z 6480` — dokładnie liczba ze zgłoszenia.
`test_p0_3_label_end_is_real_time_not_row_count`: etykieta z ceny spoza t + 24 h.

**Poprawka:** moduł `quant_lab/timegrid.py`:
- `grid()` — regularna siatka co 1 h (brakujące chwile = NaN, bez uzupełniania),
- `forward_returns()` — zwrot do dokładnie t + h; brak ceny w t + h = brak etykiety, próbka odpada,
- `label_end()` — rzeczywisty znacznik końca etykiety,
- `forward_min()` — minimum w oknie czasowym.

Zastosowane w `ml.features` i `ml.walk_forward` (cechy i etykiety na siatce; purge `t_k − h`, a nie
`idx[k − h]`), `ml_ops.build_xy`, `agents.oos_weights`, `detectors.calibrate` i
`detectors.validate_crash_thresholds`, `pipeline.crash_policy_test`. W `champion_challenger` purge
`te = ws − h` jest teraz zgodny z rzeczywistym końcem etykiety. Dostępność: próbka trafia do treningu tylko,
gdy koniec jej etykiety < początek okna oceny.

**Po:** 0 zmienionych etykiet i cech treningowych. Na prawdziwych danych (Binance, 17 525 świec × 10) indeks
nie ma luk: 0 z 175 010 etykiet różni się między starą i nową metodą. Szczegóły i przeliczone metryki:
`ML_LEAKAGE_REPORT.md`.

## P0-4. Globalny wyłącznik awaryjny

**Zgłoszenie:** `db.set_control(conn, "halt", "1")` zatrzymuje `lab.forward_step`, ale
`l2.PaperExchange.submit_market` nadal kupuje.

**Przyczyna:** wyłącznik sprawdzany tylko na starcie `forward_step`; ścieżka L2 go nie czytała. Odczyt nie był
„fail closed”.

**Odtworzenie (przed):** `test_p0_4_global_halt_blocks_l2_paper_execution`: status `filled` przy halt=1.
Restart, uszkodzona wartość i brak tabeli `control`: wykonanie lub brak funkcji `db.trading_halt`.

**Poprawka:** `db.trading_halt(conn)` — jeden punkt prawdy, stan trwały w tabeli `control` (przeżywa restart).
Wartość inna niż „0”/„1” albo błąd odczytu = wstrzymanie. Sprawdzany:
1. w `PaperExchange._execute` wewnątrz transakcji `BEGIN IMMEDIATE` (bez okna między sprawdzeniem a
   zapisem; odrzucenie `emergency_halt` w dzienniku zleceń),
2. na starcie `forward_step`,
3. przed każdą strategią,
4. przy każdym zapisie wykonania (`DBRecorder.fill`) — włączenie w trakcie cyklu wycofuje niezatwierdzoną
   transakcję strategii (`db.TradingHalted`), więc nie ma częściowych zapisów.

Inne ścieżki zapisu wykonań nie istnieją (`grep "INSERT INTO fills\|INSERT INTO paper_fills"`).

**Po:** 4 testy zielone, w tym restart, wartość „garbage”, usunięta tabela `control` i włączenie w trakcie
cyklu.

## P0-5. Podwójne użycie płynności L2

**Zgłoszenie:** jedna migawka z 1 BTC, dwa różne identyfikatory zleceń po 1 BTC → wykonano 2 BTC.

**Przyczyna:** `_execute` każdorazowo czytał pełną migawkę. Ochrona idempotencji działała tylko dla tego samego
klucza.

**Odtworzenie (przed):**
- dwa zlecenia po 1 BTC: oba po 100 (ten sam poziom),
- 6 równoległych wątków po 1 BTC na migawce 1 + 2 BTC: wykonano 6,0 BTC,
- osobne eksperymenty: brak pojęcia puli.

**Poprawka:** tabela `l2_consumed(pool, snapshot_id, side, price, qty)`, czytana i aktualizowana w tej samej
transakcji co wykonanie, więc działa równolegle i po restarcie. Konto ma `pool`:
- konta z tej samej puli (domyślnie `shared`) konkurują o jedną płynność migawki,
- niezależne eksperymenty portfelowe dostają osobne pule i widzą pełną księgę.

Wyczerpany poziom daje dalsze poziomy albo odrzucenie `liquidity_consumed`. Migracja istniejących baz:
`ALTER TABLE paper_accounts ADD COLUMN pool`.

**Po:** 1 BTC z migawki z 1 BTC (drugie zlecenie odrzucone), ≤ 3 BTC przy 6 równoległych zleceniach, po
restarcie zużycie zachowane, w osobnych pulach oba zlecenia po cenie 100 (każda pula widzi pełną księgę).

## V2-T1. Test zależny od kolejności (niski, otwarty)

`test_integration.py::test_counterfactual_separate_db_read_only_main` przechodzi w pełnym zestawie, ale
uruchomiony sam nie przechodzi — także na bf7661f. Korzysta ze wspólnego `world` (scope=module), w którym
wykonania tworzy wcześniejszy test. Nie maskuje błędu produkcyjnego. Do naprawy: własne przygotowanie danych
w teście.

## V2-S1. Zakup o zerowej ilości po poprawce P0-1 (wykryty przez istniejący test)

Pierwsza wersja `exposure_cap` przy wyczerpanym limicie i `min_notional=0` tworzyła wykonanie o ilości 0
(`ValueError: niepoprawne wykonanie`). Wykrył to test 100 000 transakcji z etapu 10. Poprawka: zakup z q ≤ 0
zwraca None. Test bez zmian.

## V2-L1. Księgi L2 zbierane tylko dla 5 z 10 handlowanych instrumentów

Przyczyna większości z 411 niezweryfikowanych wykonań w CI. `pipeline.py` zbierał księgi dla `CRYPTO[:5]`.
Poprawka: wszystkie `TRADABLE` + raport pokrycia `l2.coverage()`. Szczegóły i liczby:
`L2_EXECUTION_VALIDATION.md`.

## V2-F1. Agent ML w konsensusie M01 nigdy nie daje sygnału

`agents.ml` czyta `ctx.cache["ml_proba"]`, ale żadne miejsce w kodzie tego klucza nie ustawia (`grep -rn
ml_proba`), więc agent 09_ml zawsze zwraca NaN. Portfel M01 („konsensus 12 agentów”) działał w praktyce bez
ML. Nie włączam ML po cichu w działającej strategii forward: zmiana logiki = nowa wersja strategii, decyzja na
podstawie ablacji poza próbą (etap 3). Do tego czasu stan jest jawny: M01 = konsensus bez ML.

Wynik ablacji (etap 3): z prawdziwymi prognozami ML poza próbą M01 traci −32,32% zamiast −30,85%. Kalibracja
(etap 4): prognozy modeli są gorsze od prognozy naiwnej (Brier 0,2494 wobec 0,2473). Decyzja: agent ML zostaje
wyłączony w M01, a opis portfela mówi to wprost. Naprawienie „podłączenia” bez dowodu poprawy pogorszyłoby wynik.

## V2-A1. Atrybucja kosztów przez symulację „bez kosztów” dawała błędne wartości (naprawione przed raportem)

Pierwsza wersja liczyła prowizje jako różnicę wyniku przebiegu z prowizją i bez niej. Dla M01 wyszło
−14,74 USD przy 500,59 USD faktycznie zapłaconych. Bez kosztów strategia idzie inną ścieżką: 580 zamiast 388
wykonań i inny moment przekroczenia limitu obsunięcia. Teraz koszty są liczone księgowo na rzeczywistych
wykonaniach, a test pilnuje tożsamości: brutto = netto + prowizje + spread + wpływ na rynek oraz prowizje = 10 bps
obrotu. Druga poprawka przed raportem: miara nadmiernego handlu z pasmem 15% blokowała każdą transakcję przy
wagach ~10%. Zastąpiona przez „te same decyzje, wykonywane najwyżej raz na dobę”.

## V2-Q1. Wykrywanie anomalii cen oznaczało prawdziwe ruchy rynku jako błędy (naprawione przed commitem)

Pierwsza wersja (sam próg 12 × MAD) oznaczyła wszystkie 10 instrumentów na prawdziwych danych. W rzeczywistości
były to spadki całego rynku 2026-12-04/05 (6–9 instrumentów w tej samej godzinie). Teraz podejrzane są tylko:
zły tick z powrotem, skok idiosynkratyczny i złe OHLC; ruchy rynku trafiają do `market_moves`.


## V2-R1. Ranking inwestorów liczył częściowe wykonania jako osobne transakcje (naprawione przed raportem)

Pierwsza wersja `investor_rank.copy_delay` traktowała każde częściowe wykonanie jednego zlecenia jako osobną
decyzję. Duże zlecenie rozbite na kilkaset wykonań dawało setki identycznych „transakcji” z tym samym wynikiem.
Skutek na prawdziwych danych: jeden „kwalifikujący się” lider i średnie rzędu +500 bps z ~1500 „transakcji”.
Poprawka: wykonania otwierające grupowane po (moneta, godzina, kierunek), cena VWAP. Po poprawce: 0/30 kwalifikujących
się, u jedynego konta z ≥ 30 decyzjami koszt opóźnienia 30,6 bps. Test odtwarzający: 2 wykonania jednego zlecenia
dają 1 decyzję; krótka pozycja ma odwrócony znak wyniku.

## V2-R2. Ranking inwestorów uruchamiany w każdym cyklu zamiast raz na dobę

W commicie 8b687e9 pipeline czytał znacznik `investor_rank_last`, ale go nie zapisywał, więc ranking (≈120 zapytań
do Hyperliquid) uruchamiałby się co godzinę. Wykryte przy przeglądzie własnej zmiany, zanim cokolwiek uruchomiło
nowy kod na produkcji. Poprawka 491bb51: `investor_rank_daily` zapisuje znacznik przed próbą, także gdy API zawiedzie.

## V2-D1. Nowe sekcje pulpitu przerywały budowę na bazie bez tabeli rankingu

`pandas.read_sql_query` zgłasza `pandas.errors.DatabaseError`, a nie `sqlite3.DatabaseError`, więc brak tabeli
`investor_rank` (świeża baza, połączenie tylko do odczytu) przerywał budowę pulpitu. Wykryło to 9 istniejących testów
`test_stage9_dashboard.py`, bez zmian w testach. Poprawka: ten wyjątek też oznacza brak danych.
