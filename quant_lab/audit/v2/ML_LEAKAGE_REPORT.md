# ML_LEAKAGE_REPORT — wyciek danych przy wspólnej luce czasowej (AUDIT V2 P0-3)

## Mechanizm

Etykiety i część cech liczono przesunięciem po wierszach: `close.shift(-24)`. Purge w `champion_challenger`
zakłada, że etykieta próbki z chwili t kończy się w t + 24 h (`te = ws − 24 h`). Gdy w danych brakuje świec
WSZYSTKICH instrumentów (wspólna luka, więc indeks panelu ją „przeskakuje”), 24 wiersze dalej to więcej niż
24 h. Etykiety próbek treningowych tuż przed purge kończyły się wtedy w oknie walidacji, czyli trening widział
ceny z walidacji.

## Odtworzenie (dokładnie według zgłoszenia)

`synthetic_panel(4000)`, BTC/ETH/SOL, horyzont 24 h, okno walidacji 720 h. Usunięte 12 h wszystkich
instrumentów tuż przed walidacją; zamknięcia pierwszych 12 h walidacji × 5. Porównanie etykiet i cech treningu
(2160 h przed purge) z wersją bez manipulacji:

| Wersja | Zmienione etykiety treningowe | Cechy treningowe |
|---|---|---|
| bf7661f (przed) | **32 z 6480** | — |
| 4dfe610 (po) | **0 z 6480** | identyczne (`assert_frame_equal`) |

Test: `quant_lab/tests/test_audit_v2_p0.py::test_p0_3_common_gap_before_validation_does_not_leak_into_training_labels`.

## Poprawka (commit 4dfe610)

- `quant_lab/timegrid.py`: regularna siatka czasu; `forward_returns` (koniec etykiety dokładnie t + h, brak ceny =
  brak etykiety, próbka odpada), `label_end`, `forward_min`.
- Cechy (`ml.features`) liczone na siatce: okno kroczące obejmujące lukę daje NaN zamiast sklejać odległe świece.
- Etykiety na siatce w: `ml.walk_forward`, `ml_ops.build_xy`, `agents.oos_weights`, `detectors.calibrate`,
  `detectors.validate_crash_thresholds`, `pipeline.crash_policy_test`.
- Purge w `ml.walk_forward`: `t_k − h` w czasie zamiast `idx[k − h]` w wierszach.
- Kontrola dostępności: próbka trafia do treningu tylko wtedy, gdy koniec jej etykiety jest wcześniejszy niż
  początek okna oceny. Embargo po oknie nie jest potrzebne w walk-forward, bo trening jest zawsze przed oknem.
  `validation.purged_kfold` (trening także po bloku testowym) ma purge i embargo, ale liczone w świecach
  szeregu zwrotów symulacji, który ma stały krok.
- Testy szeregów nieregularnych:
  - `test_p0_3_label_end_is_real_time_not_row_count` (etykieta z ceny w t + 24 h, a gdy jej brak — NaN),
  - `test_p0_3_walk_forward_labels_are_time_based_too`.

## Przeliczenie metryk ML na prawdziwych danych

Dane: Binance, 17 525 świec 1 h × 10 instrumentów (2024-12-21 → 2026-12-21). Wynik wprost:

1. Indeks prawdziwych danych nie ma żadnej luki (0 kroków ≠ 1 h). Etykiety różniące się między starą i nową
   metodą: **0 z 175 010**.
2. Wejścia modeli są bit w bit identyczne: skróty SHA-256 X / y / fwd z `ml_ops.build_xy` na bf7661f i po
   poprawce: `7dc7d14c69cc449a / 3e69f9a34a63692b / 66b5f128e70afe05` (oba).
3. Pełne przeliczenie 53 cotygodniowych rund champion/challenger (7 modeli, 3 okna po 720 h) osobno na obu
   wersjach kodu: **wyniki identyczne we wszystkich 53 rundach** (`diff` = brak różnic). Czas 619 s i 627 s.
   Wydruki: `paper-trading/quant-lab/dowody/audit-v2-ml-przeliczenie.md`.

Metryki po poprawce (ostatnie okno oceny każdej rundy, 53 rundy, 2025-12-22 → 2026-12-21):

| Model | Średnie AUC | Mediana wyniku netto (bps/transakcję) | Rundy z wynikiem > 0 i n ≥ 30 |
|---|---|---|---|
| logistic | 0,507 | −23,8 | 20 / 53 |
| rf | 0,510 | −49,1 | 13 / 53 |
| gbm | 0,507 | −58,1 | 11 / 53 |
| xgboost | 0,507 | −81,0 | 3 / 53 |
| lightgbm | 0,509 | −84,9 | 2 / 53 |
| catboost | 0,508 | −81,3 | 3 / 53 |
| ensemble | 0,507 | −82,5 | 8 / 53 |

Decyzje: 47 rund bez modelu, 1 awans (regresja logistyczna, 2026-10-19), 4 utrzymania, 1 wycofanie
(2026-11-23, wynik −0,24% na transakcję po kosztach).

Uwaga do starszej tabeli w `quant_lab/audit/PERFORMANCE_REPORT.md` (AUC 0,522–0,528): pochodzi z wersji 1
skryptu (jedno okno oceny 720 h). Powyższe wartości liczy obowiązująca wersja 2 (trzy okna). Decyzje wersji 2
są te same co w raporcie etapu 4.

## Wniosek

- Błąd był prawdziwy i groźny dla danych z lukami (np. przerwa w pracy giełdy lub dostawcy). Na obecnych
  danych nie zawyżył żadnej metryki — wyniki ML przed i po poprawce są identyczne.
- Rzetelny odczyt pozostaje bez zmian: **żaden model nie ma stabilnej przewagi po kosztach** (AUC ≈ 0,51,
  mediana wyniku netto ujemna dla wszystkich 7 konfiguracji). System poprawnie odmawia wdrożenia modelu w 47
  z 53 tygodni.

## Polecenia

```
python -m pytest -q -p no:cacheprovider quant_lab/tests/test_audit_v2_p0.py -k p0_3
PYTHONPATH=. python quant_lab/audit/scripts/stage4_evidence.py <kopia lab.sqlite> <wyniki.sqlite> 52
```
