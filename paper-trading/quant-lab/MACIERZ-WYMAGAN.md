# AI Quant Lab — macierz wymagań (rozdziały 23–40)

Stan na 2026-12-21. Kod: `quant_lab/`. Testy: `quant_lab/tests/` (88 testów, wszystkie zaliczone lokalnie;
przebiegi w GitHub Actions zielone). Dowody z prawdziwych danych: `paper-trading/quant-lab/dowody/`.

Statusy:

- **ZROBIONE** — działa, jest test, który to sprawdza, i dowód z rzeczywistego przebiegu.
- **ZROBIONE (test)** — działa i jest test; w rzeczywistym przebiegu jeszcze nie wystąpiła sytuacja,
  która by to uruchomiła (np. nikt nie zmanipulował dziennika).
- **W WERYFIKACJI** — kod gotowy, ale wymaga czasu (np. 30 lub 90 dni testu forward). Nie da się tego
  przyspieszyć bez fałszowania wyników.
- **CZĘŚCIOWO** — działa w ograniczonym zakresie; ograniczenie i jego przyczyna są opisane.
- **BRAK** — nie zrobione; przyczyna podana.

Program **nie osiąga 100%**: kilka wymagań czeka na czas (forward 30/90 dni), a kilka źródeł danych nie ma
legalnego darmowego odpowiednika w sieci dostępnej dla systemu. Szczegóły w ostatniej sekcji.

## Rozdział 23 — Laboratorium 100 strategii

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| 100 wariantów, 10 rodzin po 10 (01–10 Momentum … 91–100 Hybrid AI) | ZROBIONE | `strategies/__init__.py` (`FAMILIES`, `population`) | `test_population_100_variants_10_per_family` | W bazie 100 aktywnych wariantów + 12 portfeli głównych (112). |
| 6000 USD wirtualnego kapitału na wariant, tylko symulacja | ZROBIONE | `config.py` (`INITIAL_CAPITAL`), `GUARDRAILS.md` | `test_no_live_trading_code` | Brak kodu składającego zlecenia u brokera; test przeszukuje źródła. |
| Niezależne parametry, pozycje, historia, wyniki, zasady ryzyka, wersja, podstawa decyzji, statystyki | ZROBIONE | `lab.py` (`save_spec`, `save_state`), `db.py` (tabele `strategies`, `positions`, `decisions`, `fills`, `metrics`) | `test_forward_journal_and_restart` | Każdy wariant ma `strategy_id`, `version`, `config_hash`, własne konto. |
| Wspólny, zsynchronizowany Market Data Engine (jedno pobranie dla wszystkich) | ZROBIONE | `market_data.py` (`Engine.sync`) | `test_single_fetch_shared_by_all_strategies` | Rzeczywisty przebieg: 17 519 świec 1h na symbol z Binance, jedno pobranie na symbol. |
| 12 portfeli głównych | ZROBIONE | `strategies/__init__.py` (`MAIN`) | `test_main_portfolios_12` | Rozdziały 1–22 nie zostały dostarczone — definicje M01–M12 przyjęte w laboratorium. |

## Rozdział 24 — Ewolucja tygodniowa

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| 20% zachowaj / 30% optymalizuj / 30% krzyżuj / 20% eksploruj | ZROBIONE | `evolution.py` (`evolve`) | `test_evolution_new_ids_history_kept` | Przebieg 2026-W52: keep 18, optimize 27, combine 27, explore 19, niedojrzałe 9 (za mała próba — nie oceniane). |
| Nowe ID, historia słabszych zachowana, bez dziedziczenia zysków | ZROBIONE | `evolution.py` (`_child`), wyzwalacze tylko-dopisywanie w `db.py` | jw. | 73 nowe warianty, stare zostają w bazie ze statusem `retired`. |
| Dziennik każdej zmiany parametru | ZROBIONE | tabela `param_changes` | jw. | |
| Ranking 25/20/15/10/10/10/10, normalizacja, wagi w konfiguracji | ZROBIONE | `evolution.py` (`rank`), `research_config.json` | jw. | 100 rankingów zapisanych w tabeli `rankings`. Strategia zatrzymana limitem obsunięcia przed okresem poza próbą nie dostaje „0%” OOS, tylko brak wyniku (ostatnie miejsce w tej składowej) — `test_drawdown_halt_records_time_and_blocks_buys`. |
| Minimalna próba, deflated Sharpe, korekta wielokrotnych testów | ZROBIONE | `metrics.py` (`deflated_sharpe`, `psr`, `min_trl`) | `test_deflated_sharpe_penalizes_many_trials` | `n_trials` = liczba wszystkich przetestowanych wariantów (112). |
| Brak awansu po jednym szczęśliwym wyniku | ZROBIONE | `readiness.py` (wymóg stabilności w podokresach), `evolution.py`, `ml.walk_forward` (nowy model porównywany z trafnością poprzednika w okresie jego użycia, nie z jego jednorazowym AUC) | `test_readiness_levels`, `test_model_replaced_when_live_accuracy_collapses` | Błąd w ML znaleziony na prawdziwych danych 2026-12-21 i poprawiony. |

## Rozdział 25 — Ochrona kapitału

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Warianty A–E (50–90%), F ATR, G zmienność, H model ryzyka | ZROBIONE | `protection.py` (`VARIANTS`, `monitor`) | `test_fixed_ratios`, `test_atr_and_risk_model_variants`, `test_all_variants_defined_and_monitor` | 63 wiersze eksperymentu ochrony w rzeczywistym przebiegu. |
| Wzór: peak, protected = peak × ratio, próg = initial + protected; aktywacja po minimalnym zysku | ZROBIONE | `protection.py` | `test_formula_and_activation` | |
| Próg nigdy nie obniżany w aktywnym cyklu | ZROBIONE | `protection.py` | `test_threshold_never_lowered_in_active_cycle` | |
| Sprawdzanie przy każdej aktualizacji; luka cenowa może wykonać poniżej progu | ZROBIONE | `simulator.py`, `execution.py` | `test_protection_exit_can_execute_below_threshold_on_gap`, `test_exit_shortfall_and_new_cycle` | Różnica zapisywana w `protection_events`. |

## Rozdział 26 — Silnik kontrfaktyczny

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Scenariusze kupna (+5m, +15m, +1h, −1%, −3%, bez kupna) i sprzedaży (trzymaj, 25%, 50%, trailing, wcześniej) | ZROBIONE (test) | `counterfactual.py` (`run`) | `test_counterfactual_separate_db_read_only_main` | Wymaga transakcji forward; pierwsze pojawiają się po kolejnych cyklach. |
| Horyzonty 5m…30d | CZĘŚCIOWO | jw. | jw. | Opóźnienia 5m/15m wymagają świec minutowych, które system ma tylko od startu zbierania; bez nich wynik ma status `resolution_unavailable` (zapisany jawnie, nie pomijany). |
| Osobna baza, brak użycia przyszłości do zmiany decyzji | ZROBIONE | `counterfactual.connect` (osobny plik, główna baza tylko do odczytu) | jw. | |
| Koszt każdego typu błędu | ZROBIONE | `error_costs` | jw. | |

## Rozdział 27 — Opportunity Score

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Wynik 0–100 ze składowymi, źródłami, trafnością, horyzontem, niepewnością, ryzykiem fałszywego sygnału | ZROBIONE | `detectors.py` (`opportunity_score`, `describe_opportunity`, `calibrate`) | `test_scores_bounded_and_documented`, `test_calibration_score_not_probability` | Rzeczywisty przebieg: najwyższa okazja LINK 34,7/100. |
| 90/100 ≠ 90% prawdopodobieństwa | ZROBIONE | `calibrate` (częstość trafień z przedziałem Wilsona osobno od wyniku) | `test_calibration_score_not_probability` | |
| Składowe z rynku pochodnych i księgi (funding, OI, głębokość) | CZĘŚCIOWO | `live_signals.py` | `test_live_components_aligned_to_known_time` | Historia tylko od rozpoczęcia zbierania (darmowe API nie dają długiej historii OI/księgi). |
| Aktywność deweloperska | CZĘŚCIOWO | `live_signals.fetch_dev_activity` | jw. | Działa w GitHub Actions (token); z kontenera sesji API GitHub dla obcych repozytoriów jest zablokowane. |
| Przepływy stablecoinów, partnerstwa, odblokowania tokenów, media społecznościowe | BRAK | `detectors.py` (waga 0, opis „BRAK”) | — | Brak legalnego darmowego źródła w dozwolonej sieci (DefiLlama/CoinGecko/X poza listą hostów). |

## Rozdział 28 — Detektor manipulacji

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Risk Score 0–100, anomalie jako przesłanki, nie dowód | ZROBIONE | `detectors.py` (`manipulation_flags`, `manipulation_score`) | `test_pump_and_dump_flag` | |
| Strategie defensywne odrzucają instrumenty wysokiego ryzyka | ZROBIONE | `simulator.py` | `test_manipulation_risk_rejects_instrument` | |
| Spoofing / wash trading | CZĘŚCIOWO | jw. | — | Wymaga ciągłego strumienia księgi; system ma migawki co godzinę i krótkie sesje WebSocket. |
| Koncentracja tokenów, napływy na giełdy | BRAK | — | — | Brak darmowego źródła on-chain w dozwolonej sieci. |

## Rozdział 29 — Globalny wywiad rynkowy

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Reżim, apetyt na ryzyko, rotacja, zmiany korelacji | ZROBIONE | `macro.py` | `test_regime_and_rotation` | Rzeczywisty przebieg: reżim `neutral`. |
| Zależności opóźnione sprawdzane na niezależnych próbach | ZROBIONE | `macro.granger`, `lead_lag` (Bonferroni + obie połowy historii) | `test_granger_detects_planted_lead_and_bonferroni` | 24 zależności potwierdzone w rzeczywistych danych. |
| Dane po zamknięciu dnia dostępne dopiero następnego dnia (bez zaglądania w przyszłość) | ZROBIONE | `context.py` | `test_signals_are_causal` | |

## Rozdział 30 — Wiadomości i polityka

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Legalne źródła oficjalne | ZROBIONE | `news.py` (`FEEDS`) | `test_parse_classify_sentiment_novelty`, `test_parse_treasury_json_index` | Fed 20, SEC 25, CFTC 10, Biały Dom 30, EBC 15 pozycji; Treasury przez oficjalny indeks JSON. |
| Reakcja 1m…7d, własna baza wpływu, uczenie powtarzalnego wpływu | ZROBIONE | `measure_impact`, `learn` | `test_impact_and_learning`, `test_news_known_only_after_detection` | 639 pomiarów reakcji w rzeczywistym przebiegu. |
| Wpisy polityków i influencerów w mediach społecznościowych | BRAK | — | — | Brak legalnego darmowego API (X wymaga płatnego dostępu i logowania); system czyta tylko oficjalne RSS. |

## Rozdział 31 — Crash Risk Engine

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Klasy 0–20…81–100 | ZROBIONE | `detectors.crash_level`, `crash_score` | `test_crash_levels` | Rzeczywisty przebieg: 14/100. |
| Weryfikacja progów na historii, test reakcji, fałszywe alarmy i koszt utraconych okazji | ZROBIONE | `validate_crash_thresholds`, `pipeline.research_tasks` | `test_crash_threshold_validation`, `test_defensive_gating_blocks_buys_at_critical_crash_risk` | Porównanie polityk (brak reakcji / blokada / −50% / 75% gotówki) zapisane w wynikach badań. |
| Składowe derywatów i niewypłacalności | CZĘŚCIOWO | `live_signals.components` | `test_live_components_aligned_to_known_time` | Historia od startu zbierania; awarie giełd — brak źródła historycznego. |

## Rozdział 32 — Alokacja

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Equal, Risk Parity, Inverse Vol, Min Var, HRP, ułamkowy Kelly z limitem, sygnałowa | ZROBIONE | `allocation.py` | `test_allocation_methods_valid` | |
| Skorelowane krypto ≠ niezależne zakłady (efektywna liczba zakładów) | ZROBIONE | `effective_bets`, `diversification` | `test_correlated_assets_are_not_independent_bets` | Raport (sekcja 12) pokazuje ENB i średnią korelację portfeli głównych. |
| Limity sektorowe i ekspozycji, 0–100% gotówki, przealokowanie tylko gdy opłaca się po kosztach | ZROBIONE | `cap_frame`, `rebalance_decision`, `strategies._limit` | `test_sector_caps_and_rebalance_cost_gate`, `test_rebalance_band_and_halt` | |

## Rozdział 33 — 12 agentów

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| 12 agentów, BUY/SELL/HOLD/ABSTAIN, pewność, dowody, źródła, ryzyka, warunek unieważnienia | ZROBIONE | `agents.py` | `test_twelve_agents_votes_and_veto` | |
| Wagi z trafności poza próbą, zależność agentów, weto Risk Managera | ZROBIONE | `oos_weights`, `dependency_adjust`, `consensus` | `test_agent_weights_use_only_known_outcomes` | |
| Bez płatnych modeli językowych | ZROBIONE | całość | `test_no_live_trading_code` (brak zależności od płatnych API) | Tylko numpy/pandas/scipy/scikit-learn. |

## Rozdział 34 — Audytor godzinowy

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Co godzinę: odtworzenie kont z dziennika i porównanie | ZROBIONE | `auditor.run`, `replay` | `test_audit_clean_then_tamper_halt_rebuild_resume` | Rzeczywisty przebieg: audyt `ok`, 0 problemów. |
| Rozbieżność → wstrzymanie → incydent → przyczyna → odbudowa → test spójności → wznowienie | ZROBIONE (test) | `handle_discrepancy`, `rebuild_from_journal`, `recovery_check` | jw., `test_hash_chain_tamper_keeps_halt` | W rzeczywistości nie wystąpiła rozbieżność; test wprowadza ją celowo. |
| Historia nie nadpisywana | ZROBIONE | wyzwalacze tylko-dopisywanie, łańcuch SHA-256 na transakcjach | `test_hash_chain_tamper_keeps_halt` | |

## Rozdział 35 — Diagnostyka i naprawa

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Monitor zasobów, watchdog, restart zadania | ZROBIONE | `health.py` (`watchdog`, `check_resources`) | `test_watchdog_restarts_hung_task`, `test_sync_data_watchdog_thread_uses_own_connection` | |
| Przełączanie dostawców danych przy awarii | ZROBIONE | `market_data.py` | `test_failover_on_schema_change_and_gap_fill` | |
| Zmiany kodu przez AI: gałąź, testy, audyt, akceptacja | ZROBIONE | `GUARDRAILS.md`, `.github/workflows/quant-lab.yml` | job `tests` w CI | Ochronę gałęzi domyślnej musi włączyć Karol w ustawieniach GitHub (AI nie ma tego uprawnienia). |
| AI nie usuwa limitów ryzyka | ZROBIONE | `guard.py` (zatwierdzenie poluzowania odrzucane w CI i w sesjach Claude) | `test_guard_rejects_loosening_without_human`, `test_risk_limits_clamp` | |

## Rozdział 36 — Baza wiedzy

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| Decision ID i dokładne informacje z chwili decyzji | ZROBIONE | tabela `decisions`, `memory.explain` | `test_decision_memory` | |
| Wyszukiwanie podobnych sytuacji (liczba, mediana, najgorszy, DD, po kosztach) | ZROBIONE | `memory.similar` | jw. | |

## Rozdział 37 — Poziomy gotowości

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| LEVEL 0–5 z kryteriami (L5: ≥90 dni forward, PF>1,3, odporność na 2× koszty, brak błędów księgowych, brak przecieku, stabilność, benchmark, niepewność) | ZROBIONE | `readiness.py` | `test_readiness_levels` | Aktywne po pierwszym cyklu tygodniowym: L1 34, L2 4, L3 1; 73 warianty utworzone przez ewolucję mają L0 do następnej oceny tygodniowej. |
| L4/L5 | W WERYFIKACJI | jw. | — | Wymagają 30 i 90 dni testu forward. Najwcześniej: L4 ok. 2027-01-20, L5 ok. 2027-03-21. |
| L5 nie uruchamia prawdziwego handlu | ZROBIONE | `GUARDRAILS.md` | `test_no_live_trading_code` | |

## Rozdział 38 — Raport dzienny 19:00 (Chicago)

| Wymaganie | Status | Kod | Test | Wynik / ograniczenia |
|---|---|---|---|---|
| 20 sekcji, tylko rzeczywiste dane | ZROBIONE | `report.py` | `test_report_and_dashboard` | Pierwszy raport z prawdziwych danych: `raport-2026-12-20.md`. |
| Automatycznie o 19:00 America/Chicago | CZĘŚCIOWO | `report.due`, harmonogram w workflow | — | Harmonogram GitHub Actions działa tylko na gałęzi domyślnej — zacznie po scaleniu PR. |

## Rozdział 39 — Test końcowy

| Wymaganie | Dowód | Status |
|---|---|---|
| Prawdziwe ceny | Binance 17 519 świec 1h × 10 krypto; Yahoo dzienne dla makro; ceny BTC z Binance i Coinbase zgodne | ZROBIONE |
| WebSocket | Coinbase: 676 wiadomości, 495 transakcji, zbudowane świece 1m | ZROBIONE |
| Zapisy w bazie | `evidence` — liczności tabel | ZROBIONE |
| Symulowane kupna/sprzedaże, prowizje, częściowe wypełnienia, trailing stop, reakcja na spadki | backtest 112 strategii (pełny dziennik), forward od bieżącej świecy | ZROBIONE (backtest), W WERYFIKACJI (forward) |
| 12 portfeli głównych, 100 wariantów | tabela `strategies` | ZROBIONE |
| Trenowanie modeli, backtesty, raporty | `models` (każda wersja walk-forward, także wycofane; ostatnia zapisana na dysk), `metrics`, `reports` | ZROBIONE — rejestr modeli naprawiony 2026-12-21 (wcześniej modele były trenowane, ale nie zapisywane) |
| Wykrywanie awarii, restart, kopia zapasowa | test końcowy w CI (zabicie procesu `SIGKILL`, ponowny cykl, audyt); kopia 209 900 wierszy, integralność `ok` | ZROBIONE |
| Dashboard, widok telefonu | `dowody/dashboard-komputer.png`, `dowody/dashboard-telefon.png` (tabele mieszczą się na ekranie telefonu) | ZROBIONE |

## Rozdział 40 — Zasady pracy

| Wymaganie | Status | Uwagi |
|---|---|---|
| Jeden projekt, nie MVP, macierz po każdym module | ZROBIONE | Ten plik. |
| Darmowe legalne odpowiedniki płatnych API | ZROBIONE | Binance/Coinbase/Kraken publiczne, Yahoo, RSS instytucji, GitHub API. |
| Długie testy w trwałym środowisku | W WERYFIKACJI | GitHub Actions co godzinę, stan przenoszony między przebiegami jako artefakt (30 dni). |

## Czego nie da się zrobić teraz i dlaczego

1. **Rozdziały 1–22 nie zostały dostarczone.** Portfele główne M01–M12 zdefiniowano w laboratorium; jeśli
   rozdziały 1–22 opisują je inaczej, trzeba je dostosować.
2. **Test forward 30/90 dni** (L4/L5, ch. 37) wymaga czasu kalendarzowego. Nie da się go skrócić bez
   fałszowania wyników.
3. **Dane on-chain, wieloryby, copy trading prawdziwych traderów.** Brak legalnego darmowego źródła w
   dozwolonej sieci. Rodzina Whale Tracking używa przybliżenia: skrajny wolumen i przewaga agresywnych kupujących (taker buy
   z publicznych świec Binance);
   Copy Trading kopiuje liderów laboratorium.
4. **Media społecznościowe polityków i influencerów.** X/Truth Social nie mają darmowego legalnego API;
   system czyta tylko oficjalne kanały instytucji.
5. **Przepływy stablecoinów, odblokowania tokenów, likwidacje, koncentracja tokenów.** Brak źródła w
   dozwolonej sieci — składowe mają wagę 0 i jawny opis „BRAK”, nie są zgadywane.
6. **Harmonogram godzinowy i raport 19:00** działają automatycznie dopiero po scaleniu PR do gałęzi
   domyślnej (ograniczenie GitHub Actions).
7. **Ochrona gałęzi domyślnej** (wymagane testy przed scaleniem) — ustawia właściciel repozytorium.
