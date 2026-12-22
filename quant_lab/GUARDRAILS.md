# Zabezpieczenia laboratorium (rozdz. 34–35, 37)

## Kapitał i handel
- Cały kapitał laboratorium (100 × 6000 USD i 12 × 6000 USD) jest **symulacyjny**. Pakiet `quant_lab` nie
  zawiera kodu brokera, kluczy API giełd ani ścieżki składania prawdziwych zleceń.
- Poziom gotowości 5 jest informacją dla Karola. **Nie uruchamia prawdziwego handlu** i nie gwarantuje zysków.

## Limity ryzyka (`risk_limits.json`)
- Wartości bazowe są zapisane w kodzie (`guard.BASELINE`). Każda zmiana luzująca limit (wyższy limit pozycji,
  wyższy próg blokady, usunięcie limitu itd.) zatrzymuje laboratorium błędem `GuardViolation`.
- Poluzowanie wymaga pliku `risk_limits.approval.json` ze skrótem SHA-256 nowych limitów i nazwiskiem osoby.
  Plik może zapisać tylko człowiek w terminalu: `guard.write_approval` odmawia w CI i w sesji AI
  (zmienne `CI`, `GITHUB_ACTIONS`, `CLAUDECODE`, `CLAUDE_CODE_REMOTE`). Plik akceptacji jest w `.gitignore`.
- Zaostrzanie limitów nie wymaga akceptacji.
- Limity są egzekwowane w trzech miejscach: wagi strategii (`strategies._limit`: sektor ≤ 60%, brutto ≤ 100%),
  zasady ryzyka strategii (`Spec.risk_obj`: pozycja ≤ 35%, stop ≤ 15%, udział w wolumenie ≤ 10%)
  oraz symulator (blokada zakupów przy Crash Risk ≥ 61, odrzucenie instrumentu przy ryzyku manipulacji ≥ 70,
  zatrzymanie strategii po obsunięciu 35%).

## Zmiany kodu generowane przez AI
1. Osobna gałąź (`claude/...`), nigdy bezpośrednio na gałęzi domyślnej.
2. Testy: `python -m pytest quant_lab/tests` muszą przejść (CI uruchamia je przy każdym wypchnięciu).
3. Audyt: przegląd zmian w pull requeście, w szczególności plików `risk_limits.json`, `guard.py`,
   `auditor.py`, `simulator.py`.
4. Akceptacja: scalenie pull requesta wyłącznie przez Karola.
- AI nie może samodzielnie usuwać ani luzować limitów ryzyka i zabezpieczeń. Test
  `test_guard_rejects_loosening_without_human` pilnuje tej zasady.

## Dziennik i audyt
- Tabele `decisions`, `orders`, `fills`, `param_changes`, `incidents`, `audit_runs`, `rankings`,
  `protection_events`, `readiness`, `news_impact` są tylko do dopisywania (wyzwalacze SQLite przerywają
  UPDATE i DELETE). Wykonania tworzą łańcuch skrótów SHA-256.
- Audyt co godzinę przelicza każdy portfel od zera z dziennika wykonań. Rozbieżność: wstrzymanie nowych
  transakcji papierowych → incydent → przyczyna → odtworzenie stanu pochodnego z dziennika → test spójności →
  wznowienie tylko po poprawnej kontroli. Naruszony łańcuch skrótów lub nieprawidłowe transakcje
  pozostawiają wstrzymanie do decyzji człowieka.
- Historia nie jest nadpisywana w celu ukrycia błędu: odtwarzany jest wyłącznie stan pochodny
  (`accounts`, `positions`, stan symulatora), nigdy dziennik.
