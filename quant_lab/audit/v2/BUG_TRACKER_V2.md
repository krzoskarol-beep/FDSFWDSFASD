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
| V2-P1 | niski (pulpit) | naprawiony przed commitem | etap 6 | `test_stage9_dashboard.py` (istniejące, bez zmian) |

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

## V2-P1. Nowe sekcje pulpitu przerywały budowę na bazie bez tabeli rankingu

`pandas.read_sql_query` zgłasza `pandas.errors.DatabaseError`, a nie `sqlite3.DatabaseError`, więc brak tabeli
`investor_rank` (świeża baza, połączenie tylko do odczytu) przerywał budowę pulpitu. Wykryło to 9 istniejących testów
`test_stage9_dashboard.py`, bez zmian w testach. Poprawka: ten wyjątek też oznacza brak danych.

(V2-P1 w commicie etapu 6 nosił oznaczenie V2-D1; zmienione, bo prefiks D oznacza niżej audyt danych.)

---

# Pkt 28. Błędy z niezależnego audytu (5 subagentów: wykonanie, księgowość, infrastruktura, ML, dane)

Każdy subagent dostał tylko kod i zadanie „znajdź błędy w swoim obszarze”, bez moich wniosków. Każde zgłoszenie
naprawione w tym audycie zostało najpierw odtworzone testem na niezmienionym kodzie. Zapis „przed” i „po”:
`quant_lab/audit/v2/pkt28_tests_before_after.txt` (przed: 33 czerwone i 2 zielone testy-strażniki; po: 35 passed).

Polecenie:
```
python -m pytest -q -p no:cacheprovider -rA quant_lab/tests/test_audit_v2_exec_findings.py \
  quant_lab/tests/test_audit_v2_ledger_findings.py quant_lab/tests/test_audit_v2_infra_findings.py \
  quant_lab/tests/test_audit_v2_ml_findings.py quant_lab/tests/test_audit_v2_data_findings.py
```

| ID | Obszar | Priorytet audytora | Błąd | Commit | Test |
|---|---|---|---|---|---|
| V2-E1 | wykonanie | wysoki | filtr manipulacji (≥ 70) działał tylko w trybie defensywnym | e0e8a56 | `test_v2e1_*` |
| V2-E2 | wykonanie | średni | take-profit anulowany jako „nieaktualne zlecenie” (P0-2) | e0e8a56 | `test_v2e2_*` |
| V2-E3 | wykonanie | średni | limit udziału w wolumenie liczony osobno dla każdego zlecenia w tej samej świecy | e0e8a56 | `test_v2e3_*` |
| V2-E4 | wykonanie | niski | wycena portfela przed wykonaniem na nieaktualnych cenach | e0e8a56 | `test_v2e4_*` |
| V2-E5 | wykonanie | wysoki | stop w lustrze L2 wykonywany na księdze z końca świecy, nie z chwili przebicia | e0e8a56 | `test_v2e5_*` |
| V2-E6 | wykonanie | średni | odrzucenie przez wyłącznik awaryjny zużywało klucz idempotencji (ponowienie po zdjęciu blokady niemożliwe) | e0e8a56 | `test_v2e6_*` |
| V2-E7 | wykonanie | średni | rozmiar lustra L2 liczony z kapitału po wykonaniu (przyszłość) | e0e8a56 | `test_v2e7_*` |
| V2-E8 | wykonanie | niski | sprzedaż w L2 mogła przekroczyć posiadaną ilość przy zaokrągleniu do lotu | e0e8a56 | `test_v2e8_*` |
| V2-K1 | księgowość | wysoki | audytor automatycznie „naprawiał” każdą rozbieżność odbudową z dziennika i wznawiał handel | 58ccf76 | `test_v2k1_*` |
| V2-K2 | księgowość | wysoki | `INSERT OR REPLACE` omijał wyzwalacze tylko-do-dopisywania; brak kotwicy końca łańcucha | 58ccf76 | `test_v2k2_*` |
| V2-K3 | księgowość | średni | wycena porównywana także przy cenach STALE / cenie średniej zakupu | 58ccf76 | `test_v2k3_*` |
| V2-I1 | infrastruktura | krytyczny | wyjątek w `forward_step` zostawiał otwartą transakcję SQLite (częściowy zapis przy następnym commit) | 18ba9f5 | `test_v2i1_*` |
| V2-I2 | infrastruktura | krytyczny | to samo w `pipeline.hourly` | 18ba9f5 | `test_v2i2_*` |
| V2-I3 | infrastruktura | wysoki | NaN/inf/tekst w limitach ryzyka przechodził kontrolę „poluzowania” | 18ba9f5 | `test_v2i3_*` |
| V2-I4 | infrastruktura | wysoki | przywrócenie kopii przy działającej usłudze; po przywróceniu handel wznawiany bez człowieka | 18ba9f5 | `test_v2i4_*` |
| V2-I5 | infrastruktura | wysoki | test 72 h „zaliczany” samym czasem działania, bez wymogu pracy (cykle, audyty, świeże dane) i liczony od pierwszego startu, nie od ostatniego błędu | 18ba9f5 | `test_v2i5_*` |
| V2-I6 | infrastruktura | średni | puls i `service_runs` bez ochrony tylko-do-dopisywania; błąd zapisu pulsu zatrzymywał pętlę | 18ba9f5 | `test_v2i6_*` |
| V2-I7 | infrastruktura | średni | baza i plik zgody na limity trafiały do obrazu Docker | 18ba9f5 | `test_v2i7_*` |
| V2-M1…M6 | ML | wysoki–niski | zob. `ML_LEAKAGE_REPORT.md`, sekcja „Niezależny audyt ML” | c2d6771 | `test_v2m*` |
| V2-D1 | dane | wysoki | ranking: kopia oceniana na tym samym okresie, który wybrał liderów | 0d820b7 | `test_v2d1_*` |
| V2-D2 | dane | średni | obsunięcie bez uwzględnienia wpłat i wypłat; brak szczytu początkowego | 0d820b7 | `test_v2d2_*` (2) |
| V2-D3 | dane | średni | wyjątek innego typu w jednym źródle przerywał zbieranie wszystkich | 0d820b7 | `test_v2d3_*` |

## Zmiany w istniejących testach (jawnie, z powodem)

Żaden test nie został wyłączony ani pominięty. Zmienione oczekiwania wynikają z poprawionej semantyki:
- `test_stage8_service::test_full_recovery_from_backup_after_corruption` (18ba9f5): po przywróceniu kopii handel
  jest wstrzymany; test zdejmuje blokadę jawnie i sprawdza, że do tego czasu nie było wykonań. Wcześniej oczekiwał
  automatycznego wznowienia, czyli zachowania, które audytor uznał za błąd.
- `test_stage8_service::test_soak_test_cannot_pass_before_72_hours` (18ba9f5): dane testowe dostały 72 udane cykle,
  audyty i świece, bo „zaliczenie” wymaga teraz pracy, nie samego czasu. Warunek „przed 72 h nie zalicza” bez zmian.
- `test_audit_v2_stage6` (c2d6771): `seal(..., now=...)` w testach z granicą w przeszłości (czas pieczętowania podany
  jawnie). Sprawdzane warunki bez zmian.
- `test_audit_v2_stage4::test_outcomes_per_horizon_with_mfe_mae_and_direction` (c2d6771): wynik sprzedaży
  1 − 134/110 zamiast 110/134 − 1, plus nowy warunek: kupno + sprzedaż = 0.
- `test_audit_v2_stage5::test_rank_does_not_follow_top_pnl_blindly_and_retries_rate_limit` (0d820b7): „teraz”
  przesunięte, żeby wykonania leżały przed oknem selekcji. Progi kwalifikacji bez zmian.

## Zgłoszenia otwarte (nienaprawione w tym audycie)

| Obszar | Zgłoszenie | Dlaczego otwarte |
|---|---|---|
| wykonanie | blokada zakupów przy ryzyku krachu ≥ 61 działa tylko w trybie defensywnym, a GUARDRAILS.md opisuje ją bez tego warunku | **decyzja Karola**: dokument i istniejący test (`test_defensive_gating…`) mówią co innego; zmiana zaostrzyłaby zachowanie portfeli w trakcie testu forward |
| wykonanie | `risk_obj` nie ogranicza `dd_halt` i `max_gross` z konfiguracji strategii do wartości bazowych | limity są dziś zgodne z bazą (sprawdzone); zmiana dotyka limitów ryzyka — do decyzji |
| wykonanie | lustro L2 nie przejmuje pozycji otwartych przed jego startem: pierwsza sprzedaż M09 (AVAX, 2026-12-22 02:00) odrzucona `no_l2_position`, więc dla portfeli głównych nie ma jeszcze żadnej pary „model vs L2” | **decyzja Karola**: zmienia zasady porównania (FORWARD_PERFORMANCE.md) |
| wykonanie | `crosscheck_fills` porównuje z L2 w oknie ±30 min | opisane w L2_EXECUTION_VALIDATION; porównanie kosztów, nie cen |
| księgowość | `rebuild_from_journal` nie odtwarza `entry_fees`, wielkości początkowej, stanu take-profit i stopu | po V2-K1 odbudowa nie jest już automatyczna (tylko pomocnicza); wymaga przebudowy dziennika |
| księgowość | łańcuch skrótów obejmuje 10 pól wykonania | kotwica (V2-K2) wykrywa usunięcie i podmianę końca; rozszerzenie pól zmienia wszystkie istniejące skróty |
| księgowość | pulpit: podział PnL przy cenach STALE i dwa sposoby liczenia niezrealizowanego PnL | tylko prezentacja |
| infrastruktura | jeden zbyt długi etap cyklu przerywa cały cykl (brak izolacji etapów); brak pulsu w trakcie długiego cyklu | wymaga przebudowy pętli; dziś cykl trwa ~4 min przy limicie 50 min |
| infrastruktura | `prune_backups` sortuje po nazwie; zależności przechodnie nieprzypięte; pulpit zapisywany nieatomowo; „locked” traktowane jak uszkodzenie | niski priorytet |
| ML | t-statystyka `econ_score` bez grupowania po czasie; brak purge w walidacji wewnętrznej `walk_forward`; rollback do modelu z innym zestawem cech | niski priorytet (ML_LEAKAGE_REPORT) |
| dane | uzupełnianie luk z innego dostawcy (inne jednostki wolumenu); zmiana giełdy w serii ksiąg zleceń; okna po wierszach przy nieregularnym indeksie; wycofany instrument zamraża stan INCOMPLETE; dostępność historii GitHub bez `fetched_at`; częściowa świeca dzienna ETF przez `INSERT OR IGNORE`; zawyżone n w uczeniu z wiadomości; kontrola siatki czasu tylko po długości | średni/niski; zapisane do kolejnej iteracji |

