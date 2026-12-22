# MODEL_IMPROVEMENTS — uczenie się systemu (AUDIT V2 pkt 14–19)

Uczciwe podsumowanie: **żaden model ani żadna zmiana z tego etapu nie poprawiła wyniku strategii.** Etap 4 dodaje
narzędzia, dzięki którym system wie, kiedy się myli, oraz zapis tego, co sprawdzono i odrzucono. Liczby z
prawdziwych danych: Binance 1 h, 10 instrumentów, 2024-12-21 → 2026-12-21.

## pkt 14. Dziennik decyzji z wynikami — `quant_lab/decision_log.py`

Tabela `decisions` już zapisywała stan informacji (migawka z sumą SHA-256, cechy, ryzyko krachu, reżim, głosy
agentów, wersja modelu i konfiguracji). Dodane, tylko do dopisywania:

| Tabela | Zawartość | Zasada bez przyszłości |
|---|---|---|
| `decision_context` | prawdopodobieństwo ML (prognoza championa ≤ 2 h przed decyzją, z nazwą modelu i czasem), oczekiwany zwrot = średni wynik 24 h wcześniejszych decyzji tej strategii i strony, z liczbą obserwacji | tylko wyniki z `ts_end ≤ ts` decyzji, także gdy kontekst liczony jest później |
| `decision_outcomes` | wynik po 1 h, 4 h, 12 h, 24 h, 48 h, 7 d; MFE i MAE (z high/low w oknie); koszt wykonania w bps z dziennika wykonań; cena odniesienia = VWAP wykonań | liczone dopiero po upływie horyzontu; brak świecy dokładnie w t + h → `missing_price`, bez przybliżania |

Kierunek: dla sprzedaży wynik dodatni oznacza, że cena potem spadła (sprzedaż „uratowała”).
`decision_log.report()` podaje na każdy horyzont: liczbę, średni wynik, trafność, MFE/MAE, koszt, liczbę braków
oraz korelację oczekiwanego i zrealizowanego wyniku 24 h (sprawdza, czy system umie przewidywać własne wyniki).
Wywoływane w każdym cyklu pipeline (`summary.decision_outcomes`).

Testy (`test_audit_v2_stage4.py`):
- `test_outcomes_per_horizon_with_mfe_mae_and_direction`: wartości liczone ręcznie, kierunek sprzedaży,
  idempotencja, zapis tylko do dopisywania;
- `test_outcome_not_computed_before_horizon_and_missing_price_not_approximated`;
- `test_expected_return_uses_only_outcomes_known_before_decision`.

**Poprawka po audycie ML (V2-M5, commit c2d6771):** wynik sprzedaży liczony jest teraz jako 1 − cena_końcowa/cena
odniesienia, symetrycznie do kupna. Wcześniej był to ref/c − 1, wzór wypukły: na rynku bez trendu sprzedaż miała
średnio dodatni wynik (≈ σ²·h), więc zawyżał trafność sprzedaży. Liczby niżej powstały przed tą poprawką.

Uruchomione na kopii prawdziwej bazy z cykli forward (`lab7`): 513 decyzji z 6 godzin (2026-12-21
02:00–08:00 UTC), ostatnia świeca 08:00. Rozliczone 811 wyników, 0 braków ceny:

| Horyzont | n | Średni wynik | Trafność | MFE | MAE | Koszt |
|---|---|---|---|---|---|---|
| 1 h | 476 | +50,8 bps | 85,7% | +69,0 bps | −19,8 bps | 12,4 bps |
| 4 h | 335 | +36,1 bps | 72,8% | +100,7 bps | −40,8 bps | 12,4 bps |
| 12 h – 7 d | 0 | — horyzont jeszcze nie minął | | | | |

**To nie jest dowód skuteczności.** Wszystkie decyzje pochodzą z jednych 6 godzin jednego ruchu rynku, są ze sobą
silnie skorelowane (wiele portfeli, te same instrumenty, ta sama godzina), a dłuższe horyzonty nie są jeszcze
znane. Korelacja „oczekiwany ↔ zrealizowany” nie jest jeszcze liczona (wymaga ≥ 20 wcześniejszych wyników 24 h).
Wiarygodne liczby da dopiero działające laboratorium (test 72 h u Karola i dalej).

## pkt 15. Kontrfakty — `quant_lab/counterfactual.py` (istniał) + atrybucja z etapu 3

Silnik kontrfaktów (osobna baza, scenariusze opóźnienia, limitu, częściowej sprzedaży, trailing stop, wyniki
liczone dopiero po horyzoncie) był już w kodzie. Etap 3 dodał kontrfakty na poziomie strategii:
- bez stopu,
- bez ochrony zysku,
- sygnał opóźniony o 1 h,
- handel raz na dobę,
- 10 wariantów ablacji M01.

Wyniki: `STRATEGY_ATTRIBUTION.md`.

## pkt 16. Pamięć błędów i sukcesów — `learning_log`

Problem → hipoteza → eksperyment → wynik → niezależna walidacja. Każdy etap to nowy wiersz, więc historia
nieudanych hipotez zostaje. **Status `confirmed` wymaga walidacji na oknie danych rozłącznym z oknem eksperymentu
i z wynikiem `passed: true`. Kod odrzuca inne potwierdzenia** (`test_learning_log_requires_independent_validation_and_keeps_history`).
Wpisy z tego audytu (`quant_lab/audit/v2/learning_log_seed.json`, wczytywane idempotentnie w każdym cyklu):

| Klucz | Hipoteza | Stan | Dowód |
|---|---|---|---|
| v2-ml-in-m01 | prawdziwe prognozy ML poprawią M01 | **odrzucona** | −32,32% wobec −30,85% bez ML |
| v2-new-families | 6 nowych rodzin da przewagę lub dywersyfikację zysków | **odrzucona** | wszystkie netto od −17% do −33% |
| v2-no-trade | filtr NO TRADE zmniejszy straty bez utraty zysków | **przetestowana** (niepotwierdzona) | mniejsze straty w 10/10 tracących portfelach; nietestowany w hossie |
| v2-logistic-confident-tail | prognozy logistyczne z p > 0,6 mają przewagę | **otwarta** | trafność 54,9% (n = 3286) wobec 45,8% bazowo; wymaga danych forward |

Żadna hipoteza nie jest potwierdzona, bo żadna nie przeszła niezależnej walidacji.

## pkt 17. Champion–challenger (bez zmian w zasadach)

Mechanizm z etapu 4 poprzedniego audytu działa bez zmian. Po poprawce P0-3 przeliczony na obu wersjach kodu
(identyczne wyniki: `ML_LEAKAGE_REPORT.md`):
- 47 z 53 tygodni bez championa,
- 1 awans (2026-10-19),
- 1 wycofanie (2026-11-23),
- 4 utrzymania.

**„Brak championa” jest poprawnym wynikiem i obecnym stanem.**

## pkt 18. Kalibracja — `quant_lab/calibration.py`

Brier, LogLoss, ECE, diagram niezawodności z 95% przedziałami Wilsona, porównanie z prognozą naiwną. Częstość
bazowa naiwnej prognozy jest znana w chwili prognozy (tylko etykiety zamknięte wcześniej), więc punkt odniesienia
nie zagląda w przyszłość.

Prawdziwe dane, prognozy poza próbą z `ml.walk_forward` (purge w czasie), etykieta: zwrot 24 h > 24 bps,
165 570 prognoz, 2025-01-29 → 2026-12-20:

| Model | Brier | Brier naiwny | Brier skill | LogLoss | LogLoss naiwny | ECE | p > 0,6: n / trafność |
|---|---|---|---|---|---|---|---|
| regresja logistyczna | 0,24936 | 0,24733 | **−0,0082** | 0,69228 | 0,68781 | 0,028 | 3286 / 54,9% |
| LightGBM | 0,25364 | 0,24733 | **−0,0255** | 0,70413 | 0,68781 | 0,050 | 6764 / 50,0% |

Częstość bazowa: 45,75%.

Diagram niezawodności, regresja logistyczna (fragment):
- p 0,3–0,4 → częstość 46,1% (n = 28 935);
- p 0,4–0,5 → 43,5% (n = 120 563);
- p 0,5–0,6 → 44,6% (n = 11 609);
- p 0,8–0,9 → 57,7% (n = 201).

LightGBM jest odwrócony w dolnych przedziałach: p 0,1–0,2 → częstość 59,4% (n = 768).

**Poprawka po audycie ML (V2-M6, commit c2d6771).** Audytor zauważył, że skrypt oceniał zdarzenie „zwrot > 24 bps”,
a model był uczony na „zwrot > 40 bps” (domyślny próg `ml.walk_forward`). Model przewidywał więc inne zdarzenie niż
oceniane, co samo psuje kalibrację. Skrypt uczy teraz na tym samym progu. Ponowny pomiar na tej samej kopii bazy
(`lab2`, te same 165 570 prognoz i okres):

| Model | Brier | Brier naiwny | Brier skill | LogLoss | LogLoss naiwny | ECE | p > 0,6: n / trafność |
|---|---|---|---|---|---|---|---|
| regresja logistyczna (po) | 0,24953 | 0,24733 | **−0,0089** | 0,69254 | 0,68781 | 0,038 | 3985 / 53,7% |
| LightGBM (po) | 0,25366 | 0,24733 | **−0,0256** | 0,70385 | 0,68781 | 0,054 | 7967 / 49,0% |

Wynik się nie poprawił: rozbieżność progów nie była przyczyną słabości. Oba modele nadal są gorsze od prognozy
naiwnej. Tabela „przed” zostaje powyżej jako zapis wcześniejszego pomiaru.

**Wniosek: oba modele są gorsze od stałej prognozy i źle skalibrowane** (ECE > 0,02, nadmierna pewność siebie). To
spójne z AUC ≈ 0,51 i z decyzjami champion–challenger. Ogon regresji logistycznej (p > 0,6) to hipoteza, nie wynik.

Testy:
- `test_calibration_metrics_detect_overconfidence`: model idealnie skalibrowany ma ECE < 0,02; model zbyt pewny
  siebie ma ECE > 0,1; szum daje Brier skill ≈ 0;
- przedziały Wilsona zawierają częstość.

Polecenie: `PYTHONPATH=. python quant_lab/audit/scripts/v2_calibration.py <kopia lab.sqlite>` (~40 s).

## pkt 19. Dryf, degradacja, zależności, automatyczne wycofanie — `quant_lab/ml_ops.py`

| Mechanizm | Działanie | Test |
|---|---|---|
| dryf cech (PSI) | istniał; alarm → wycofanie | `test_feature_drift_triggers_rollback` |
| degradacja prognoz na żywo | istniała; **po audycie ML (V2-M4): sama strata po kosztach (n ≥ 30) → wycofanie do poprzednika.** Wcześniej wymagano też AUC < 0,5, a przy etykietach jednej klasy (wszystkie transakcje stratne) AUC ustawiano na 0,5, więc tracący model zostawał | `test_live_degradation_rolls_back_to_previous_champion`, `test_v2m4_champion_losing_after_costs_is_retired_even_with_auc_above_half` |
| **dryf koncepcji** (nowe) | AUC na żywo niższe o > 0,05 od AUC poza próbą z chwili wyboru (n ≥ 200) → alarm `concept_drift` | `test_concept_drift_alarm_when_live_auc_drops` |
| **zmiana zależności** (nowe) | przy awansie zapisywane są wersje Pythona, numpy, pandas, sklearn, xgboost, lightgbm, catboost. Inna wersja w środowisku → model przestaje prognozować, monitor go wycofuje i przywraca poprzednika tylko wtedy, gdy ten ma zgodne wersje; incydent `model_rollback` | `test_dependency_change_blocks_predictions_and_rolls_back` |

Modele zapisane przed tą zmianą nie mają zapisu wersji. Dostają status `unknown_env`: są raportowane, ale nie
wycofywane automatycznie. Bez tego zmiana kodu wycofałaby wszystkie istniejące modele naraz.

## Polecenia testów

```
python -m pytest -q -p no:cacheprovider quant_lab/tests/test_audit_v2_stage4.py quant_lab/tests/test_stage4_ml.py
```
