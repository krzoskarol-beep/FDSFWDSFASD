# AUDIT_PROGRESS — naprawa i rozbudowa po niezależnym audycie (ocena wyjściowa 7/10)

Tryb: wyłącznie PAPER TRADING. Kod nie zawiera ścieżki do składania prawdziwych zleceń
(`test_no_live_trading_code`). PR: #41, gałąź `claude/jolly-babbage-ct5ogo`.

| Etap | Zakres | Status | Commit | Dowód |
|---|---|---|---|---|
| 1 | 5 krytycznych błędów wykonania i księgowania | ZROBIONE | `760e39e` (CI 50749884094: sukces) | `BUG_REPORT.md`, `TEST_RESULTS.md`, `tests/test_stage1_bugs.py` |
| 2 | Silnik realizacji na księdze L2 | ZROBIONE (z zastrzeżeniem poniżej) | `a7a00d8` | `l2.py`, `tests/test_l2.py`, `paper-trading/quant-lab/dowody/etap2-l2-na-zywo.md` |
| 3 | Rozbudowa ochrony kapitału | ZROBIONE (wynik in-sample, patrz zastrzeżenie) | `7d94a6b` | `tests/test_stage3_protection.py`, `PERFORMANCE_REPORT.md`, `dowody/etap3-ochrona-prawdziwe-dane.md` |
| 4 | Uczenie maszynowe (modele, drift, champion/challenger) | ZROBIONE (brak stabilnej przewagi modeli — wynik rzetelny) | `fd66a22` | `ml_ops.py`, `tests/test_stage4_ml.py`, `PERFORMANCE_REPORT.md`, `dowody/etap4-ml-prawdziwe-dane.md` |
| 5 | Zapobieganie przeuczeniu (PBO, purged CV, Monte Carlo) | ZROBIONE (0 z 15 strategii zalicza bramkę — wynik rzetelny) | `19988b6` | `validation.py`, `tests/test_stage5_validation.py`, `tests/test_reproducibility.py`, `PERFORMANCE_REPORT.md`, `dowody/etap5-walidacja-prawdziwe-dane.md` |
| 6 | Źródła informacji | CZĘŚCIOWO (SEC wymaga kontaktu w User-Agent; ETF kreacje i on-chain niedostępne) | `c6ceb9a` | `sources.py`, `tests/test_stage6_sources.py`, `dowody/etap6-zrodla-prawdziwe-dane.md`, `REQUIREMENTS_MATRIX.md` |
| 7 | Architektura 112 portfeli × 6000 USD | ZROBIONE | `4edcacc` | `portfolios.py`, `tests/test_stage7_portfolios.py`, B15/B16 w `BUG_REPORT.md` |
| 8 | Praca 24/7 | ZROBIONE poza testem 72 h — próba 1 NIEZALICZONA (restart maszyny sesji, przestój 2859 s); B19 | `c50d681` | `service.py`, `deploy/`, `tests/test_stage8_service.py`, `PRODUCTION_READINESS.md` |
| 9 | Dashboard | ZROBIONE | `cf9b6dd` | `dashboard.py`, `tests/test_stage9_dashboard.py`, zrzuty Galaxy S24 / komputer (opis poniżej) |
| 10 | Testy końcowe (≥200, pokrycie ≥85%) | ZROBIONE: 250 testów, pokrycie 89,41%, 17/17 scenariuszy | `8a69c5b` | `tests/test_stage10_scenarios.py`, `tests/test_stage10_cli.py`, `.coveragerc`, próg w CI, `TEST_RESULTS.md` |

## Dziennik

### 2026-12-21 — etap 1

- Polecenia: `python -m pytest quant_lab/tests/test_stage1_bugs.py -q -rf` (przed i po),
  `python -m pytest quant_lab/tests -q`.
- Wynik: 7 testów odtwarzających błędy nie przechodziło na `1a26ecc`; po poprawkach wszystkie przechodzą;
  pełny zestaw 106 → 107 testów, wszystkie zaliczone.
- Uwaga do audytu: łączny kapitał początkowy w specyfikacji audytu (672 000 USD) to 112 × 6000 USD. Dashboard
  pokazuje 1 110 000 USD, bo sumuje także warianty wycofane przez ewolucję (ich historia zostaje w bazie).
  Do poprawy w etapie 7/9: suma tylko aktywnych portfeli, wycofane osobno.

### 2026-12-21 — etap 2

- Nowy moduł `quant_lab/l2.py`: księgi L2 z Kraken (`/0/public/Depth`), Coinbase (`/products/{id}/book?level=2`),
  Binance (`data-api.binance.vision/api/v3/depth`; `api.binance.com` zwraca HTTP 451 w tym regionie); parametry
  instrumentów (krok ceny, krok ilości, min. ilość, min. wartość zlecenia) z publicznych endpointów giełd;
  przejście po kolejnych poziomach, VWAP, spread, wpływ na rynek; opóźnienie wykonania (pierwsza księga po
  chwili decyzji + opóźnienie, inaczej odrzucenie `no_book_after_latency`); prowizje maker/taker; ID zlecenia,
  ID wykonania (jedno na poziom), klucz idempotencji (UNIQUE); księgowanie w jednej transakcji
  `BEGIN IMMEDIATE`; dziennik tylko do dopisywania (wyzwalacze); `reconcile` odtwarza saldo i pozycje z dziennika.
- Rozdzielenie i oznaczenie jakości danych: `paper_fills`/`paper_orders` = `L2_REAL`; `fills` (model na świecach)
  = `MODEL_HIST` (migracja schematu nr 2, istniejące wiersze dostają etykietę, nic nie jest kasowane);
  `l2_crosscheck` porównuje wykonanie modelu z prawdziwą księgą z ±30 min — bez migawki w oknie wykonanie
  zostaje nieporównane (nie zgadujemy).
- Integracja: cykl godzinowy z `--extras` pobiera księgi L2 co godzinę, parametry instrumentów raz na dobę,
  po kroku forward uruchamia porównanie; polecenie `python -m quant_lab.cli l2 [--paper-test 0.01] [--crosscheck]`.
- Polecenia i wyniki: `python -m pytest quant_lab/tests/test_l2.py -q` → 13 passed; pełny zestaw → 120 passed
  (3 min 42 s); cykl godzinowy na prawdziwych danych (`hourly --extras --no-evolve`, 07:28 UTC): 13/13 ksiąg i
  13/13 specyfikacji OK, migracja do wersji 2, 335 wykonań oznaczonych `MODEL_HIST`.
- **Zastrzeżenie (nierozwiązane w tym etapie):** 112 portfeli nadal księguje się modelem na świecach; księga L2
  służy do realizacji PAPER na żądanie i do porównania kosztów modelu z rzeczywistością. Pierwsze porównanie w
  cyklu 07:28 objęło 0 wykonań (najnowsze wykonania z 05:00 UTC, migawki z 07:28 — poza oknem 30 min); wynik
  porównania po następnym cyklu zostanie dopisany. Darmowych historycznych ksiąg L2 nie ma, więc backtest
  wieloletni pozostaje modelem szacunkowym (`MODEL_HIST`).

### 2026-12-21 — etap 3

- Nowe mechanizmy (execution.py, simulator.py): trailing stop k × ATR (horyzont dzienny), break-even
  uwzględniający koszty obu stron, częściowa realizacja zysku (10%/20% → po 25%, każdy poziom raz, bez
  dokupowania po realizacji), ochrona przed krachem błyskawicznym (instrument −10% w świecy → 24 świece bez
  zakupów; portfel −5% w świecy → tryb defensywny), dzienny (5%) i tygodniowy (10%) limit straty, limit łącznej
  wagi grupy skorelowanych instrumentów (korelacja ≥ 0,7 z 720 zamkniętych świec → maks. 60%), limit sektora
  (istniejący, 60%), karencja 6 świec po zamknięciu pozycji, automatyczny tryb defensywny (wagi × 0,5,
  jednorazowa redukcja, wyjście po 24 świecach bez wyzwalacza), wykrywanie awarii źródła danych (≥50%
  instrumentów bez nowej świecy → blokada zakupów). Wszystkie blokady przechodzą przez centralne weto
  `risk_veto` sprawdzane tuż przed wykonaniem.
- Nowe twarde limity w `risk_limits.json` i `guard.BASELINE` (można je tylko zaostrzać — test
  `test_new_protection_limits_cannot_be_loosened`); parametry pozycji w `research_config.json → risk_defaults`.
- Warianty A–H: `simulator.compare_protection` — identyczne dane (skrót danych w wyniku), osobne świeże stany;
  `lab.protection_experiment` z niego korzysta.
- Polecenia: `pytest quant_lab/tests/test_stage3_protection.py` (czerwone przed, 12 passed po), pełny zestaw
  132 passed; `audit/scripts/stage3_evidence.py` i `stage3_ablation.py` na kopii bazy z prawdziwymi danymi.
- Wynik i zastrzeżenia: `PERFORMANCE_REPORT.md` (DD niższe w 11/11 aktywnych portfeli, netto lepsze w 10/11;
  parametr horyzontu ATR wybrany po obejrzeniu wyniku — poprawa in-sample, do potwierdzenia forward).
- Porównanie model vs L2 (etap 2): cykl 07:54 UTC również 0 porównań — najnowsza świeca 1h (07:00) zamyka się
  o 08:00; wynik zostanie dopisany po cyklu po 08:00.
- Porównanie model vs L2 (cykl 08:05 UTC): 15 wykonań porównanych — patrz `PERFORMANCE_REPORT.md` (prowizja
  modelu odpowiada Binance; Kraken/Coinbase 4–6× drożej).

### 2026-12-21 — etap 4

- `ml.make_model`: regresja logistyczna (punkt odniesienia), las losowy, HistGB, XGBoost, LightGBM, CatBoost,
  zespół (miękkie głosowanie); brak biblioteki → `ModelUnavailable`, nigdy podmiana.
- `ml_ops.py`: wersjonowanie zbiorów (SHA-256 cech, etykiet, czasu → tabela `datasets`), champion/challenger
  (wszyscy kandydaci trenowani na tych samych danych sprzed okien oceny, purge = horyzont; awans tylko przy
  stabilnej przewadze poza próbą po kosztach), wycofanie championa tracącego po kosztach, zapis prognoz w chwili
  wydania (`ml_predictions`), monitoring na żywo (AUC, wynik po kosztach) i dryf cech (PSI) → automatyczne
  przywrócenie poprzedniego championa + incydent, wykrywanie zmiany reżimu (stosunek zmienności, t Welcha).
  Tabele `datasets`, `ml_decisions`, `ml_predictions` tylko do dopisywania.
- Cykl godzinowy: krok `ml` (prognozy, monitoring, runda co ≥ 24 nowe świece albo przy zmianie reżimu);
  na prawdziwych danych 4,7 s, decyzja „no_model”.
- Polecenia: `pytest quant_lab/tests/test_stage4_ml.py` (13 passed), pełny zestaw 145 passed;
  `audit/scripts/stage4_evidence.py` — 53 rundy na prawdziwych danych, wersja 1 i 2.
- Nierozwiązane: mechanizm wycofania na żywo nie zadziałał jeszcze na prawdziwych danych (brak championa);
  zastrzeżenie o nakładających się oknach w ocenie po awansie (`PERFORMANCE_REPORT.md`).

### 2026-12-21 — etap 5

- `validation.py`: purged K-fold z embargiem, walk-forward (rosnące okno, wybór parametrów tylko na przeszłości),
  Deflated Sharpe (liczba prób = laboratorium + sąsiedzi), PBO metodą CSCV (16 bloków, 12 870 podziałów), Monte
  Carlo transakcji 10 000 ścieżek (bootstrap + permutacje), stacjonarny bootstrap blokowy 10 000 prób, koszty
  ×1/×2/×3/×5, odporność na sąsiednie parametry, zamrożony zbiór testowy (granica zapisana raz, każdy dostęp
  zapisany, ponowne użycie blokuje awans), benchmarki BTC, ETH, koszyk kup-i-trzymaj, gotówka. Tabele
  `frozen_split`, `frozen_access`, `validations` tylko do dopisywania.
- Bramka awansu (`validation.gate`) — 12 warunków, żaden nie porównuje ROI; `evolution.evolve` nadaje status
  „kandydat” wyłącznie po zaliczonej walidacji tej samej konfiguracji; cykl tygodniowy waliduje do 3
  oczekujących strategii; polecenie `python -m quant_lab validate <id…>`.
- Błąd B11 (wynik zależny od `PYTHONHASHSEED`) wykryty przez porównanie dwóch przebiegów walidacji — poprawiony,
  test w 4 procesach. Wcześniejsze dowody etapu 3 przeliczone po poprawce (`PERFORMANCE_REPORT.md`).
- Błąd B12 (niestabilny test CI) — poprawiony test, dodany test regresyjny.
- Prawdziwe dane: 12 portfeli głównych + 3 strategie laboratorium z najwyższym DSR → **0/15 zalicza**; każda nie
  spełnia 8–11 warunków. S042-v2: +12,9% na zamrożonym zbiorze, odrzucona (DSR 0,026, PBO 0,71).
- Nierozwiązane: granica zamrożonego zbioru w bazie produkcyjnej ustali się przy pierwszej walidacji; dane to
  18 miesięcy jednego, silnie skorelowanego rynku.

### 2026-12-21 — etap 6

- `sources.py`: rejestr źródeł, obserwacje z czasem publikacji / dostępności / pobrania (`source_obs`, tylko do
  dopisywania), stan każdego źródła z przyczyną niedostępności (`source_status`, `source_checks`), odczyt
  przyczynowy `as_of` / `series`. Adaptery: Hyperliquid `metaAndAssetCtxs` (funding, OI) i pozycje 20
  największych kont (`clearinghouseState`), DefiLlama (podaż stablecoinów, historia od 2017), obrót ETF (Yahoo,
  przybliżenie), SEC Form 4 i 13F (EDGAR Atom, wymagany `QUANT_LAB_SEC_UA`); kanały RSS Fed: przemówienia
  i zeznania.
- Składniki: `hl_smart_money` (Opportunity), `stablecoin_outflow` (Crash Risk); strategia `hl_copy`
  zarejestrowana poza populacją (brak historii do walidacji).
- Sieć: dopuszczone hosty `api.hyperliquid.xyz`, `stats-data.hyperliquid.xyz`, `stablecoins.llama.fi`
  (zgoda użytkownika na karcie środowiska).
- Prawdziwy cykl 09:29 UTC: 5 źródeł działa, 4 oznaczone jako niedostępne z przyczyną.
- Błędy: B13 (zegary), B14 (dostępność przed publikacją). Utworzono `REQUIREMENTS_MATRIX.md`,
  `PRODUCTION_READINESS.md`.
- Nierozwiązane: SEC (kontakt w User-Agent — decyzja właściciela), kierunek transakcji Form 4 i pozycje 13F
  nieparsowane, przepływy kreacji ETF i on-chain bez darmowego źródła.

### 2026-12-21 — etap 7

- Prawdziwe laboratorium: 12 głównych + 100 aktywnych strategii laboratorium = 672 000 USD; 73 wycofane
  (historia zachowana). Pulpit sumował wszystkie 185 kont (B15) — poprawione.
- `equity` objęta zakazem nadpisywania i kasowania (B16).
- Scenariusz 17: dwie bazy różniące się tylko kapitałem M05 → pozostałe 111 portfeli identyczne (konto,
  wykonania, krzywa, pozycje). Wymuszona blokada ryzyka jednej strategii nie zatrzymuje innych.
- Każde z 112 kont uzgodnione z własnym dziennikiem wykonań; powiązania decyzja → zlecenie → wykonanie nigdy
  nie przechodzą między portfelami.
- Aktualizacja kodu (migracje + inicjalizacja + forward bez nowych świec) nie zmienia żadnego wyniku.
- Cykl godzinowy na kopii prawdziwej bazy 09:45 UTC: bez błędów, pulpit 668 732 $ / 672 000 $.

### 2026-12-21 — etap 8

- `service.py`: pętla usługi (cykl w osobnym procesie z limitem czasu — zawieszony cykl jest zabijany),
  puls co ≤ 60 s, wykładnicze odczekanie po błędach, codzienna kopia z weryfikacją, odtworzenie bazy przy starcie,
  opóźnienia dostawców, `health_report`, raport testu 72 h.
- CLI: `service`, `healthcheck` (kod wyjścia), `soak`; `serve --bind`.
- `deploy/`: Dockerfile, docker-compose.yml (`restart: unless-stopped`, healthcheck), jednostka systemd.
- Docker w tym środowisku: obraz zbudowany, oba kontenery `healthy`; cykl w kontenerze na prawdziwych danych 38–43 s
  (Binance p50 ≈ 0,6–0,85 s); `kill -9` usługi w spoczynku i w trakcie cyklu → samoczynny restart (RestartCount 1, 2),
  incydent `restart_recovery`, kolejny cykl ok, audyt ok, 672 000 USD ok; `docker compose stop` → puls „stop”.
- Błędy: B17 (serwer pulpitu udostępniał bazę i kopie), B18 (kopia bez weryfikacji, puls zawsze „error”).
- Test 72 h: uruchomiony 10:05:41 UTC — W TOKU, niezaliczony.

### 2026-12-21 — etap 9

- `dashboard.py` przebudowany: 14 sekcji po polsku z menu w przyklejonym nagłówku — podsumowanie (kapitał 112
  portfeli, wynik netto, puls usługi, stan testu 72 h), wykresy (łączny kapitał, portfele główne), portfele główne
  (wynik zrealizowany i niezrealizowany), ranking 112 portfeli (wynik, wartość, maks. DD, Sharpe, Sortino, Calmar,
  PF, wyniki backtestu z DSR), pozycje otwarte i zamknięte (P&L z prowizją wejścia i wyjścia), koszty (prowizje,
  spread/poślizg), historia decyzji AI z uzasadnieniem i głosami agentów, status trenowania modeli
  (champion/challenger), historia ulepszania strategii, status źródeł danych i opóźnień, błędy i incydenty,
  ostatni audyt, rynek.
- Wskaźniki nie są pokazywane na zbyt krótkiej historii (Sharpe/Sortino < 168 świec, Calmar < 720 świec → „—”).
- Strona samowystarczalna: bez skryptów i zasobów zewnętrznych, treści z bazy escapowane (test XSS).
- Prawdziwe laboratorium (kopia, 10:21 UTC): budowa 0,15 s; Galaxy S24 (360 px) i komputer 1440 px — 14 sekcji,
  112 wierszy rankingu, brak przewijania strony w poziomie, 0 błędów strony (Playwright).
- Tożsamość księgowa na prawdziwych danych: zrealizowany + niezrealizowany − (kapitał − 6000) — maks. |różnica|
  1,5·10⁻⁶ USD dla 112 portfeli.
- Nowe testy: `tests/test_stage9_dashboard.py` — 11 passed.

### 2026-12-21 — etap 10

- Polecenie (identyczne jak w CI): `python -m pytest quant_lab/tests -q -p no:cacheprovider --cov
  --cov-config=quant_lab/.coveragerc --cov-report=term --cov-fail-under=85` → **250 passed**, pokrycie kodu
  produkcyjnego **89,41%** (6561 instrukcji, 695 niepokrytych; testy wyłączone z pomiaru), 536 s, kod wyjścia 0.
- Księgowość i ryzyko: execution 95%, simulator 98%, protection 99%, auditor 91%, db 99%, lab 97%, portfolios 97%.
- Najsłabiej: macro 58%, market_data 67%, pipeline 68%, cli 71% — niepokryte są głównie parsery odpowiedzi HTTP
  dostawców i ścieżki sieciowe cyklu; działają w zadaniu CI „cykl na prawdziwych danych”, ale testy bez sieci ich
  nie obejmują.
- Nowe scenariusze: 5 (nieaktualna cena — test w symulatorze), 14 (100 000 wykonań przez `execute_market`
  i dziennik z łańcuchem skrótów, 4 portfele, uzgodnienie z `auditor.replay`, 5 s). Mapa 17 scenariuszy → nazwane
  testy sprawdzana testem (`test_every_mandatory_scenario_has_a_test[1..17]`).
- Próg pokrycia 85% dopisany do CI — spadek poniżej przerywa zadanie testów.

### 2026-12-21 — weryfikacja instalacji od zera

Weryfikacja z czystego klonu (2026-12-21 10:48–11:14 UTC): `git clone` gałęzi z GitHuba (commit `8a69c5b`) do pustego
katalogu, nowe `python3 -m venv` (Python 3.13.18), kroki z `quant_lab/README.md`, pusty `QUANT_LAB_HOME`:
`pip install -r quant_lab/requirements.txt` 22 s → `init` 4 s → `hourly --ws 45 --extras --news` na prawdziwych
danych 928 s (pobranie danych 240 s, pierwsza ewolucja tygodniowa 578 s), kod 0 → `audit` ok, brak problemów →
`portfolios` 12 + 100, 672 000 USD, ok → `dashboard` → `healthcheck --no-service` kod 0 → pełne testy z progiem
pokrycia: **250 passed**, pokrycie **89,44%**, 625 s, kod 0. Kroki jak wyżej (skrypt pomocniczy poza repozytorium).

CI dla `8a69c5b` (run 50783748824): sukces (testy z progiem pokrycia, Docker, cykl).
Test 72 h o 11:15 UTC: 1,2 z 72 h, pokrycie czasu 100%, 0 s przestoju, 0 restartów, audyt ok — W TOKU.

### 2026-12-21 12:06 UTC — test 72 h, próba 1: NIEZALICZONA

- Sprawdzenie o 12:06 UTC: maszyna sesji uruchomiona od nowa (`uptime` 0 min), demon Dockera zatrzymany.
  Dane testu przetrwały (katalog na dysku). Po ponownym uruchomieniu `dockerd` oba kontenery wstały same
  (`restart: unless-stopped`), usługa zarejestrowała restart, audyt ok.
- `python -m quant_lab soak`: przestój 11:19:31–12:07:10 UTC = 2859 s, pokrycie czasu 0,61 po 2,04 h. Limit
  całego okna to 1% z 72 h = 2592 s — **próby nie da się już zaliczyć**.
- B19: raport mimo to pokazywał „W TOKU”. Test czerwony → poprawka → status „NIEZALICZONY przed końcem”.
- Wniosek: środowisko tej sesji jest restartowane przez platformę i nie zapewnia ciągłości 72 h. Test trzeba
  przeprowadzić na trwałym hoście (Docker Compose lub systemd, `PRODUCTION_READINESS.md`).
- 13:10 UTC: kolejny restart maszyny sesji (`uptime` 0 min, Docker zatrzymany) — łączny przestój 5680 s, 3 starty
  usługi. Obraz przebudowany z bieżącym kodem (`254a705`), usługa wznowiona; `soak` w kontenerze: „NIEZALICZONY
  przed końcem: przestój 5680 s > dopuszczalne 2592 s”. Potwierdza: platforma restartuje maszynę sesji po każdym
  okresie bezczynności, więc ta sesja nie może hostować testu 72 h.
