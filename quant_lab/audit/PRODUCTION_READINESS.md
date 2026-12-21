# Gotowość produkcyjna (paper trading)

Stan na 2026-12-21. **System nie jest gotowy do pracy produkcyjnej 24/7** — brakuje elementów etapu 8 i testu
72 h. Wszystkie operacje są wyłącznie papierowe; w kodzie nie ma ścieżki składania prawdziwych zleceń (moduł L2
używa wyłącznie publicznych ksiąg zleceń i kont `paper_*`).

| Obszar | Stan | Dowód / brak |
|---|---|---|
| Poprawność księgowa | gotowe | etap 1 i 2: testy, uzgadnianie salda, łańcuch skrótów wykonań |
| Powtarzalność wyników | gotowe od `19988b6` | B11 — `test_reproducibility.py` (4 procesy) |
| Ochrona kapitału | gotowe | etap 3 |
| Walidacja przed awansem | gotowe | etap 5 — obecnie 0/15 strategii zalicza bramkę |
| Źródła danych | częściowo | etap 6: SEC wymaga `QUANT_LAB_SEC_UA`; ETF kreacje i on-chain niedostępne |
| Cykl godzinowy | działa w CI (`quant-lab.yml`, cron „17 * * * *” na gałęzi domyślnej) i ręcznie | log cyklu 09:30 UTC |
| Docker Compose laboratorium | brak | do zrobienia w etapie 8 |
| Heartbeat, monitoring opóźnień, autostart | brak / częściowo | etap 8 |
| Backup i odtworzenie | częściowo | `health.backup/verify_backup/restore` z weryfikacją; brak testu „odtworzenie całego systemu” (scenariusz 16) |
| Test ciągłości 72 h | nie rozpoczęty | |
| Pokrycie testami ≥ 85% | niezmierzone | etap 10 |

Nierozwiązane problemy: patrz `BUG_REPORT.md` (U1–U3) i `AUDIT_PROGRESS.md`.
