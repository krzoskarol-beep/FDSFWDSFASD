# BUG_REPORT — AI Quant Lab

Każdy błąd: opis, test, który go odtwarza, wynik testu przed poprawką i po niej, commit poprawki.
Testy odtwarzające napisano przed zmianą kodu i uruchomiono na commicie `1a26ecc` (stan sprzed poprawek).

## Etap 1 — błędy krytyczne (zgłoszone w niezależnym audycie, potwierdzone)

| # | Błąd | Test odtwarzający | Przed (1a26ecc) | Po poprawce |
|---|---|---|---|---|
| B1 | Wykonanie przy zerowym wolumenie: `execute_market` przy `vol_units == 0` nie stosował limitu (cap = całe zlecenie) | `test_zero_liquidity_blocks_entry` | FAILED: kupno 20,5 BTC przy zerowym wolumenie | PASSED |
| B1b | Stop-loss bez reguł płynności (wykonywany zawsze, w całości) | `test_zero_liquidity_blocks_stop_loss_and_keeps_it_pending` | FAILED: sprzedaż bez płynności | PASSED (stop czeka jako pilna sprzedaż, wykonanie częściowe przy małej płynności) |
| B2 | Zaglądanie w przyszłość: realizacja na otwarciu świecy t używała HIGH, LOW i wolumenu tej samej świecy (koszt wpływu i limit udziału) | `test_open_execution_ignores_same_bar_high_low_volume` | FAILED: różne realizacje po zmianie przyszłych HIGH/LOW/wolumenu | PASSED |
| B3 | Fałszywa wycena: brak ceny → pozycja wyceniana po średniej cenie zakupu (`p.avg`) w wycenie i ekspozycji | `test_missing_price_is_not_valued_at_cost` | FAILED: wartość 100 przy braku ceny | PASSED |
| B4 | Księgowanie prowizji: zrealizowany wynik pomijał prowizję wejścia (zakup i sprzedaż po 100 USD, 0,1% w każdą stronę → raport −0,10 zamiast −0,20) | `test_round_trip_realized_includes_entry_and_exit_fee`, `test_partial_sells_allocate_entry_fee_proportionally` | FAILED: −0,10 zamiast −0,20; przy sprzedaży częściowej różnica 0,05 | PASSED |
| B5 | Ominięcie blokady ryzyka: oczekujący zakup (reszta częściowego zlecenia) wykonany po `halted=True` | `test_no_buy_executes_after_risk_halt` | FAILED: 2 zakupy po aktywacji blokady | PASSED |

Dodatkowe testy regresji (przechodziły już przed poprawką, zostają jako zabezpieczenie):
`test_peak_equity_not_updated_from_incomplete_valuation`, `test_halt_survives_restart`.

### Co zmieniono

- **B1** `execution.execute_market`, `check_stop`: zerowa, ujemna, NaN lub nieznana płynność → brak wykonania;
  zlecenie zostaje w `pending` do wygaśnięcia TTL (zlecenia pilne — stop, wyjście ochronne — nie wygasają).
  Stop: wykonanie z tym samym limitem udziału co zwykłe zlecenia, reszta jako pilna sprzedaż.
- **B2** `simulator.simulate`: płynność = mediana wolumenu z 24 zamkniętych świec przed t (zero, jeśli ostatnia
  zamknięta świeca nie miała obrotu), zmienność = średni zakres (HIGH−LOW)/CLOSE z 14 zamkniętych świec przed t.
  Jedyne użycie danych świecy t: wyzwolenie stopu przez LOW (zlecenie stop leżące w rynku) i aktualizacja
  trailing stopu z HIGH działająca od t+1 — opisane w `execution.py`.
- **B3** `Book.valuation`: statusy COMPLETE / STALE / INCOMPLETE; ostatnia znana cena tylko do `price_max_age`
  (6 h), potem INCOMPLETE (wartość NaN). Ostatnia pełna wycena trzymana z czasem (`last_complete_equity`,
  `last_complete_ts`). Przy wycenie innej niż COMPLETE: brak aktualizacji rekordu kapitału, obsunięcia i ochrony
  zysku, blokada zakupów, dozwolone tylko sprzedaże instrumentów z bieżącą ceną. Status zapisywany w historii
  kapitału (migracja schematu nr 1: kolumna `equity.valuation_status`).
- **B4** `Book.apply`: prowizja wejścia trzymana w `Position.entry_fees` i rozliczana proporcjonalnie przy każdej
  sprzedaży (także częściowej). Sprzedaż większa niż posiadana → wyjątek. Test zgodności salda po 5000 losowych
  transakcjach: saldo = kapitał + zrealizowany + niezrealizowany.
- **B5** centralne weto `execution.risk_veto` sprawdzane bezpośrednio przed każdym wykonaniem; `block_buys`
  anuluje oczekujące zakupy w chwili aktywacji blokady (obsunięcie, Crash Risk, wyjście ochronne, niekompletna
  wycena). Po wyjściu ochronnym zakupy zablokowane do nowego cyklu i spadku Crash Risk poniżej progu. Blokady są
  częścią stanu księgi (zapisywane i odtwarzane po restarcie).

## Wcześniejsze błędy znalezione na prawdziwych danych (2026-12-21, przed audytem)

| Błąd | Commit |
|---|---|
| Modele ML trenowane, ale nie zapisywane w rejestrze | `ca78466` |
| Strategia zatrzymana limitem obsunięcia miała „0% poza próbą” (lepsze niż strata w rankingu) | `ca78466` |
| Nowy model ML porównywany ze starym jednorazowym AUC — szczęśliwy model zostawał na zawsze | `e423ece` |
| Treasury bez RSS (404) | `f95b06c` |

## Nierozwiązane

Brak otwartych błędów z etapu 1. Zakres etapów 2–10 opisany w `AUDIT_PROGRESS.md`.

## Etap 2 — błędy znalezione podczas budowy realizacji na księdze L2

| # | Błąd | Jak wykryty | Poprawka |
|---|---|---|---|
| B6 | (nowy kod, przed commitem) dopasowanie zakupu do gotówki zostawiało ok. 1,4% gotówki niewykorzystane — iteracja używała VWAP zbyt dużego zlecenia | `test_minimum_notional_lot_and_cash_limits` (4,24 USD z 300 USD) | dokładne liczenie po poziomach księgi (`l2.affordable_qty`), commit `a7a00d8` |

## Etap 3 — błędy znalezione podczas rozbudowy ochrony

| # | Błąd | Jak wykryty | Poprawka |
|---|---|---|---|
| B7 | Tryb defensywny nie zmniejszał ekspozycji, gdy redukcja na pozycję była mniejsza niż pasmo rebalansu 5% (np. 10% → 7,5%) | `test_portfolio_flash_crash_triggers_defensive_and_scales_down` (brak sprzedaży po krachu 30% wszystkich instrumentów) | `orders_for_targets(force_reduce=…)` — redukcja wykonywana jednorazowo przy wejściu w tryb defensywny |
| B8 | Domyślna ochrona etapu 3 zmieniała benchmark M12 (kup-i-trzymaj) w strategię aktywną (945 wykonań) i limit korelacji przycinał jego wagi | porównanie na prawdziwych danych (`PERFORMANCE_REPORT.md`) | benchmark wyłączony z ochrony pozycji i z limitu korelacji |
| B9 | Trailing 3 × ATR z świec 1h dawał cykle „stop → ponowne wejście” (M02: 444 wyjścia trailing; M11 −32,4% zamiast −17,4%) | ablacja mechanizmów na prawdziwych danych (`audit/scripts/stage3_ablation.py`) | ATR w horyzoncie dziennym (`trail_atr_horizon = 24`: ATR 1h × √24); wybór po obejrzeniu wyniku — zastrzeżenie in-sample w `PERFORMANCE_REPORT.md` |

## Etap 4 — ML

| # | Błąd / ustalenie | Jak wykryty | Poprawka |
|---|---|---|---|
| B10 | Champion/challenger awansował model po jednym oknie oceny; w kolejnych rundach champion średnio −66,7 bps na transakcję | rok cotygodniowych rund na prawdziwych danych (`audit/scripts/stage4_evidence.py`) | 3 rozłączne okna oceny, dodatni wynik w każdym, t ≥ 2 (`ml_ops._beats`); test `test_single_lucky_window_or_insignificant_edge_is_not_promoted` |
| U1 | Model kosztów laboratorium (10 bps prowizji) odpowiada Binance; na Kraken/Coinbase realna prowizja taker 40/60 bps | porównanie `l2_crosscheck` (etap 2) | nie jest to błąd kodu — założenie opisane w `PERFORMANCE_REPORT.md`; testy kosztów ×2/×3/×5 w etapie 5 |

## Etap 5 — walidacja (i błędy wykryte przy okazji)

| # | Błąd / ustalenie | Jak wykryty | Poprawka |
|---|---|---|---|
| B11 | **Wynik symulacji zależał od procesu.** `orders_for_targets` iterował po zbiorze (`set`) symboli, a kolejność iteracji po napisach zależy od `PYTHONHASHSEED` (losowany przy każdym starcie Pythona). Ta kolejność trafiała do kolejki zleceń, a przy ograniczonej gotówce pierwsze zlecenie kupna dostaje środki. Ten sam kod na tych samych danych dawał po restarcie inny wynik: M09 4592,78 / 4444,62 / 4449,67 USD (447 / 429 / 429 wykonań) dla ziaren 1/2/3. | dwa przebiegi walidacji etapu 5 na tych samych danych różniły się na 5. cyfrze; potwierdzone uruchomieniem z `PYTHONHASHSEED=1,2,3` | posortowane symbole w `orders_for_targets`, kolejka wykonywana „sprzedaże, potem symbol”; test `test_reproducibility.py` (4 procesy z różnymi ziarnami) — czerwony przed poprawką, zielony po; na prawdziwych danych M02 i M09 identyczne dla 3 ziaren |
| B12 | Niestabilny test w CI (`7d94a6b`): odrzucony przez wyzwalacz `UPDATE` w teście zostawiał otwartą niejawną transakcję z blokadą zapisu; drugi `counterfactual.run()` czekał 30 s i padał „database is locked”, gdy między wywołaniami dojrzał nowy horyzont | log CI (job 156622095531) | błąd testu, nie kodu: `rollback()` po oczekiwanym wyjątku; test regresyjny `test_rejected_append_only_update_holds_lock_until_rollback` |

**Wpływ B11 na wcześniejsze dowody.** Liczby z etapów 3–4 (`PERFORMANCE_REPORT.md`, `dowody/etap3-…`, `etap4-…`)
policzono kodem z błędem B11: każda to jedna z możliwych wartości, zależna od ziarna procesu (dla M09 rozrzut ok.
3%). Porównania wariantów wewnątrz jednego przebiegu (A–H, z ochroną / bez) liczono w jednym procesie, więc
z tym samym ziarnem — porównanie jest spójne, ale poziomy mogą się przesunąć. Wyniki etapu 5 policzono po poprawce.

## Etap 6 — źródła informacji

| # | Błąd / ustalenie | Jak wykryty | Poprawka |
|---|---|---|---|
| B13 | (nowy kod, przed commitem) minimalny odstęp między odczytami źródła liczony z dwóch różnych zegarów: czas zapisu kontroli brany z zegara systemowego, a porównywany z czasem pobrania przekazanym do `collect(now=…)` — źródło mogło być pomijane lub odpytywane za często | `test_minimum_interval_and_append_only` (po 1 h nadal „skipped”) | czas kontroli zapisywany z tego samego zegara co `fetched_ts` |
| U2 | SEC EDGAR (Form 4, 13F) odrzuca zapytania bez zadeklarowanego User-Agent z adresem kontaktowym (zasady fair access SEC) | odpowiedź 403 „Undeclared Automated Tool” | nie wstawiamy cudzego ani wymyślonego adresu: zmienna `QUANT_LAB_SEC_UA`; do jej ustawienia źródło ma status „unavailable” z tą przyczyną |
| U3 | Przepływy kreacji/umorzeń ETF i transfery on-chain „wielorybów” — brak darmowego, legalnego API dostępnego z tego środowiska | przegląd źródeł | status „unavailable” z przyczyną; zastępniki oznaczone jako przybliżenia: obrót ETF (Yahoo) i publiczne pozycje największych kont Hyperliquid |
| B14 | Publiczne pozycje liderów Hyperliquid zapisywane jako „dostępne” o 13 s wcześniej niż ich publikacja: `available_ts` = początek zbierania (09:29:49), a znacznik odpowiedzi serwera = 09:30:02 (20 kont odpytywanych ~12 s) | przegląd prawdziwych danych w bazie laboratorium po cyklu 09:29 UTC | `available_ts = max(pobranie, publikacja)`; test `test_available_never_before_publication_when_fetch_takes_time` — czerwony przed poprawką, zielony po |

## Etap 7 — 112 niezależnych portfeli

| # | Błąd / ustalenie | Jak wykryty | Poprawka |
|---|---|---|---|
| B15 | **Pulpit zawyżał kapitał.** Karta „Kapitał symulacyjny” sumowała konta wszystkich strategii, także 73 wycofanych przez ewolucję: prawdziwe laboratorium pokazywało podstawę 1 110 000 $ (185 kont) zamiast 672 000 $ (12 + 100) | zapytanie do bazy laboratorium; test `test_dashboard_total_is_672000_active_portfolios_only` — **czerwony** przed poprawką (na bazie testowej: 717 000 $ / „od startu (702 000 $)”) | `portfolios.summary`: suma tylko aktywnych portfeli, kontrola struktury 12 + 100 i kapitału 6000; wycofane w osobnym wierszu (historia zachowana) |
| B16 | **Historię krzywych kapitału dało się nadpisać lub skasować.** Tabela `equity` nie była objęta wyzwalaczami tylko-do-dopisywania, a zapis używał `INSERT OR REPLACE` (REPLACE kasuje wiersz z pominięciem wyzwalaczy) — ponowny zapis tej samej świecy po cichu zastępował historię | `test_accounts_history_cannot_be_deleted` — **czerwony** (`DELETE FROM equity` przeszło) | `equity` dodana do `APPEND_ONLY`; zapis zwykłym `INSERT` (duplikat → błąd zamiast nadpisania); istniejące bazy dostają wyzwalacze przy następnym połączeniu (sprawdzone na kopii prawdziwego laboratorium) |
| U4 | Rodzina `copy` z założenia czyta krzywe kapitału liderów laboratorium, więc wynik lidera może zmienić jej decyzje | test izolacji (scenariusz 17) | to przepływ informacji, nie wspólne saldo; test sprawdza jawnie, że poza `copy` zmiana jednego portfela nie zmienia żadnego innego |

## Etap 8 — praca ciągła

| # | Błąd / ustalenie | Jak wykryty | Poprawka |
|---|---|---|---|
| B17 | **Serwer pulpitu udostępniał cały katalog roboczy**: `GET /lab.sqlite` → 200 i pełna baza laboratorium („SQLite format 3”, 274 kB), `GET /backups/…sqlite.gz` → 200 (kopie). Przy nasłuchu 0.0.0.0 (kontener) baza byłaby dostępna dla każdego, kto dotrze do portu | przegląd kodu `dashboard.serve` (SimpleHTTPRequestHandler na katalogu domowym) + uruchomienie i pobranie pliku; test `test_dashboard_server_does_not_expose_database_or_backups` | serwer odpowiada wyłącznie na `/`, `/dashboard.html`, `/health`; wszystko inne 404; pulpit odświeżany z bazy w trybie tylko do odczytu |
| B18 | (nowy kod etapu 8, przed commitem) puls kopii zapasowej zawsze „error”, a kopia nie była weryfikowana — `service.run` sprawdzał nieistniejący klucz `ok` w manifeście; ponadto każda kopia nadpisywała ten sam plik (`label="service"`) | prawdziwe uruchomienie w Dockerze (puls `backup: error` przy poprawnej kopii); asercja dopisana do `test_service_loop_heartbeat_backoff_and_backup` — czerwona | weryfikacja `verify_backup` po każdej kopii, status z wyniku weryfikacji, incydent przy błędzie; nazwy kopii ze znacznikiem czasu |
| B19 | `soak_report` pokazywał „W TOKU”, choć łączny przestój przekroczył już limit całego okna (1% z 72 h = 2592 s) i zaliczenie było niemożliwe — raport sugerował szansę, której nie było | prawdziwy przebieg: maszyna sesji zrestartowana 11:19:31–12:07:10 UTC, przestój 2859 s, raport nadal „W TOKU (2.0 z 72 h)”; `test_soak_test_reports_failure_as_soon_as_it_cannot_pass` — czerwony | status „NIEZALICZONY przed końcem” przy przestoju ponad limit albo cyklu z błędem; nowa próba wymaga nowego startu (nowa baza usługi) |
| U5 | Pełna awaria wszystkich giełd nie zostawiała śladu w tabeli `health` (wykrywał ją dopiero audyt jako nieświeże dane) | `test_total_outage_stores_nothing_and_reports_gap` | `sync` zapisuje stan `error` z przyczynami; nadal bez żadnych danych zastępczych |
| U6 | Budowa obrazu w tym środowisku: `deb.debian.org` poza listą dozwolonych hostów, a proxy TLS używa własnego CA | `docker compose build` | obraz bazowy `python:3.13` (zawiera libgomp1, bez apt); opcjonalny sekret BuildKit `extra_ca` (CA nie trafia do obrazu ani repozytorium) |
